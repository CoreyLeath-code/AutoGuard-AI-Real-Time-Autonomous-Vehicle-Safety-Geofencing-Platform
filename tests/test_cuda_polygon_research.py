"""Opt-in tests requiring a CUDA-enabled PyTorch and local CUDA toolkit."""

import math
import os
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def extension():
    if os.getenv("AUTOGUARD_CUDA_POLYGON_TEST") != "1":
        pytest.skip("CUDA polygon build not requested")
    import torch
    from torch.utils.cpp_extension import load

    assert torch.cuda.is_available(), "CUDA GPU required"
    root = Path(__file__).resolve().parents[1] / "cuda"
    return load(
        name="autoguard_polygon_research",
        sources=[str(root / "binding.cpp"), str(root / "geofence_kernel.cu")],
    )


@pytest.mark.parametrize("vertices", [4, 800])
def test_polygon_cache_and_global_path(extension, vertices):
    import torch

    polygon = [
        (math.cos(2 * math.pi * i / vertices), math.sin(2 * math.pi * i / vertices))
        for i in range(vertices)
    ]
    points = torch.tensor([[0.0, 0.0], [2.0, 0.0]], device="cuda")
    shape = torch.tensor(polygon, device="cuda", dtype=torch.float32)
    stream = torch.cuda.Stream()
    with torch.cuda.stream(stream):
        mask = extension.geofence_pip_cuda(points, shape)
        reverse = extension.geofence_pip_cuda(points, shape.flip(0).contiguous())
    stream.synchronize()
    assert mask.tolist() == reverse.tolist() == [True, False]
    assert extension.geofence_pip_cuda(points[:0], shape).numel() == 0
    with pytest.raises(RuntimeError, match="shape"):
        extension.geofence_pip_cuda(points.flatten(), shape)
