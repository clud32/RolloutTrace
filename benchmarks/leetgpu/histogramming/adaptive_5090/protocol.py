"""Shared rules. Imports stay CPU-only until an explicit driver stage."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if not (HERE/"BUILD.json").exists():
    sys.path.extend(str(HERE.parent / name) for name in ("cuda_5090", "bench_5090"))
import adaptive
import experiment as c
import summary as s
from bridge import digest as fh
from experiment import read
from summary import require

PLAN = "f6571382e8b316d71888515e21989ad6287e4874f8e406b05e46f7bbab91c459"
STAGES = ("dev", "first", "repeat", "main", "extend")
GPU = "NVIDIA GeForce RTX 5090"
# GPU machine instruction lines from the 010-C cuobjdump --dump-sass check.
SASS = {"candidate.so":"08c0114fe1059b6570e2b7e478aaddc1838ff6e87c1ae7040e78a1766d532aa5",
        "histogram.so":"1f0bc8bf9797fd946077d828ed16d23c795f01a012f8b6ef1c40283be70a1c3d"}


def plan():
    path = HERE/"010-E-plan.json"
    require(fh(path)==PLAN, "plan identity")
    return read(path)


def verify():
    p = plan()
    b = read(HERE/"BUILD.json")
    require(b["mode"] in ("dev","fixed") and b["base"] == p["base"] and
            b["plan"] == PLAN and len(b["commit"])==40, "build identity")
    manifest = HERE/"SHA256SUMS"
    names = {"adaptive.py","protocol.py","score.py","driver.py","010-E-plan.json",
             "freeze.json","histogram.cu","candidate.py","experiment.py","bridge.py","cub.cu",
             "summary.py","run.py","machine.py","BUILD.json"}
    if b["mode"] == "fixed":
        names.add("selection.json")
    require({x.name for x in HERE.iterdir()} == names | {"SHA256SUMS"} and
            all(x.is_file() and not x.is_symlink() for x in HERE.iterdir()), "package files")
    hashed = {k: fh(HERE/k) for k in sorted(names)}
    require(manifest.read_text().splitlines() == [f"{h}  {k}" for k,h in hashed.items()],
            "digest mismatch")
    for k,h in p["frozen"].items():
        require(hashed[Path(k).name] == h, "frozen inputs")
    cfg = read(HERE/"freeze.json")
    for k,h in cfg["sources"].items():
        if k in names:
            require(hashed[k]==h,"original program")
    require(adaptive.CONFIG==cfg["config"], "preserve 29")
    sources = {k:h for k,h in hashed.items() if k not in ("BUILD.json","selection.json")}
    k = None
    if b["mode"] == "fixed":
        choice = read(HERE/"selection.json")
        k = choice["k"]
        require(k in p["tune"]["k"] and choice["sources"] == sources and
                choice["ranking"][0]["k"]==k, "invalid selection")
    return dict(b, payload=fh(manifest), k=k), p, sources


def design(p, stage):
    require(stage in STAGES, "unknown stage")
    if stage=="dev":
        t = p["tune"]
        cells = [(n,dist) for n in t["N"] for dist in t["distributions"]]
        return cells, t["seeds"], ["fixed29", "k1", "k2", "k4"], 8
    t = p["extend" if stage in ("main","extend") else stage]
    sizes = t["N"] if type(t["N"]) is list else [t["N"]]
    cells = [(n,dist) for n in sizes for dist in t["dist"]]
    if stage == "main":
        cells = cells[:1]
    if stage == "extend":
        cells = cells[1:]
    return cells, t["seeds"], t["order"], t["rounds"]


def parameters(order, k):
    values = {"fixed29":None, "k1":1, "k2":2, "k4":4, "adaptive":k}
    return {key:values[key] for key in order if key!="cub"}


def schedule(order, seed_index, rounds, edge):
    phases = [("edge",2)] if edge else [("first",1), ("warmup",2), ("measured",rounds)]
    for phase,count in phases:
        for rnd in range(count):
            shift = (seed_index*rounds+rnd) % len(order)
            for position, key in enumerate(order[shift:]+order[:shift]):
                yield phase,rnd,position,key


def edges():
    import numpy as np
    yield from c.edge_inputs(np)
    for n in (2047,2048,2049):
        yield s.generate(n,"edge",1015), 0, "tile"
    yield s.generate(524289,"all_zero",1015), 0, "all_zero"
    yield s.generate(1_000_001,"edge",1015), 1, "scalar"
    # Last increment to 1360 and transition from natural to capped grid.
    for k in (1,2,4):
        for blocks in (1359,1360):
            for delta in (-1,0,1):
                yield s.generate(2048*k*blocks+delta,"edge",1015), 0, f"cap-{k}"


def edge_reference(values):
    import numpy as np
    valid = values[(values>=0) & (values<256)]
    return s.digest(memoryview(values).cast("B")), np.bincount(valid,minlength=256).tolist()
