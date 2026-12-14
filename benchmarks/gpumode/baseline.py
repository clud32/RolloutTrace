# AI-assisted original implementation for GPU Mode / reference-kernels (PMPP v3).
# Spec and license: https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/LICENSE
"""histogram_v3 baseline: one global increment per input byte."""
import torch


def custom_kernel(data):
    x, out = data
    if (x.ndim != 1 or x.dtype != torch.uint8 or out.shape != (256,)
            or out.dtype != torch.int64 or not x.is_cuda or out.device != x.device
            or not x.is_contiguous() or not out.is_contiguous()):
        raise ValueError("expected contiguous CUDA uint8[N] and int64[256] on one device")
    with torch.cuda.device(x.device):
        indices = x.long()
        out.zero_()
        out.scatter_add_(0, indices, torch.ones_like(indices))
        return out
