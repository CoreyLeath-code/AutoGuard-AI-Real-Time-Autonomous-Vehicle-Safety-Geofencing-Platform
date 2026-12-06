"""CPU-only classification of an artificial signal, not human fatigue."""

import hashlib
import platform
from typing import Any

import numpy as np

FEATURES = ("synthetic_ear", "synthetic_blink_fraction")


def make_dataset(seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    """Generate independent artificial samples with noisy rule-based labels."""
    if count < 2:
        raise ValueError("Dataset needs at least two samples")
    rng = np.random.default_rng(seed)
    ear = rng.uniform(0.15, 0.35, count)
    blink = rng.uniform(0.0, 1.0, count)
    noise = rng.normal(0.0, 0.3, count)
    score = (0.25 - ear) * 15.0 + (blink - 0.5) * 2.0 + noise
    return np.column_stack((ear, blink)), (score > 0).astype(np.int64)


def dataset_digest(features: np.ndarray, labels: np.ndarray) -> str:
    """Fingerprint ordered rows with canonical little-endian numeric encoding."""
    digest = hashlib.sha256()
    digest.update(np.asarray(features, dtype="<f8").tobytes())
    digest.update(np.asarray(labels, dtype="<i8").tobytes())
    return digest.hexdigest()


def sigmoid(values: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(values, -40.0, 40.0)))


def fit(features: np.ndarray, labels: np.ndarray) -> dict[str, Any]:
    """Fit training-only normalization and batch logistic regression."""
    mean = features.mean(axis=0)
    scale = features.std(axis=0)
    scale = np.where(scale == 0.0, 1.0, scale)
    normalized = (features - mean) / scale
    weights = np.zeros(features.shape[1])
    bias = 0.0
    for _ in range(400):
        residual = sigmoid(normalized @ weights + bias) - labels
        weights -= 0.1 * (normalized.T @ residual) / len(labels)
        bias -= float(0.1 * residual.mean())
    return {
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "weights": weights.tolist(),
        "bias": bias,
    }


def predict(features: np.ndarray, model: dict[str, Any]) -> np.ndarray:
    """Apply the stored train-only normalization and fixed 0.5 threshold."""
    normalized = (features - model["mean"]) / model["scale"]
    logits = normalized @ np.asarray(model["weights"]) + model["bias"]
    return (sigmoid(logits) >= 0.5).astype(np.int64)


def classification_metrics(labels: np.ndarray, predictions: np.ndarray) -> dict:
    """Report confusion counts and defined zero-denominator behavior."""
    tp = int(np.sum((labels == 1) & (predictions == 1)))
    tn = int(np.sum((labels == 0) & (predictions == 0)))
    fp = int(np.sum((labels == 0) & (predictions == 1)))
    fn = int(np.sum((labels == 1) & (predictions == 0)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": (tp + tn) / len(labels) if len(labels) else 0.0,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def run_experiment(seed: int = 42, count: int = 2000) -> dict[str, Any]:
    """Evaluate once on a separately generated holdout, without tuning."""
    x_train, y_train = make_dataset(seed, count)
    x_test, y_test = make_dataset(seed + 1, count // 4)
    model = fit(x_train, y_train)
    majority = int(y_train.mean() >= 0.5)
    predictions = predict(x_test, model)
    return {
        "schema_version": 1,
        "scope": "synthetic_signal_only",
        "model_type": "logistic_regression",
        "feature_names": list(FEATURES),
        "model": model,
        "training": {"steps": 400, "learning_rate": 0.1, "threshold": 0.5},
        "train": {
            "seed": seed,
            "rows": len(y_train),
            "sha256": dataset_digest(x_train, y_train),
        },
        "holdout": {
            "seed": seed + 1,
            "rows": len(y_test),
            "sha256": dataset_digest(x_test, y_test),
        },
        "metrics": classification_metrics(y_test, predictions),
        "majority_baseline": classification_metrics(
            y_test, np.full_like(y_test, majority)
        ),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "platform": platform.platform(),
        },
    }
