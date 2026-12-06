"""Bounded closed-loop benchmark for the local protected synthetic HTTP API."""

import argparse
import asyncio
import json
import math
import platform
import time
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from prometheus_client.parser import text_string_to_metric_families

PAYLOAD = {"lat": 40, "lon": -83, "speed": 0, "vehicle_id": "sim-benchmark"}


def percentile(values: list[float], quantile: float) -> float:
    if not values or not 0 < quantile <= 1:
        raise ValueError("Invalid percentile input")
    return sorted(values)[math.ceil(len(values) * quantile) - 1]


def summarize(samples: list[dict[str, Any]], elapsed: float) -> dict[str, Any]:
    if not samples or not math.isfinite(elapsed) or elapsed <= 0:
        raise ValueError("Invalid measurement window")
    successful = [row["latency_ms"] for row in samples if row["ok"]]
    counts = Counter(str(row["status"]) for row in samples)
    return {
        "attempts": len(samples),
        "successful": len(successful),
        "error_rate": 1 - len(successful) / len(samples),
        "elapsed_seconds": elapsed,
        "attempts_per_second": len(samples) / elapsed,
        "successful_per_second": len(successful) / elapsed,
        "status_counts": dict(counts),
        "success_latency_ms": (
            {
                "p50": percentile(successful, 0.50),
                "p95": percentile(successful, 0.95),
                "p99": percentile(successful, 0.99),
            }
            if successful
            else None
        ),
    }


def process_metrics(text: str) -> dict[str, float]:
    names = {"process_cpu_seconds_total", "process_resident_memory_bytes"}
    values = {
        sample.name: sample.value
        for family in text_string_to_metric_families(text)
        for sample in family.samples
        if sample.name in names and not sample.labels
    }
    if set(values) != names or not all(
        math.isfinite(value) and value >= 0 for value in values.values()
    ):
        raise ValueError("Missing or invalid process metrics")
    return values


async def sample_process(client: httpx.AsyncClient, token: str) -> dict[str, float]:
    response = await client.get(
        "/metrics", headers={"Authorization": f"Bearer {token}"}
    )
    response.raise_for_status()
    return process_metrics(response.text)


async def request_once(client: httpx.AsyncClient, token: str) -> dict[str, Any]:
    start = time.perf_counter()
    status: int | str = "transport_error"
    ok = False
    try:
        response = await client.post(
            "/predict", json=PAYLOAD, headers={"Authorization": f"Bearer {token}"}
        )
        status = response.status_code
        if status == 200:
            try:
                body = response.json()
                ok = (
                    isinstance(body, dict)
                    and body.get("geofence_valid") is True
                    and body.get("vehicle_id") == PAYLOAD["vehicle_id"]
                )
            except ValueError:
                pass
    except httpx.RequestError:
        pass
    return {
        "status": status,
        "ok": ok,
        "latency_ms": (time.perf_counter() - start) * 1000,
    }


async def run_stage(
    client: httpx.AsyncClient,
    concurrency: int,
    count: int,
    prediction: str,
    monitoring: str,
) -> dict[str, Any]:
    if not 1 <= concurrency <= 64 or not concurrency <= count <= 10000:
        raise ValueError("Invalid workload size")

    async def snapshot():
        try:
            return await sample_process(client, monitoring)
        except (httpx.HTTPError, ValueError):
            return None

    before = await snapshot()

    async def worker(index: int):
        return [
            await request_once(client, prediction)
            for _ in range(index, count, concurrency)
        ]

    started = time.perf_counter()
    batches = await asyncio.gather(*(worker(i) for i in range(concurrency)))
    elapsed = time.perf_counter() - started
    after = await snapshot()
    cpu_delta = None
    if before is not None and after is not None:
        delta = after["process_cpu_seconds_total"] - before["process_cpu_seconds_total"]
        if delta >= 0:
            cpu_delta = delta
    samples = [row for batch in batches for row in batch]
    return {
        "concurrency": concurrency,
        **summarize(samples, elapsed),
        "process_cpu_seconds_delta": cpu_delta,
        "approximate_mean_cpu_cores": (
            cpu_delta / elapsed if cpu_delta is not None else None
        ),
        "rss_before_bytes": (
            before["process_resident_memory_bytes"] if before is not None else None
        ),
        "rss_after_bytes": (
            after["process_resident_memory_bytes"] if after is not None else None
        ),
        "samples": samples,
    }


def gate(stage: dict[str, Any]) -> list[str]:
    failures = []
    if stage["successful"] != stage["attempts"]:
        failures.append("Unexpected failed or invalid response")
    latency = stage["success_latency_ms"]
    if latency is None or latency["p99"] > 1000:
        failures.append("p99 exceeds 1000 ms or is unavailable")
    if stage["concurrency"] >= 8 and stage["successful_per_second"] < 20:
        failures.append("Successful throughput below 20 requests/s")
    rss = (stage["rss_before_bytes"], stage["rss_after_bytes"])
    if None in rss or stage["process_cpu_seconds_delta"] is None:
        failures.append("Process metrics unavailable or CPU counter reset")
    elif max(rss) > 512 * 1024**2:
        failures.append("Sampled process RSS exceeds 512 MiB")
    return failures


def validate_loopback(url: str) -> None:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in ("127.0.0.1", "::1")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Benchmark requires an explicit loopback HTTP origin")


async def benchmark(
    url: str, prediction: str, monitoring: str, count: int
) -> list[dict[str, Any]]:
    validate_loopback(url)
    async with httpx.AsyncClient(
        base_url=url,
        timeout=5,
        trust_env=False,
        limits=httpx.Limits(max_connections=32, max_keepalive_connections=32),
    ) as client:
        for _ in range(20):
            if not (await request_once(client, prediction))["ok"]:
                raise RuntimeError("Warm-up request failed")
        return [
            await run_stage(client, concurrency, count, prediction, monitoring)
            for concurrency in (1, 8, 32)
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18081")
    parser.add_argument("--prediction-token-file", type=Path, required=True)
    parser.add_argument("--monitoring-token-file", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--count", type=int, default=512)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 32 <= args.count <= 10000:
        parser.error("count must be between 32 and 10000")
    stages = asyncio.run(
        benchmark(
            args.url,
            args.prediction_token_file.read_text().strip(),
            args.monitoring_token_file.read_text().strip(),
            args.count,
        )
    )
    for stage in stages:
        stage["gate_failures"] = gate(stage)
    report = {
        "schema_version": 1,
        "scope": "local_synthetic_closed_loop_http",
        "source_commit": args.commit,
        "environment": {
            "python": platform.python_version(),
            "host": platform.platform(),
        },
        "requests_per_stage": args.count,
        "warmup_requests": 20,
        "stages": stages,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for stage in stages:
        print(json.dumps({key: val for key, val in stage.items() if key != "samples"}))
    return int(any(stage["gate_failures"] for stage in stages))


if __name__ == "__main__":
    raise SystemExit(main())
