"""Offline by default. Only the explicit first/extend subcommands access CUDA."""
import argparse
import json
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bridge
import machine
import summary as review
from summary import require


def save(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


def timed(fn):
    start = time.perf_counter_ns()
    value = fn()
    return value, (time.perf_counter_ns() - start) / 1000


def timers(torch, stream):
    pair = [torch.cuda.Event(enable_timing=True) for _ in range(2)]
    for event in pair:
        event.record(stream)
    stream.synchronize()
    return pair


def clock(call, stream, events):
    stream.synchronize()
    events[0].record(stream)
    start = time.perf_counter_ns()
    call()
    events[1].record(stream)
    stream.synchronize()
    elapsed = time.perf_counter_ns() - start
    ms = events[0].elapsed_time(events[1])
    return dict(wall_us=elapsed / 1000, event_ms=ms, event_us=ms * 1000)


def batches(torch, stream, data, variants):
    x = torch.from_numpy(data).to("cuda")
    original = torch.from_numpy(data).to("cuda")
    outs = {k: torch.empty(256, dtype=torch.int32, device=x.device) for k in variants}
    bridge.disjoint(x, original, *outs.values())
    stream.synchronize()
    return x, original, outs


def measure_seed(emit, runtime, group, i, case, references):
    import numpy as np
    torch, solve, lib, stream, p, variants, remaining = runtime
    n, dist, seed = case
    remaining()
    values, generate_us = timed(lambda: review.generate(n, dist, seed))
    (sha, bins), cpu_us = timed(lambda: review.reference(values))
    references.append((sha, bins))
    (x, original, outs), prepare_us = timed(lambda: batches(torch, stream, values, variants))
    # Check the actual transfer once in bounded chunks. Keep an independent device
    # copy for the exact post-call equality check, outside both timing regions.
    def verify_transfer():
        for offset in range(0, n, 1 << 22):
            sl = slice(offset, offset + (1 << 22))
            require(np.array_equal(x[sl].cpu().numpy(), values[sl]), "bad H2D")
        require(torch.equal(x, original), "input duplicate mismatch")
    _, transfer_check_us = timed(verify_transfer)
    del values
    for tensor in (x, original, *outs.values()):
        require(tensor.is_cuda and tensor.device == x.device and tensor.dtype == torch.int32
                and tensor.is_contiguous() and tensor.ndim == 1, "buffer contract")
    calls = {"triton": lambda: solve(x, outs["triton"], n, 256),
             "torch": lambda: outs["torch"].copy_(torch.bincount(x, minlength=256))}
    meta = dict(n=n, distribution=dist, seed=seed, sha256=sha, stream=stream.cuda_stream)
    setup = dict(reference=bins, generate_us=generate_us, cpu_us=cpu_us,
                 transfer_and_allocation_us=prepare_us, transfer_check_us=transfer_check_us)
    if lib is not None:
        def allocate():
            cub = bridge.CubCall(lib, torch, x, outs["cub"], stream)
            bridge.disjoint(x, original, *outs.values(), cub.storage)
            stream.synchronize()
            return cub
        cub, setup["workspace_setup_us"] = timed(allocate)
        setup.update(workspace_bytes=cub.size, allocated_bytes=cub.allocated)
        calls["cub"] = cub
    events = timers(torch, stream)
    emit("setup", **meta, **setup, resources=machine.memory(torch))
    for phase, rnd, pos, name in review.schedule(p, i, variants, group == -1):
        remaining()
        out = outs[name]
        task = dict(phase=phase, round=rnd, variant=name, position=pos, prefill=-7)
        try:
            require(torch.cuda.current_stream().cuda_stream == stream.cuda_stream, "stream changed")
            out.fill_(-7)
            task.update(clock(calls[name], stream, events))
            actual = out.cpu().tolist()
            task.update(bins=actual, total=sum(actual), input_equal=torch.equal(x, original))
            require(task["input_equal"] and actual == bins and sum(actual) == n, "verification failed")
            require(all(review.good(task[f]) for f in ("wall_us", "event_us")), "invalid timing")
        except Exception as exc:
            emit("call", **meta, **task, error=repr(exc))
            raise
        emit("call", **meta, **task, resources=machine.memory(torch))


def group_run(folder, env, group, runtime, partial):
    torch, _, _, _, p, _, remaining = runtime
    stem = "edges" if group < 0 else f"cell-{group:02}"
    path = folder / (stem + ".jsonl")
    n = max(case[0] for case in review.cases(p, group))
    refs = []
    with path.open("x", encoding="utf8", buffering=1) as out:
        def emit(kind, error=None, **row):
            item = dict(type=kind, group=group, env=env, error=error, at_ns=time.time_ns(), **row)
            print(json.dumps(item, allow_nan=False, separators=(",", ":")), file=out)
        try:
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            before = machine.observe()
            emit("start", resources=machine.memory(torch), observation=before, remaining_s=remaining())
            machine.check(before, p, n, env["device_hash"])
            for i, case in enumerate(review.cases(p, group)):
                measure_seed(emit, runtime, group, i, case, refs)
            torch.cuda.synchronize()
            after = machine.observe()
            emit("end", resources=machine.memory(torch), observation=after, remaining_s=remaining())
            machine.check(after, p, 0, env["device_hash"])
        except BaseException as exc:
            emit("failure", error=repr(exc))
            raise
    raw = path.read_bytes()
    result = review.validate((json.loads(line) for line in raw.splitlines()),
                             group, env, p, partial=partial, references=refs)
    save(path.with_suffix(".summary.json"), result)
    with path.with_suffix(".sha256").open("x") as f:
        print(review.digest(raw), file=f)
    print(json.dumps(dict(group=group, partial=partial, result=result)), flush=True)


def load_build(folder, stage, remaining):
    log = folder / "build.json"
    if stage == "extend":
        meta = json.loads(log.read_bytes())
        return bridge.load_cub(folder / "histogram.so", meta), meta
    meta = {}
    try:
        try:
            lib = bridge.compile_cub(folder, meta, remaining)
        except (OSError, ValueError, UnicodeError) as exc:
            meta.update(error=repr(exc))
            lib = None
        return lib, meta
    finally:
        save(log, meta)


def execute(args, ident, p, remaining):
    folder, stage = args.results, args.stage
    previous = None
    if stage == "extend":
        previous = review.audit(folder, "first")["env"]
    for i in range(3):
        remaining()
        sample = machine.observe()
        save(folder / f"{stage}-pre-{i}.json", sample)
        require(not sample["compute"], "pre-existing compute task")
        if i == 0:
            initial = sample["gpu"]["device_hash"]
        machine.check(sample, p, p["order"][0]["N"], initial)
        if i != 2:
            time.sleep(5)
    lib, build = load_build(folder, stage, remaining)
    partial = lib is None
    require(not partial or stage == "first", "cannot extend a partial measurement")
    remaining()
    import numpy as np
    import torch
    import triton
    from submission import solve
    require(torch.cuda.device_count() == 1, "single CUDA device required")
    gpu = sample["gpu"]
    cub_keys = ("cub_version", "toolkit_version", "header_sha256", "library_sha256")
    env = dict(**ident, kind="device", gpu=torch.cuda.get_device_name(0),
               cc=list(torch.cuda.get_device_capability(0)), device_hash=gpu["device_hash"],
               driver=gpu["driver_version"], python=sys.version.split()[0],
               torch=str(torch.__version__), cuda=torch.version.cuda, triton=triton.__version__,
               numpy=np.__version__, candidate=review.CANDIDATE, plan=review.PLAN_HASH,
               cub=None if partial else {k: build[k] for k in cub_keys}, cub_error=build.get("error"))
    save(folder / ("environment.json" if stage == "first" else "extend-environment.json"), env)
    variants = review.check_identity(env, p, partial)
    if previous is not None:
        require(previous == env, "refusing extension on new device/build/environment")
    stream = torch.cuda.Stream(device=0)
    require(stream.cuda_stream != torch.cuda.default_stream().cuda_stream, "need nondefault stream")
    runtime = torch, solve, lib, stream, p, variants, remaining
    with torch.cuda.stream(stream):
        groups = [-1, 0] if stage == "first" else range(1, len(p["order"]))
        for group in groups:
            group_run(folder, env, group, runtime, partial)
    return 2 if partial else 0


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=["verify", "first", "extend"], nargs="?", default="verify")
    cli.add_argument("--results", type=Path, default=Path("results"))
    cli.add_argument("--until", type=int, help="authorized hard stop, Unix seconds UTC")
    cli.add_argument("--reserve", type=int, default=90, help="seconds reserved for retrieval")
    args = cli.parse_args()
    ident, p = review.verify_payload(), review.plan()
    print(json.dumps(dict(verified=ident, stage=args.stage)), flush=True)
    if args.stage == "verify":
        return 0
    require(args.until and args.reserve > 0, "provide a deadline and positive retrieval reserve")
    cutoff = args.until - args.reserve
    deadline = time.monotonic() + cutoff - time.time()

    def remaining():
        left = min(cutoff - time.time(), deadline - time.monotonic())
        if left <= 0:
            raise TimeoutError("stop for retrieval")
        return left

    remaining()
    args.results = args.results.resolve()
    require(not args.results.is_relative_to(HERE), "keep results outside payload")
    if args.stage == "first":
        args.results.mkdir(exist_ok=False)
    start = dict(started_ns=time.time_ns(), until=args.until, reserve=args.reserve,
                 stage=args.stage, build=ident)
    save(args.results / (args.stage + "-start.json"), start)
    status = {"exit": 1}
    try:
        status["exit"] = execute(args, ident, p, remaining)
        return status["exit"]
    except BaseException:
        status["error"] = traceback.format_exc()
        raise
    finally:
        status["ended_ns"] = time.time_ns()
        save(args.results / (args.stage + "-exit.json"), status)


if __name__ == "__main__":
    sys.exit(main())
