"""Optional CPU neural-model training and checkpoint regression tests."""

import hashlib
import json

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from libs.models.neural_research import (
    load_checkpoint,
    make_patterns,
    train_and_evaluate,
)


@pytest.fixture(scope="module", autouse=True)
def deterministic_cpu():
    threads = torch.get_num_threads()
    deterministic = torch.are_deterministic_algorithms_enabled()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    try:
        yield
    finally:
        torch.set_num_threads(threads)
        torch.use_deterministic_algorithms(deterministic)


@pytest.mark.parametrize(
    "kind, shape",
    [("cnn", (16, 1, 28, 28)), ("lstm", (16, 8, 5)), ("vit", (16, 3, 32, 32))],
)
def test_dataset_contract(kind, shape):
    x, y = make_patterns(kind, 42, 16)
    repeated, labels = make_patterns(kind, 42, 16)
    holdout, _ = make_patterns(kind, 43, 16)
    assert x.shape == shape
    assert np.array_equal(x, repeated)
    assert np.array_equal(y, labels)
    assert not np.array_equal(x, holdout)


@pytest.mark.parametrize("kind", ["cnn", "lstm", "vit"])
def test_training_reproducibility_and_checkpoint(tmp_path, kind):
    first = train_and_evaluate(kind, tmp_path / "first", "test-commit")
    second = train_and_evaluate(kind, tmp_path / "second", "test-commit")
    assert first == second
    assert first["train"]["sha256"] != first["holdout"]["sha256"]
    assert first["training"]["epoch_losses"][-1] < first["training"]["epoch_losses"][0]
    metrics = first["metrics"]
    assert sum(metrics[key] for key in ("tp", "tn", "fp", "fn")) == 64
    assert 0 <= metrics["f1"] <= 1
    checkpoint = tmp_path / "first" / first["checkpoint"]["name"]
    assert hashlib.sha256(checkpoint.read_bytes()).hexdigest() == (
        first["checkpoint"]["sha256"]
    )
    assert first["checkpoint"]["identical_scores_after_reload"] is True
    assert not load_checkpoint(checkpoint, kind).training
    payload = json.loads(checkpoint.read_text())
    payload["state"].pop(next(iter(payload["state"])))
    checkpoint.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="tensor keys"):
        load_checkpoint(checkpoint, kind)
