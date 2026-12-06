"""Regression coverage for metadata-only rejection and commit ordering."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from libs.streaming.events import TOPIC, synthetic_event
from libs.streaming.kafka_consumer import process_with_quarantine
from libs.streaming.quarantine import REJECTION_TOPIC, publish_rejection
from libs.streaming.replay_store import ReplayStore


def test_invalid_input_is_quarantined_before_commit(tmp_path):
    calls = []
    store = ReplayStore(tmp_path / "journal.db")
    assert not process_with_quarantine(
        b"invalid",
        store,
        lambda: calls.append("commit"),
        lambda reason: calls.append(reason),
    )
    assert calls == ["invalid_schema", "commit"]


def test_conflicting_id_is_quarantined(tmp_path):
    store = ReplayStore(tmp_path / "journal.db")
    event = synthetic_event()
    assert store.persist(event)
    conflict = event.model_copy(update={"speed_mps": 22.0})
    ack, reject = Mock(), Mock()
    assert not process_with_quarantine(
        conflict.model_dump_json().encode(), store, ack, reject
    )
    reject.assert_called_once_with("conflicting_event_id")
    ack.assert_called_once()


def test_quarantine_failure_leaves_source_uncommitted(tmp_path):
    ack = Mock()
    reject = Mock(side_effect=TimeoutError("broker unavailable"))
    with pytest.raises(TimeoutError):
        process_with_quarantine(
            b"invalid", ReplayStore(tmp_path / "journal.db"), ack, reject
        )
    ack.assert_not_called()


def test_storage_failure_is_not_quarantined():
    store, ack, reject = Mock(), Mock(), Mock()
    store.persist.side_effect = OSError("disk unavailable")
    with pytest.raises(OSError):
        process_with_quarantine(
            synthetic_event().model_dump_json().encode(), store, ack, reject
        )
    ack.assert_not_called()
    reject.assert_not_called()


def test_valid_event_and_replay_are_acknowledged(tmp_path):
    store = ReplayStore(tmp_path / "journal.db")
    ack, reject = Mock(), Mock()
    payload = synthetic_event().model_dump_json().encode()
    assert process_with_quarantine(payload, store, ack, reject)
    assert not process_with_quarantine(payload, store, ack, reject)
    assert ack.call_count == 2
    reject.assert_not_called()


def test_rejection_has_no_raw_payload_and_waits_for_broker():
    producer = Mock()
    record = SimpleNamespace(topic=TOPIC, partition=1, offset=7, value=b"private")
    publish_rejection(producer, record, "invalid_schema")
    args, kwargs = producer.send.call_args
    assert args == (REJECTION_TOPIC,)
    assert kwargs["key"] == f"{TOPIC}:1:7".encode()
    assert json.loads(kwargs["value"]) == {
        "schema_version": 1,
        "source_topic": TOPIC,
        "source_partition": 1,
        "source_offset": 7,
        "reason": "invalid_schema",
    }
    producer.send.return_value.get.assert_called_once_with(timeout=15)
    with pytest.raises(ValueError):
        publish_rejection(producer, record, "unsupported")
