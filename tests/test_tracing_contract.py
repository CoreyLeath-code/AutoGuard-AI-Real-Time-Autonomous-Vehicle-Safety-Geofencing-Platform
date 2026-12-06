"""Optional SDK tests with a real in-memory OpenTelemetry span exporter."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from libs.monitoring.tracing import create_provider
from services.api.main import app

TRACE_ID = "0123456789abcdef0123456789abcdef"
PARENT_ID = "0123456789abcdef"
HEADERS = {"traceparent": f"00-{TRACE_ID}-{PARENT_ID}-01"}


def test_tracing_disabled(monkeypatch):
    monkeypatch.delenv("AUTOGUARD_TRACING", raising=False)
    assert create_provider() is None


@pytest.fixture
def traced_client(monkeypatch):
    pytest.importorskip("opentelemetry.sdk.trace")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    provider = TracerProvider()
    result = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(result))
    monkeypatch.setattr("services.api.main.create_provider", lambda: provider)
    monkeypatch.setattr(app.state, "accepting_traffic", True, raising=False)
    with TestClient(app) as client:
        yield client, result
    assert app.state.tracer_provider is None


def test_parent_child_log_correlation(traced_client, telemetry_payload, caplog):
    caplog.set_level(logging.INFO, logger="autoguard.api")
    client, exporter = traced_client
    result = client.post("/predict", json=telemetry_payload, headers=HEADERS)
    assert result.status_code == 200
    assert client.get("/metrics").status_code == 200
    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert set(spans) == {"http.predict", "geofence.evaluate"}
    server = spans["http.predict"]
    child = spans["geofence.evaluate"]
    assert f"{server.context.trace_id:032x}" == TRACE_ID
    assert f"{server.parent.span_id:016x}" == PARENT_ID
    assert child.parent.span_id == server.context.span_id
    assert server.attributes["http.response.status_code"] == 200
    records = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "autoguard.api"
    ]
    finished = next(row for row in records if row.get("event") == "request_finished")
    assert finished["trace_id"] == TRACE_ID
    assert finished["span_id"] == f"{server.context.span_id:016x}"
    assert finished["request_id"] == result.headers["X-Request-ID"]
    assert "vehicle_id" not in str(server.attributes)


def test_error_span_without_exception_payload(
    traced_client, telemetry_payload, monkeypatch
):
    def fail(*args):
        raise RuntimeError("private telemetry marker")

    monkeypatch.setattr("services.api.main.check_geofence", fail)
    client, exporter = traced_client
    result = client.post("/predict", json=telemetry_payload, headers=HEADERS)
    assert result.status_code == 502
    assert "private telemetry marker" not in result.text
    spans = exporter.get_finished_spans()
    assert len(spans) == 2
    assert all(span.status.status_code.name == "ERROR" for span in spans)
    assert all(not span.events for span in spans)
