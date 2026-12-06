"""Opt-in real-broker test; run against an isolated development Kafka instance."""

import json
import os
import sqlite3
from contextlib import closing
from uuid import uuid4

import pytest

from libs.streaming.events import TOPIC, synthetic_event
from libs.streaming.kafka_consumer import consume_records
from libs.streaming.kafka_producer import publish
from libs.streaming.quarantine import REJECTION_TOPIC
from libs.streaming.replay_store import ReplayStore


@pytest.mark.skipif(
    not os.getenv("AUTOGUARD_KAFKA_TEST_BOOTSTRAP"),
    reason="requires an isolated Kafka test broker",
)
def test_real_broker_delivery_and_quarantine(tmp_path):
    from kafka import KafkaConsumer, KafkaProducer
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.structs import TopicPartition

    bootstrap = os.environ["AUTOGUARD_KAFKA_TEST_BOOTSTRAP"]
    admin = KafkaAdminClient(bootstrap_servers=bootstrap)
    try:
        admin.create_topics(
            [
                NewTopic(name=TOPIC, num_partitions=1, replication_factor=1),
                NewTopic(
                    name=REJECTION_TOPIC, num_partitions=1, replication_factor=1
                ),
            ]
        )
    finally:
        admin.close()

    producer = KafkaProducer(bootstrap_servers=bootstrap, acks="all")
    consumer = KafkaConsumer(
        bootstrap_servers=bootstrap,
        group_id=f"autoguard-integration-{uuid4()}",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=10000,
    )
    rejection_reader = KafkaConsumer(
        REJECTION_TOPIC,
        bootstrap_servers=bootstrap,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=10000,
    )
    try:
        first, last = synthetic_event(), synthetic_event()
        publish(producer, first)
        publish(producer, first)
        malformed = producer.send(TOPIC, value=b"invalid").get(timeout=15)
        publish(producer, last)

        partition = TopicPartition(TOPIC, 0)
        consumer.assign([partition])
        consumer.seek_to_beginning(partition)
        path = tmp_path / "broker-journal.db"
        consume_records(consumer, ReplayStore(path), producer)
        assert consumer.committed(partition) == 4

        with closing(sqlite3.connect(path)) as conn:
            ids = {row[0] for row in conn.execute("SELECT event_id FROM telemetry")}
        assert ids == {str(first.event_id), str(last.event_id)}

        rejection = next(rejection_reader)
        assert json.loads(rejection.value) == {
            "schema_version": 1,
            "source_topic": TOPIC,
            "source_partition": malformed.partition,
            "source_offset": malformed.offset,
            "reason": "invalid_schema",
        }
    finally:
        rejection_reader.close(autocommit=False)
        consumer.close(autocommit=False)
        producer.close(timeout=15)
