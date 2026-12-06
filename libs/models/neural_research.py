"""Train the existing neural architectures on artificial patterns, offline only."""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

from .fatigue_cnn import FatigueCNN
from .fatigue_lstm import DriverFatigueLSTM
from .research_baseline import classification_metrics, dataset_digest
from .transformer_perception import TransformerPerception


def make_patterns(kind: str, seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    if count < 2:
        raise ValueError("At least two samples are required")
    rng = np.random.default_rng(seed)
    labels = rng.integers(0, 2, size=count, dtype=np.int64)
    if kind == "cnn":
        features = rng.normal(0, 0.15, (count, 1, 28, 28)).astype(np.float32)
        for i, label in enumerate(labels):
            position = int(rng.integers(4, 22))
            if label == 0:
                features[i, 0, position : position + 3, 4:24] += 1.0
            else:
                features[i, 0, 4:24, position : position + 3] += 1.0
    elif kind == "vit":
        features = rng.normal(0, 0.1, (count, 3, 32, 32)).astype(np.float32)
        for i, label in enumerate(labels):
            # Identical bright patches, different spatial positions.
            column = 0 if label == 0 else 24
            features[i, :, 8:16, column : column + 8] += 1.0
    elif kind == "lstm":
        features = rng.normal(0, 0.2, (count, 8, 5)).astype(np.float32)
        trend = np.linspace(-1.0, 1.0, 8, dtype=np.float32)
        features[:, :, 0] += (2 * labels - 1)[:, None] * trend[None, :]
    else:
        raise ValueError("Unknown architecture")
    return features, labels


def build_model(kind: str) -> nn.Module:
    if kind == "cnn":
        return FatigueCNN()
    if kind == "lstm":
        return DriverFatigueLSTM()
    if kind == "vit":
        return TransformerPerception(
            emb_dim=32,
            num_heads=4,
            num_layers=1,
            num_classes=2,
            img_size=32,
            patch_size=8,
            dropout=0.0,
        )
    raise ValueError("Unknown architecture")


def save_checkpoint(model: nn.Module, kind: str, path: Path) -> str:
    """Use plain JSON tensors, not executable model serialization."""
    payload = {
        "schema_version": 1,
        "architecture": kind,
        "scope": "synthetic_patterns_only",
        "state": {
            name: tensor.detach().cpu().tolist()
            for name, tensor in model.state_dict().items()
        },
    }
    data = (json.dumps(payload, sort_keys=True, allow_nan=False) + "\n").encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def load_checkpoint(path: Path, kind: str) -> nn.Module:
    """Reload locally generated research weights and verify tensor structure."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if (
        payload["schema_version"] != 1
        or payload["architecture"] != kind
        or payload["scope"] != "synthetic_patterns_only"
    ):
        raise ValueError("Incompatible research checkpoint")
    model = build_model(kind)
    expected = model.state_dict()
    if set(payload["state"]) != set(expected):
        raise ValueError("Checkpoint tensor keys do not match")
    state = {}
    for name, reference in expected.items():
        value = torch.tensor(payload["state"][name], dtype=reference.dtype)
        if value.shape != reference.shape or not torch.isfinite(value).all():
            raise ValueError("Invalid checkpoint tensor")
        state[name] = value
    model.load_state_dict(state, strict=True)
    return model.eval()


def train_and_evaluate(
    kind: str,
    output: Path,
    source_commit: str,
    seed: int = 42,
    count: int = 256,
    epochs: int = 8,
) -> dict[str, Any]:
    if seed < 0 or count < 8 or epochs < 1:
        raise ValueError("Invalid experiment parameters")
    x_train, y_train = make_patterns(kind, seed, count)
    x_test, y_test = make_patterns(kind, seed + 1, count // 4)
    train_x = torch.from_numpy(x_train)
    train_y = torch.from_numpy(y_train)
    test_x = torch.from_numpy(x_test)
    generator = torch.Generator().manual_seed(seed)
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        model = build_model(kind)
        optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
        losses = []
        for _ in range(epochs):
            model.train()
            total = 0.0
            for batch in torch.randperm(count, generator=generator).split(32):
                optimizer.zero_grad()
                values = model(train_x[batch])
                if kind in ("cnn", "vit"):
                    loss = nn.functional.cross_entropy(values, train_y[batch])
                else:
                    loss = nn.functional.binary_cross_entropy(
                        values.squeeze(-1), train_y[batch].float()
                    )
                loss.backward()
                optimizer.step()
                total += float(loss.detach()) * len(batch)
            losses.append(total / count)
        model.eval()
        with torch.no_grad():
            scores = model(test_x)
        output.mkdir(parents=True, exist_ok=True)
        path = output / f"{kind}-checkpoint.json"
        checkpoint_digest = save_checkpoint(model, kind, path)
        reloaded = load_checkpoint(path, kind)
        with torch.no_grad():
            restored = reloaded(test_x)
        if not torch.equal(scores, restored):
            raise RuntimeError("Checkpoint reload changed predictions")
    if kind in ("cnn", "vit"):
        predictions = scores.argmax(dim=1)
    else:
        predictions = (scores.squeeze(-1) >= 0.5).long()
    majority = int(y_train.mean() >= 0.5)
    report = {
        "schema_version": 1,
        "scope": "synthetic_patterns_only",
        "architecture": kind,
        "source_commit": source_commit,
        "train": {
            "seed": seed,
            "rows": count,
            "sha256": dataset_digest(x_train, y_train),
        },
        "holdout": {
            "seed": seed + 1,
            "rows": len(y_test),
            "sha256": dataset_digest(x_test, y_test),
        },
        "training": {
            "epochs": epochs,
            "batch_size": 32,
            "optimizer": "Adam",
            "learning_rate": 0.01,
            "epoch_losses": losses,
        },
        "metrics": classification_metrics(y_test, predictions.numpy()),
        "majority_baseline": classification_metrics(
            y_test, np.full_like(y_test, majority)
        ),
        "checkpoint": {
            "name": path.name,
            "sha256": checkpoint_digest,
            "identical_scores_after_reload": True,
        },
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "torch": str(torch.__version__),
            "device": "cpu",
            "threads": torch.get_num_threads(),
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        },
    }
    (output / f"{kind}-evaluation.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    for kind in ("cnn", "lstm", "vit"):
        train_and_evaluate(kind, args.output, args.commit)


if __name__ == "__main__":
    main()
