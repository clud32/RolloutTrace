"""User API. Bind once per set of tensors. Call on the specified non-default stream."""
import ctypes as ct
from pathlib import Path

# threads, vectors per thread per iteration, shared replicas, int4, global merge
KERNELS = [
    (256, 2, 1, True, True), (256, 2, 4, True, True),
    (256, 2, 8, True, True), (256, 2, 16, True, True),
    (256, 1, 8, True, True), (256, 4, 8, True, True),
    (256, 2, 8, True, False), (256, 2, 1, True, False),
    (256, 4, 8, False, True), (512, 2, 8, True, True),
    (128, 2, 8, True, True), (256, 4, 16, True, True),
]


def configs():
    choices = []
    for kernel, (threads, unroll, shards, vector, atomic) in enumerate(KERNELS):
        for scale in (2, 4, 8):
            choices.append(dict(id=len(choices), kernel=kernel, threads=threads,
                                unroll=unroll, shards=shards, int4=vector,
                                atomic=atomic, blocks_per_sm=scale))
    return choices


def declarations():
    return "".join(f"CONFIG({i},{t},{u},{s},{int(v)},{int(g)})\n"
                   for i, (t, u, s, v, g) in enumerate(KERNELS))


def load(path):
    if ct.sizeof(ct.c_void_p) != 8 or ct.sizeof(ct.c_size_t) != 8:
        raise RuntimeError("Expected 64-bit host")
    lib = ct.CDLL(str(Path(path).resolve()))
    lib.count256.restype = ct.c_int
    lib.count256.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_int32, ct.c_void_p,
                             ct.c_size_t, ct.c_void_p, ct.c_int32, ct.c_int32]
    return lib


def workspace_bytes(cfg, sms):
    if cfg not in configs() or not 1 <= sms <= 8191:
        raise ValueError("bad kernel or SM count")
    return 0 if cfg["atomic"] else 1024 * sms * cfg["blocks_per_sm"]


class Bound:
    """Integers outside 0..255 are ignored. Caller keeps this object until completion."""
    def __init__(self, lib, x, out, workspace, stream, cfg):
        import torch
        if not x.is_cuda or x.device != out.device or x.device != stream.device:
            raise ValueError("expected one GPU")
        if not stream.cuda_stream or x.numel() > 500_000_000 or out.numel() != 256:
            raise ValueError("size or stream")
        for tensor in (x, out):
            if tensor.dtype != torch.int32 or tensor.ndim != 1 or not tensor.is_contiguous():
                raise ValueError("expected contiguous int32")
        sms = torch.cuda.get_device_properties(x.device).multi_processor_count
        needed = workspace_bytes(cfg, sms)
        if (workspace.device != x.device or workspace.dtype != torch.uint8 or
                not workspace.is_contiguous() or workspace.numel() < needed or
                workspace.data_ptr() % 4):
            raise ValueError("invalid workspace")
        self.keep = (x, out, workspace, stream)
        spans = sorted((a.data_ptr(), a.data_ptr() + a.numel() * a.element_size())
                       for a in (x, out, workspace) if a.numel())
        if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
            raise ValueError("overlap")
        self.fn = lib.count256
        self.args = (x.data_ptr(), out.data_ptr(), x.numel(), workspace.data_ptr(),
                     workspace.numel(), stream.cuda_stream, cfg["kernel"], sms * cfg["blocks_per_sm"])

    def __call__(self):
        code = self.fn(*self.args)
        if code:
            raise RuntimeError(f"count256 CUDA error {code}")
