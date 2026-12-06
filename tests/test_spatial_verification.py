"""Independent spherical geometry, bounded noise and recovery regressions."""

import json
import math
import sys

import numpy as np
import pytest

from libs.simulation.spatial_verification import (
    EARTH_RADIUS_M,
    correlated_offsets,
    destination,
    geometry_checks,
    main,
    reference_distance,
    run_spatial_campaign,
)


def test_reference_known_distances():
    assert reference_distance((0, 0), (0, 0)) == 0
    assert reference_distance((0, 0), (0, 90)) == pytest.approx(
        math.pi * EARTH_RADIUS_M / 2
    )
    assert reference_distance((0, 0), (0, 180)) == pytest.approx(
        math.pi * EARTH_RADIUS_M
    )
    assert all(row["absolute_error_m"] < 0.001 for row in geometry_checks())


@pytest.mark.parametrize("origin", [(0, 0), (40, -83), (0, 179.9999)])
def test_destination_distance(origin):
    target = destination(origin, 30, 40)
    assert reference_distance(origin, target) == pytest.approx(50, abs=1e-6)
    assert -180 <= target[1] < 180


@pytest.mark.parametrize("point", [(91, 0), (0, 181), (math.nan, 0)])
def test_invalid_reference(point):
    with pytest.raises(ValueError):
        reference_distance(point, (0, 0))


def test_invalid_displacement():
    with pytest.raises(ValueError):
        destination((0, 0), math.inf, 0)


@pytest.mark.parametrize("weight", [0.0, 0.75, 0.99])
def test_correlated_offsets_bound_and_reproducibility(weight):
    offsets = correlated_offsets(42, 256, 10, weight)
    assert np.array_equal(offsets, correlated_offsets(42, 256, 10, weight))
    assert not np.array_equal(offsets, correlated_offsets(43, 256, 10, weight))
    assert np.linalg.norm(offsets, axis=1).max() <= 10 + 1e-12


@pytest.mark.parametrize(
    "seed, count, bound, weight",
    [(-1, 2, 10, 0.5), (1, 0, 10, 0.5), (1, 2, -1, 0.5), (1, 2, 10, 1)],
)
def test_invalid_noise_configuration(seed, count, bound, weight):
    with pytest.raises(ValueError):
        correlated_offsets(seed, count, bound, weight)


@pytest.mark.parametrize("seed", [0, 42, 99, 1234])
def test_spatial_campaign_fault_recovery(seed):
    report = run_spatial_campaign(seed)
    assert report == run_spatial_campaign(seed)
    assert report["definite_disagreements"] == 0
    rows = report["rows"]
    assert all(row["actual_error_m"] <= 10 + 1e-6 for row in rows)
    assert rows[1]["classification"] == "missing"
    assert rows[2]["classification"] == "invalid"
    assert rows[3]["classification"] in ("inside", "outside", "ambiguous")
    assert rows[3]["last_accepted_sequence"] == 3
    assert rows[4]["classification"] == "duplicate_or_out_of_order"
    assert rows[5]["classification"] == "stale"
    assert rows[5]["last_accepted_sequence"] == 3
    assert rows[6]["classification"] == "inside"
    assert rows[6]["last_accepted_sequence"] == 6


def test_cli_report(tmp_path, monkeypatch):
    output = tmp_path / "reports" / "spatial.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["spatial", "--commit", "test-commit", "--output", str(output)],
    )
    main()
    assert json.loads(output.read_text())["source_commit"] == "test-commit"


def test_cli_invalid_seed(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["spatial", "--commit", "test", "--output", "unused", "--seed", "-1"],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
