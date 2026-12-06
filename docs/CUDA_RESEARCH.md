# Phase 5B — CUDA research (opt-in, not validated on GPU yet)

The standalone CUDA radius library exposes the same synchronous C ABI as
the CPU library. It validates coordinates and allocation sizes, uses
double-precision computation and releases device buffers on every return
path. The device-to-host copy is blocking. The Python adapter selects a
trusted explicitly supplied CUDA library only if a device is available;
otherwise it uses the optional CPU library or Python. Errors after device
selection raise rather than silently returning fallback results. The
near-antipodal Python recomputation applies to both native backends.

The separate legacy planar polygon kernel now corrects the sign of the
ray intersection inequality for descending edges, uses global memory
when the polygon exceeds the shared-memory threshold, and handles empty
batches. Its binding validates shape, dtype and device, uses the current
PyTorch CUDA stream and rejects raw external stream handles. Polygon
boundary semantics and arbitrary polygon validity remain unverified.
This kernel does not implement the spherical radius API.

## Reproduce on a trusted Linux GPU development host

Install a compatible NVIDIA driver and CUDA toolkit, CUDA-enabled PyTorch
for the separate polygon test, a C++ compiler, and test dependencies.
Do not run untrusted PR code on a privileged GPU runner.

```bash
python -m pip install ".[test]"
mkdir -p build/native-radius
nvcc -O3 -std=c++17 -shared -Xcompiler=-fPIC cuda/radius_batch.cu -o build/native-radius/libautoguard_radius_cuda.so
cmake -S libs/geofence/native -B build/native-radius -DCMAKE_BUILD_TYPE=Release
cmake --build build/native-radius --parallel 2
export AUTOGUARD_NATIVE_TEST_LIBRARY=build/native-radius/libautoguard_radius.so
export AUTOGUARD_CUDA_TEST_LIBRARY=build/native-radius/libautoguard_radius_cuda.so
PYTHONPATH=. pytest tests/test_native_batch.py
AUTOGUARD_CUDA_POLYGON_TEST=1 PYTHONPATH=. pytest tests/test_cuda_polygon_research.py
python -m scripts.benchmark_native_geofence --cuda --library "$AUTOGUARD_CUDA_TEST_LIBRARY" --commit "$(git rev-parse HEAD)" --output research-artifacts/cuda-benchmark.json
nvidia-smi > research-artifacts/gpu.txt
nvcc --version > research-artifacts/cuda-compiler.txt
python -m pip freeze > research-artifacts/environment.txt
```

GPU parity tests fail if the explicitly requested GPU library cannot
select CUDA. Standard CPU CI exercises CPU fallback and skips GPU-only
tests. GPU benchmark timing includes host validation, allocation, transfer,
launch, synchronization and conversion. No GPU compilation, runtime,
speedup or numerical parity result is asserted without a real run.
No GPU runner is assumed to be available. No changes are made to API
or supervisor behavior, vehicle control or safety certification.
