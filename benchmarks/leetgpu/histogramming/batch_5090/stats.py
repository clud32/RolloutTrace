"""Independent window/seed statistics. No CUDA imports. --inputs regenerates arrays."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PLAN_HASH = "16e527905297497683bfa7e9905539da5132a9dfb681fdf828e5572609fca075"
MODES = ["resident", "single", "double"]
METHODS = ["candidate", "cub"]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


def fh(path):
    return digest(path.read_bytes())


def spec():
    path = HERE / "010-D-plan.json"
    need(fh(path) == PLAN_HASH, "wrong plan")
    plan = load(path)
    path = HERE / "010-D-bgl-profile.json"
    need(fh(path) == plan["profile_sha256"], "profile identity")
    counts = load(path)["counts"]
    need(len(counts) == 256 and sum(counts) == 4747963 and
         sum(x > 0 for x in counts) == 151, "profile")
    return plan, counts


def verify():
    files = {"010-D-plan.json", "010-D-bgl-profile.json", "BUILD.json", "batch.py", "stats.py",
             "candidate.py", "histogram.cu", "bridge.py", "cub.cu", "machine.py", "summary.py",
             "freeze.json"}
    need({x.name for x in HERE.iterdir()} == files | {"SHA256SUMS"}, "unexpected file set")
    need(all(x.is_file() and not x.is_symlink() for x in HERE.iterdir()), "unsafe entry")
    lines = (HERE / "SHA256SUMS").read_text().splitlines()
    need(lines == [f"{fh(HERE / k)}  {k}" for k in sorted(files)], "payload integrity")
    plan, counts = spec()
    for rel, h in plan["frozen"].items():
        need(fh(HERE / Path(rel).name) == h, "configuration or reference changed")
    frozen = load(HERE / "freeze.json")
    for name in ("machine.py", "summary.py"):
        need(fh(HERE / name) == frozen["sources"][name], "measurement helper changed")
    build = load(HERE / "BUILD.json")
    need(build["base"] == plan["base"] and build["plan"] == PLAN_HASH, "build mismatch")
    return plan, counts, dict(build, payload=fh(HERE / "SHA256SUMS"))


def inputs(config, counts, seed):
    import numpy as np
    rng = np.random.Generator(np.random.PCG64(seed))
    n = config["n"]
    for _ in range(4):
        if config["name"] == "uniform":
            yield rng.integers(0, 256, size=n, dtype=np.int32)
        else:
            need(config["name"] == "bgl_profile" and sum(counts) == n, "bad distribution")
            x = np.repeat(np.arange(256, dtype=np.int32), counts)
            rng.shuffle(x)
            yield x


def reference(values):
    import numpy as np
    need(values.dtype == np.int32 and values.flags.c_contiguous and values.ndim == 1, "input type")
    result = np.zeros(256, dtype=np.int64)
    for offset in range(0, len(values), 1 << 20):
        result += np.bincount(values[offset:offset+(1 << 20)], minlength=256)
    return dict(sha256=digest(memoryview(values).cast("B")), bins=result.tolist(),
                sample_hash=digest(values[:256].tobytes()))


def schedule(i):
    for phase, count in [("cold", 1), ("warmup", 2), ("measured", 3)]:
        for rnd in range(count):
            for pos in range(3):
                mode = (i + rnd + pos) % 3
                for slot in range(2):
                    yield phase, rnd, pos, MODES[mode], slot, METHODS[(i+rnd+mode+slot) % 2]
    for rnd in range(3):
        for pos in range(2):
            yield "copy", rnd, pos, ("single", "double")[(i+rnd+pos) % 2], 0, "copy"


def compare(a, b):
    need(len(a) == len(b) == 12, "require twelve seeds")
    reductions = [1-x/y for x,y in zip(a,b)]
    wins = sum(x < y for x,y in zip(a,b))
    return dict(median_paired_reduction=median(reductions), wins=wins,
                per_seed_reduction=reductions, consistent=wins >= 10 and median(reductions) > 0)


def valid_time(t):
    return type(t) in (float, int) and math.isfinite(t) and t > 0


def validate(rows, env, cfg, counts, i, regenerate=False):
    seed = cfg["seeds"][i]
    n = cfg["n"]
    seq = iter(rows)

    def take(kind):
        r = next(seq, None)
        need(r is not None and r.get("type") == kind and r.get("error") is None, "broken ledger")
        need(r["env"] == env and r["seed"] == seed and r["n"] == n and r["index"] == i,
             "wrong build, input or device")
        return r

    setup = take("setup")
    refs = setup["refs"]
    hashes = [x["sha256"] for x in refs]
    need(len(hashes) == len(set(hashes)) == 4, "need four distinct arrays")
    for key in ("generate_us", "pin_copy_us", "cpu_us"):
        need(len(setup[key]) == 4 and all(map(valid_time, setup[key])), "setup timing")
    for item in refs:
        bins = item["bins"]
        need(len(bins) == 256 and all(type(v) is int and v >= 0 for v in bins) and
             sum(bins) == n, "bad counts")
        if cfg["name"] == "bgl_profile":
            need(bins == counts, "profile shifted")
    if regenerate:
        need([reference(v) for v in inputs(cfg, counts, seed)] == refs, "regeneration failed")
    steady = {m: {v: [] for v in METHODS} for m in MODES}
    events = {v: [] for v in METHODS}
    copies = {"single": [], "double": []}
    for key in schedule(i):
        phase, rnd, pos, mode, slot, variant = key
        r = take("window")
        need(tuple(r[f] for f in ("phase","round","mode_position","mode","position","variant")) == key,
             "missing, duplicate or out-of-order window")
        need(r["input_sha256"] == hashes and r["input_ok"] is True and r["prefill"] == -7,
             "incorrect input or prefill")
        cores = r["streams"]
        need(cores == env["streams"][:(2 if mode == "double" else 1)] and
             r["completed"] == cores, "unconfirmed stream completion")
        indices = {"resident": [0,1,2,3], "single": [3], "double": [2,3]}
        need(r["checked_indices"] == indices[mode], "input slot mismatch")
        w = r["wall_us"]
        need(valid_time(w) and r["batch_us"] == w/4 and r["wall_ns"]/1000 == w, "wall units")
        if mode == "resident":
            need(valid_time(r["event_us"]) and r["event_us"] == r["event_ms"]*1000, "event units")
        else:
            need(r["event_us"] is None and r["event_ms"] is None, "do not add individual stream timings")
        if phase == "copy":
            need(r["copy_hash"] == [x["sample_hash"] for x in refs], "transfer control")
            copies[mode].append(w/4)
        else:
            need(r["actual"] == [x["bins"] for x in refs] and
                 all(type(v) is int for row in r["actual"] for v in row), "wrong batch output")
            if phase == "measured":
                steady[mode][variant].append(w/4)
                if mode == "resident":
                    events[variant].append(r["event_us"]/4)
    end = take("end")
    need(next(seq, None) is None and end["sha256_after"] == hashes, "extra data or input changed")
    for r in (setup,end):
        need(r["state"]["gpu"]["device_hash"] == env["device_hash"] and
             valid_time(r["memory"]["free_bytes"]), "resource evidence")
    return dict(seed=seed, hashes=hashes, raw=steady, events=events, copies=copies)


def aggregate(groups, cfg):
    need([r["seed"] for r in groups] == cfg["seeds"] and len(groups) == 12, "seed count or order")
    need(len(set(h for g in groups for h in g["hashes"])) == 48, "repeated input")
    stats = {}
    for mode in MODES:
        by = {}
        for v in METHODS:
            triples = [r["raw"][mode][v] for r in groups]
            need(all(len(t) == 3 for t in triples), "three pairs per seed")
            seeds = [median(t) for t in triples]
            us = median(seeds)
            by[v] = dict(us=us, seed_us=seeds, min_seed_us=min(seeds), max_seed_us=max(seeds),
                         window_us=us*4, Gelem_s=cfg["n"]/(us*1000), batches_s=1e6/us)
            if mode == "resident":
                by[v]["event_us"] = median(median(r["events"][v]) for r in groups)
        by["comparison"] = compare(by["candidate"]["seed_us"], by["cub"]["seed_us"])
        if mode != "resident":
            by["no_compute_us"] = median(median(r["copies"][mode]) for r in groups)
        stats[mode] = by
    changes = {k: compare(stats["double"][k]["seed_us"],stats["single"][k]["seed_us"])
               for k in METHODS}
    return dict(name=cfg["name"], n=cfg["n"], measured=216, outputs=864, modes=stats,
                double_vs_single=changes, control_windows=72)


def audit(folder, name, rebuild=False):
    plan, counts, build = verify()
    cfg = next(v for v in plan["configs"] if v["name"] == name)
    env, log = load(folder/"env.json"), load(folder/"compile.json")
    launch, end = load(folder/"start.json"), load(folder/"exit.json")
    need(launch["distribution"] == env["distribution"] == name and end["exit"] == 0 and
         launch["at_ns"] < end["at_ns"] < (launch["until"]-plan["reserve"])*10**9, "stage not finished")
    need(env["build"] == build and env["config"] == load(HERE/"freeze.json")["config"] and
         env["config"]["id"] == 29 and env["gpu"] == "NVIDIA GeForce RTX 5090" and
         env["cc"] == [12, 0] and len(set(env["streams"])) == 2 and all(env["streams"]),
         "wrong build or streams")
    need(fh(folder/"candidate.so") == env["candidate"] == log["candidate_so"] and
         fh(folder/"histogram.so") == env["cub"] == log["library_sha256"] and
         log["header_sha256"] == plan["cub_header"] and
         log["build"]["code"] == log["code"] == 0, "compile mismatch")
    frozen = load(HERE/"freeze.json")
    need(fh(folder/"configs.inc") == log["declarations"] == frozen["declarations"] and
         log["command"][1:7] == log["build"]["command"][1:7] == frozen["compile_flags"] and
         log["toolkit_version"] // 1000 == 13, "compiler settings")
    prep = load(folder/"preparation.json")
    need(prep["pinned_requested_bytes"] == 16*cfg["n"]+4096 and
         valid_time(prep["pin_allocate_us"]) and valid_time(prep["allocation_and_binding_us"]),
         "allocation")
    for mode in MODES:
        bindings = prep["binding"][mode]
        need(len(bindings) == 4 and all(b["candidate_bytes"] == 0 and b["cub_bytes"] > 0
             and valid_time(b["candidate_us"]) and valid_time(b["cub_us"]) for b in bindings),
             "workspace and binding")
    probes = load(folder/"probes.json")
    need([p["lengths"] for p in probes] == probe_sizes(), "probe sizes")
    for probe in probes:
        expected = probe["reference"]
        need(len(expected) == len(probe["lengths"]) and
             len(set(map(tuple, expected))) == len(expected), "interleaved reference")
        need(expected == [[n if k == 17+39*j else 0 for k in range(256)]
                          for j,n in enumerate(probe["lengths"])], "probe bins")
        need(len(probe["calls"]) == (12 if expected else 0), "probe count")
        if expected:
            need([(r["mode"],r["variant"],r["repeat"]) for r in probe["calls"]] ==
                 [(m,v,j) for m in MODES for v in METHODS for j in range(2)], "probe order")
        for r in probe["calls"]:
            need(r["actual"] == expected and r["input_ok"] and
                 r["streams"] == r["completed"] == env["streams"][:2 if r["mode"]=="double" else 1],
                 "probe results")
    samples = [load(folder/f"pre-{i}.json") for i in range(3)]
    need(all(v["gpu"]["device_hash"] == env["device_hash"] and not v["compute"] for v in samples)
         and all(b["time_ns"]-a["time_ns"] >= 5_000_000_000 for a,b in zip(samples,samples[1:])),
         "preflight")
    need({p.name for p in folder.glob("*.jsonl")} == {f"group-{i:02}.jsonl" for i in range(12)},
         "group set mismatch")
    groups = []
    for i in range(12):
        with (folder/f"group-{i:02}.jsonl").open() as f:
            groups.append(validate((json.loads(row) for row in f),env,cfg,counts,i,rebuild))
    result = aggregate(groups,cfg)
    result.update(env=env, inputs_regenerated=rebuild)
    return result


def probe_sizes():
    return [[], [4097], [4097]*3, [4097]*4+[31]]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("name", choices=["uniform", "bgl_profile"])
    cli.add_argument("--inputs", action="store_true")
    args = cli.parse_args()
    print(json.dumps(audit(args.folder, args.name, args.inputs), indent=2, allow_nan=False))
