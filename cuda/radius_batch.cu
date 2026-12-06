// Synchronous offline radius experiment; no vehicle-control integration.
#include <cuda_runtime.h>
#include <cmath>
#include <cstddef>
#include <limits>

namespace {
constexpr double radius = 6371000.0;
constexpr double radians = 3.14159265358979323846 / 180.0;

bool valid(double lat, double lon) {
    return std::isfinite(lat) && std::isfinite(lon) &&
           lat >= -90.0 && lat <= 90.0 && lon >= -180.0 && lon <= 180.0;
}

// Own device memory on all return paths, including CUDA errors.
struct DeviceBuffer {
    double* ptr = nullptr;
    DeviceBuffer() = default;
    DeviceBuffer(const DeviceBuffer&) = delete;
    DeviceBuffer& operator=(const DeviceBuffer&) = delete;
    ~DeviceBuffer() { if (ptr) cudaFree(ptr); }
    cudaError_t allocate(std::size_t bytes) {
        return cudaMalloc(reinterpret_cast<void**>(&ptr), bytes);
    }
};

__global__ void distances_kernel(const double* points, std::size_t count,
                                 double center_lat, double center_lon,
                                 double* output) {
    const std::size_t i = static_cast<std::size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
    if (i >= count) return;
    const double lat = points[2 * i], lon = points[2 * i + 1];
    const double phi = lat * radians, center_phi = center_lat * radians;
    const double s1 = sin((center_lat - lat) * radians / 2.0);
    const double s2 = sin((center_lon - lon) * radians / 2.0);
    const double a = fmin(1.0, fmax(0.0,
        s1 * s1 + cos(phi) * cos(center_phi) * s2 * s2));
    output[i] = radius * 2.0 * atan2(sqrt(a), sqrt(1.0 - a));
}
}

extern "C" int autoguard_radius_abi_version() { return 1; }

extern "C" int autoguard_radius_cuda_available() {
    int count = 0;
    return cudaGetDeviceCount(&count) == cudaSuccess && count > 0 ? 1 : 0;
}

extern "C" int autoguard_radius_distances(
    const double* points, std::size_t count,
    double center_lat, double center_lon, double* output) {
    if (!valid(center_lat, center_lon)) return 1;
    if (!count) return 0;
    if (!points || !output ||
        count > std::numeric_limits<std::size_t>::max() / (2 * sizeof(double))) return 1;
    constexpr unsigned threads = 256;
    const std::size_t blocks = (count - 1) / threads + 1;
    int device = 0;
    cudaDeviceProp props{};
    if (cudaGetDevice(&device) != cudaSuccess ||
        cudaGetDeviceProperties(&props, device) != cudaSuccess) return 2;
    if (blocks > static_cast<std::size_t>(props.maxGridSize[0])) return 1;
    for (std::size_t i = 0; i < count; ++i) {
        if (!valid(points[2*i], points[2*i+1])) return 1;
    }
    DeviceBuffer input, result;
    const auto input_bytes = count * 2 * sizeof(double);
    const auto output_bytes = count * sizeof(double);
    if (input.allocate(input_bytes) != cudaSuccess ||
        result.allocate(output_bytes) != cudaSuccess) return 2;
    if (cudaMemcpy(input.ptr, points, input_bytes, cudaMemcpyHostToDevice) != cudaSuccess) return 2;
    distances_kernel<<<static_cast<unsigned>(blocks), threads>>>(
        input.ptr, count, center_lat, center_lon, result.ptr);
    if (cudaGetLastError() != cudaSuccess) return 2;
    // Blocking device-to-host copy also observes asynchronous kernel errors.
    if (cudaMemcpy(output, result.ptr, output_bytes, cudaMemcpyDeviceToHost) != cudaSuccess) return 2;
    return 0;
}
