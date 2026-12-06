"""Opt-in destructive experiments against labeled disposable CI containers only."""

import asyncio
import json
import os
import sqlite3
import subprocess
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from libs.streaming.events import TOPIC, synthetic_event
from libs.streaming.kafka_consumer import consume_records, process_record
from libs.streaming.kafka_producer import publish
from libs.streaming.replay_store import ReplayStore
from scripts.benchmark_http_api import request_once

pytestmark = pytest.mark.skipif(
    os.getenv("AUTOGUARD_RESILIENCE_TEST") != "1",
    reason="requires disposable labeled API and Kafka containers",
)
API = "autoguard-resilience-api"
BROKER = "autoguard-resilience-kafka"
BOOTSTRAP = "127.0.0.1:9092"
ORIGIN = "http://127.0.0.1:18082"


def docker(*args, timeout=30):
    return subprocess.run(
        ["docker", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    ).stdout


def require_disposable(name):
    label = docker(
        "inspect", "--format", '{{index .Config.Labels "autoguard.resilience"}}', name
    )
    assert label.strip() == "disposable-ci"


def evidence(name, report):
    path = Path(os.environ["AUTOGUARD_RESILIENCE_EVIDENCE"]) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


def wait_broker():
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            docker(
                "exec",
                BROKER,
                "/opt/kafka/bin/kafka-topics.sh",
                "--bootstrap-server",
                "localhost:9092",
                "--list",
                timeout=10,
            )
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            time.sleep(1)
    raise AssertionError("Broker did not recover")


def journal_rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return dict(conn.execute("SELECT event_id, payload FROM telemetry"))


def test_broker_interruption_and_replay(tmp_path):
    from kafka import KafkaConsumer, KafkaProducer
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import KafkaError
    from kafka.structs import OffsetAndMetadata, TopicPartition

    require_disposable(BROKER)
    report = {"scenario": "broker_kill_and_replay", "passed": False}
    producer = None
    consumer = None
    try:
        wait_broker()
        admin = KafkaAdminClient(bootstrap_servers=BOOTSTRAP)
        try:
            admin.create_topics(
                [NewTopic(name=TOPIC, num_partitions=1, replication_factor=1)]
            )
        finally:
            admin.close()
        group = f"resilience-{uuid4()}"
        partition = TopicPartition(TOPIC, 0)
        path = tmp_path / "replay.db"
        store = ReplayStore(path)

        def new_consumer():
            return KafkaConsumer(
                bootstrap_servers=BOOTSTRAP,
                group_id=group,
                enable_auto_commit=False,
                auto_offset_reset="earliest",
                consumer_timeout_ms=8000,
                max_poll_records=1,
            )

        producer = KafkaProducer(
            bootstrap_servers=BOOTSTRAP, acks="all", max_block_ms=3000, retries=0
        )
        first, pending, after = (
            synthetic_event(),
            synthetic_event(),
            synthetic_event(),
        )
        publish(producer, first)
        publish(producer, pending)
        consumer = new_consumer()
        consumer.assign([partition])
        consumer.seek_to_beginning(partition)
        record = next(consumer)
        assert record.offset == 0
        assert process_record(
            record.value,
            store,
            lambda: consumer.commit(
                {partition: OffsetAndMetadata(record.offset + 1, "", -1)}
            ),
        )
        record = next(consumer)
        assert record.offset == 1

        def interrupted_commit():
            raise RuntimeError("Injected interruption after durable write")

        with pytest.raises(RuntimeError, match="Injected interruption"):
            process_record(record.value, store, interrupted_commit)
        assert consumer.committed(partition) == 1
        assert len(journal_rows(path)) == 2
        consumer.close(autocommit=False)
        consumer = None
        report["committed_offset_before_outage"] = 1

        # Close the acknowledged producer while the broker is healthy. A
        # timed-out send on a warm producer can remain buffered after get()
        # raises; flushing it while the broker is down is not a recovery test.
        producer.close(timeout=15)
        producer = None
        stopped = time.monotonic()
        docker("kill", BROKER)
        # Explicit version avoids startup version discovery on the dead broker.
        # A fresh client has no cached topic metadata or outstanding sends.
        producer = KafkaProducer(
            bootstrap_servers=BOOTSTRAP,
            api_version=(3, 9, 0),
            acks="all",
            max_block_ms=3000,
            retries=0,
        )
        with pytest.raises(KafkaError):
            publish(producer, after)
        report["offline_publish_failed"] = True
        producer.close(timeout=15)
        producer = None
        restart = time.monotonic()
        docker("start", BROKER)
        wait_broker()
        producer = KafkaProducer(bootstrap_servers=BOOTSTRAP, acks="all")
        publish(producer, pending)
        publish(producer, after)
        report["broker_publish_recovery_seconds"] = time.monotonic() - restart

        # Reopen the same persistent journal and resume the real group offset.
        consumer = new_consumer()
        consumer.assign([partition])
        assert consumer.committed(partition) == 1
        consumer.seek(partition, 1)
        consume_records(consumer, ReplayStore(path))
        assert consumer.committed(partition) == 4
        rows = journal_rows(path)
        expected = {
            str(event.event_id): event.model_dump_json()
            for event in (first, pending, after)
        }
        assert rows == expected
        report.update(
            committed_offset_after_replay=4,
            unique_events=len(rows),
            expected_unique_events=3,
            duplicate_rows=0,
            recovery_with_replay_seconds=time.monotonic() - restart,
            total_experiment_interruption_seconds=time.monotonic() - stopped,
        )
        assert report["broker_publish_recovery_seconds"] <= 120
        assert report["recovery_with_replay_seconds"] <= 150
        report["passed"] = True
    finally:
        evidence("kafka-recovery.json", report)
        if consumer is not None:
            consumer.close(autocommit=False)
        if producer is not None:
            producer.close(timeout=15)


def test_api_container_failure_under_concurrent_traffic():
    require_disposable(API)
    token = Path(os.environ["AUTOGUARD_RESILIENCE_TOKEN_FILE"]).read_text().strip()
    report = {"scenario": "api_container_kill_restart", "passed": False}
    samples = []

    async def exercise():
        phase = "baseline"
        done = asyncio.Event()
        started = time.monotonic()
        async with httpx.AsyncClient(
            base_url=ORIGIN, timeout=2, trust_env=False
        ) as client:

            async def worker(index):
                while not done.is_set():
                    current = phase
                    row = await request_once(client, token)
                    samples.append(
                        {
                            **row,
                            "phase": current,
                            "worker": index,
                            "elapsed_seconds": time.monotonic() - started,
                        }
                    )
                    await asyncio.sleep(0.05)

            async def wait_for(predicate, seconds):
                deadline = time.monotonic() + seconds
                while time.monotonic() < deadline:
                    if predicate():
                        return
                    await asyncio.sleep(0.1)
                raise AssertionError("Expected traffic state not reached")

            def stable_successes(label):
                # Require a successful tail of 20 completed requests.
                rows = [row for row in samples if row["phase"] == label]
                return len(rows) >= 20 and all(row["ok"] for row in rows[-20:])

            workers = [asyncio.create_task(worker(i)) for i in range(4)]
            try:
                await wait_for(lambda: stable_successes("baseline"), 30)
                phase = "outage"
                killed_at = time.monotonic()
                await asyncio.to_thread(docker, "kill", API)
                await wait_for(
                    lambda: sum(
                        not row["ok"] for row in samples if row["phase"] == "outage"
                    )
                    >= 8,
                    15,
                )
                phase = "recovery"
                restart = time.monotonic()
                await asyncio.to_thread(docker, "start", API)
                await wait_for(lambda: stable_successes("recovery"), 60)
                report["stable_recovery_seconds"] = time.monotonic() - restart
                report["interruption_to_stable_seconds"] = time.monotonic() - killed_at
                assert report["stable_recovery_seconds"] <= 60
                phase = "post_recovery"
                await wait_for(lambda: stable_successes("post_recovery"), 15)
            finally:
                done.set()
                await asyncio.gather(*workers)
            # All started requests must have completed before success is decided.
            post_recovery = [
                row for row in samples if row["phase"] == "post_recovery"
            ]
            assert len(post_recovery) >= 20
            assert all(row["ok"] for row in post_recovery)
            report["passed"] = True

    try:
        asyncio.run(exercise())
    finally:
        report["samples"] = samples
        report["phase_counts"] = {
            label: {
                "attempts": sum(row["phase"] == label for row in samples),
                "successful": sum(
                    row["phase"] == label and row["ok"] for row in samples
                ),
            }
            for label in ("baseline", "outage", "recovery", "post_recovery")
        }
        evidence("api-recovery.json", report)
        print(json.dumps({key: val for key, val in report.items() if key != "samples"}))
