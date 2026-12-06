"""At-least-once synthetic telemetry ingestion into a local journal."""

import os
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from .events import TOPIC, TelemetryEvent
from .quarantine import publish_rejection
from .replay_store import EventConflictError, ReplayStore


def process_record(
    payload: bytes, store: ReplayStore, acknowledge: Callable[[], None]
) -> bool:
    """Persist before acknowledging; fail without acknowledging invalid records."""
    event = TelemetryEvent.model_validate_json(payload)
    inserted = store.persist(event)
    acknowledge()
    return inserted


def process_with_quarantine(
    payload: bytes,
    store: ReplayStore,
    acknowledge: Callable[[], None],
    reject: Callable[[str], None],
) -> bool:
    """Only permanent input failures go to quarantine; other errors propagate."""
    try:
        event = TelemetryEvent.model_validate_json(payload)
    except ValidationError:
        reject("invalid_schema")
        acknowledge()
        return False

    try:
        inserted = store.persist(event)
    except EventConflictError:
        reject("conflicting_event_id")
        acknowledge()
        return False

    acknowledge()
    return inserted


def consume_records(
    consumer: Any, store: ReplayStore, rejection_producer: Any = None
) -> None:
    from kafka.structs import OffsetAndMetadata, TopicPartition

    for record in consumer:
        # Commit only this partition's next offset, not prefetched positions.
        offsets = {
            TopicPartition(record.topic, record.partition): OffsetAndMetadata(
                record.offset + 1, "", -1
            )
        }
        if rejection_producer is None:
            process_record(record.value, store, lambda: consumer.commit(offsets))
        else:
            process_with_quarantine(
                record.value,
                store,
                lambda: consumer.commit(offsets),
                lambda reason: publish_rejection(rejection_producer, record, reason),
            )


def main() -> None:
    from kafka import KafkaConsumer, KafkaProducer

    store = ReplayStore(os.getenv("TELEMETRY_JOURNAL", "telemetry.sqlite3"))
    bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    consumer = KafkaConsumer(
        TOPIC,
        bootstrap_servers=bootstrap,
        group_id=os.getenv("TELEMETRY_GROUP_ID", "autoguard-simulation-v1"),
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        max_poll_records=1,
    )
    try:
        producer = KafkaProducer(
            bootstrap_servers=bootstrap,
            acks="all",
            retries=3,
            max_in_flight_requests_per_connection=1,
            max_block_ms=10000,
        )
        try:
            consume_records(consumer, store, producer)
        finally:
            producer.close(timeout=15)
    finally:
        consumer.close(autocommit=False)


if __name__ == "__main__":
    main()
