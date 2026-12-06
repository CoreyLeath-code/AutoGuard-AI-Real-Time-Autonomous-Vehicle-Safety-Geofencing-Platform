# Phase 5A — Optional native CPU radius computation

The experimental C++17 library computes batches of spherical Haversine
distances in double precision using the same Earth radius as the Python
reference. It amortizes Python/native boundary calls and precomputes the
center latitude cosine; no speedup is presumed. It does not change the
API, supervisor, polygon semantics, or vehicle behavior.

The standard-library ctypes adapter uses Python by default. An explicitly
supplied trusted library path enables C++ when the library loads and its
ABI version matches. Unavailable libraries fall back to Python with an
observable reason. A loaded but incompatible library or runtime error
raises instead of silently producing fallback results. No native binary
is bundled in the Python wheel. Only load libraries you trust.

## Linux reproduction

```bash
python -m pip install ".[test]"
cmake -S libs/geofence/native -B build/native-radius -DCMAKE_BUILD_TYPE=Release
cmake --build build/native-radius --parallel 2
AUTOGUARD_NATIVE_TEST_LIBRARY=build/native-radius/libautoguard_radius.so PYTHONPATH=. pytest tests/test_native_batch.py
python -m scripts.benchmark_native_geofence --library build/native-radius/libautoguard_radius.so --commit "$(git rev-parse HEAD)" --output research-artifacts/native-benchmark.json
```

CI requires the native backend to load, compares distances with Python
to 1 mm absolute tolerance on fixed and seeded samples, tests empty
batches and invalid inputs, then measures batch sizes 1, 100, 1000 and
10000 over 15 repetitions. Benchmark timings include adapter validation,
allocation, FFI conversion and output conversion; imports and library
loading are outside the timed region. The report preserves individual
samples, medians, parity error, environment, compiler and source revision.
No performance threshold or claimed speedup is used.

## Near-antipodal parity

Near the antipode the original Haversine formula amplifies rounding differences.
The adapter recomputes distances within 10 km of the antipode using the original
Python reference, preserving its numerical contract rather than claiming a new
accuracy guarantee. Regressions include the nearly antipodal review example.

## Remaining scope

The standard CI remains CPU-only. See [CUDA research](CUDA_RESEARCH.md)
for the optional GPU radius backend and separate experimental planar kernel.
Actual GPU parity and benchmarks require compatible hardware. The separate legacy risk-engine C++ stub is
not built or validated by this workflow. None of these experiments
establish safety, production latency or vehicle-control readiness.
