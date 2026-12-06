"""Deterministic benchmark accounting and gate tests, without external traffic."""

import asyncio

import httpx
import pytest

from scripts.benchmark_http_api import (
    gate,
    percentile,
    process_metrics,
    run_stage,
    summarize,
    validate_loopback,
)

METRICS = """# TYPE process_cpu_seconds_total counter
process_cpu_seconds_total 1.5
# TYPE process_resident_memory_bytes gauge
process_resident_memory_bytes 123456
"""


def test_percentile_and_accounting():
    assert percentile([4, 1, 3, 2], 0.5) == 2
    assert percentile([1, 2, 3, 4], 0.99) == 4
    with pytest.raises(ValueError):
        percentile([], 0.5)
    rows = [
        {"ok": True, "status": 200, "latency_ms": 10},
        {"ok": False, "status": 502, "latency_ms": 900},
    ]
    result = summarize(rows, 2)
    assert result["successful_per_second"] == 0.5
    assert result["error_rate"] == 0.5
    assert result["success_latency_ms"]["p99"] == 10
    assert result["status_counts"] == {"200": 1, "502": 1}
    assert summarize(rows[1:], 2)["success_latency_ms"] is None
    with pytest.raises(ValueError):
        summarize([], 0)


def test_process_metrics_contract():
    assert process_metrics(METRICS)["process_cpu_seconds_total"] == 1.5
    with pytest.raises(ValueError):
        process_metrics("")


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1",
        "http://example.com",
        "http://127.0.0.1@example.com",
        "http://127.0.0.1/path",
    ],
)
def test_only_loopback(url):
    with pytest.raises(ValueError):
        validate_loopback(url)
    validate_loopback("http://127.0.0.1:18081")


def test_regression_gates():
    stage = {
        "successful": 100,
        "attempts": 100,
        "success_latency_ms": {"p99": 50},
        "concurrency": 8,
        "successful_per_second": 100,
        "process_cpu_seconds_delta": 1.0,
        "rss_before_bytes": 100,
        "rss_after_bytes": 200,
    }
    assert gate(stage) == []
    assert len(gate({**stage, "successful": 99})) == 1
    assert len(gate({**stage, "success_latency_ms": None})) == 1
    assert len(gate({**stage, "successful_per_second": 19})) == 1
    assert len(gate({**stage, "rss_after_bytes": 1024**3})) == 1


def test_concurrent_stage_accounts_for_invalid_and_transport_responses():
    calls = 0

    async def handler(request):
        nonlocal calls
        if request.url.path == "/metrics":
            assert request.headers["Authorization"] == "Bearer monitor"
            return httpx.Response(200, text=METRICS)
        assert request.headers["Authorization"] == "Bearer predict"
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("synthetic failure")
        if calls == 2:
            return httpx.Response(200, json={"geofence_valid": False})
        return httpx.Response(
            200, json={"geofence_valid": True, "vehicle_id": "sim-benchmark"}
        )

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://127.0.0.1"
        ) as client:
            return await run_stage(client, 4, 12, "predict", "monitor")

    result = asyncio.run(exercise())
    assert result["attempts"] == calls == 12
    assert result["successful"] == 10
    assert result["status_counts"] == {"200": 11, "transport_error": 1}
    assert len(result["samples"]) == 12
    assert result["rss_after_bytes"] == 123456
    assert gate(result)


@pytest.mark.parametrize("fail_at", [1, 2])
def test_metrics_failure_preserves_request_samples(fail_at):
    scrapes = 0

    async def handler(request):
        nonlocal scrapes
        if request.url.path == "/metrics":
            scrapes += 1
            if scrapes == fail_at:
                return httpx.Response(503)
            return httpx.Response(200, text=METRICS)
        raise httpx.ConnectError("synthetic outage")

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://127.0.0.1"
        ) as client:
            return await run_stage(client, 2, 4, "predict", "monitor")

    result = asyncio.run(exercise())
    assert result["attempts"] == 4
    assert result["status_counts"] == {"transport_error": 4}
    assert len(result["samples"]) == 4
    assert result["process_cpu_seconds_delta"] is None
    assert "Process metrics unavailable or CPU counter reset" in gate(result)
