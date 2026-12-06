"""Offline regressions; no broker, real telemetry, or vehicle hardware needed."""

import json
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from libs.streaming.events import TOPIC, TelemetryEvent, synthetic_event
from libs.streaming.kafka_consumer import process_record
from libs.streaming.kafka_producer import publish
from libs.streaming.replay_store import ReplayStore


def test_versioned_event_round_trip():
    event = synthetic_event()
    assert TelemetryEvent.model_validate_json(event.model_dump_json()) == event


@pytest.mark.parametrize(
    "field, value",
    [
        ("schema_version", 2),
        ("latitude", 91),
        ("longitude", -181),
        ("speed_mps", -1),
        ("speed_mps", float("inf")),
        ("vehicle_id", "real-vehicle"),
        ("recorded_at", "2026-01-01T00:00:00"),
        ("unexpected", True),
    ],
)
def test_invalid_event_is_never_acknowledged(tmp_path, field, value):
    payload = synthetic_event().model_dump(mode="json")
    payload[field] = value
    ack = Mock()
    with pytest.raises(ValidationError):
        process_record(
            json.dumps(payload).encode(), ReplayStore(tmp_path / "events.db"), ack
        )
    ack.assert_not_called()


def test_persist_before_ack_and_replay_after_ack_failure(tmp_path):
    path = tmp_path / "events.db"
    event = synthetic_event()
    payload = event.model_dump_json().encode()
    ack = Mock(side_effect=RuntimeError("broker unavailable"))
    with pytest.raises(RuntimeError, match="broker unavailable"):
        process_record(payload, ReplayStore(path), ack)
    ack.assert_called_once()
    recovered = Mock()
    assert process_record(payload, ReplayStore(path), recovered) is False
    recovered.assert_called_once()


def test_first_delivery_and_conflicting_duplicate(tmp_path):
    store = ReplayStore(tmp_path / "events.db")
    event = synthetic_event()
    ack = Mock()
    assert process_record(event.model_dump_json().encode(), store, ack) is True
    conflict = event.model_copy(update={"speed_mps": 20.0})
    with pytest.raises(ValueError, match="Conflicting"):
        process_record(conflict.model_dump_json().encode(), store, ack)
    ack.assert_called_once()


def test_storage_failure_does_not_acknowledge():
    store = Mock()
    store.persist.side_effect = OSError("disk failure")
    ack = Mock()
    with pytest.raises(OSError, match="disk failure"):
        process_record(synthetic_event().model_dump_json().encode(), store, ack)
    ack.assert_not_called()


def test_producer_waits_for_broker_and_propagates_failure():
    producer = Mock()
    event = synthetic_event()
    publish(producer, event)
    producer.send.assert_called_once_with(
        TOPIC,
        key=event.vehicle_id.encode(),
        value=event.model_dump_json().encode(),
    )
    producer.send.return_value.get.assert_called_once_with(timeout=15)
    producer.send.return_value.get.side_effect = TimeoutError("broker timeout")
    with pytest.raises(TimeoutError):
        publish(producer, event)
