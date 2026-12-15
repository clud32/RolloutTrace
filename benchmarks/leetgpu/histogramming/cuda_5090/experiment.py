"""CARD-010-C harness. Original B timer, generator, CUB wrapper, PyTorch inputs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate
import bridge
import machine
import run as b
import summary as s
from summary import require

def read(path):
    return json.loads(path.read_bytes())


def check_payload():
    build = read(HERE / "BUILD.json")
    manifest = (HERE / "SHA256SUMS").read_text().splitlines()
    expected = [f"{bridge.digest(HERE / name)}  {name}" for name in
                sorted(p.name for p in HERE.iterdir() if p.name != "SHA256SUMS")]
    require(manifest == expected, "release integrity")
    plan = read(HERE / "010-C-plan.json")
    require(bridge.digest(HERE / "010-C-plan.json") ==
            "d618c9a61d2d3dd9f94d0ed3e01b08d136d8b69dabe0c480ebe2db27a008f415", "wrong plan")
    require(bridge.digest(HERE / "cub.cu") == plan["cub_source"] and
            bridge.digest(HERE / "submission.py") == plan["original"], "changed reference")
    require(len(candidate.configs()) <= plan["tune"]["max_configs"], "too many configurations")
    return build, plan, s.plan()


def compile_libs(folder, remaining, plan):
    result = {}
    try:
        cub = bridge.compile_cub(folder, result, remaining)
        require(cub is not None and result["header_sha256"] == plan["cub_header"], "CUB build")
        path = folder / "candidate.so"
        inc = folder / "configs.inc"
        inc.write_text(candidate.declarations())
        cmd = [str(bridge.locate()), "-std=c++17", "-O3", "-arch=sm_120", "--shared",
               "--cudart=shared", "-Xcompiler=-fPIC", "-I", str(folder),
               "-Xlinker", "-rpath", "-Xlinker", "/usr/local/cuda/lib64",
               str(HERE / "histogram.cu"), "-o", str(path)]
        result.update(command=cmd, declarations=bridge.digest(inc))
        start = time.monotonic()
        rc = subprocess.run(cmd, capture_output=True, text=True, timeout=remaining())
        result.update(code=rc.returncode, seconds=time.monotonic()-start,
                      stdout=rc.stdout, stderr=rc.stderr)
        require(rc.returncode == 0, "candidate compilation")
        result["candidate_so"] = bridge.digest(path)
        return cub, candidate.load(path), result
    finally:
        b.save(folder / "compile.json", result)


def edge_inputs(np):
    yield np.empty(0, np.int32), 0, "empty"
    yield np.array([255], np.int32), 0, "single"
    yield np.array([0, 255, -1, 256, 0, 2147483647, -2147483648], np.int32), 0, "bounds"
    for n in (4095, 4096, 4097, 524289):
        yield s.generate(n, "edge", 1015), 0, "edge"
    yield s.generate(1027, "uniform", 1015), 1, "misaligned"
    rng = np.random.Generator(np.random.PCG64(1015))
    vals = rng.integers(0, 256, size=32017, dtype=np.int32)
    vals[:29000] = 173
    rng.shuffle(vals)
    yield vals, 0, "hot173"


def input_set(torch, stream, values, shift, methods):
    n = len(values)
    if shift:
        buf = torch.empty(n+shift, dtype=torch.int32, device="cuda")
        x = buf[shift:]
        x.copy_(torch.from_numpy(values))
        require(x.data_ptr() % 16 != 0, "need unaligned test")
    else:
        x = torch.from_numpy(values).to("cuda")
    copy = torch.from_numpy(values).to("cuda")
    outs = {v: torch.empty(256, dtype=torch.int32, device="cuda") for v in methods}
    if n:
        bridge.disjoint(x, copy, *outs.values())
    stream.synchronize()
    return x, copy, outs


def measure(ctx, emit, values, meta, configs, rounds, seed_index, reverse=False, edge=False):
    torch, solve, cub, lib, stream, remaining = ctx
    import numpy as np
    n = len(values)
    shift = meta.get("shift", 0)
    tune = len(configs) > 1
    methods = ["candidate"] if edge else (["candidate", "cub"] if tune else ["candidate", "cub", "triton"])
    remaining()
    t0 = time.perf_counter_ns()
    if edge:
        valid = values[(values >= 0) & (values < 256)]
        bins = np.bincount(valid, minlength=256).tolist()
        digest = s.digest(values.tobytes())
    else:
        digest, bins = s.reference(values)
        require(sum(bins) == n, "reference total")
    cpu_us = (time.perf_counter_ns()-t0)/1000
    buffers, allocation_us = b.timed(lambda: input_set(torch, stream, values, shift, methods))
    x, copy, outs = buffers
    t0 = time.perf_counter_ns()
    for pos in range(0, n, 1 << 22):
        sl = slice(pos, pos+(1 << 22))
        require(np.array_equal(values[sl], x[sl].cpu().numpy()), "input transfer")
    require(torch.equal(x, copy), "resident copy")
    verify_us = (time.perf_counter_ns()-t0)/1000
    sms = torch.cuda.get_device_properties(0).multi_processor_count
    t0 = time.perf_counter_ns()
    space = max(candidate.workspace_bytes(c, sms) for c in configs)
    work = torch.empty(space, dtype=torch.uint8, device=x.device)
    stream.synchronize()
    setup_us = (time.perf_counter_ns()-t0)/1000
    bindings, bind_us = {}, {}
    for cfg in configs:
        key = str(cfg["id"]) if tune else "candidate"
        bindings[key], bind_us[key] = b.timed(
            lambda: candidate.Bound(lib, x, outs["candidate"], work, stream, cfg))
    meta = dict(meta, n=n, sha256=digest, stream=stream.cuda_stream)
    setup = dict(reference=bins, cpu_us=cpu_us, allocation_us=allocation_us, transfer_check_us=verify_us,
                 workspace_bytes=space, workspace_setup_us=setup_us, bind_us=bind_us)
    if not edge:
        bindings["cub"], setup["cub_bind_setup_us"] = b.timed(
            lambda: bridge.CubCall(cub, torch, x, outs["cub"], stream))
        setup["cub_workspace_bytes"] = bindings["cub"].size
        if not tune:
            bindings["triton"] = lambda: solve(x, outs["triton"], n, 256)
        bridge.disjoint(x, copy, *outs.values(), bindings["cub"].storage,
                        *([work] if space else []))
    events = b.timers(torch, stream)
    emit("setup", **meta, **setup, resources=machine.memory(torch))
    order = list(bindings)
    if reverse:
        order.reverse()
    for phase, count in rounds:
        for rnd in range(count):
            offset = (5*seed_index + rnd) % len(order)
            for pos, key in enumerate(order[offset:] + order[:offset]):
                remaining()
                name = "candidate" if key.isnumeric() else key
                row = dict(phase=phase, round=rnd, position=pos, variant=name,
                           config=int(key) if key.isnumeric() else
                           configs[0]["id"] if name == "candidate" else None, prefill=-7)
                try:
                    out = outs[name]
                    require(torch.cuda.current_stream().cuda_stream == stream.cuda_stream, "wrong stream")
                    out.fill_(-7)
                    row.update(b.clock(bindings[key], stream, events))
                    actual = out.cpu().tolist()
                    row.update(bins=actual, total=sum(actual), input_equal=torch.equal(x, copy))
                    require(row["input_equal"] and actual == bins and sum(actual) == sum(bins),
                            "wrong output or modified input")
                    require(s.good(row["event_us"]) and s.good(row["wall_us"]), "invalid timer")
                except BaseException as exc:
                    emit("call", **meta, **row, error=repr(exc))
                    raise
                emit("call", **meta, **row, resources=machine.memory(torch))


def group(folder, ctx, env, p, stage, index, configs):
    torch = ctx[0]
    remaining = ctx[-1]
    import numpy as np
    label = "edges" if index == -1 else f"cell-{index:02}"
    path = folder / (label + ".jsonl")
    with path.open("x", encoding="utf8", buffering=1) as f:
        def emit(kind, error=None, **row):
            record = dict(type=kind, at_ns=time.time_ns(), env=env, index=index, error=error, **row)
            print(json.dumps(record, allow_nan=False, separators=(",", ":")), file=f)
        try:
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            before = machine.observe()
            emit("start", observation=before, memory=machine.memory(torch), seconds_left=remaining())
            machine.check(before, p, 524289 if index < 0 else p["order"][index]["N"], env["device_hash"])
            if index == -1:
                for i, (values, shift, dist) in enumerate(edge_inputs(np)):
                    measure(ctx, emit, values, dict(distribution=dist, shift=shift, seed=None),
                            configs, [("edge", 2)], i, edge=True)
            else:
                spec = p["order"][index]
                seeds = env["seeds"][:1] if stage == "dev" and index else env["seeds"]
                for i, seed in enumerate(seeds):
                    remaining()
                    values, gen = b.timed(lambda: s.generate(spec["N"], spec["distribution"], seed))
                    meta = dict(seed=seed, distribution=spec["distribution"], generation_us=gen)
                    measure(ctx, emit, values, meta, configs,
                            [("first", 1), ("warmup", 2), ("measured", 5)], i,
                            reverse=stage == "repeat")
                    del values
            torch.cuda.synchronize()
            after = machine.observe()
            emit("end", observation=after, memory=machine.memory(torch), seconds_left=remaining())
            machine.check(after, p, 0, env["device_hash"])
        except BaseException as exc:
            emit("failure", error=repr(exc))
            raise
    print(label, bridge.digest(path), flush=True)


def execute(stage, folder, build, plan, p, remaining):
    is_dev = stage == "dev"
    require(build["mode"] == ("dev" if is_dev else "fixed"), "wrong package")
    if is_dev:
        configs = candidate.configs()
        seeds = plan["tune"]["seeds"]
    else:
        freeze = read(HERE / "freeze.json")
        require(all(bridge.digest(HERE / n) == h for n, h in freeze["sources"].items()),
                "frozen source mismatch")
        configs = [freeze["config"]]
        require(configs[0] in candidate.configs(), "unknown configuration")
        seeds = (plan["validation"]["primary_repeat"] if stage == "repeat"
                 else plan["validation"])["seeds"]
    b.save(folder / "configs.json", configs)
    for i in range(3):
        remaining()
        sample = machine.observe()
        b.save(folder / f"pre-{i}.json", sample)
        require(not sample["compute"], "existing GPU job")
        machine.check(sample, p, 50_000_000, build["device_hash"])
        if i < 2:
            time.sleep(5)
    cub, lib, compile_log = compile_libs(folder, remaining, plan)
    import numpy, torch, triton
    from submission import solve
    require(torch.cuda.device_count() == 1 and torch.cuda.get_device_name(0) == p["gpu"] and
            torch.cuda.get_device_capability(0) == (12, 0), "wrong device")
    require(sample["gpu"]["driver_version"] == build["driver"], "driver changed")
    stream = torch.cuda.Stream(device=0)
    require(stream.cuda_stream != torch.cuda.default_stream().cuda_stream, "default stream")
    env = dict(**build, stage=stage, gpu=p["gpu"], cc=[12, 0], pid=os.getpid(),
               torch=str(torch.__version__), triton=triton.__version__, numpy=numpy.__version__,
               sms=torch.cuda.get_device_properties(0).multi_processor_count,
               stream=stream.cuda_stream, cuda=torch.version.cuda, seeds=seeds,
               cub_header=compile_log["header_sha256"], cub_so=compile_log["library_sha256"],
               cub_version=compile_log["cub_version"], candidate_so=compile_log["candidate_so"],
               payload=bridge.digest(HERE / "SHA256SUMS"), configs=bridge.digest(folder / "configs.json"))
    b.save(folder / "env.json", env)
    ctx = torch, solve, cub, lib, stream, remaining
    order = {"dev": [-1, 0, 1, 2], "first": [-1, 0], "repeat": [-1, 0],
             "extend": [-1] + list(range(1, 15))}[stage]
    with torch.cuda.stream(stream):
        for index in order:
            group(folder, ctx, env, p, stage, index, configs)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=["verify", "dev", "first", "repeat", "extend"],
                     nargs="?", default="verify")
    cli.add_argument("--until", type=int)
    args = cli.parse_args()
    build, plan, p = check_payload()
    print(json.dumps(build), flush=True)
    if args.stage == "verify":
        return
    require(args.until and args.until <= plan["max_epoch"], "invalid deadline")

    def remaining():
        seconds = args.until - time.time() - 120
        if seconds < 1:
            raise TimeoutError("retrieval margin")
        return seconds

    remaining()
    folder = Path("results").resolve()
    folder.mkdir()
    b.save(folder / "start.json", dict(stage=args.stage, at_ns=time.time_ns(), until=args.until))
    status = {"exit": 1}
    try:
        execute(args.stage, folder, build, plan, p, remaining)
        status["exit"] = 0
    except BaseException:
        status["traceback"] = traceback.format_exc()
        raise
    finally:
        b.save(folder / "exit.json", dict(ended_ns=time.time_ns(), **status))


if __name__ == "__main__":
    main()
