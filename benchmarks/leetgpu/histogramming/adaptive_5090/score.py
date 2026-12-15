"""Recompute ordered, complete paired results on CPU. No dynamic libraries are loaded."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import protocol as p
from protocol import require, read, fh, s


def expected_grid(n, shift, k):
    width = 1 if shift else 4
    limit = 1360 if k is None else min(1360,max(1,math.ceil(n/(512*width*k))))
    active = math.ceil((n//width)/512)
    if n%width:
        active = max(1,active)
    return dict(width=width,k=k,argument=limit,launched=limit if n else 0,
                idle=max(0,limit-active) if n else 0)


def validate_call(r, key, bins, argument):
    require(tuple(r[a] for a in ("phase","round","position","variant")) == key,
            "order, position or variant")
    require(r["prefill"] == -7 and r["argument"] == argument and
            r["input_equal"] is True, "grid or input")
    require(r["bins"]==bins and all(type(v) is int for v in r["bins"]) and
            r["total"]==sum(bins), "damaged output")
    require(s.good(r["event_us"]) and s.good(r["event_ms"]) and s.good(r["wall_us"]) and
            r["event_us"]==r["event_ms"]*1000 and
            abs(r["wall_us"]*1000-round(r["wall_us"]*1000)) < 1e-5, "time units")


def compare(a,b):
    require(len(a)==len(b)>0 and all(len(x)==len(y)>0 for x,y in zip(a,b)), "pairing")
    wins = [sum(t<u for t,u in zip(x,y)) for x,y in zip(a,b)]
    seeds = [median(x)<median(y) for x,y in zip(a,b)]
    by_round = [sum(x[j]<y[j] for x,y in zip(a,b)) for j in range(len(a[0]))]
    return dict(pairs=sum(map(len,a)),wins=sum(wins),wins_by_seed=wins,wins_by_round=by_round,
                seed_wins=sum(seeds),seed_count=len(a),
                reduction=1-median(sum(a,[]))/median(sum(b,[])))


def evaluate(times,order,dev):
    result = {}
    for metric in ("wall_us","event_us"):
        rows = {key:[[v[metric] for v in seed[key]] for seed in times] for key in order}
        numbers = {k:median(sum(a,[])) for k,a in rows.items()}
        medians = {k:list(map(median,a)) for k,a in rows.items()}
        if dev:
            pairs = {k:compare(rows[k],rows["fixed29"]) for k in order if k!="fixed29"}
        else:
            pairs = {k:compare(rows["adaptive"],rows[k]) for k in ("fixed29","cub")}
        result[metric] = dict(medians=numbers,seed_medians=medians,comparisons=pairs)
    return result


def ranking(cells):
    require(len(cells)==12, "development groups")
    ordered = []
    for k in (1,2,4):
        ratios = []
        for cell in cells:
            med = cell["wall_us"]["seed_medians"]
            require(len(med["fixed29"])==len(med[f"k{k}"])==3, "development seeds")
            ratios.extend(x/y for x,y in zip(med[f"k{k}"],med["fixed29"]))
        score = math.exp(math.fsum(math.log(v) for v in ratios)/len(ratios))
        ordered.append(dict(k=k,geomean=score,conditions=len(ratios)))
    return sorted(ordered,key=lambda r:(r["geomean"],r["k"]))


def cell(rows,env,index,spec,rebuild):
    rows = iter(rows)
    previous = 0

    def take(kind,meta=None):
        nonlocal previous
        r = next(rows,None)
        require(r and r["type"]==kind and r["error"] is None and r["env"]==env and
                r["index"]==index and r["at_ns"]>=previous, "ledger identity or sequence")
        previous = r["at_ns"]
        if meta:
            require(all(r[k]==v for k,v in meta.items()), "changed input or device")
        return r

    def state(kind):
        r = take(kind)
        gpu = r["state"]["gpu"]
        require(gpu["device_hash"]==env["device_hash"] and gpu["name"]==env["gpu"] and
                r["memory"]["free_bytes"]>0 and r["seconds_left"]>0, "state mismatch")
        return r["memory"]

    state("start")
    edge = spec is None
    variants = p.parameters(env["order"],env["build"]["k"])
    order = list(variants) if edge else env["order"]
    cases = p.edges() if edge else ((None,0,spec[1]) for _ in env["seeds"])
    times, hashes, calls, first = [], [], 0, []
    for i,(values,shift,dist) in enumerate(cases):
        n = len(values) if edge else spec[0]
        seed = None if edge else env["seeds"][i]
        meta = dict(n=n,case=i,distribution=dist,shift=shift,alignment=shift*4,
                    seed=seed,stream=env["stream"])
        setup = take("setup",meta)
        digest,bins = setup["sha256"],setup["reference"]
        require(s.hash_ok(digest) and len(bins)==256 and all(type(v) is int and v>=0 for v in bins),
                "reference")
        if edge:
            require((digest,bins)==p.edge_reference(values),"edge input")
        else:
            require(sum(bins)==n and s.good(setup["generation_us"]), "bad input")
            if dist in ("all_zero","hot90"):
                require(bins[0]==(n if dist=="all_zero" else n*9//10), "distribution")
            if rebuild:
                require((digest,bins)==s.reference(s.generate(n,dist,seed)), "regenerated input")
            meta["generation_us"] = setup["generation_us"]
        hashes.append(digest)
        meta["sha256"] = digest
        grids = {name:expected_grid(n,shift,k) for name,k in variants.items()}
        require(setup["grids"]==grids and setup["workspace_bytes"]==0 and
                set(setup["bind_us"])==set(order) and all(s.good(x) for x in setup["bind_us"].values())
                and s.good(setup["cpu_us"]) and s.good(setup["allocation_us"]) and
                (s.good(setup["cub_bytes"]) if "cub" in order else setup["cub_bytes"] is None),
                "allocation or grid")
        steady = {v:[] for v in order}
        initial = {}
        for key in p.schedule(order,i,env["rounds"],edge):
            r = take("call",meta)
            method = key[-1]
            arg = None if method=="cub" else grids[method]["argument"]
            validate_call(r,key,bins,arg)
            calls += 1
            if key[0]=="measured":
                steady[method].append(dict(wall_us=r["wall_us"],event_us=r["event_us"]))
            if key[0]=="first":
                initial[method] = r["wall_us"]
        take("verified",meta)
        times.append(steady)
        first.append(initial)
    memory = state("end")
    require(next(rows,None) is None,"extra record")
    if edge:
        return dict(cases=len(hashes),calls=calls,hashes=hashes)
    require(len(set(hashes))==(1 if dist=="all_zero" else len(env["seeds"])), "seed identities")
    return dict(n=n,dist=dist,seeds=env["seeds"],hashes=hashes,grids=grids,
                measured=len(times)*len(order)*env["rounds"],calls=calls,first_us=first,
                cub_bytes=setup["cub_bytes"],peak_bytes=memory["peak_bytes"],
                **evaluate(times,order,env["stage"]=="dev"))


def audit(folder,stage,rebuild=False):
    build,plan,sources = p.verify()
    require((stage=="dev")==(build["mode"]=="dev"), "phase")
    cells,seeds,order,rounds = p.design(plan,stage)
    env = read(folder/"env.json")
    log = read(folder/"compile.json")
    start,end = read(folder/"start.json"),read(folder/"exit.json")
    require(start["stage"]==stage and end["exit"]==0 and
            start["at_ns"]<end["ended_ns"]<(start["until"]-120)*10**9,"unfinished or too late")
    require(env["stage"]==stage and env["build"]==build and env["stream"] and
            env["seeds"]==seeds and env["order"]==order and env["rounds"]==rounds and
            env["gpu"]==p.GPU and env["cc"]==[12,0] and env["sms"]==170 and
            s.hash_ok(env["device_hash"]) and start["device_hash"] in (None,env["device_hash"]),
            "stage identity")
    frozen = read(HERE/"freeze.json")
    require(log["build"]["code"]==log["code"]==0 and log["header_sha256"]==plan["header"] and
            log["cub_version"]==300001 and log["toolkit_version"]==13000 and
            log["command"][1:7]==log["build"]["command"][1:7]==frozen["compile_flags"] and
            fh(folder/"configs.inc")==log["declarations"]==frozen["declarations"],"build")
    require(fh(folder/"instructions.json")==env["instructions"],"device code ledger")
    instructions = read(folder/"instructions.json")
    for name,variant,field in (("candidate.so","candidate","candidate_so"),
                               ("histogram.so","cub","library_sha256")):
        data = instructions[name]
        require(data["code"]==0 and data["instructions"]==p.SASS[name] and
                env[variant]==fh(folder/name)==data["sha256"]==log[field],"GPU instructions")
    samples = [read(folder/f"pre-{i}.json") for i in range(3)]
    require(all(x["gpu"]["device_hash"]==env["device_hash"] and
                x["gpu"]["driver_version"]==env["driver"] and not x["compute"] for x in samples)
            and all(y["time_ns"]-x["time_ns"]>=5_000_000_000 for x,y in zip(samples,samples[1:])),
            "preflight")
    files = ["edges.jsonl"]+[f"cell-{i:02}.jsonl" for i in range(len(cells))]
    require({x.name for x in folder.glob("*.jsonl")}==set(files),"group set")
    groups = []
    for i,(name,spec) in enumerate(zip(files,[None]+cells,strict=True)):
        with (folder/name).open() as f:
            groups.append(cell((json.loads(line) for line in f),env,i-1,spec,rebuild))
    edges = groups.pop(0)
    measured = sum(g["measured"] for g in groups)
    require(measured==dict(dev=1152,first=486,repeat=486,main=45,extend=495)[stage],"denominator")
    report = dict(stage=stage,env=env,edges=edges,groups=groups,measured=measured,
                  inputs_regenerated=rebuild,sources=sources)
    if stage=="dev":
        report["ranking"] = ranking(groups)
    return report


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("stage",choices=p.STAGES)
    cli.add_argument("--inputs",action="store_true")
    args = cli.parse_args()
    print(json.dumps(audit(args.folder,args.stage,args.inputs),allow_nan=False,indent=2))
