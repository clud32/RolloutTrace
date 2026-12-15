"""Four-batch runner. No CUDA access without explicit run and deadline."""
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
import stats
from stats import need
if not (HERE / "BUILD.json").exists():
    sys.path.extend(str(HERE.parent / sub) for sub in ("bench_5090", "cuda_5090"))
import bridge
import candidate
import machine


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def timed(fn):
    t = time.perf_counter_ns()
    result = fn()
    return result, (time.perf_counter_ns()-t)/1e3


def compile_pair(out, plan, remain):
    log = {}
    try:
        cub = bridge.compile_cub(out, log, remain)
        need(cub and log["header_sha256"] == plan["cub_header"], "CUB unavailable or header changed")
        need(log["toolkit_version"] // 1000 == 13 and log["cub_version"] == 300001, "toolkit version")
        inc = out / "configs.inc"
        inc.write_text(candidate.declarations())
        frozen = stats.load(HERE / "freeze.json")
        need(stats.fh(inc) == frozen["declarations"], "changed dispatch")
        target = out / "candidate.so"
        nvcc = bridge.locate()
        cmd = [str(nvcc), *frozen["compile_flags"], "-I", str(out),
               "-Xlinker", "-rpath", "-Xlinker", str(nvcc.parent.parent/"lib64"),
               str(HERE/"histogram.cu"), "-o", str(target)]
        log.update(command=cmd, declarations=stats.fh(inc))
        r, us = timed(lambda: subprocess.run(cmd, capture_output=True, text=True, timeout=remain()))
        log.update(code=r.returncode, stdout=r.stdout, stderr=r.stderr, compile_us=us)
        need(r.returncode == 0, "candidate compilation failed")
        log["candidate_so"] = stats.fh(target)
        return candidate.load(target), cub, log
    finally:
        save(out/"compile.json", log)


def slots_for(mode, count):
    if mode not in stats.MODES or count < 0:
        raise ValueError("invalid batch or mode")
    return [(j if mode == "resident" else j % (2 if mode == "double" else 1))
            for j in range(count)]


class Batch:
    """Prebind the same pinned CPU rows to three modes. All output rows are distinct."""
    def __init__(self, torch, libraries, cfg, host, streams):
        self.torch, self.host, self.streams = torch, host, streams
        self.count = len(host)
        self.lengths = [x.numel() for x in host]
        if not self.count:
            return
        need(len(streams) == 2 and len({v.cuda_stream for v in streams}) == 2 and
             all(v.cuda_stream and v.device == streams[0].device for v in streams), "two streams")
        need(all(x.is_pinned() and x.is_contiguous() and x.ndim == 1 and
                 x.dtype == torch.int32 and 0 < x.numel() <= 500_000_000 for x in host), "host input")
        bridge.disjoint(*host)
        self.device = streams[0].device
        self.actual_host = torch.empty((self.count, 256), dtype=torch.int32, pin_memory=True)
        self.host_rows = list(self.actual_host.unbind())
        bridge.disjoint(*host, *self.host_rows)
        self.gpu = {}
        self.output = {}
        self.bound = {}
        self.binding = {}
        cap = max(self.lengths)
        sm = torch.cuda.get_device_properties(self.device).multi_processor_count
        size = candidate.workspace_bytes(cfg, sm)
        need(size == 0 and cfg["id"] == 29, "expected fixed atomic implementation")
        self.work = []
        on_gpu = dict(device=self.device, dtype=torch.int32)
        self.reference = [torch.empty(n, **on_gpu) for n in self.lengths]
        for mode in stats.MODES:
            slots = slots_for(mode, self.count)
            buffers = [torch.empty(cap, **on_gpu) for _ in range(max(slots)+1)]
            self.gpu[mode] = [buffers[k][:n] for k,n in zip(slots,self.lengths)]
            self.output[mode] = [torch.empty(256, **on_gpu) for _ in host]
            bridge.disjoint(*buffers, *self.output[mode], *self.reference)
            self.bound[mode] = {"candidate": [], "cub": []}
            timing = self.binding[mode] = []
            for j, (x, out) in enumerate(zip(self.gpu[mode],self.output[mode])):
                stream = streams[j % 2 if mode == "double" else 0]
                with torch.cuda.stream(stream):
                    tmp = torch.empty(size, dtype=torch.uint8, device=self.device)
                    self.work.append(tmp)
                    c, a = timed(lambda: candidate.Bound(libraries[0], x, out, tmp, stream, cfg))
                    ref, b = timed(lambda: bridge.CubCall(libraries[1], torch, x, out, stream))
                    self.bound[mode]["candidate"].append(c)
                    self.bound[mode]["cub"].append(ref)
                    timing.append(dict(candidate_us=a, cub_us=b, candidate_bytes=size, cub_bytes=ref.size))
            bridge.disjoint(*(call.storage for call in self.bound[mode]["cub"]))
        self.events = [torch.cuda.Event(enable_timing=True) for _ in range(2)]
        for ev in self.events:
            ev.record(streams[0])
        torch.cuda.synchronize(self.device)

    def prepare(self):
        """Called after filling pinned rows. Streaming buffers are never preloaded."""
        if self.count:
            with self.torch.cuda.stream(self.streams[0]):
                for i, src in enumerate(self.host):
                    self.reference[i].copy_(src, non_blocking=True)
                    self.gpu["resident"][i].copy_(src, non_blocking=True)
            self.streams[0].synchronize()

    def window(self, mode, method):
        if not self.count:
            return []
        torch = self.torch
        resident = mode == "resident"
        copy_only = method == "copy"
        need(not copy_only or (not resident and min(self.lengths) >= 256), "invalid control")
        streams = self.streams[:2 if mode == "double" else 1]
        x, out = self.gpu[mode], self.output[mode]
        calls = None if copy_only else self.bound[mode][method]
        self.actual_host.fill_(-7)
        for j, dst in enumerate(out):
            with torch.cuda.stream(streams[j % len(streams)]):
                dst.fill_(-7)
                if not resident:
                    x[j].fill_(-1)
        for stream in streams:
            stream.synchronize()
        if resident:
            with torch.cuda.stream(streams[0]):
                self.events[0].record(streams[0])
                start = time.perf_counter_ns()
                for call in calls:
                    call()
                self.events[1].record(streams[0])
                streams[0].synchronize()
                ns = time.perf_counter_ns() - start
            ms = self.events[0].elapsed_time(self.events[1])
        else:
            start = time.perf_counter_ns()
            for j, src in enumerate(self.host):
                with torch.cuda.stream(streams[j % len(streams)]):
                    x[j].copy_(src, non_blocking=True)
                    if not copy_only:
                        calls[j]()
                    result = x[j][:256] if copy_only else out[j]
                    self.host_rows[j].copy_(result, non_blocking=True)
            for stream in streams:
                stream.synchronize()
            ns = time.perf_counter_ns() - start
            ms = None

        # Only the last occupant of each reused slot can be compared after a window.
        # Every returned row is checked separately, including the interleaved probes.
        last = {slot:j for j,slot in enumerate(slots_for(mode, self.count))}
        ok = all(torch.equal(x[j], self.reference[j]) for j in last.values())
        ids = [stream.cuda_stream for stream in streams]
        data = dict(wall_ns=ns, wall_us=ns/1000, batch_us=ns/1000/self.count, event_ms=ms,
                    event_us=None if ms is None else ms*1000, streams=ids, completed=list(ids),
                    input_ok=ok, checked_indices=list(last.values()), prefill=-7)
        if copy_only:
            data["copy_hash"] = [stats.digest(y.numpy().tobytes()) for y in self.host_rows]
        else:
            data["actual"] = [y.cpu().tolist() for y in out] if resident else self.actual_host.tolist()
        return data


def probes(torch, libs, cfg, streams):
    records = []
    for lengths in stats.probe_sizes():
        values = [torch.empty(n, dtype=torch.int32, pin_memory=True).fill_(17+39*i)
                  for i,n in enumerate(lengths)]
        test = Batch(torch, libs, cfg, values, streams)
        test.prepare()
        refs = [stats.reference(x.numpy())["bins"] for x in values]
        calls = []
        if not lengths:
            need(test.window("single", "cub") == [], "empty handling")
        else:
            for mode in stats.MODES:
                for method in stats.METHODS:
                    for j in range(2):
                        result = test.window(mode,method)
                        need(result["input_ok"] and result["actual"] == refs, "interleaved probe")
                        calls.append(dict(mode=mode, variant=method, repeat=j, **result))
        records.append(dict(lengths=lengths, reference=refs, calls=calls))
    return records


def group(batch, folder, env, cfg, counts, i, remain):
    seed, n = cfg["seeds"][i], cfg["n"]
    with (folder / f"group-{i:02}.jsonl").open("x", buffering=1) as f:
        def emit(kind, error=None, **row):
            obj = dict(type=kind, at_ns=time.time_ns(), env=env, seed=seed, index=i, n=n,
                       error=error, **row)
            print(json.dumps(obj, allow_nan=False, separators=(",", ":")), file=f)
        try:
            remain()
            state = machine.observe()
            machine.check(state, {"gpu":env["gpu"]}, n, env["device_hash"])
            refs, generation, staging, cpu = [], [], [], []
            generator = stats.inputs(cfg,counts,seed)
            for dst in batch.host:
                values, gen = timed(lambda: next(generator))
                _, copy = timed(lambda: dst.copy_(batch.torch.from_numpy(values)))
                ref, check = timed(lambda: stats.reference(dst.numpy()))
                need(stats.digest(memoryview(values).cast("B")) == ref["sha256"], "pinned staging")
                if cfg["name"] == "bgl_profile":
                    need(ref["bins"] == counts, "profile counts")
                generation.append(gen)
                staging.append(copy)
                cpu.append(check)
                refs.append(ref)
                del values
            generator.close()
            hashes = [r["sha256"] for r in refs]
            need(len(set(hashes)) == 4, "duplicate array")
            _, ready = timed(batch.prepare)
            emit("setup", refs=refs, generate_us=generation, pin_copy_us=staging, cpu_us=cpu,
                 reference_and_resident_h2d_us=ready, state=state, memory=machine.memory(batch.torch))
            for phase, rnd, pos, mode, slot, variant in stats.schedule(i):
                remain()
                row = dict(phase=phase, round=rnd, mode_position=pos, mode=mode, position=slot,
                           variant=variant, input_sha256=hashes)
                try:
                    row.update(batch.window(mode,variant))
                    need(row["input_ok"] and stats.valid_time(row["wall_us"]), "input/time")
                    if variant == "copy":
                        need(row["copy_hash"] == [x["sample_hash"] for x in refs], "copy verification")
                    else:
                        need(row["actual"] == [x["bins"] for x in refs], "incorrect output")
                except BaseException as exc:
                    emit("window",error=repr(exc),**row)
                    raise
                emit("window",**row)
            after = [stats.digest(memoryview(x.numpy()).cast("B")) for x in batch.host]
            need(after == hashes, "host input modified")
            state = machine.observe()
            emit("end", sha256_after=after, state=state, memory=machine.memory(batch.torch))
            machine.check(state, {"gpu":env["gpu"]}, 0, env["device_hash"])
        except BaseException as exc:
            emit("failure", error=repr(exc))
            raise
    print("completed", seed, flush=True)


def measure(args, folder, plan, counts, build, remain):
    cfg = next(c for c in plan["configs"] if c["name"] == args.distribution)
    wanted = {"gpu":"NVIDIA GeForce RTX 5090"}
    for i in range(3):
        remain()
        sample = machine.observe()
        save(folder/f"pre-{i}.json",sample)
        need(not sample["compute"], "other GPU job")
        machine.check(sample, wanted, cfg["n"], args.device_hash)
        need(sample["host"]["host_available"] > 32*cfg["n"]+2**30, "host margin")
        need(int(sample["gpu"]["memory.free"])*2**20 > 48*cfg["n"]+2**31, "device margin")
        if i < 2:
            time.sleep(5)
    compiled = compile_pair(folder,plan,remain)
    libs, log = compiled[:2], compiled[2]
    import numpy as np
    import torch
    need(torch.cuda.device_count()==1 and torch.cuda.get_device_name(0)==wanted["gpu"] and
         torch.cuda.get_device_capability(0)==(12,0), "RTX 5090 required")
    config = stats.load(HERE/"freeze.json")["config"]
    streams = [torch.cuda.Stream(device=0) for _ in range(2)]
    model = next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                 if x.startswith("model name"))
    env = dict(cpu=model, arch=os.uname().machine, sms=torch.cuda.get_device_properties(0).multi_processor_count,
               distribution=cfg["name"], gpu=wanted["gpu"], cc=[12,0], build=build,
               driver=sample["gpu"]["driver_version"], device_hash=sample["gpu"]["device_hash"],
               config=config, candidate=log["candidate_so"], cub=log["library_sha256"],
               streams=[v.cuda_stream for v in streams], numpy=np.__version__,
               torch=str(torch.__version__), cuda=torch.version.cuda, python=sys.version.split()[0])
    save(folder/"env.json",env)
    records, probe_us = timed(lambda: probes(torch,libs,config,streams))
    save(folder/"probes.json",records)
    torch.cuda.synchronize()
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    host, pin_us = timed(lambda: torch.empty((4,cfg["n"]),dtype=torch.int32,pin_memory=True))
    batch, bind_us = timed(lambda: Batch(torch,libs,config,list(host.unbind()),streams))
    save(folder/"preparation.json",dict(pin_allocate_us=pin_us, allocation_and_binding_us=bind_us,
         probe_us=probe_us, binding=batch.binding, pinned_requested_bytes=host.numel()*4+4096,
         gpu=machine.memory(torch), host=machine.host(), pid=os.getpid()))
    for i in range(len(cfg["seeds"])):
        group(batch,folder,env,cfg,counts,i,remain)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("distribution",nargs="?",choices=["verify","uniform","bgl_profile"],default="verify")
    cli.add_argument("--until", type=int, help="UTC Unix time, at least 120 s reserved for retrieval")
    cli.add_argument("--device-hash", help="optional pinned SHA-256 of the GPU UUID")
    args = cli.parse_args()
    plan, counts, build = stats.verify()
    print(json.dumps(build),flush=True)
    if args.distribution == "verify":
        return
    need(args.until, "provide a deadline")
    cutoff = time.monotonic()+args.until-time.time()-plan["reserve"]

    def remain():
        seconds = min(cutoff-time.monotonic(),args.until-time.time()-plan["reserve"])
        if seconds <= 1:
            raise TimeoutError("stop to retrieve")
        return seconds

    remain()
    target = Path("results").resolve()
    need(not target.is_relative_to(HERE), "keep results outside payload")
    target.mkdir()
    save(target/"start.json",dict(at_ns=time.time_ns(), distribution=args.distribution,until=args.until))
    status = {"exit":1}
    try:
        measure(args,target,plan,counts,build,remain)
        status["exit"] = 0
    except BaseException:
        status["error"] = traceback.format_exc()
        raise
    finally:
        save(target/"exit.json", dict(status,at_ns=time.time_ns()))


if __name__ == "__main__":
    main()
