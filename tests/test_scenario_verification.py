"""Offline trajectory, uncertainty and telemetry fault regression tests."""

import json
import math
import sys

import pytest

from libs.simulation.scenario_verification import (
    classify_observation,
    evaluate_frame,
    main,
    run_campaign,
    run_scenario,
)


@pytest.mark.parametrize(
    "distance, uncertainty, expected",
    [
        (90.0, 5.0, "inside"),
        (95.0, 5.0, "inside"),
        (100.0, 0.0, "inside"),
        (105.0, 5.0, "ambiguous"),
        (100.0, 5.0, "ambiguous"),
        (106.0, 5.0, "outside"),
    ],
)
def test_interval_classification(distance, uncertainty, expected):
    assert classify_observation(distance, uncertainty) == expected


@pytest.mark.parametrize(
    "distance, uncertainty",
    [(-1.0, 0.0), (math.inf, 0.0), (0.0, -1.0), (0.0, math.nan)],
)
def test_invalid_interval(distance, uncertainty):
    with pytest.raises(ValueError):
        classify_observation(distance, uncertainty)


def test_trajectory_ground_truth():
    assert run_scenario("inside")["classification_counts"] == {"inside": 3}
    assert run_scenario("outside")["classification_counts"] == {"outside": 3}
    outbound = run_scenario("outbound", uncertainty_m=0)
    assert [row["truth_inside"] for row in outbound["rows"]] == [
        True,
        True,
        True,
        False,
        False,
    ]
    inbound = run_scenario("inbound", uncertainty_m=0)
    assert [row["truth_inside"] for row in inbound["rows"]] == [
        False,
        False,
        True,
        True,
        True,
    ]


@pytest.mark.parametrize("seed", [0, 42, 99, 1234])
def test_bounded_noise_campaign(seed):
    report = run_campaign(seed)
    assert report == run_campaign(seed)
    assert all(item["definite_disagreements"] == 0 for item in report["scenarios"])
    outbound = report["scenarios"][2]
    assert outbound["rows"][2]["classification"] == "ambiguous"


def test_faults_do_not_masquerade_as_valid_observations():
    result = run_scenario("outbound", inject_faults=True)
    assert [row["classification"] for row in result["rows"]] == [
        "inside",
        "missing",
        "invalid",
        "stale",
        "duplicate_or_out_of_order",
    ]
    assert result["rows"][1]["observation"] is None


@pytest.mark.parametrize(
    "update",
    [
        {"sequence": None},
        {"captured_tick": 8},
        {"sequence": -1},
        {"latitude": "invalid"},
        {"longitude": math.nan},
        {"uncertainty_m": -1},
        {"uncertainty_m": True},
        {"uncertainty_m": "5"},
    ],
)
def test_invalid_frames_preserve_sequence(update):
    frame = {
        "sequence": 3,
        "captured_tick": 3,
        "latitude": 0.0,
        "longitude": 0.0,
        "uncertainty_m": 0.0,
    }
    frame.update(update)
    assert evaluate_frame(frame, 3, 1) == ("invalid", 1)


def test_out_of_order_then_recovery():
    frame = {
        "sequence": 2,
        "captured_tick": 4,
        "latitude": 0.0,
        "longitude": 0.0,
        "uncertainty_m": 0.0,
    }
    assert evaluate_frame(frame, 4, 3) == ("duplicate_or_out_of_order", 3)
    frame["sequence"] = 4
    assert evaluate_frame(frame, 4, 3) == ("inside", 4)


@pytest.mark.parametrize(
    "name, options",
    [
        ("unknown", {}),
        ("inside", {"seed": -1}),
        ("inside", {"uncertainty_m": 21}),
        ("inside", {"inject_faults": True}),
    ],
)
def test_invalid_scenario_configuration(name, options):
    with pytest.raises(ValueError):
        run_scenario(name, **options)


def test_cli_evidence(tmp_path, monkeypatch):
    output = tmp_path / "campaign" / "report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["scenario", "--commit", "test-commit", "--output", str(output)],
    )
    main()
    report = json.loads(output.read_text())
    assert report["source_commit"] == "test-commit"
    assert len(report["scenarios"]) == 5


def test_cli_invalid_seed(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["scenario", "--commit", "test", "--output", "unused", "--seed", "-1"],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
