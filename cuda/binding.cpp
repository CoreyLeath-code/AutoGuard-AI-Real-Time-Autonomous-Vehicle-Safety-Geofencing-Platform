// Experimental planar polygon kernel binding; separate from radius geometry.
#include <torch/extension.h>
#include <ATen/cuda/CUDAContext.h>
#include <c10/cuda/CUDAGuard.h>
#include <cuda_runtime.h>
#include <limits>

extern "C" cudaError_t launchGeofenceKernel(
    const float*, const float*, int, int, bool*, cudaStream_t);

torch::Tensor geofence_pip_cuda(
    torch::Tensor points, torch::Tensor vertices, int64_t stream_id = 0) {
    TORCH_CHECK(points.is_cuda() && vertices.is_cuda(), "CUDA tensors required");
    TORCH_CHECK(points.device() == vertices.device(), "Same CUDA device required");
    TORCH_CHECK(points.dtype() == torch::kFloat32 && vertices.dtype() == torch::kFloat32,
                "float32 tensors required");
    TORCH_CHECK(points.is_contiguous() && vertices.is_contiguous(), "Contiguous tensors required");
    TORCH_CHECK(points.dim() == 2 && points.size(1) == 2, "points must have shape [N, 2]");
    TORCH_CHECK(vertices.dim() == 2 && vertices.size(1) == 2, "vertices must have shape [M, 2]");
    TORCH_CHECK(vertices.size(0) >= 3 && vertices.size(0) <= std::numeric_limits<int>::max()/2,
                "Invalid vertex count");
    TORCH_CHECK(points.size(0) <= std::numeric_limits<int>::max()/2, "Too many points");
    TORCH_CHECK(stream_id == 0, "Use the current PyTorch CUDA stream instead of a raw stream handle");
    c10::cuda::CUDAGuard guard(points.device());
    auto output = torch::empty({points.size(0)}, points.options().dtype(torch::kBool));
    auto stream = at::cuda::getCurrentCUDAStream(points.get_device());
    auto error = launchGeofenceKernel(
        points.data_ptr<float>(), vertices.data_ptr<float>(),
        static_cast<int>(vertices.size(0)), static_cast<int>(points.size(0)),
        output.data_ptr<bool>(), stream.stream());
    TORCH_CHECK(error == cudaSuccess, "CUDA launch failed: ", cudaGetErrorString(error));
    return output;
}

torch::Tensor geofence_pip_cuda_sync(
    torch::Tensor points, torch::Tensor vertices, bool sync = false) {
    auto output = geofence_pip_cuda(points, vertices);
    if (sync) {
        c10::cuda::CUDAGuard guard(points.device());
        auto error = cudaStreamSynchronize(at::cuda::getCurrentCUDAStream(points.get_device()).stream());
        TORCH_CHECK(error == cudaSuccess, "CUDA synchronization failed: ", cudaGetErrorString(error));
    }
    return output;
}

PYBIND11_MODULE(TORCH_EXTENSION_NAME, m) {
    m.def("geofence_pip_cuda", &geofence_pip_cuda,
          pybind11::arg("vehicle_coords"), pybind11::arg("polygon_vertices"),
          pybind11::arg("stream_id") = 0);
    m.def("geofence_pip_cuda_sync", &geofence_pip_cuda_sync,
          pybind11::arg("vehicle_coords"), pybind11::arg("polygon_vertices"),
          pybind11::arg("sync") = false);
}
