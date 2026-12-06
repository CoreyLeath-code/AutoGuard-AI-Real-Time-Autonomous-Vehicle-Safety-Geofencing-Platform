"""Metadata-only dead-letter messages for synthetic telemetry experiments."""

import json
from typing import Any

from .events import TOPIC

REJECTION_TOPIC = f"{TOPIC}_rejected"


def publish_rejection(producer: Any, record: Any, reason: str) -> None:
    """Require acknowledgement before the caller commits the source offset."""
    if reason not in ("invalid_schema", "conflicting_event_id"):
        raise ValueError("Unsupported rejection reason")
    metadata = {
        "schema_version": 1,
        "source_topic": record.topic,
        "source_partition": record.partition,
        "source_offset": record.offset,
        "reason": reason,
    }
    key = f"{record.topic}:{record.partition}:{record.offset}".encode()
    producer.send(
        REJECTION_TOPIC,
        key=key,
        value=json.dumps(metadata, sort_keys=True).encode(),
    ).get(timeout=15)
