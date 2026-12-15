"""Offline verification of the four-batch host experiment."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from host import MODES, METHODS
import protocol as e
import stats as d
from stats import need, fh, load, valid_time

PLAN = "8ae7d9f98c7f3eb27f7a3dfc5687108668151eed8e93a67856242f898a565b02"
STATS = "14764d113db3d5e5d65b6f638fe8ed2a0a3543b9e163ed13740d04c6e40f7a8a"


def verify():
    plan = load(HERE/"010-F-plan.json")
    need(fh(HERE/"010-F-plan.json")==PLAN,"plan")
    names = {"010-F-plan.json","host.py","measure.py","report.py","BUILD.json","freeze.json",
             "experiment.py","bridge.py","candidate.py","machine.py","run.py","cub.cu","stats.py",
             "histogram.cu","summary.py","selection.json","adaptive.py","protocol.py","driver.py",
             "010-D-bgl-profile.json"}
    need(set(x.name for x in HERE.iterdir())==names|{"SHA256SUMS"} and
         all(x.is_file() and not x.is_symlink() for x in HERE.iterdir()),"payload entries")
    hashes = {k:fh(HERE/k) for k in sorted(names)}
    need((HERE/"SHA256SUMS").read_text().splitlines()==[f"{v}  {k}" for k,v in hashes.items()],
         "manifest digest")
    for key,v in plan["freeze"].items():
        need(hashes[Path(key).name]==v,"frozen source")
    selection = load(HERE/"selection.json")
    for k,v in selection["sources"].items():
        if k in hashes:
            need(hashes[k]==v,"dependency")
    need(hashes["stats.py"]==STATS and selection["k"]==4,"generator or grid")
    build = load(HERE/"BUILD.json")
    need(build["base"]==plan["base"] and build["plan"]==PLAN and
         list(MODES)==plan["mode_order"] and list(METHODS)==plan["method_order"],"identity")
    return plan,load(HERE/"010-D-bgl-profile.json")["counts"],dict(build,payload=fh(HERE/"SHA256SUMS"))


def schedule(i):
    for phase,times in (("cold",1),("warmup",2),("measured",3)):
        for r in range(times):
            for j in range(4):
                mode = (i+r+j)%4
                for pos in range(3):
                    yield phase,r,j,MODES[mode],pos,METHODS[(i+r+mode+pos)%3]


def sizes():
    return [[],[4097],[4097]*3,[4097]*4+[31]]


def grid(n):
    return min(1360,max(1,(n+8191)//8192))


def binding(info,lengths):
    streams = info["streams"]
    need(len(set(streams))==len(streams)==2 and all(streams),"distinct streams")
    need(info["pinned_inputs"]==info["device_inputs"]==2 and info["pinned_output"] and
         info["pinned_input_bytes"]==max(lengths)*8 and info["pinned_output_bytes"]==1024*len(lengths)
         and info["resident_inputs"]==len(lengths) and info["independent_rows"] and
         info["cub_workspaces"]==len(lengths)*3 and info["cuda_workspace_bytes"]==0 and
         valid_time(info["pin_allocate_us"]) and valid_time(info["device_allocate_us"]),"memory")
    for mode in MODES:
        for j,(row,n) in enumerate(zip(info["binding"][mode],lengths,strict=True)):
            need(row["alignment"]==0 and row["adaptive"]==grid(n) and row["fixed29"]==1360 and
                 row["stream"]==streams[j%2 if mode=="pipeline" else 0] and row["cub_bytes"]>0
                 and all(valid_time(row[k+"_us"]) for k in METHODS),"grid or binding")
    return streams


def check_window(row,mode,method,streams,bins):
    n = len(bins)
    depth = 2 if mode=="pipeline" else 1
    pinned = mode in ("staged","pipeline")
    slots = list(range(n)) if mode=="resident" else [j%depth for j in range(n)]
    need(row["mode"]==mode and row["method"]==method and row["slots"]==slots and
         row["synchronized"]==streams[:depth],"streams")
    need(row["active_pinned_inputs"]==(depth if pinned else 0) and
         row["h2d_events"]==(n if pinned else 0) and
         row["waits"]==(max(0,n-depth) if pinned else 0),"staging events")
    need(row["input_ok"] is True and row["prefill"]==[-1,-7] and
         row["checked"]==list({v:j for j,v in enumerate(slots)}.values()) and
         row["owner"]==("device" if mode=="resident" else "pinned") and
         row["actual"]==bins and all(type(v) is int for x in row["actual"] for v in x),"data")
    w = row["wall_us"]
    need(valid_time(w) and type(row["wall_ns"]) is int and w==row["wall_ns"]/1000 and
         row["batch_us"]==w/n,"wall timing")
    if mode=="resident":
        need(valid_time(row["event_us"]) and row["event_us"]==row["event_ms"]*1000,"event")
    else:
        need(row["event_us"] is None and row["event_ms"] is None,"event outside resident")


def validate(rows,env,cfg,i,counts,rebuild):
    seq = iter(rows)
    previous = 0
    seed = cfg["seeds"][i]

    def take(kind):
        nonlocal previous
        r = next(seq,None)
        need(r and r["type"]==kind and r["env"]==env and r["index"]==i and r["seed"]==seed and
             r["error"] is None and r["at_ns"]>=previous,"ledger identity")
        previous = r["at_ns"]
        return r

    first = take("setup")
    refs = first["refs"]
    hashes = [v["sha256"] for v in refs]
    bins = [v["bins"] for v in refs]
    need(len(set(hashes))==len(refs)==4 and first["pinned"]==[False]*4 and
         len(set(first["pointer_ids"]))==4 and first["ordinary_bytes"]==16*cfg["n"],"sources")
    for b in bins:
        need(len(b)==256 and sum(b)==cfg["n"] and all(type(v) is int and v>=0 for v in b)
             and (cfg["name"]=="uniform" or b==counts),"reference")
    if rebuild:
        need([d.reference(v) for v in d.inputs(cfg,counts,seed)]==refs,"regeneration")
    data = {mode:{m:[] for m in METHODS} for mode in MODES}
    events = {m:[] for m in METHODS}
    for key in schedule(i):
        r = take("window")
        phase,rnd,pos,mode,order,method = key
        need((r["phase"],r["round"],r["mode_position"],r["mode"],r["position"],r["method"])==key
             and r["sha256"]==hashes,"sequence")
        check_window(r,mode,method,env["streams"],bins)
        if phase=="measured":
            data[mode][method].append(r["batch_us"])
            if mode=="resident":
                events[method].append(r["event_us"]/4)
    end = take("end")
    need(end["sha256"]==hashes and next(seq,None) is None,"modified input or extra row")
    for r in (first,end):
        need(r["state"]["gpu"]["device_hash"]==env["device_hash"] and
             r["memory"]["free_bytes"]>0 and r["state"]["host"]["host_available"]>0,"resources")
    return dict(seed=seed,hashes=hashes,measured=data,events=events)


def compare(values,ref):
    need(len(values)==len(ref)==12 and all(len(a)==len(b)==3 for a,b in zip(values,ref)),"pairs")
    out = d.compare(list(map(median,values)),list(map(median,ref)))
    out["small"] = abs(out["median_paired_reduction"])<.01
    out["wins_36"] = sum(x<y for a,b in zip(values,ref) for x,y in zip(a,b))
    return out


def aggregate(groups,cfg):
    need([g["seed"] for g in groups]==cfg["seeds"] and len(groups)==12 and
         len({h for g in groups for h in g["hashes"]})==48,"group set")
    modes, paths, fastest = {},{},{}
    raw = {m:{v:[r["measured"][m][v] for r in groups] for v in METHODS} for m in MODES}
    for m in MODES:
        result = {}
        for method in METHODS:
            seeds = list(map(median,raw[m][method]))
            us = median(seeds)
            result[method] = dict(seed_us=seeds,us=us,window_us=us*4,Gelem_s=cfg["n"]/us/1000)
            if m=="resident":
                result[method]["event_us"] = median(median(r["events"][method]) for r in groups)
        for a,b in (("adaptive","cub"),("adaptive","fixed29"),("fixed29","cub")):
            result[a+"_vs_"+b] = compare(raw[m][a],raw[m][b])
        modes[m] = result
    for v in METHODS:
        paths[v] = {a+"_vs_"+b:compare(raw[a][v],raw[b][v]) for a,b in
                    (("staged","direct"),("pipeline","direct"),("pipeline","staged"))}
        fastest[v] = min(MODES[1:],key=lambda m:modes[m][v]["us"])
    return dict(name=cfg["name"],measured=432,outputs=1728,modes=modes,paths=paths,fastest=fastest,
                identical_grid=grid(cfg["n"])==1360)


def audit(folder,name,rebuild=False):
    plan,counts,build = verify()
    cfg = next(c for c in plan["sets"] if c["name"]==name)
    env = load(folder/"env.json")
    start,end = load(folder/"start.json"),load(folder/"exit.json")
    need(start["distribution"]==name==env["distribution"] and env["build"]==build and
         end["exit"]==0 and start["at_ns"]<end["ended_ns"]<(start["until"]-150)*10**9 and
         env["gpu"]==e.GPU and env["sms"]==170 and env["cc"]==[12,0] and
         start["device_hash"] in (None,env["device_hash"]),"execution")
    log = load(folder/"compile.json")
    frozen = load(HERE/"freeze.json")
    need(log["build"]["code"]==log["code"]==0 and log["header_sha256"]==plan["cub_header"] and
         log["cub_version"]==300001 and log["toolkit_version"]==13000 and
         log["command"][1:7]==log["build"]["command"][1:7]==frozen["compile_flags"] and
         fh(folder/"configs.inc")==log["declarations"]==frozen["declarations"],"build")
    instructions = load(folder/"instructions.json")
    for lib,variant,field in (("candidate.so","candidate","candidate_so"),
                              ("histogram.so","cub","library_sha256")):
        data = instructions[lib]
        need(data["code"]==0 and data["instructions"]==e.SASS[lib] and
             env[variant]==fh(folder/lib)==data["sha256"]==log[field],"GPU instructions")
    samples = [load(folder/f"pre-{i}.json") for i in range(3)]
    need(all(x["gpu"]["device_hash"]==env["device_hash"] and
             x["gpu"]["driver_version"]==env["driver"] and not x["compute"] for x in samples)
         and all(y["time_ns"]-x["time_ns"]>=5_000_000_000 for x,y in zip(samples,samples[1:])),
         "preflight")
    prep = load(folder/"preparation.json")
    need(binding(prep["memory_plan"],[cfg["n"]]*4)==env["streams"],"streams")
    probes = load(folder/"probes.json")
    need([x["lengths"] for x in probes]==sizes(),"probe set")
    for q in probes:
        lengths = q["lengths"]
        if not lengths:
            need(q["empty"] and not q["calls"],"empty")
            continue
        ids = binding(q["memory_plan"],lengths)
        keys = [(m,v,r) for m in MODES for v in METHODS for r in range(2)]
        for (m,v,r),rec in zip(keys,q["calls"],strict=True):
            expected = [[n if i==17+31*j+r else 0 for i in range(256)] for j,n in enumerate(lengths)]
            check_window(rec,m,v,ids,expected)
    need({v.name for v in folder.glob("*.jsonl")}=={f"group-{i:02}.jsonl" for i in range(12)},
         "unexpected files")
    groups = []
    for i in range(12):
        with (folder/f"group-{i:02}.jsonl").open() as f:
            groups.append(validate((json.loads(line) for line in f),env,cfg,i,counts,rebuild))
    return dict(aggregate(groups,cfg),env=env,inputs_regenerated=rebuild)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("name",choices=["uniform","bgl_profile"])
    cli.add_argument("--inputs",action="store_true")
    args = cli.parse_args()
    print(json.dumps(audit(args.folder,args.name,args.inputs),allow_nan=False,indent=2))
