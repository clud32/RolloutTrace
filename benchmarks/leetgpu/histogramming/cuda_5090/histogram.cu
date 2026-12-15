// Contiguous int32 input and 256 counters. All scratch is overwritten per call.
#include <cuda_runtime.h>
#include <cstdint>
#include <climits>
static_assert(sizeof(int) == 4 && sizeof(void*) == 8 && sizeof(size_t) == 8);

__device__ __forceinline__ void vote(int* bins, int v) {
    if (static_cast<unsigned>(v) < 256u) atomicAdd(bins + v, 1);
}

template<int T, int U, int S, bool Vector, bool Global>
__global__ void count_blocks(const int* __restrict__ x, int* __restrict__ dest, int n) {
    // Padding moves equal bins in different replicas onto different banks.
    __shared__ int local[S * 257];
    const int tid = threadIdx.x;
    for (int k = tid; k < S * 257; k += T) local[k] = 0;
    __syncthreads();
    int* bins = local + (tid & (S - 1)) * 257;
    const int base = blockIdx.x * T + tid;
    const int stride = gridDim.x * T;
    if constexpr (Vector) {
        // The launcher selects this specialization only for 16-byte alignment.
        const auto* src = reinterpret_cast<const int4*>(x);
        const int vectors = n / 4;
        int i = base;
        for (; i + (U - 1) * stride < vectors; i += U * stride) {
            int4 batch[U];
#pragma unroll
            for (int u = 0; u < U; ++u) batch[u] = src[i + u * stride];
#pragma unroll
            for (int u = 0; u < U; ++u) {
                vote(bins, batch[u].x);
                vote(bins, batch[u].y);
                vote(bins, batch[u].z);
                vote(bins, batch[u].w);
            }
        }
        for (; i < vectors; i += stride) {
            int4 v = src[i];
            vote(bins, v.x);
            vote(bins, v.y);
            vote(bins, v.z);
            vote(bins, v.w);
        }
        if (base < n % 4) vote(bins, x[vectors * 4 + base]);
    } else {
        int i = base;
        for (; i + (U - 1) * stride < n; i += U * stride) {
            int batch[U];
#pragma unroll
            for (int u = 0; u < U; ++u) batch[u] = x[i + u * stride];
#pragma unroll
            for (int u = 0; u < U; ++u) vote(bins, batch[u]);
        }
        for (; i < n; i += stride) vote(bins, x[i]);
    }
    __syncthreads();
    for (int bin = tid; bin < 256; bin += T) {
        int value = 0;
#pragma unroll
        for (int j = 0; j < S; ++j) value += local[j * 257 + bin];
        if constexpr (Global) atomicAdd(dest + bin, value);
        else dest[blockIdx.x * 256 + bin] = value;
    }
}

// 16 bins per block. The y dimension splits the reduction across 16 lanes.
__global__ void merge_rows(const int* __restrict__ rows, int* __restrict__ out, int blocks) {
    __shared__ int partial[16][16];
    const int x = threadIdx.x, y = threadIdx.y;
    const int bin = blockIdx.x * 16 + x;
    int total = 0;
    for (int row = y; row < blocks; row += 16) total += rows[row * 256 + bin];
    partial[y][x] = total;
    __syncthreads();
    if (y == 0) {
        int result = 0;
#pragma unroll
        for (int k = 0; k < 16; ++k) result += partial[k][x];
        out[bin] = result;
    }
}

template<int T, int U, int S, bool Vector, bool Global>
int launch(const int* x, int* out, int n, int* tmp, int blocks, cudaStream_t stream) {
    static_assert(S > 0 && !(S & (S - 1)));
    if constexpr (Global) {
        auto rc = cudaMemsetAsync(out, 0, 256 * sizeof(int), stream);
        if (rc != cudaSuccess) return rc;
    }
    int* target = Global ? out : tmp;
    if (Vector && !(reinterpret_cast<uintptr_t>(x) & 15))
        count_blocks<T,U,S,true,Global><<<blocks,T,0,stream>>>(x, target, n);
    else
        count_blocks<T,U,S,false,Global><<<blocks,T,0,stream>>>(x, target, n);
    auto rc = cudaPeekAtLastError();
    if (rc != cudaSuccess || Global) return rc;
    merge_rows<<<16,dim3(16,16),0,stream>>>(target, out, blocks);
    return cudaPeekAtLastError();
}

extern "C" int count256(const int* x, int* out, int n, int* tmp, size_t bytes,
                        cudaStream_t stream, int config, int blocks) {
    if (!out || !stream || n < 0 || n > 500000000 || blocks < 1 || blocks > 65535)
        return cudaErrorInvalidValue;
    if (!n) return cudaMemsetAsync(out, 0, 256 * sizeof(int), stream);
    if (!x) return cudaErrorInvalidValue;
    switch (config) {
#define CONFIG(ID,T,U,S,V,G) case ID: \
        if (!G && (!tmp || bytes < size_t(blocks) * 1024)) return cudaErrorInvalidValue; \
        return launch<T,U,S,V,G>(x, out, n, tmp, blocks, stream);
#include "configs.inc"
#undef CONFIG
        default: return cudaErrorInvalidValue;
    }
}
