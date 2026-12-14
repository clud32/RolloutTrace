# AI-assisted original implementation for GPU Mode / reference-kernels (PMPP v3).
# Spec and license: https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/LICENSE
"""Ascending sort starter. Gather original values to preserve duplicates exactly."""
import torch


def custom_kernel(data):
    x, out = data
    if (x.ndim != 1 or out.shape != x.shape or not x.is_cuda or x.device != out.device
            or x.dtype != torch.float32 or out.dtype != torch.float32
            or not x.is_contiguous() or not out.is_contiguous()):
        raise ValueError("expected two equal-length contiguous CUDA float32 vectors")
    with torch.cuda.device(x.device):
        order = x.argsort()
        torch.index_select(x, 0, order, out=out)
        return out
