"""Optional native CPU batch distances with explicit Python fallback."""

import ctypes
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .google_maps_geofence import _validate_coordinates, haversine

Point = tuple[float, float]
# Preserve the existing Python rounding contract near the antipode.
ANTIPODAL_LIMIT_M = math.pi * 6371000 - 10000


class RadiusBatch:
    """Load only an explicitly supplied, trusted local shared library."""

    def __init__(self, library_path: Path | None = None):
        self.backend = "python"
        self.fallback_reason = "native library not requested"
        self._function: Any = None
        self._library: Any = None
        if library_path is None:
            return
        try:
            library = ctypes.CDLL(str(library_path.resolve()))
        except OSError:
            self.fallback_reason = "native library could not be loaded"
            return
        version = library.autoguard_radius_abi_version
        version.argtypes = []
        version.restype = ctypes.c_int
        if version() != 1:
            raise RuntimeError("Unsupported native radius ABI")
        function = library.autoguard_radius_distances
        pointer = ctypes.POINTER(ctypes.c_double)
        function.argtypes = [
            pointer,
            ctypes.c_size_t,
            ctypes.c_double,
            ctypes.c_double,
            pointer,
        ]
        function.restype = ctypes.c_int
        self._library = library
        self._function = function
        self.backend = "cpp"
        self.fallback_reason = ""

    def distances(self, points: Sequence[Point], center: Point) -> list[float]:
        _validate_coordinates(*center)
        for point in points:
            _validate_coordinates(*point)
        if self._function is None:
            return [float(haversine(*point, *center)) for point in points]
        count = len(points)
        if count == 0:
            return []
        coordinates = (ctypes.c_double * (2 * count))(
            *(value for point in points for value in point)
        )
        output = (ctypes.c_double * count)()
        result = self._function(coordinates, count, *center, output)
        if result != 0:
            raise RuntimeError("Native radius calculation failed")
        return [
            float(haversine(*point, *center)) if value >= ANTIPODAL_LIMIT_M else value
            for point, value in zip(points, output)
        ]


class CudaRadiusBatch(RadiusBatch):
    """Explicit opt-in CUDA library; unavailable hardware uses CPU fallback."""

    def __init__(
        self, cuda_path: Path | None = None, cpu_path: Path | None = None
    ):
        super().__init__(cpu_path)
        if cuda_path is None:
            self.fallback_reason = "CUDA library not requested"
            return
        try:
            library = ctypes.CDLL(str(cuda_path.resolve()))
        except OSError:
            self.fallback_reason = "CUDA library could not be loaded"
            return
        available = library.autoguard_radius_cuda_available
        available.argtypes = []
        available.restype = ctypes.c_int
        if available() != 1:
            self.fallback_reason = "CUDA device unavailable"
            return
        version = library.autoguard_radius_abi_version
        version.argtypes = []
        version.restype = ctypes.c_int
        if version() != 1:
            raise RuntimeError("Unsupported CUDA radius ABI")
        function = library.autoguard_radius_distances
        pointer = ctypes.POINTER(ctypes.c_double)
        function.argtypes = [
            pointer,
            ctypes.c_size_t,
            ctypes.c_double,
            ctypes.c_double,
            pointer,
        ]
        function.restype = ctypes.c_int
        self._library = library
        self._function = function
        self.backend = "cuda"
        self.fallback_reason = ""
