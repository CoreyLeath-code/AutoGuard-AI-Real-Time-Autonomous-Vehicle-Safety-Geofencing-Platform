"""Offline synthetic radius-geofence experiments; never a control interface."""

import argparse
import json
import math
import platform
from pathlib import Path
from typing import Any, TypedDict

import numpy as np

from libs.geofence.google_maps_geofence import haversine, is_inside_geofence

EARTH_RADIUS_M = 6_371_000
RADIUS_M = 100.0
SCENARIOS = {
    "inside": (20.0, 30.0, 40.0),
    "outside": (130.0, 140.0, 150.0),
    "outbound": (60.0, 90.0, 100.0, 110.0, 140.0),
    "inbound": (140.0, 110.0, 100.0, 90.0, 60.0),
}


class ScenarioRow(TypedDict):
    tick: int
    truth_distance_m: float
    truth_inside: bool
    injected_fault: str
    observation: dict[str, Any] | None
    classification: str


def latitude_at_distance(distance_m: float) -> float:
    """Synthetic northbound points on the equator-centered meridian."""
    return math.degrees(distance_m / EARTH_RADIUS_M)


def classify_observation(distance_m: float, uncertainty_m: float) -> str:
    """Classify only a modeled distance interval, not a safety decision."""
    if not math.isfinite(distance_m) or distance_m < 0:
        raise ValueError("Invalid distance")
    if not math.isfinite(uncertainty_m) or uncertainty_m < 0:
        raise ValueError("Invalid uncertainty")
    if distance_m + uncertainty_m <= RADIUS_M:
        return "inside"
    if max(0.0, distance_m - uncertainty_m) > RADIUS_M:
        return "outside"
    return "ambiguous"


def evaluate_frame(
    frame: dict[str, Any], tick: int, previous_sequence: int
) -> tuple[str, int]:
    """Reject malformed, duplicate or stale synthetic observations explicitly."""
    sequence = frame.get("sequence")
    captured = frame.get("captured_tick")
    if type(sequence) is not int or type(captured) is not int:
        return "invalid", previous_sequence
    if sequence < 0 or captured < 0 or captured > tick:
        return "invalid", previous_sequence
    if sequence <= previous_sequence:
        return "duplicate_or_out_of_order", previous_sequence
    if tick - captured > 1:
        return "stale", previous_sequence
    latitude = frame.get("latitude")
    longitude = frame.get("longitude")
    if type(latitude) not in (int, float) or type(longitude) not in (int, float):
        return "invalid", previous_sequence
    try:
        distance = haversine(latitude, longitude, 0.0, 0.0)
        uncertainty = frame["uncertainty_m"]
        if type(uncertainty) not in (int, float):
            return "invalid", previous_sequence
        classification = classify_observation(distance, uncertainty)
    except (ValueError, TypeError, KeyError, OverflowError):
        return "invalid", previous_sequence
    return classification, sequence


def run_scenario(
    name: str, seed: int = 42, uncertainty_m: float = 5.0, inject_faults: bool = False
) -> dict[str, Any]:
    """Evaluate a known synthetic trajectory with bounded along-track noise."""
    if name not in SCENARIOS:
        raise ValueError("Unknown scenario")
    if seed < 0 or not math.isfinite(uncertainty_m) or not 0 <= uncertainty_m <= 20:
        raise ValueError("Invalid seed or uncertainty outside 0 to 20 metres")
    if inject_faults and len(SCENARIOS[name]) < 5:
        raise ValueError("Fault campaign requires a five-frame trajectory")

    rng = np.random.default_rng(seed)
    rows: list[ScenarioRow] = []
    previous = -1
    for tick, truth_distance in enumerate(SCENARIOS[name]):
        truth_lat = latitude_at_distance(truth_distance)
        truth_inside = is_inside_geofence(truth_lat, 0.0, 0.0, 0.0, RADIUS_M)
        noise = float(rng.uniform(-uncertainty_m, uncertainty_m))
        frame: dict[str, Any] = {
            "sequence": tick,
            "captured_tick": tick,
            "latitude": latitude_at_distance(truth_distance + noise),
            "longitude": 0.0,
            "uncertainty_m": uncertainty_m,
        }
        fault = "none"
        if inject_faults:
            if tick == 1:
                fault = "missing"
            elif tick == 2:
                fault = "invalid_coordinate"
                frame["latitude"] = 91.0
            elif tick == 3:
                fault = "stale"
                frame["captured_tick"] = 0
            elif tick == 4:
                fault = "duplicate"
                frame["sequence"] = 0
        if fault == "missing":
            status = "missing"
        else:
            status, previous = evaluate_frame(frame, tick, previous)
        rows.append(
            {
                "tick": tick,
                "truth_distance_m": truth_distance,
                "truth_inside": bool(truth_inside),
                "injected_fault": fault,
                "observation": None if fault == "missing" else frame,
                "classification": status,
            }
        )
    counts: dict[str, int] = {}
    disagreements = 0
    for row in rows:
        status = row["classification"]
        counts[status] = counts.get(status, 0) + 1
        if status in ("inside", "outside"):
            disagreements += int((status == "inside") != row["truth_inside"])
    return {
        "scenario": name,
        "seed": seed,
        "radius_m": RADIUS_M,
        "uncertainty_m": uncertainty_m,
        "faults_enabled": inject_faults,
        "rows": rows,
        "classification_counts": counts,
        "definite_disagreements": disagreements,
    }


def run_campaign(seed: int = 42) -> dict[str, Any]:
    scenarios = [run_scenario(name, seed) for name in SCENARIOS]
    scenarios.append(run_scenario("outbound", seed, inject_faults=True))
    return {
        "schema_version": 1,
        "scope": "offline_synthetic_radius_verification_only",
        "scenarios": scenarios,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("seed must be non-negative")
    report = run_campaign(args.seed)
    report["source_commit"] = args.commit
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
