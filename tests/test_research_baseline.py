"""Reproducibility and evaluation contract for synthetic research only."""

import json
import sys

import numpy as np
import pytest

from libs.models.research_baseline import (
    classification_metrics,
    fit,
    make_dataset,
    predict,
    run_experiment,
)
from scripts.train_research_baseline import main


def test_reproducible_holdout_and_train_only_statistics():
    report = run_experiment()
    assert report == run_experiment()
    assert report["train"]["sha256"] != report["holdout"]["sha256"]
    assert report["train"]["seed"] != report["holdout"]["seed"]
    x, y = make_dataset(report["train"]["seed"], report["train"]["rows"])
    assert report["model"] == fit(x, y)
    metrics = report["metrics"]
    assert sum(metrics[key] for key in ("tp", "tn", "fp", "fn")) == 500
    assert metrics["f1"] > report["majority_baseline"]["f1"]


def test_metrics_known_confusion_matrix():
    metrics = classification_metrics(
        np.array([1, 1, 0, 0]), np.array([1, 0, 1, 0])
    )
    assert metrics == {
        "tp": 1,
        "tn": 1,
        "fp": 1,
        "fn": 1,
        "accuracy": 0.5,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
    }


def test_metrics_zero_denominators():
    metrics = classification_metrics(np.zeros(4), np.zeros(4))
    assert metrics["accuracy"] == 1.0
    assert metrics["precision"] == metrics["recall"] == metrics["f1"] == 0.0
    assert classification_metrics(np.array([]), np.array([]))["accuracy"] == 0.0


def test_constant_feature_and_dataset_validation():
    x = np.ones((4, 2))
    model = fit(x, np.array([0, 0, 1, 1]))
    assert model["scale"] == [1.0, 1.0]
    assert np.isfinite(predict(x, model)).all()
    with pytest.raises(ValueError):
        make_dataset(42, 1)


def test_cli_writes_json_evidence(tmp_path, monkeypatch):
    path = tmp_path / "reports" / "evaluation.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "train_research_baseline",
            "--count",
            "80",
            "--commit",
            "test-commit",
            "--output",
            str(path),
        ],
    )
    main()
    report = json.loads(path.read_text())
    assert report["source_commit"] == "test-commit"
    assert report["holdout"]["rows"] == 20
    assert report["scope"] == "synthetic_signal_only"


def test_cli_rejects_invalid_count(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "train_research_baseline",
            "--count",
            "7",
            "--commit",
            "test",
            "--output",
            "unused.json",
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
