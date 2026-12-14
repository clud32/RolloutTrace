# AI-assisted original implementation for GPU Mode / reference-kernels (PMPP v3).
# Spec and license: https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/LICENSE
"""histogram_v3: block-private counts, then an exact reduction on the caller's stream."""
import torch
import triton
import triton.language as tl


@triton.jit
def _partials(src, dst, n, BLOCK: tl.constexpr):
    row = tl.program_id(0).to(tl.int64)
    start = row * BLOCK
    indices = start + tl.arange(0, BLOCK)
    values = tl.load(src + indices, mask=indices < n, other=0)
    bins = tl.arange(0, 256)
    counts = tl.histogram(values.to(tl.int32), 256)
    # Masked lanes voted for zero. Remove only their votes, including for n == 0.
    padding = tl.maximum(start + BLOCK - n, 0).to(tl.int32)
    counts = counts - tl.where(bins == 0, padding, 0)
    tl.store(dst + row * 256 + bins, counts)


def custom_kernel(data):
    x, out = data
    if (x.ndim != 1 or x.dtype != torch.uint8 or out.shape != (256,)
            or out.dtype != torch.int64 or not x.is_cuda or out.device != x.device
            or not x.is_contiguous() or not out.is_contiguous()):
        raise ValueError("expected contiguous CUDA uint8[N] and int64[256] on one device")
    with torch.cuda.device(x.device):
        n = x.numel()
        if not n:
            return out.zero_()
        block = 4096
        rows = triton.cdiv(n, block)
        # Each row contains at most 4096 votes per bin. No global atomic updates.
        partial = out if rows == 1 else torch.empty((rows, 256), device=x.device, dtype=torch.int32)
        _partials[(rows,)](x, partial, n, BLOCK=block, num_warps=4)
        if rows > 1:
            torch.sum(partial, dim=0, dtype=torch.int64, out=out)
        return out
