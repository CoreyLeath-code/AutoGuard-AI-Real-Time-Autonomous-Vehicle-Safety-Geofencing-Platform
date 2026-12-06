"""Python fallback and optional compiled CPU parity contract."""

import math
import os
from pathlib import Path

import numpy as np
import pytest

from libs.geofence.native_batch import CudaRadiusBatch, RadiusBatch


def test_python_fallback_and_missing_library(tmp_path):
    expected = RadiusBatch().distances([(0, 0), (0, 90)], (0, 0))
    assert expected == pytest.approx([0, math.pi * 6371000 / 2])
    fallback = RadiusBatch(tmp_path / "missing.so")
    assert fallback.backend == "python"
    assert fallback.fallback_reason
    assert fallback.distances([(0, 0), (0, 90)], (0, 0)) == expected
    assert fallback.distances([], (0, 0)) == []


@pytest.fixture(params=["python", "cpp", "cuda"])
def backend(request):
    if request.param == "python":
        return RadiusBatch()
    if request.param == "cuda":
        path = os.getenv("AUTOGUARD_CUDA_TEST_LIBRARY")
        if not path:
            pytest.skip("CUDA runtime library not supplied")
        result = CudaRadiusBatch(Path(path))
        assert result.backend == "cuda", result.fallback_reason
        return result
    path = os.getenv("AUTOGUARD_NATIVE_TEST_LIBRARY")
    if not path:
        pytest.skip("Compiled native library not supplied")
    result = RadiusBatch(Path(path))
    assert result.backend == "cpp", result.fallback_reason
    return result


@pytest.mark.parametrize("point", [(91, 0), (0, 181), (math.nan, 0), (0, math.inf)])
def test_invalid_coordinates(backend, point):
    with pytest.raises(ValueError):
        backend.distances([point], (0, 0))
    with pytest.raises(ValueError):
        backend.distances([], point)


def test_batch_parity(backend):
    rng = np.random.default_rng(42)
    points = [(0.0, 0.0), (0.0, 180.0), (89.999, 180.0)]
    points += [
        (float(lat), float(lon))
        for lat, lon in zip(rng.uniform(-90, 90, 512), rng.uniform(-180, 180, 512))
    ]
    reference = RadiusBatch()
    for center in [(0, 0), (40, -83), (89.9, -179.9)]:
        actual = backend.distances(points, center)
        expected = reference.distances(points, center)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=0.001)
    assert backend.distances([], (0, 0)) == []


def test_native_error_is_not_silently_swallowed():
    backend = RadiusBatch()
    backend._function = lambda *args: 1
    with pytest.raises(RuntimeError, match="Native radius"):
        backend.distances([(0, 0)], (0, 0))


def test_nearly_antipodal_parity(backend):
    center = (5.0, 0.0)
    points = [(-5.0, 180.0), (-4.99999, 179.99999), (-5.00001, -179.99999)]
    expected = RadiusBatch().distances(points, center)
    np.testing.assert_allclose(
        backend.distances(points, center), expected, atol=0.001, rtol=0
    )


def test_cuda_missing_library_fallback(tmp_path):
    backend = CudaRadiusBatch(tmp_path / "missing.so")
    assert backend.backend == "python"
    assert backend.fallback_reason == "CUDA library could not be loaded"
    assert backend.distances([(0, 0)], (0, 0)) == [0.0]
