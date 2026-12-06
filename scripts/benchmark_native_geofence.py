"""Measure batch distance computation, including Python/FFI overhead."""

import argparse
import json
import platform
import statistics
import time
from pathlib import Path
from typing import Any

import numpy as np

from libs.geofence.native_batch import CudaRadiusBatch, RadiusBatch


def benchmark(library: Path, commit: str, cuda: bool = False) -> dict[str, Any]:
    native = CudaRadiusBatch(library) if cuda else RadiusBatch(library)
    if native.backend != ("cuda" if cuda else "cpp"):
        raise RuntimeError(native.fallback_reason)
    python = RadiusBatch()
    rng = np.random.default_rng(42)
    points = [
        (float(lat), float(lon))
        for lat, lon in zip(rng.uniform(-90, 90, 10000), rng.uniform(-180, 180, 10000))
    ]
    center = (40.0, -83.0)
    rows: list[dict[str, Any]] = []
    for count in (1, 100, 1000, 10000):
        batch = points[:count]
        expected = python.distances(batch, center)
        actual = native.distances(batch, center)
        max_error = max(abs(a - b) for a, b in zip(actual, expected))
        if max_error > 0.001:
            raise RuntimeError("Native and Python parity failed")
        timings: dict[str, list[float]] = {"python": [], native.backend: []}
        for _ in range(15):
            for backend in (python, native):
                start = time.perf_counter_ns()
                backend.distances(batch, center)
                elapsed = (time.perf_counter_ns() - start) / 1e6
                timings[backend.backend].append(elapsed)
        rows.append(
            {
                "batch_size": count,
                "max_absolute_error_m": max_error,
                "median_ms": {
                    name: statistics.median(values) for name, values in timings.items()
                },
                "samples_ms": timings,
            }
        )
    return {
        "schema_version": 1,
        "scope": "offline_batch_distance_microbenchmark",
        "source_commit": commit,
        "seed": 42,
        "repetitions": 15,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "results": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--cuda", action="store_true")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = benchmark(args.library, args.commit, args.cuda)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
