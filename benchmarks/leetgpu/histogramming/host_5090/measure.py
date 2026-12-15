"""Run resident and ordinary host requests; archive actual outputs, inputs and checks."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import host
import report
import driver
import machine
import run as b
from report import d, e, need


def request(runner, inputs, mode, method):
    torch = runner.torch
    runner.poison(mode)
    rows = runner(inputs,mode,method)
    r = dict(runner.timing,mode=mode,method=method,prefill=[-1,-7])
    checked = list({v:j for j,v in enumerate(r["slots"])}.values())
    ok = all(torch.equal(runner.inputs[mode][i],runner.loaded[i]) for i in checked)
    if mode in ("staged","pipeline"):
        ok = ok and all(torch.equal(runner.views[mode][j],inputs[j]) for j in checked)
    resident = mode=="resident"
    expected = runner.out if resident else runner.rows
    need(all(x is y for x,y in zip(rows,expected,strict=True)),"output owner")
    r.update(checked=checked,input_ok=ok,owner="device" if resident else "pinned",
             actual=[row.cpu().tolist() for row in rows])
    return r


def probes(libs,torch):
    results = []
    for lengths in report.sizes():
        runner = host.Histogram(libs,lengths,resident=True)
        records = []
        if not lengths:
            need(runner([])==[],"empty batch")
        else:
            for mode in host.MODES:
                for method in host.METHODS:
                    for rep in range(2):
                        src = [torch.full((n,),17+31*i+rep,dtype=torch.int32)
                               for i,n in enumerate(lengths)]
                        runner.preload(src)
                        bins = [d.reference(x.numpy())["bins"] for x in src]
                        r = request(runner,src,mode,method)
                        report.check_window(r,mode,method,runner.info["streams"],bins)
                        need(all(torch.all(x==17+31*i+rep).item() for i,x in enumerate(src)),
                             "probe input modified")
                        records.append(r)
        results.append(dict(lengths=lengths,calls=records,empty=not lengths,memory_plan=runner.info))
        del runner
    return results


def group(folder,runner,env,cfg,counts,i,remaining):
    torch = runner.torch
    seed = cfg["seeds"][i]
    with (folder/f"group-{i:02}.jsonl").open("x",buffering=1) as f:
        def emit(kind,error=None,**row):
            data = dict(type=kind,error=error,env=env,index=i,seed=seed,at_ns=time.time_ns(),**row)
            print(json.dumps(data,allow_nan=False,separators=(",",":")),file=f)
        try:
            remaining()
            state = machine.observe()
            machine.check(state,env,cfg["n"],env["device_hash"])
            values,gen_us = b.timed(lambda:list(d.inputs(cfg,counts,seed)))
            host_rows = [torch.from_numpy(a) for a in values]
            runner.check(host_rows)
            pinned = [x.is_pinned() for x in host_rows]
            ptr = [d.digest(str(v.data_ptr()).encode()) for v in host_rows]
            refs,reference_us = b.timed(lambda:[d.reference(a) for a in values])
            hashes = [v["sha256"] for v in refs]
            bins = [v["bins"] for v in refs]
            need(len(set(hashes))==4 and not any(pinned),"ordinary distinct input required")
            if cfg["name"]=="bgl_profile":
                need(all(row==counts for row in bins),"unexpected frequencies")
            _,preload_us = b.timed(lambda:runner.preload(host_rows))
            for tensor,h in zip(runner.loaded,hashes):
                need(d.digest(memoryview(tensor.cpu().numpy()).cast("B"))==h,"resident bytes")
            emit("setup",refs=refs,generation_us=gen_us,reference_us=reference_us,
                 preload_us=preload_us,pinned=pinned,pointer_ids=ptr,
                 ordinary_bytes=sum(x.nbytes for x in values),state=state,memory=machine.memory(torch))
            for phase,rnd,j,mode,pos,method in report.schedule(i):
                remaining()
                data = dict(phase=phase,round=rnd,mode_position=j,position=pos,
                            mode=mode,method=method,sha256=hashes)
                try:
                    data.update(request(runner,host_rows,mode,method))
                    report.check_window(data,mode,method,env["streams"],bins)
                except BaseException as exc:
                    emit("window",error=repr(exc),**data)
                    raise
                emit("window",**data)
            after = [d.digest(memoryview(v).cast("B")) for v in values]
            need(after==hashes,"host input modified")
            for tensor,h in zip(runner.loaded,hashes):
                need(d.digest(memoryview(tensor.cpu().numpy()).cast("B"))==h,"resident input modified")
            state = machine.observe()
            emit("end",sha256=after,state=state,memory=machine.memory(torch))
            machine.check(state,env,0,env["device_hash"])
        except BaseException as exc:
            emit("failure",error=repr(exc))
            raise
    print("completed",seed,flush=True)


def measure(args,folder,plan,counts,build,remaining):
    cfg = next(c for c in plan["sets"] if c["name"]==args.distribution)
    n = cfg["n"]
    for i in range(3):
        remaining()
        sample = machine.observe()
        b.save(folder/f"pre-{i}.json",sample)
        need(not sample["compute"], "other device task")
        machine.check(sample,{"gpu":e.GPU},n,args.device_hash)
        need(sample["host"]["host_available"]>36*n+2**30 and
             int(sample["gpu"]["memory.free"])*2**20>48*n+2**31, "insufficient margin")
        if i<2:
            time.sleep(5)
    cub,lib,log = e.c.compile_libs(folder,remaining,{"cub_header":plan["cub_header"]})
    need(log["cub_version"]==300001 and log["toolkit_version"]==13000 and
         log["declarations"]==d.load(HERE/"freeze.json")["declarations"],"toolchain mismatch")
    driver.instructions(folder,remaining)
    import numpy as np
    import torch
    need(torch.cuda.device_count()==1 and torch.cuda.get_device_name(0)==e.GPU and
         torch.cuda.get_device_capability(0)==(12,0) and
         torch.cuda.get_device_properties(0).multi_processor_count==170,"device")
    libraries = (lib,cub)
    cases,probe_us = b.timed(lambda:probes(libraries,torch))
    b.save(folder/"probes.json",cases)
    torch.cuda.synchronize()
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    runner,construction_us = b.timed(lambda:host.Histogram(libraries,[n]*4,resident=True))
    streams = report.binding(runner.info,[n]*4)
    model = next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                 if x.startswith("model name"))
    env = dict(build=build,distribution=cfg["name"],gpu=e.GPU,sms=170,cc=[12,0],cpu=model,
               torch_threads=torch.get_num_threads(),python=sys.version.split()[0],
               device_hash=sample["gpu"]["device_hash"],driver=sample["gpu"]["driver_version"],
               pid=os.getpid(),streams=streams,numpy=np.__version__,torch=str(torch.__version__),
               cuda=torch.version.cuda,candidate=log["candidate_so"],cub=log["library_sha256"])
    b.save(folder/"env.json",env)
    b.save(folder/"preparation.json",dict(memory_plan=runner.info,probe_us=probe_us,
           construction_us=construction_us,host=machine.host(),memory=machine.memory(torch)))
    for i in range(12):
        group(folder,runner,env,cfg,counts,i,remaining)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("distribution",choices=["verify","uniform","bgl_profile"],
                     nargs="?",default="verify")
    cli.add_argument("--until",type=int)
    cli.add_argument("--device-hash")
    args = cli.parse_args()
    plan,counts,build = report.verify()
    print(json.dumps(build),flush=True)
    if args.distribution=="verify":
        return
    need(args.until, "deadline required")
    stop = time.monotonic()+args.until-time.time()-plan["reserve"]

    def remaining():
        left = min(stop-time.monotonic(),args.until-time.time()-plan["reserve"])
        if left<1:
            raise TimeoutError("reserve time for retrieval")
        return left

    remaining()
    folder = Path("results").resolve()
    need(not folder.is_relative_to(HERE),"output outside package")
    folder.mkdir()
    b.save(folder/"start.json",dict(distribution=args.distribution,at_ns=time.time_ns(),
                                   until=args.until,device_hash=args.device_hash))
    status = {"exit":1}
    try:
        measure(args,folder,plan,counts,build,remaining)
        status["exit"] = 0
    except BaseException:
        status["traceback"] = traceback.format_exc()
        raise
    finally:
        b.save(folder/"exit.json",dict(ended_ns=time.time_ns(),**status))


if __name__=="__main__":
    main()
