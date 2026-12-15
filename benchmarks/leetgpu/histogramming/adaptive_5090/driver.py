"""Controlled grid sweep and held-out evaluation. No GPU access on verify."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import protocol as p
from protocol import c, s, require, adaptive
import machine
import bridge
import run as b


def instructions(folder, remaining):
    tool = bridge.locate().parent/"cuobjdump"
    evidence = {}
    for name, expected in p.SASS.items():
        args = [str(tool),"--dump-sass",str(folder/name)]
        r = subprocess.run(args, capture_output=True, timeout=remaining())
        code = [v for v in r.stdout.splitlines() if re.match(rb'^\s*/\*[0-9a-fA-F]{4,}\*/',v)
                or re.match(rb'^\s*/\* 0x[0-9a-fA-F]{16} \*/',v)]
        digest = s.digest(b"\n".join(code))
        evidence[name] = dict(args=args, code=r.returncode, stderr=r.stderr.decode("utf8","replace"),
                              sha256=p.fh(folder/name), lines=len(code), instructions=digest,
                              sass=s.digest(r.stdout))
    b.save(folder/"instructions.json", evidence)
    require(all(v["code"] == 0 and v["instructions"] == p.SASS[k] for k,v in evidence.items()),
            "GPU instructions changed")


def measure(ctx, emit, values, meta, i, edge=False):
    import numpy as np
    torch, stream, lib, cub, env, remaining = ctx
    n = len(values)
    variants = p.parameters(env["order"],env["build"]["k"])
    order = list(variants) if edge else env["order"]
    remaining()
    (digest, bins), cpu_us = b.timed(lambda: (p.edge_reference if edge else s.reference)(values))
    require(edge or sum(bins)==n, "count sum")
    buffers, allocate_us = b.timed(lambda: c.input_set(torch,stream,values,meta["shift"],order))
    x, copy, outs = buffers
    address = x.data_ptr()
    require(address % 16 == meta["shift"] * 4, "input alignment")
    for pos in range(0,n,1<<22):
        sl = slice(pos,pos+(1<<22))
        require(np.array_equal(x[sl].cpu().numpy(),values[sl]), "input transfer")
    require(torch.equal(x,copy), "input copy")
    start = time.perf_counter_ns()
    space = adaptive.candidate.workspace_bytes(adaptive.CONFIG,env["sms"])
    workspace = torch.empty(space,dtype=torch.uint8,device=x.device)
    stream.synchronize()
    setup_us = (time.perf_counter_ns()-start)/1000
    calls, bind, grids = {}, {}, {}
    for name, k in variants.items():
        if name=="fixed29":
            fn = lambda: adaptive.candidate.Bound(lib,x,outs[name],workspace,stream,adaptive.CONFIG)
        elif name=="adaptive":
            fn = lambda: adaptive.frozen(lib,x,outs[name],workspace,stream)
        else:
            fn = lambda: adaptive.bind(lib,x,outs[name],workspace,stream,k)
        call, bind[name] = b.timed(fn)
        grids[name] = adaptive.grid(n,address,env["sms"],k)
        require(call.args==(address,outs[name].data_ptr(),n,workspace.data_ptr(),space,
                            stream.cuda_stream,9,grids[name]["argument"]), "kernel arguments")
        calls[name] = call
    cub_bytes = None
    if "cub" in order:
        calls["cub"], bind["cub"] = b.timed(lambda: bridge.CubCall(cub,torch,x,outs["cub"],stream))
        cub_bytes = calls["cub"].size
        bridge.disjoint(x,copy,*outs.values(),calls["cub"].storage)
    events = b.timers(torch,stream)
    meta = dict(meta,n=n,sha256=digest,alignment=address%16,stream=stream.cuda_stream)
    emit("setup",**meta,reference=bins,cpu_us=cpu_us,allocation_us=allocate_us,bind_us=bind,
         workspace_bytes=space,workspace_setup_us=setup_us,cub_bytes=cub_bytes,grids=grids,
         memory=machine.memory(torch))
    for phase,rnd,pos,key in p.schedule(order,i,env["rounds"],edge):
        remaining()
        call = calls[key]
        arg = call.args[-1] if key!="cub" else None
        row = dict(phase=phase,round=rnd,position=pos,variant=key,argument=arg,prefill=-7)
        try:
            require(torch.cuda.current_stream().cuda_stream==stream.cuda_stream, "wrong stream")
            out = outs[key]
            out.fill_(-7)
            row.update(b.clock(call,stream,events))
            actual = out.cpu().tolist()
            row.update(bins=actual,total=sum(actual),input_equal=torch.equal(x,copy))
            require(row["input_equal"] and actual==bins and sum(actual)==sum(bins),"incorrect result")
            require(s.good(row["event_us"]) and s.good(row["wall_us"]), "invalid timing")
        except BaseException as exc:
            emit("call",**meta,**row,error=repr(exc))
            raise
        emit("call",**meta,**row)
    require(s.digest(memoryview(values).cast("B"))==digest, "host changed")
    emit("verified",**meta,memory=machine.memory(torch))


def group(folder,ctx,index,spec):
    torch,stream,lib,cub,env,remaining = ctx
    label = "edges" if spec is None else f"cell-{index:02}"
    path = folder/(label+".jsonl")
    with path.open("x",buffering=1) as f:
        def emit(kind,error=None,**row):
            obj = dict(type=kind,at_ns=time.time_ns(),env=env,index=index,error=error,**row)
            print(json.dumps(obj,allow_nan=False,separators=(",",":")),file=f)

        def check(kind,n):
            state = machine.observe()
            emit(kind,state=state,memory=machine.memory(torch),seconds_left=remaining())
            machine.check(state,env,n,env["device_hash"])

        try:
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            check("start",spec[0] if spec else 12_000_000)
            if spec is None:
                for i,(values,shift,dist) in enumerate(p.edges()):
                    meta = dict(distribution=dist,shift=shift,seed=None,case=i)
                    measure(ctx,emit,values,meta,i,True)
                    del values
            else:
                for i,seed in enumerate(env["seeds"]):
                    remaining()
                    values,us = b.timed(lambda: s.generate(*spec,seed))
                    meta = dict(distribution=spec[1],shift=0,seed=seed,case=i,generation_us=us)
                    measure(ctx,emit,values,meta,i)
                    del values
            torch.cuda.synchronize()
            check("end",0)
        except BaseException as exc:
            emit("failure",error=repr(exc))
            raise
    print(label,p.fh(path),flush=True)


def execute(args, folder, build, plan, remaining):
    stage = args.stage
    cells,seeds,order,rounds = p.design(plan,stage)
    for i in range(3):
        remaining()
        sample = machine.observe()
        b.save(folder/f"pre-{i}.json",sample)
        require(not sample["compute"], "other job")
        machine.check(sample,{"gpu":p.GPU},max(n for n,_ in cells),args.device_hash)
        if i<2:
            time.sleep(5)
    cub,lib,log = c.compile_libs(folder,remaining,{"cub_header":plan["header"]})
    require(log["cub_version"]==300001 and log["toolkit_version"]==13000 and
            log["declarations"]==p.read(HERE/"freeze.json")["declarations"], "toolchain mismatch")
    instructions(folder,remaining)
    import numpy
    import torch
    require(torch.cuda.device_count()==1 and torch.cuda.get_device_name(0)==p.GPU and
            torch.cuda.get_device_capability(0)==(12,0), "need RTX 5090")
    stream = torch.cuda.Stream(device=0)
    sms = torch.cuda.get_device_properties(0).multi_processor_count
    require(sms==170 and stream.cuda_stream!=torch.cuda.default_stream().cuda_stream, "stream or GPU")
    model = next(v.split(":",1)[1].strip() for v in Path("/proc/cpuinfo").read_text().splitlines()
                 if v.startswith("model name"))
    env = dict(build=build,stage=stage,seeds=seeds,order=order,rounds=rounds,gpu=p.GPU,
               cc=[12,0],device_hash=sample["gpu"]["device_hash"],sms=sms,
               driver=sample["gpu"]["driver_version"],cpu=model,pid=os.getpid(),
               numpy=numpy.__version__,torch=str(torch.__version__),cuda=torch.version.cuda,
               stream=stream.cuda_stream,python=sys.version.split()[0],
               cub=log["library_sha256"],candidate=log["candidate_so"],
               instructions=p.fh(folder/"instructions.json"))
    b.save(folder/"env.json",env)
    ctx = torch,stream,lib,cub,env,remaining
    with torch.cuda.stream(stream):
        group(folder,ctx,-1,None)
        for index,spec in enumerate(cells):
            group(folder,ctx,index,spec)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=["verify",*p.STAGES],nargs="?",default="verify")
    parser.add_argument("--until",type=int)
    parser.add_argument("--device-hash")
    args = parser.parse_args()
    build,plan,_ = p.verify()
    print(json.dumps(build),flush=True)
    if args.stage=="verify":
        return
    require((args.stage=="dev")==(build["mode"]=="dev"), "wrong package")
    require(args.until, "set an authorized deadline")
    target = time.monotonic()+args.until-time.time()-120

    def remaining():
        left = min(target-time.monotonic(),args.until-time.time()-120)
        if left<1:
            raise TimeoutError("reserve 120 seconds for retrieval")
        return left

    remaining()
    folder = Path("results").resolve()
    require(not folder.is_relative_to(HERE),"results outside package")
    folder.mkdir()
    b.save(folder/"start.json",dict(stage=args.stage,at_ns=time.time_ns(),until=args.until,
                                   device_hash=args.device_hash))
    status = {"exit":1}
    try:
        execute(args,folder,build,plan,remaining)
        status["exit"] = 0
    except BaseException:
        status["traceback"] = traceback.format_exc()
        raise
    finally:
        b.save(folder/"exit.json",dict(ended_ns=time.time_ns(),**status))


if __name__=="__main__":
    main()
