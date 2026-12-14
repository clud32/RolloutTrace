# AI-assisted original implementation for GPU Mode / reference-kernels (PMPP v3).
# Spec and license: https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/LICENSE
"""Local, opt-in 5090 check only. No remote runner, account or submission interface."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import sys
import time


# Public (size, seed, contention percent), transcribed from histogram_py/task.yml.
TESTS = (
    (5120, 9991, 10), (7840, 2105, 10), (30080, 9999, 10), (30080, 4254, 90),
    (100000, 1212, 10), (5120, 3917, 0), (5120, 3918, 100),
)
BENCHMARKS = (
    (1310720, 6252, 10), (2621440, 8841, 10), (2621440, 3411, 40),
    (2621440, 8753, 90), (5242880, 6252, 10), (10485760, 8841, 10),
)
EXTRA = ((0, 21, 0), (1, 22, 100), (4095, 23, 100), (4096, 24, 10), (4097, 25, 90))
HERE = Path(__file__).resolve().parent


def log(**record):
    print(json.dumps(record, allow_nan=False), flush=True)


def load(name):
    path = HERE / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    log(module=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return module.custom_kernel


def sample(torch, device, n, seed, percent):
    gen = torch.Generator(device=device).manual_seed(seed)
    options = dict(generator=gen, device=device)
    raw = torch.randint(256, (n,), dtype=torch.uint8, **options)
    hot = torch.randint(256, (), dtype=torch.uint8, **options)
    hits = torch.rand(n, dtype=torch.float32, **options) < percent / 100
    src = torch.where(hits, hot, raw)
    # The CPU reference has private storage and never sees either kernel's buffer.
    expected = torch.bincount(src.cpu().long(), minlength=256)
    return src, expected


def verify(torch, original, private, expected, result, out, ptr):
    if (type(result) is not torch.Tensor or result is not out or out.data_ptr() != ptr
            or out.shape != (256,) or out.device != original.device
            or out.dtype != torch.int64 or not out.is_contiguous()):
        raise ValueError("result contract or output buffer changed")
    if (private.shape != original.shape or private.dtype != original.dtype
            or private.device != original.device or not torch.equal(private, original)):
        raise ValueError("input changed")
    if not torch.equal(result.cpu(), expected):
        raise ValueError("incorrect histogram")


def measure(torch, stream, fn, src, expected, out, timed):
    private = src.clone()
    ptr = out.data_ptr()
    if timed:
        begin, end = (torch.cuda.Event(enable_timing=True) for _ in range(2))
        begin.record(stream)
        end.record(stream)  # initialize events outside measurement
    stream.synchronize()
    start = time.perf_counter_ns()
    if timed:
        begin.record(stream)
    result = fn((private, out))
    if timed:
        end.record(stream)
    stream.synchronize()
    wall_ms = (time.perf_counter_ns() - start) / 1e6
    if torch.cuda.current_stream() != stream:
        raise ValueError("caller stream changed")
    verify(torch, src, private, expected, result, out, ptr)
    if not timed:
        return wall_ms
    us = begin.elapsed_time(end) * 1000
    if not math.isfinite(us) or us <= 0:
        raise ValueError("invalid device timing")
    return us


def run(torch, device, stream, repeats, warmup):
    kernels = {key: load(key) for key in ("baseline", "submission")}
    buffers = {key: torch.full((256,), -71, device=device, dtype=torch.int64)
               for key in kernels}
    for section, specs in (("tests", TESTS), ("benchmarks", BENCHMARKS), ("edge", EXTRA)):
        for i, (n, seed, pct) in enumerate(specs):
            tag = dict(section=section, index=i, n=n, seed=seed, contention=pct)
            readings = {key: [] for key in kernels}
            log(**tag, phase="start")
            for step in range(1 + warmup + repeats):
                actual_seed = seed + 13 * step
                src, expected = sample(torch, device, n, actual_seed, pct)
                timed = step > warmup
                order = list(kernels)
                if (step + i) % 2:
                    order.reverse()
                for key in order:
                    # Reuse both dirty buffers across changing distributions.
                    if step == 0:
                        buffers[key].fill_(-71)
                    try:
                        value = measure(torch, stream, kernels[key], src, expected,
                                        buffers[key], timed)
                    except Exception:
                        log(**tag, phase="failed", kernel=key, step=step, actual_seed=actual_seed)
                        raise
                    if step == 0:
                        log(**tag, kernel=key, first_call_wall_ms=value,
                            process_first=(section == "tests" and i == 0))
                    if timed:
                        readings[key].append(value)
            medians = {key: statistics.median(values) for key, values in readings.items()}
            log(**tag, phase="verified", warm_us=readings, median_us=medians,
                baseline_over_submission=medians["baseline"] / medians["submission"])
    log(status="passed", tests=len(TESTS), benchmarks=len(BENCHMARKS), edge=len(EXTRA))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-5090", action="store_true", required=True)
    parser.add_argument("--device", type=int, default=0)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--warmup", type=int, default=3)
    args = parser.parse_args()
    if not (0 <= args.device and 3 <= args.repeats <= 100 and 1 <= args.warmup <= 20):
        parser.error("require device >= 0, 3..100 repeats and 1..20 warmup")
    import torch
    if not torch.cuda.is_available() or args.device >= torch.cuda.device_count():
        raise RuntimeError("requested CUDA device unavailable")
    device = torch.device("cuda", args.device)
    name = torch.cuda.get_device_name(device)
    capability = torch.cuda.get_device_capability(device)
    log(device=args.device, gpu=name, capability=capability, torch=torch.__version__,
        cuda=torch.version.cuda, warmup=args.warmup, repeats=args.repeats, seed_step=13)
    if name != "NVIDIA GeForce RTX 5090" or capability != (12, 0):
        raise RuntimeError("not the requested RTX 5090, aborting")
    import triton
    log(triton=triton.__version__, stream="non-default", timing="local only")
    with torch.cuda.device(device), torch.no_grad():
        stream = torch.cuda.Stream(device=device)
        with torch.cuda.stream(stream):
            run(torch, device, stream, args.repeats, args.warmup)


if __name__ == "__main__":
    main()
