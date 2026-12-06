"""Independent spherical reference and bounded spatial-noise research fixtures."""

import argparse
import json
import math
import platform
from pathlib import Path
from typing import Any

import numpy as np

from libs.geofence.google_maps_geofence import haversine
from libs.simulation.scenario_verification import (
    EARTH_RADIUS_M,
    RADIUS_M,
    evaluate_frame,
)

Point = tuple[float, float]


def unit_vector(point: Point) -> np.ndarray:
    lat, lon = point
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid geographic coordinates")
    phi, lam = math.radians(lat), math.radians(lon)
    return np.array(
        [math.cos(phi) * math.cos(lam), math.cos(phi) * math.sin(lam), math.sin(phi)]
    )


def reference_distance(first: Point, second: Point) -> float:
    """Vector central angle, independent of the implementation's haversine formula."""
    a, b = unit_vector(first), unit_vector(second)
    cross = float(np.linalg.norm(np.cross(a, b)))
    dot = float(np.dot(a, b))
    return EARTH_RADIUS_M * math.atan2(cross, dot)


def destination(origin: Point, east_m: float, north_m: float) -> Point:
    """Map a local displacement to the sphere via a great-circle destination."""
    unit_vector(origin)
    if not math.isfinite(east_m) or not math.isfinite(north_m):
        raise ValueError("Displacement must be finite")
    phi, lam = map(math.radians, origin)
    angle = math.hypot(east_m, north_m) / EARTH_RADIUS_M
    bearing = math.atan2(east_m, north_m)
    sin_phi = (
        math.sin(phi) * math.cos(angle)
        + math.cos(phi) * math.sin(angle) * math.cos(bearing)
    )
    lat = math.asin(max(-1.0, min(1.0, sin_phi)))
    lon = lam + math.atan2(
        math.sin(bearing) * math.sin(angle) * math.cos(phi),
        math.cos(angle) - math.sin(phi) * math.sin(lat),
    )
    return math.degrees(lat), (math.degrees(lon) + 180.0) % 360.0 - 180.0


def correlated_offsets(
    seed: int, count: int, bound_m: float, correlation: float
) -> np.ndarray:
    """Convex recurrence of disk-bounded innovations, not calibrated GPS statistics."""
    if (
        seed < 0
        or count < 1
        or not math.isfinite(bound_m)
        or bound_m < 0
        or not 0 <= correlation < 1
    ):
        raise ValueError("Invalid noise configuration")
    rng = np.random.default_rng(seed)
    offsets = np.zeros((count, 2))
    previous = np.zeros(2)
    for i in range(count):
        angle = rng.uniform(0, 2 * math.pi)
        radius = bound_m * math.sqrt(rng.uniform())
        innovation = radius * np.array([math.cos(angle), math.sin(angle)])
        previous = correlation * previous + (1 - correlation) * innovation
        offsets[i] = previous
    return offsets


def geometry_checks() -> list[dict[str, Any]]:
    """Check known edge cases using an independent spherical distance formula."""
    cases: list[tuple[Point, Point]] = [
        ((0.0, 0.0), (0.0, 0.0)),
        ((0.0, 0.0), (0.0, 90.0)),
        ((0.0, 0.0), (0.0, 180.0)),
        ((0.0, 179.999), (0.0, -179.999)),
        ((89.9, 0.0), (89.9, 180.0)),
        ((40.0, -83.0), (40.0001, -83.0001)),
    ]
    rows: list[dict[str, Any]] = []
    for first, second in cases:
        reference = reference_distance(first, second)
        measured = float(haversine(*first, *second))
        rows.append(
            {
                "first": list(first),
                "second": list(second),
                "reference_m": reference,
                "haversine_m": measured,
                "absolute_error_m": abs(reference - measured),
            }
        )
    return rows


def run_spatial_campaign(seed: int = 42) -> dict[str, Any]:
    """Run a synthetic eight-frame path with faults and subsequent recovery."""
    offsets = correlated_offsets(seed, 8, 10.0, 0.75)
    path = [(20, 20), (40, 30), (70, 60), (80, 60)]
    path += [(100, 60), (120, 80), (40, 40), (10, 10)]
    rows: list[dict[str, Any]] = []
    previous = -1
    for tick, (east, north) in enumerate(path):
        truth = destination((0.0, 0.0), east, north)
        dx, dy = map(float, offsets[tick])
        observed = destination(truth, dx, dy)
        distance = reference_distance((0.0, 0.0), truth)
        actual_error = reference_distance(truth, observed)
        frame: dict[str, Any] = {
            "sequence": tick,
            "captured_tick": tick,
            "latitude": observed[0],
            "longitude": observed[1],
            "uncertainty_m": 10.0,
        }
        fault = "none"
        if tick == 1:
            fault = "missing"
        elif tick == 2:
            fault = "future_timestamp"
            frame["captured_tick"] = tick + 1
        elif tick == 4:
            fault = "duplicate"
            frame["sequence"] = previous
        elif tick == 5:
            fault = "stale"
            frame["captured_tick"] = 0
        if fault == "missing":
            status = "missing"
        else:
            status, previous = evaluate_frame(frame, tick, previous)
        rows.append(
            {
                "tick": tick,
                "truth": list(truth),
                "truth_distance_m": distance,
                "truth_inside": distance <= RADIUS_M,
                "actual_error_m": actual_error,
                "offset_m": [dx, dy],
                "fault": fault,
                "classification": status,
                "last_accepted_sequence": previous,
            }
        )
    disagreements = sum(
        (row["classification"] == "inside") != row["truth_inside"]
        for row in rows
        if row["classification"] in ("inside", "outside")
    )
    return {
        "schema_version": 1,
        "scope": "offline_synthetic_spatial_verification_only",
        "seed": seed,
        "noise_bound_m": 10.0,
        "recurrence_weight": 0.75,
        "geometry_checks": geometry_checks(),
        "rows": rows,
        "definite_disagreements": disagreements,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("seed must be non-negative")
    report = run_spatial_campaign(args.seed)
    report["source_commit"] = args.commit
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
