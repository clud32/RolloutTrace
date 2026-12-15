"""Frozen inputs and CPU-only reconstruction of the measurement ledger."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


HERE = Path(__file__).resolve().parent
PLAN_HASH = "c14e11bbc246bbbeebe37c425b49b0b4172b811b6aa134eeeca7925fac5ebd1a"
CANDIDATE = "2e606308e28380485edd69bcf292b585650e0575ae9b811212c3845473f701f7"
EDGES = (1, 256, 4095, 4096, 4097, 128 * 4096 + 1)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def plan():
    path = HERE / "010-B-plan.json"
    if not path.exists():
        path = HERE.parents[3] / "scratch/card-010/010-B-plan.json"
    raw = path.read_bytes()
    require(digest(raw) == PLAN_HASH, "wrong plan")
    return json.loads(raw)


def generate(n, dist, seed):
    import numpy as np
    rng = np.random.Generator(np.random.PCG64(seed))
    if dist == "uniform":
        return rng.integers(0, 256, size=n, dtype=np.int32)
    if dist == "edge":
        return np.arange(n, dtype=np.int32) % 256 if n > 1 else np.array([255], np.int32)
    values = np.zeros(n, np.int32)
    if dist == "hot90":
        zeros = 9 * n // 10
        values[zeros:] = rng.integers(1, 256, size=n - zeros, dtype=np.int32)
        rng.shuffle(values)
    else:
        require(dist == "all_zero", "unknown input")
    return values


def reference(values):
    import numpy as np
    require(values.flags.c_contiguous and values.dtype == np.int32 and values.ndim == 1,
            "expected flat contiguous int32")
    counts = np.zeros(256, dtype=np.int64)
    for pos in range(0, len(values), 1 << 20):
        counts += np.bincount(values[pos:pos + (1 << 20)], minlength=256)
    return digest(memoryview(values).cast("B")), counts.tolist()


def cases(p, group):
    if group == -1:
        return [(n, "edge", 1015) for n in EDGES]
    spec = p["order"][group]
    return [(spec["N"], spec["distribution"], seed) for seed in p["seed_order"]]


def schedule(p, index, variants, edge=False):
    phases = [("edge", 2)] if edge else [
        ("first", 1), ("warmup", p["warmup_per_variant_per_seed"]),
        ("measured", p["measured_rounds_per_seed"])]
    for phase, count in phases:
        for r in range(count):
            k = (5 * index + r) % len(variants)
            for pos, name in enumerate(variants[k:] + variants[:k]):
                yield phase, r, pos, name


def good(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def hash_ok(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def check_identity(env, p, partial=False, fixture=False):
    require(env["kind"] == ("fixture" if fixture else "device"), "not a device measurement")
    require(env["gpu"] == p["gpu"] and env["cc"] == [12, 0], "wrong GPU")
    require(env["candidate"] == CANDIDATE and env["plan"] == PLAN_HASH, "changed candidate/plan")
    for key in ("device_hash", "payload_hash"):
        require(hash_ok(env[key]), key)
    for key in ("torch", "cuda", "triton", "driver", "numpy", "commit", "run_id"):
        require(isinstance(env[key], str) and env[key], "missing " + key)
    if partial:
        require(env["cub"] is None and env.get("cub_error"), "missing reason for partial run")
        return ["triton", "torch"]
    require(isinstance(env["cub"], dict), "CUB required")
    lib = env["cub"]
    require(hash_ok(lib["header_sha256"]) and hash_ok(lib["library_sha256"]) and
            good(lib["toolkit_version"]) and good(lib["cub_version"]), "invalid CUB evidence")
    return p["variants"]


def aggregate(rows, p, n, dist, variants):
    result = {}
    for name in variants:
        part = [row for row in rows if row["variant"] == name]
        require(len(part) == 15, "expected 15 steady samples")
        if len(variants) == 3:
            require(Counter(x["position"] for x in part) == {0: 5, 1: 5, 2: 5}, "unbalanced order")
        stats = {}
        for field in ("wall_us", "event_us"):
            vals = [x[field] for x in part]
            stats[field] = dict(median=median(vals), min=min(vals), max=max(vals),
                                per_seed={str(s): median(x[field] for x in part if x["seed"] == s)
                                          for s in p["seed_order"]})
        stats["input_GB_s"] = 4 * n / (1000 * stats["wall_us"]["median"])
        result[name] = stats
    answer = dict(N=n, distribution=dist, measurements=len(rows), variants=result,
                  independent_inputs=1 if dist == "all_zero" else 3)
    if "cub" in variants:
        c = result["cub"]["wall_us"]
        t = result["triton"]["wall_us"]
        signs = ["faster" if v < c["per_seed"][s] else "slower" if v > c["per_seed"][s]
                 else "tie" for s, v in t["per_seed"].items()]
        answer.update(cub_over_triton=c["median"] / t["median"],
                      improvement=1 - t["median"] / c["median"],
                      triton_by_seed=signs, mixed_direction=len(set(signs)) > 1)
    return answer


def validate(records, group, env, p, *, partial=False, fixture=False, references=None):
    """Consume the exact expected sequence, including setup, warmups and first calls."""
    require(-1 <= group < len(p["order"]) and (not partial or group <= 0), "invalid group")
    variants = check_identity(env, p, partial, fixture)
    iterator = iter(records)
    measured = []
    stream = None

    def take(kind):
        r = next(iterator, None)
        require(isinstance(r, dict) and r.get("type") == kind, f"missing/out of order {kind}")
        require(r["group"] == group and r["env"] == env and not r["error"], "mixed identity/error")
        if not fixture:
            require(good(r["at_ns"]) and good(r["resources"]["free_bytes"]), "resource/time evidence")
            if kind in ("start", "end"):
                observed = r["observation"]["gpu"]
                require(observed["device_hash"] == env["device_hash"] and
                        observed["driver_version"] == env["driver"] and observed["name"] == env["gpu"],
                        "hardware observation mismatch")
        return r

    first = take("start")
    require(good(first["resources"]["free_bytes"]), "missing free memory")
    for i, (n, dist, seed) in enumerate(cases(p, group)):
        sha, bins = references[i] if references is not None else reference(generate(n, dist, seed))
        require(sum(bins) == n, "bad reference")
        setup = take("setup")
        require((setup["n"], setup["distribution"], setup["seed"], setup["sha256"]) ==
                (n, dist, seed, sha) and setup["reference"] == bins, "bad input/ref")
        stream = stream or setup["stream"]
        require(good(stream) and setup["stream"] == stream, "default or changed stream")
        if not partial:
            require(0 <= setup["workspace_bytes"] <= setup["allocated_bytes"]
                    and setup["allocated_bytes"] > 0, "CUB workspace")
        for phase, rnd, pos, variant in schedule(p, i, variants, group == -1):
            row = take("call")
            require((row["phase"], row["round"], row["position"], row["variant"]) ==
                    (phase, rnd, pos, variant), "duplicate, missing or reordered call")
            require((row["n"], row["distribution"], row["seed"], row["sha256"], row["stream"]) ==
                    (n, dist, seed, sha, stream), "sample pairing mismatch")
            require(row["input_equal"] is True and row["prefill"] == -7 and
                    row["bins"] == bins and row["total"] == n and
                    all(type(x) is int for x in row["bins"]), "invalid input or output")
            require(all(good(row[k]) for k in ("wall_us", "event_us", "event_ms")) and
                    row["event_us"] == 1000 * row["event_ms"], "invalid timing")
            if phase == "measured":
                measured.append(row)
    end = take("end")
    require(good(end["resources"]["free_bytes"]) and good(end["resources"]["peak_bytes"]),
            "missing resource record")
    require(next(iterator, None) is None, "extra records")
    if group == -1:
        return {"edge_sizes": list(EDGES), "calls": len(EDGES) * 2 * len(variants)}
    return aggregate(measured, p, n, dist, variants)


def read_checked(folder, group, env, p, partial=False):
    stem = "edges" if group < 0 else f"cell-{group:02}"
    path = folder / (stem + ".jsonl")
    raw = path.read_bytes()
    require(digest(raw) == path.with_suffix(".sha256").read_text().strip(), "ledger hash")
    return validate((json.loads(line) for line in raw.splitlines()), group, env, p, partial=partial)


def audit(folder, scope, payload=HERE):
    p = plan()
    env = json.loads((folder / "environment.json").read_bytes())
    partial = scope == "partial"
    check_identity(env, p, partial)
    identity = verify_payload(payload)
    require(all(env[k] == identity[k] for k in ("commit", "run_id", "payload_hash")), "wrong build")
    build = json.loads((folder / "build.json").read_bytes())
    if not partial:
        require(build["build"]["code"] == 0 and all(build[k] == v for k, v in env["cub"].items()),
                "CUB build mismatch")
    else:
        require(build["error"] == env["cub_error"], "CUB failure mismatch")
    edges = read_checked(folder, -1, env, p, partial)
    count = len(p["order"]) if scope == "full" else 1
    data = [read_checked(folder, group, env, p, partial) for group in range(count)]
    if scope == "full":
        require({f.name for f in folder.glob("cell-*.jsonl")} ==
                {f"cell-{i:02}.jsonl" for i in range(count)}, "unexpected group")
    for stage in (["first", "extend"] if scope == "full" else ["first"]):
        start = json.loads((folder / f"{stage}-start.json").read_bytes())
        require(start["build"] == identity and start["stage"] == stage, "launch identity")
        for i in range(3):
            sample = json.loads((folder / f"{stage}-pre-{i}.json").read_bytes())
            require(sample["gpu"]["device_hash"] == env["device_hash"] and not sample["compute"],
                    "preflight device or compute load")
        status = json.loads((folder / f"{stage}-exit.json").read_bytes())
        require(status["exit"] == (2 if partial else 0) and "error" not in status, "stage failure")
        if stage == "extend":
            require(json.loads((folder / "extend-environment.json").read_bytes()) == env,
                    "extension environment changed")
    return dict(scope=scope, env=env, edges=edges, cells=data,
                measured=sum(x["measurements"] for x in data))


FILES = {"010-B-plan.json", "submission.py", "cub.cu", "bridge.py", "run.py",
         "summary.py", "machine.py", "BUILD.json"}


def verify_payload(folder=HERE):
    require({p.name for p in folder.iterdir()} == FILES | {"SHA256SUMS"}, "wrong payload set")
    require(all(x.is_file() and not x.is_symlink() for x in folder.iterdir()), "unsafe member")
    raw = (folder / "SHA256SUMS").read_bytes()
    entries = raw.decode("ascii").splitlines()
    hashes = {name: digest((folder / name).read_bytes()) for name in FILES}
    require(entries == [f"{hashes[k]}  {k}" for k in sorted(FILES)], "payload mismatch")
    ident = json.loads((folder / "BUILD.json").read_bytes())
    require(hashes["010-B-plan.json"] == PLAN_HASH and hashes["submission.py"] == CANDIDATE,
            "changed plan or candidate")
    require(ident["base"] == plan()["base"] and len(ident["commit"]) == 40, "wrong build")
    return dict(ident, payload_hash=digest(raw))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("results", type=Path)
    cli.add_argument("--scope", choices=["first", "partial", "full"], default="first")
    cli.add_argument("--payload", type=Path, default=HERE)
    args = cli.parse_args()
    print(json.dumps(audit(args.results, args.scope, args.payload), indent=2, allow_nan=False))
