"""Verify and summarize one C stage on the CPU. Use --inputs to regenerate input arrays."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate
import bridge
import experiment
import summary as s
from summary import require

read = experiment.read


def metrics(rounds):
    result = {}
    for method in ("candidate", "cub", "triton"):
        samples = [r[method] for r in rounds]
        require(len(samples) == 15 and Counter(x["position"] for x in samples) == {0:5, 1:5, 2:5},
                "rotation imbalance")
        stats = {}
        for key in ("wall_us", "event_us"):
            values = [x[key] for x in samples]
            stats[key] = dict(median=median(values), min=min(values), max=max(values),
                              seeds=[median(values[i:i+5]) for i in range(0, 15, 5)])
        result[method] = stats
    comparisons = {}
    for key in ("wall_us", "event_us"):
        x, c = result["candidate"][key], result["cub"][key]
        ratios = [v / u for u, v in zip(x["seeds"], c["seeds"])]
        comparisons[key] = dict(speedup=c["median"]/x["median"],
                                reduction=1-x["median"]/c["median"],
                                paired_wins=sum(r["candidate"][key] < r["cub"][key] for r in rounds),
                                seed_ratios=ratios,
                                leads=x["median"] < c["median"] and all(r > 1 for r in ratios))
    return dict(methods=result, comparison=comparisons,
                leads=all(v["leads"] for v in comparisons.values()))


def consume(rows, env, index, specs, cfg, rebuild=False):
    it = iter(rows)

    def take(kind):
        r = next(it, None)
        require(r and r["type"] == kind and r["error"] is None, "missing or failed row")
        require(r["env"] == env and r["index"] == index, "mixed identity")
        if kind in ("start", "end"):
            g = r["observation"]["gpu"]
            require(g["name"] == env["gpu"] and g["device_hash"] == env["device_hash"] and
                    g["driver_version"] == env["driver"] and s.good(r["memory"]["free_bytes"]),
                    "device or resource mismatch")
        else:
            require(r["stream"] == env["stream"] != 0 and s.good(r["resources"]["free_bytes"]),
                    "stream or memory")
        return r

    start = take("start")
    rounds, seen = [], set()
    edge = index == -1
    order = ["candidate"] if edge else ["candidate", "cub", "triton"]
    if env["stage"] == "repeat":
        order.reverse()
    for i, (n, dist, seed, shift, values) in enumerate(specs):
        setup = take("setup")
        sha = setup["sha256"]
        ref = setup["reference"]
        require(s.hash_ok(sha) and len(ref) == 256 and all(type(v) is int and v >= 0 for v in ref),
                "bad reference")
        require((setup["n"], setup["distribution"], setup["seed"], setup.get("shift", 0)) ==
                (n, dist, seed, shift), "case mismatch")
        require(setup["workspace_bytes"] == candidate.workspace_bytes(cfg, env["sms"]),
                "workspace mismatch")
        seen.add(sha)
        if edge:
            require(sha == s.digest(values.tobytes()), "bad edge hash")
            counts = Counter(int(v) for v in values if 0 <= v < 256)
            require(ref == [counts[j] for j in range(256)], "bad edge reference")
        else:
            require(sum(ref) == n and s.good(setup["cub_workspace_bytes"]), "wrong sum/workspace")
            if dist != "uniform":
                require(ref[0] == (n if dist == "all_zero" else 9*n//10), "incorrect distribution")
            if rebuild:
                require(s.reference(s.generate(n, dist, seed)) == (sha, ref), "PCG64 input mismatch")
        phases = [("edge", 2)] if edge else [("first", 1), ("warmup", 2), ("measured", 5)]
        for phase, count in phases:
            for rnd in range(count):
                offset = (5*i + rnd) % len(order)
                trio = {}
                for pos, method in enumerate(order[offset:] + order[:offset]):
                    r = take("call")
                    require((r["seed"], r["n"], r["distribution"], r["sha256"], r.get("shift", 0))
                            == (seed, n, dist, sha, shift), "input mismatch")
                    require((r["phase"], r["round"], r["position"], r["variant"]) ==
                            (phase, rnd, pos, method), "missing, duplicate or reordered call")
                    require(r["config"] == (cfg["id"] if method == "candidate" else None), "config")
                    require(r["input_equal"] is True and r["prefill"] == -7 and r["bins"] == ref and
                            all(type(v) is int for v in r["bins"]) and r["total"] == sum(ref),
                            "incorrect result")
                    require(all(s.good(r[f]) for f in ("wall_us", "event_us", "event_ms")) and
                            r["event_us"] == 1000*r["event_ms"], "bad timing")
                    trio[method] = r
                if phase == "measured":
                    rounds.append(trio)
    end = take("end")
    require(next(it, None) is None, "extra rows")
    if edge:
        return {"passed": len(specs)*2}
    require(len(seen) == (1 if dist == "all_zero" else 3), "independence")
    return dict(index=index, n=n, distribution=dist, independent_inputs=len(seen),
                memory_before=start["memory"], memory_after=end["memory"], **metrics(rounds))


def audit(folder, stage, rebuild):
    import numpy as np
    build, cp, bp = experiment.check_payload()
    freeze = read(HERE / "freeze.json")
    cfg = freeze["config"]
    env = read(folder / "env.json")
    log = read(folder / "compile.json")
    launch = read(folder / "start.json")
    end = read(folder / "exit.json")
    require(end["exit"] == 0 and launch["stage"] == stage and launch["until"] <= cp["max_epoch"]
            and launch["at_ns"] < end["ended_ns"] < launch["until"]*10**9, "exit or deadline")
    require(build["mode"] == "fixed" and all(env[k] == v for k,v in build.items()) and
            env["stage"] == stage and env["gpu"] == bp["gpu"] and env["cc"] == [12,0] and
            env["payload"] == bridge.digest(HERE / "SHA256SUMS"), "mixed build")
    require(all(bridge.digest(HERE / n) == h for n,h in freeze["sources"].items()), "freeze")
    require(env["configs"] == bridge.digest(folder / "configs.json") and
            read(folder / "configs.json") == [cfg] and cfg in candidate.configs(), "selection")
    require(env["candidate_so"] == bridge.digest(folder / "candidate.so") == log["candidate_so"]
            and env["cub_so"] == bridge.digest(folder / "histogram.so") == log["library_sha256"]
            and env["cub_header"] == cp["cub_header"] == log["header_sha256"]
            and env["cub_version"] == log["cub_version"] and log["code"] == log["build"]["code"] == 0
            and log["declarations"] == freeze["declarations"] == bridge.digest(folder / "configs.inc")
            and log["command"][1:7] == freeze["compile_flags"], "build evidence")
    seeds = (cp["validation"]["primary_repeat"] if stage == "repeat" else cp["validation"])["seeds"]
    require(env["seeds"] == seeds and not set(seeds).intersection(freeze["seeds"]), "seeds")
    samples = [read(folder / f"pre-{i}.json") for i in range(3)]
    require(all(r["gpu"]["device_hash"] == env["device_hash"] and not r["compute"] for r in samples)
            and all(b["time_ns"] - a["time_ns"] >= 5*10**9 for a,b in zip(samples, samples[1:])),
            "preflight")
    order = list(range(1, 15)) if stage == "extend" else [0]
    require({x.name for x in folder.glob("*.jsonl")} ==
            {"edges.jsonl"} | {f"cell-{i:02}.jsonl" for i in order}, "wrong cell set")

    def ledger(name):
        with (folder / (name + ".jsonl")).open() as f:
            for line in f:
                yield json.loads(line)

    specs = [(len(v), k, None, shift, v) for v, shift, k in experiment.edge_inputs(np)]
    edges = consume(ledger("edges"), env, -1, specs, cfg)
    cells = []
    for index in order:
        o = bp["order"][index]
        specs = [(o["N"], o["distribution"], seed, 0, None) for seed in seeds]
        cells.append(consume(ledger(f"cell-{index:02}"), env, index, specs, cfg, rebuild))
    return dict(env=env, edges=edges, stage=stage, inputs_regenerated=rebuild,
                measured=45*len(cells), cells=cells)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("stage", choices=["first", "repeat", "extend"])
    cli.add_argument("--inputs", action="store_true")
    args = cli.parse_args()
    print(json.dumps(audit(args.folder, args.stage, args.inputs), allow_nan=False, indent=2))
