"""Regression tests for patch geometry and sample-independent attention."""

import pytest

torch = pytest.importorskip("torch")

from libs.models.transformer_perception import PatchEmbedding, TransformerPerception


@pytest.fixture
def model():
    return TransformerPerception(
        emb_dim=24,
        num_heads=4,
        num_layers=1,
        num_classes=3,
        img_size=32,
        patch_size=8,
        dropout=0.0,
    )


def test_configured_embedding_and_output_shape(model):
    images = torch.randn(2, 3, 32, 32)
    assert model.patch_embed(images).shape == (2, 16, 24)
    assert model.position.shape == (1, 16, 24)
    assert model(images).shape == (2, 3)


def test_batch_independence_and_permutation(model):
    model.eval()
    first = torch.randn(1, 3, 32, 32)
    second = torch.randn(1, 3, 32, 32)
    with torch.no_grad():
        alone = model(first)
        together = model(torch.cat((first, second)))
        reversed_batch = model(torch.cat((second, first)))
    torch.testing.assert_close(alone[0], together[0])
    torch.testing.assert_close(together.flip(0), reversed_batch)


def test_positional_embedding_receives_gradient(model):
    model(torch.randn(2, 3, 32, 32)).square().mean().backward()
    assert model.position.grad is not None
    assert torch.isfinite(model.position.grad).all()
    assert model.position.grad.abs().sum() > 0


@pytest.mark.parametrize("shape", [(2, 1, 32, 32), (2, 3, 31, 32), (3, 32, 32)])
def test_invalid_input_shape(model, shape):
    with pytest.raises(ValueError, match="configured RGB"):
        model(torch.zeros(shape))


def test_invalid_configuration():
    with pytest.raises(ValueError, match="divisible"):
        PatchEmbedding(img_size=31, patch_size=8)
    with pytest.raises(ValueError, match="divisible"):
        TransformerPerception(emb_dim=25, num_heads=4)
