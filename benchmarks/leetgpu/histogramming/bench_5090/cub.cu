#include <cuda_runtime.h>
#include <cub/device/device_histogram.cuh>
#include <cub/version.cuh>
#include <cstdint>

static_assert(sizeof(int) == 4 && sizeof(void*) == 8 && sizeof(size_t) == 8);

extern "C" int cub_version() { return CUB_VERSION; }
extern "C" int toolkit_version() { return CUDART_VERSION; }

extern "C" int histogram(const int32_t* x, int32_t* out, int32_t n,
                         void* workspace, size_t* bytes, cudaStream_t stream) {
    if (!x || !out || !bytes || n <= 0 || !stream) return cudaErrorInvalidValue;
    // Null storage means a size query. Execution always supplies allocated storage.
    cudaError_t status = cub::DeviceHistogram::HistogramEven(
        workspace, *bytes, x, out, 257, 0, 256, n, stream);
    if (status != cudaSuccess || !workspace) return static_cast<int>(status);
    return static_cast<int>(cudaPeekAtLastError());
}
