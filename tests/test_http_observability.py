"""Verify live API metrics against bounded labels and failure responses."""

import json
from pathlib import Path

from prometheus_client import REGISTRY


def sample(name, route, status):
    return (
        REGISTRY.get_sample_value(name, {"route": route, "status_class": status}) or 0
    )


def test_prediction_success_validation_and_failure(
    api_client, telemetry_payload, monkeypatch
):
    name = "autoguard_http_requests_total"
    before = {
        status: sample(name, "predict", status) for status in ("2xx", "4xx", "5xx")
    }
    duration = sample("autoguard_http_request_duration_seconds_count", "predict", "2xx")
    assert api_client.post("/predict", json=telemetry_payload).status_code == 200
    assert api_client.post("/predict", json={}).status_code == 422

    def fail(*args):
        raise RuntimeError("synthetic fault")

    monkeypatch.setattr("services.api.main.check_geofence", fail)
    assert api_client.post("/predict", json=telemetry_payload).status_code == 502
    for status in before:
        assert sample(name, "predict", status) == before[status] + 1
    assert (
        sample("autoguard_http_request_duration_seconds_count", "predict", "2xx")
        == duration + 1
    )


def test_unknown_paths_and_scrapes(api_client):
    name = "autoguard_http_requests_total"
    before = sample(name, "other", "4xx")
    assert api_client.get("/arbitrary-private-test-id").status_code == 404
    assert sample(name, "other", "4xx") == before + 1
    response = api_client.get("/metrics")
    assert "arbitrary-private-test-id" not in response.text
    assert 'route="metrics"' not in response.text
    assert "autoguard_http_request_duration_seconds_bucket" in response.text


def test_dashboard_uses_emitted_metric_families(api_client):
    root = Path(__file__).resolve().parents[1]
    dashboard = json.loads(
        (root / "infra/monitoring/grafana-dashboard.json").read_text()
    )
    metrics = api_client.get("/metrics").text
    for panel in dashboard["panels"]:
        for target in panel["targets"]:
            expr = target["expr"]
            for metric in (
                "autoguard_http_requests_total",
                "autoguard_http_request_duration_seconds_bucket",
                "autoguard_http_request_duration_seconds_count",
            ):
                if metric in expr:
                    assert metric in metrics
            assert "autoguard_fatigue_alerts" not in expr
            assert "autoguard_drift_events" not in expr
