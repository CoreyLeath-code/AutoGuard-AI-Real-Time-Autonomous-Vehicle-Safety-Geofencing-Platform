"""At-least-once synthetic telemetry ingestion into a local journal."""

import os
from collections.abc import Callable
from typing import Any

from .events import TOPIC, TelemetryEvent
from .replay_store import ReplayStore


def process_record(
    payload: bytes, store: ReplayStore, acknowledge: Callable[[], None]
) -> bool:
    """Persist before acknowledging; fail without acknowledging invalid records."""
    event = TelemetryEvent.model_validate_json(payload)
    inserted = store.persist(event)
    acknowledge()
    return inserted


def consume_records(consumer: Any, store: ReplayStore) -> None:
    from kafka.structs import OffsetAndMetadata, TopicPartition

    for record in consumer:
        # Commit only this partition's next offset, not prefetched positions.
        offsets = {
            TopicPartition(record.topic, record.partition): OffsetAndMetadata(
                record.offset + 1, "", -1
            )
        }
        process_record(record.value, store, lambda: consumer.commit(offsets))


def main() -> None:
    from kafka import KafkaConsumer

    store = ReplayStore(os.getenv("TELEMETRY_JOURNAL", "telemetry.sqlite3"))
    consumer = KafkaConsumer(
        TOPIC,
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        group_id=os.getenv("TELEMETRY_GROUP_ID", "autoguard-simulation-v1"),
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        max_poll_records=1,
    )
    try:
        consume_records(consumer, store)
    finally:
        consumer.close(autocommit=False)


if __name__ == "__main__":
    main()
