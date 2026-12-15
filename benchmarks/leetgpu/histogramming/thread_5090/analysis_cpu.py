"""CPU-only reconstruction, selection and matched comparisons for the thread trial."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if not (HERE/"BUILD.json").exists():
    sys.path.insert(1,str(HERE.parent/"host_5090"))
import report
from report import need, d, e

PLAN = "1ad96b9c81c334ef5e2f238fe70ccd0a1da2c6de58aace12e64f3b2011eb8a90"
MODES = ["direct","staged","pipeline"]
METHODS = ["adaptive","cub"]


def verify():
    plan = d.load(HERE/"010-G-plan.json")
    build = d.load(HERE/"BUILD.json")
    need(d.fh(HERE/"010-G-plan.json")==PLAN==build["plan"] and
         build["mode"] in ("dev","fixed") and plan["base"]==build["base"],"identity")
    names = {"010-G-plan.json","trial.py","analysis_cpu.py","host.py","measure.py","report.py",
             "freeze.json","experiment.py","bridge.py","candidate.py","machine.py","run.py","cub.cu",
             "stats.py","histogram.cu","summary.py","selection.json","adaptive.py","protocol.py",
             "driver.py","010-D-bgl-profile.json"}
    if build["mode"]=="fixed":
        names.add("threads.json")
    names.add("BUILD.json")
    need(set(x.name for x in HERE.iterdir())==names|{"SHA256SUMS"} and
         all(x.is_file() and not x.is_symlink() for x in HERE.iterdir()),"entries")
    hashes = {k:d.fh(HERE/k) for k in sorted(names)}
    need((HERE/"SHA256SUMS").read_text().splitlines()==[f"{h}  {k}" for k,h in hashes.items()],
         "manifest")
    for rel,expected in plan["freeze"].items():
        need(hashes[Path(rel).name]==expected,"frozen dependency")
    choice = d.load(HERE/"selection.json")
    for k,h in choice["sources"].items():
        if k in hashes:
            need(hashes[k]==h,"source identity")
    need(hashes["report.py"]=="a83e6a995f2d89b949d4f1e2d146b161063f4e90411ca21796b6fb18c7c0feac" and
         hashes["stats.py"]==report.STATS and choice["k"]==4 and
         plan["mode_order"]==MODES and plan["method_order"]==METHODS,"policy")
    sources = {k:v for k,v in hashes.items() if k not in ("BUILD.json","threads.json")}
    chosen = None
    if build["mode"]=="fixed":
        frozen = d.load(HERE/"threads.json")
        chosen = frozen["threads"]
        need(frozen["sources"]==sources and chosen==frozen["ranking"][0]["threads"]
             and chosen in plan["dev_threads"],"freeze mismatch")
    build.update(chosen=chosen,payload=d.fh(HERE/"SHA256SUMS"))
    return plan,d.load(HERE/"010-D-bgl-profile.json")["counts"],build,sources


def processes(plan,build):
    if build["mode"]=="dev":
        return [["dev",v,0,3] for v in plan["dev_threads"]]
    return [[mode,build["chosen"] if mode=="chosen" else None,lo,hi]
            for mode,lo,hi in plan["test_order"]]


def schedule(i,dev):
    for phase,number in (("cold",1),("warmup",2),("measured",4)):
        for rnd in range(number):
            for pos in range(1 if dev else 3):
                mode = 2 if dev else (i+rnd+pos)%3
                for slot in range(2):
                    yield phase,rnd,pos,MODES[mode],slot,METHODS[(i+rnd+mode+slot)%2]


def libraries(folder,plan):
    log = d.load(folder/"compile.json")
    frozen = d.load(HERE/"freeze.json")
    need(log["build"]["code"]==log["code"]==0 and log["header_sha256"]==plan["cub_header"] and
         log["cub_version"]==300001 and log["toolkit_version"]==13000 and
         log["command"][1:7]==log["build"]["command"][1:7]==frozen["compile_flags"] and
         d.fh(folder/"configs.inc")==log["declarations"]==frozen["declarations"],"compiler")
    evidence = d.load(folder/"instructions.json")
    for name,field in (("candidate.so","candidate_so"),("histogram.so","library_sha256")):
        row = evidence[name]
        need(row["code"]==0 and row["instructions"]==e.SASS[name] and
             d.fh(folder/name)==row["sha256"]==log[field],"device instructions")
    return log


def cpu(state):
    need(state["host"]["cpu.max"].split()==["2500000","100000"] and
         state["available_cpus"]>=24 and len(state["mhz"])==3 and min(state["mhz"])>0 and
         state["host"]["host_available"]>0,"CPU state")
    return {k:int(v) for k,v in (line.split() for line in state["host"]["cpu.stat"].splitlines())}


def delta(before,after):
    a,b = cpu(before),cpu(after)
    data = {k:b[k]-a[k] for k in ("usage_usec","nr_periods","nr_throttled","throttled_usec")}
    need(min(data.values())>=0,"nonmonotonic CPU totals")
    return data


def ledger(lines,cfg,i,counts,env,streams,rebuild,cache):
    rows = iter(lines)
    dev = env["stage"]=="dev"
    seed = cfg["dev_seeds" if dev else "seeds"][i]
    previous = 0

    def take(kind):
        nonlocal previous
        r = next(rows,None)
        need(r and r["type"]==kind and r["error"] is None and r["env"]==env and
             r["index"]==i and r["seed"]==seed and r["at_ns"]>=previous and
             r["distribution"]==cfg["name"],"ledger order or identity")
        previous = r["at_ns"]
        return r

    setup = take("setup")
    refs = setup["refs"]
    hashes = [r["sha256"] for r in refs]
    bins = [r["bins"] for r in refs]
    need(setup["streams"]==streams and setup["pinned"]==[False]*4 and
         len(set(setup["pointer_ids"]))==4 and len(set(hashes))==len(refs)==4 and
         setup["ordinary_bytes"]==cfg["n"]*16,"input shape")
    for b in bins:
        need(len(b)==256 and all(type(x) is int and x>=0 for x in b) and sum(b)==cfg["n"] and
             (cfg["name"]=="uniform" or b==counts),"wrong reference")
    key = cfg["name"],seed
    if key not in cache:
        cache[key] = [d.reference(x) for x in d.inputs(cfg,counts,seed)] if rebuild else refs
    need(cache[key]==refs,"input reconstruction or cross-process mismatch")
    raw = {m:{v:[] for v in METHODS} for m in (["pipeline"] if dev else MODES)}
    prep = {m:[] for m in raw}
    cold = {m:{} for m in raw}
    for order in schedule(i,dev):
        r = take("window")
        phase,_,_,mode,_,method = order
        need(tuple(r[k] for k in ("phase","round","mode_position","mode","position","method"))==order
             and r["sha256"]==hashes and d.valid_time(r["prepare_us"]) and
             r["cpu_fill"]=="memset-ff/numpy-i32","sequence or sentinel")
        report.check_window(r,mode,method,streams,bins)
        if phase=="measured":
            raw[mode][method].append(r["batch_us"])
            prep[mode].append(r["prepare_us"])
        elif phase=="cold":
            cold[mode][method] = r["batch_us"]
    end = take("end")
    need(next(rows,None) is None and end["sha256"]==hashes,"extra rows or changed source")
    for record in (setup,end):
        need(record["state"]["gpu"]["device_hash"]==env["device_hash"] and
             record["memory"]["free_bytes"]>0,"resources")
    return dict(seed=seed,hashes=hashes,raw=raw,cold=cold,preparation=prep,
                cpu_delta=delta(setup["state"],end["state"]),peak_bytes=end["memory"]["peak_bytes"])


def rank(results):
    ranking = []
    for result in results:
        medians = [median(row["raw"]["pipeline"][method])
                   for sets in result["data"].values() for row in sets for method in METHODS]
        need(len(medians)==12 and min(medians)>0,"development set incomplete")
        score = math.exp(math.fsum(math.log(x) for x in medians)/12)
        ranking.append(dict(threads=result["env"]["torch_threads"],geomean_us=score,
                            medians_us=medians))
    return sorted(ranking,key=lambda x:(x["geomean_us"],x["threads"]))


def compare(first,second):
    need(len(first)==len(second)==12 and
         all(len(x)==len(y)==4 for x,y in zip(first,second)),"need 12 four-window samples")
    result = d.compare(list(map(median,first)),list(map(median,second)))
    result.update(wins_by_half=[sum(r>0 for r in result["per_seed_reduction"][i:i+6])
                                for i in (0,6)],
                  wins_48=sum(x<y for a,b in zip(first,second) for x,y in zip(a,b)),
                  small=abs(result["median_paired_reduction"])<.01)
    return result


def paired(results,cfg):
    raw,stats = {},{}
    for label in ("default","chosen"):
        rows = [r for trial in results if trial["env"]["policy"]==label
                for r in trial["data"][cfg["name"]]]
        need([r["seed"] for r in rows]==cfg["seeds"],"half or order mismatch")
        for mode in MODES:
            for method in METHODS:
                key = label+"_"+mode+"_"+method
                raw[key] = [r["raw"][mode][method] for r in rows]
                per_seed = list(map(median,raw[key]))
                us = median(per_seed)
                stats[key] = dict(us=us,window_us=4*us,seed_us=per_seed,Gelem_s=cfg["n"]/us/1000)
    comparisons = {}
    def add(x,y):
        comparisons[x+"__"+y] = compare(raw[x],raw[y])
    for method in METHODS:
        add("chosen_pipeline_"+method,"default_direct_cub")
        for mode in MODES:
            add("chosen_"+mode+"_"+method,"default_"+mode+"_"+method)
    fastest = {}
    for label in ("default","chosen"):
        for mode in MODES:
            add(label+"_"+mode+"_adaptive",label+"_"+mode+"_cub")
        for method in METHODS:
            fastest[label+"_"+method] = min(MODES,key=lambda m:stats[label+"_"+m+"_"+method]["us"])
    return dict(paths=stats,comparisons=comparisons,fastest=fastest)


def audit(folder,stage,rebuild):
    plan,counts,build,sources = verify()
    start,end = d.load(folder/"start.json"),d.load(folder/"exit.json")
    need(stage==build["mode"]==start["stage"] and start["build"]==build and end["exit"]==0 and
         start["at_ns"]<end["ended_ns"]<(start["until"]-plan["reserve"])*10**9,"stage completion")
    log = libraries(folder,plan)
    ids,cache,files,results = set(),{},set(),[]
    previous = start["at_ns"]
    windows = 0

    def preflight(prefix):
        samples = [d.load(folder/f"{prefix}pre-{i}.json") for i in range(3)]
        need(all(cpu(x) and x["gpu"]["device_hash"]==start["device_hash"] and
                 not x["compute"] for x in samples) and
             all(b["time_ns"]-a["time_ns"]>=5_000_000_000 for a,b in zip(samples,samples[1:])),
             "preflight")
        return samples[0]["gpu"]

    gpu = preflight("")
    jobs = processes(plan,build)
    need({p.name for p in folder.glob("p*-env.json")}=={f"p{i}-env.json" for i in range(len(jobs))},
         "process set")
    for index,job in enumerate(jobs):
        policy,requested,lo,hi = job
        prefix = f"p{index}-"
        env = d.load(folder/(prefix+"env.json"))
        rc = d.load(folder/(prefix+"exit.json"))
        a = d.load(folder/(prefix+"start.json"))
        z = d.load(folder/(prefix+"end.json"))
        need(rc["code"]==0 and rc["job"]==job and
             previous<=rc["start_ns"]<=a["time_ns"]<z["time_ns"]<=rc["end_ns"]<=end["ended_ns"],
             "serial execution")
        previous = rc["end_ns"]
        need(env["pid"] not in ids and env["stage"]==stage and env["index"]==index and
             [env["policy"],env["requested"],env["lo"],env["hi"]]==job and
             env["torch_threads"]==(requested or 104) and env["build"]==build,"thread policy")
        ids.add(env["pid"])
        sample = preflight(prefix)
        need(env["gpu"]==gpu["name"]==e.GPU and env["cc"]==[12,0] and env["sms"]==170 and
             env["device_hash"]==sample["device_hash"]==a["gpu"]["device_hash"]==z["gpu"]["device_hash"]
             and env["driver"]==gpu["driver_version"] and env["candidate"]==log["candidate_so"]
             and env["cub"]==log["library_sha256"] and
             env["instructions"]==d.fh(folder/"instructions.json"),"changed GPU or binary")
        probes = d.load(folder/(prefix+"probes.json"))["tests"]
        need([t["lengths"] for t in probes]==report.sizes(),"probe set")
        for test in probes:
            lengths = test["lengths"]
            if not lengths:
                need(test["calls"]==[],"empty batch")
                continue
            streams = report.binding(test["memory_plan"],lengths)
            schedule_probe = [(m,v,i) for m in MODES for v in METHODS for i in range(2)]
            for (m,v,i),r in zip(schedule_probe,test["calls"],strict=True):
                bins = [[n if b==17+31*j+i else 0 for b in range(256)] for j,n in enumerate(lengths)]
                report.check_window(r,m,v,streams,bins)
        data = {}
        for cfg in plan["sets"]:
            name = cfg["name"]
            prep = d.load(folder/(prefix+name+".json"))
            streams = report.binding(prep["memory_plan"],[cfg["n"]]*4)
            data[name] = []
            for i in range(lo,hi):
                fname = f"{prefix}{name}-{i:02}.jsonl"
                files.add(fname)
                with (folder/fname).open() as f:
                    r = ledger((json.loads(row) for row in f),cfg,i,counts,env,streams,rebuild,cache)
                windows += sum(len(ts) for modes in r["raw"].values() for ts in modes.values())
                data[name].append(r)
        results.append(dict(env=env,cpu_delta=delta(a,z),data=data))
    need({x.name for x in folder.glob("*.jsonl")}==files,"unexpected group")
    need(windows==plan["dev_windows" if stage=="dev" else "windows"] and
         len({x["sha256"] for refs in cache.values() for x in refs})==len(cache)*4,"count")
    out = dict(stage=stage,build=build,processes=results,measured=windows,outputs=windows*4,
               inputs_regenerated=rebuild,unique_arrays=len(cache)*4,sources=sources)
    if stage=="dev":
        out["ranking"] = rank(results)
    else:
        out["results"] = {cfg["name"]:paired(results,cfg) for cfg in plan["sets"]}
    return out


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("stage",choices=["dev","fixed"])
    cli.add_argument("--inputs",action="store_true")
    args = cli.parse_args()
    print(json.dumps(audit(args.folder,args.stage,args.inputs),indent=2,allow_nan=False))
