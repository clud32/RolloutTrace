"""Start one compiler and isolated, serial measurement processes. CPU-only by default."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import analysis_cpu as a
import bridge
import candidate
import driver
import machine
import measure as f
from analysis_cpu import d, e, need, report
from host import Histogram
import run as b


def snapshot():
    state = machine.observe()
    allowed = os.sched_getaffinity(0)
    info = Path("/proc/cpuinfo").read_text().split("\n\n")
    mhz = []
    for section in info:
        fields = {k.strip():v.strip() for k,_,v in
                  (line.partition(":") for line in section.splitlines())}
        if int(fields.get("processor",-1)) in allowed and "cpu MHz" in fields:
            mhz.append(float(fields["cpu MHz"]))
    need(mhz, "CPU frequency observation unavailable")
    state.update(available_cpus=len(allowed),mhz=[min(mhz),statistics.median(mhz),max(mhz)])
    return state


def poison(runner,mode):
    # int32 -1 is four FF bytes. Use no torch CPU worker pool in this preparation.
    runner.returned.numpy().fill(-7)
    depth = 2 if mode=="pipeline" else 1
    if mode!="direct":
        for x in runner.stage[:depth]:
            ctypes.memset(x.data_ptr(),255,4*x.numel())
    for i,stream in enumerate(runner.streams[:depth]):
        with runner.torch.cuda.stream(stream):
            runner.slots[i].fill_(-1)
            for row in runner.out[i::depth]:
                row.fill_(-7)
        stream.synchronize()


def window(runner,src,mode,method):
    import numpy as np
    _,us = b.timed(lambda:poison(runner,mode))
    result = runner(src,mode,method)
    row = dict(runner.timing,mode=mode,method=method,prefill=[-1,-7],prepare_us=us,
               cpu_fill="memset-ff/numpy-i32",owner="pinned")
    need(all(x is y and x.is_pinned() for x,y in zip(result,runner.rows,strict=True)), "rows")
    checked = list({slot:j for j,slot in enumerate(row["slots"])}.values())
    ok = all(runner.torch.equal(runner.inputs[mode][j],runner.loaded[j]) for j in checked)
    if mode!="direct":
        ok = ok and all(np.array_equal(runner.views[mode][j].numpy(),src[j].numpy())
                        for j in checked)
    row.update(checked=checked,input_ok=ok,actual=runner.returned.numpy().tolist())
    return row


def probes(libs,torch):
    tests = []
    for lengths in report.sizes():
        runner = Histogram(libs,lengths,resident=True)
        calls = []
        if not lengths:
            need(runner([])==[],"empty")
        else:
            for mode in a.MODES:
                for method in a.METHODS:
                    for rep in range(2):
                        src = [torch.full((n,),17+31*i+rep,dtype=torch.int32)
                               for i,n in enumerate(lengths)]
                        runner.preload(src)
                        bins = [d.reference(x.numpy())["bins"] for x in src]
                        row = f.request(runner,src,mode,method)
                        report.check_window(row,mode,method,runner.info["streams"],bins)
                        calls.append(row)
        tests.append(dict(lengths=lengths,memory_plan=runner.info,calls=calls))
        del runner
    return tests


def group(folder,env,cfg,i,counts,runner,remaining):
    torch = runner.torch
    dev = env["stage"]=="dev"
    seed = cfg["dev_seeds" if dev else "seeds"][i]
    name = cfg["name"]
    key = f"p{env['index']}-{name}-{i:02}"
    with (folder/(key+".jsonl")).open("x",buffering=1) as handle:
        def emit(kind,error=None,**kw):
            record = dict(type=kind,env=env,at_ns=time.time_ns(),distribution=name,
                          index=i,seed=seed,error=error,**kw)
            print(json.dumps(record,allow_nan=False,separators=(",",":")),file=handle)
        try:
            remaining()
            start = snapshot()
            machine.check(start,env,cfg["n"],env["device_hash"])
            values,gen_us = b.timed(lambda:list(d.inputs(cfg,counts,seed)))
            src = [torch.from_numpy(x) for x in values]
            runner.check(src)
            refs,ref_us = b.timed(lambda:[d.reference(x) for x in values])
            hashes = [r["sha256"] for r in refs]
            bins = [r["bins"] for r in refs]
            need(len(set(hashes))==4 and (name=="uniform" or all(y==counts for y in bins)),"input")
            _,copy_us = b.timed(lambda:runner.preload(src))
            for tensor,h in zip(runner.loaded,hashes):
                need(d.digest(memoryview(tensor.cpu().numpy()).cast("B"))==h,"resident copy")
            emit("setup",state=start,memory=machine.memory(torch),refs=refs,
                 generation_us=gen_us,reference_us=ref_us,preload_us=copy_us,
                 pinned=[x.is_pinned() for x in src],
                 pointer_ids=[d.digest(str(x.data_ptr()).encode()) for x in src],
                 streams=runner.info["streams"],ordinary_bytes=sum(x.nbytes for x in values))
            for phase,r,j,mode,pos,method in a.schedule(i,dev):
                remaining()
                row = dict(phase=phase,round=r,mode_position=j,mode=mode,position=pos,
                           method=method,sha256=hashes)
                try:
                    row.update(window(runner,src,mode,method))
                    report.check_window(row,mode,method,runner.info["streams"],bins)
                except BaseException as exc:
                    emit("window",error=repr(exc),**row)
                    raise
                emit("window",**row)
            after = [d.digest(memoryview(x).cast("B")) for x in values]
            need(after==hashes,"host input changed")
            for tensor,h in zip(runner.loaded,hashes):
                need(d.digest(memoryview(tensor.cpu().numpy()).cast("B"))==h,"resident mutation")
            end = snapshot()
            emit("end",state=end,memory=machine.memory(torch),sha256=after)
            machine.check(end,env,0,env["device_hash"])
        except BaseException as exc:
            emit("failure",error=repr(exc))
            raise
    print(key,seed,flush=True)


def preflight(folder,prefix,device,remaining):
    for i in range(3):
        remaining()
        sample = snapshot()
        b.save(folder/f"{prefix}pre-{i}.json",sample)
        need(not sample["compute"],"GPU already in use")
        machine.check(sample,{"gpu":e.GPU},50_000_000,device)
        need(sample["host"]["host_available"]>36*50_000_000+2**30 and
             int(sample["gpu"]["memory.free"])*2**20>48*50_000_000+2**31,"memory margin")
        need(sample["host"]["cpu.max"].split()==["2500000","100000"] and
             sample["available_cpus"]>=24,"expected CPU quota and availability")
        if i<2:
            time.sleep(5)
    return sample


def child(args,folder,build,plan,counts,remaining):
    index = args.child
    prefix = f"p{index}-"
    policy,threads,lo,hi = a.processes(plan,build)[index]
    initial = snapshot()
    b.save(folder/(prefix+"start.json"),initial)
    sample = preflight(folder,prefix,args.device_hash,remaining)
    log = a.libraries(folder,plan)
    cub = bridge.load_cub(folder/"histogram.so",log)
    lib = candidate.load(folder/"candidate.so")
    import numpy as np
    import torch
    if threads is not None:
        torch.set_num_threads(threads)
    actual = torch.get_num_threads()
    need(actual==(104 if threads is None else threads),"thread setting")
    need(torch.cuda.device_count()==1 and torch.cuda.get_device_name(0)==e.GPU and
         torch.cuda.get_device_capability(0)==(12,0) and
         torch.cuda.get_device_properties(0).multi_processor_count==170,"device")
    model = next(s.split(":",1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                 if s.startswith("model name"))
    env = dict(build=build,stage=args.stage,index=index,pid=os.getpid(),policy=policy,
               requested=threads,torch_threads=actual,lo=lo,hi=hi,device_hash=sample["gpu"]["device_hash"],
               gpu=e.GPU,driver=sample["gpu"]["driver_version"],sms=170,cc=[12,0],cpu=model,
               numpy=np.__version__,torch=str(torch.__version__),cuda=torch.version.cuda,
               python=sys.version.split()[0],cub=log["library_sha256"],candidate=log["candidate_so"],
               instructions=d.fh(folder/"instructions.json"))
    b.save(folder/(prefix+"env.json"),env)
    libs = (lib,cub)
    tests,probe_us = b.timed(lambda:probes(libs,torch))
    b.save(folder/(prefix+"probes.json"),dict(tests=tests,probe_us=probe_us))
    for cfg in plan["sets"]:
        torch.cuda.synchronize()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        runner,us = b.timed(lambda:Histogram(libs,[cfg["n"]]*4,resident=True))
        report.binding(runner.info,[cfg["n"]]*4)
        b.save(folder/(prefix+cfg["name"]+".json"),dict(memory_plan=runner.info,
               construction_us=us,host=machine.host(),memory=machine.memory(torch)))
        for i in range(lo,hi):
            group(folder,env,cfg,i,counts,runner,remaining)
        del runner
    torch.cuda.synchronize()
    need(torch.get_num_threads()==actual,"thread count changed")
    end = snapshot()
    machine.check(end,env,0,env["device_hash"])
    b.save(folder/(prefix+"end.json"),end)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("stage",choices=["verify","dev","fixed"],nargs="?",default="verify")
    cli.add_argument("--device-hash")
    cli.add_argument("--until",type=int)
    cli.add_argument("--child",type=int,help=argparse.SUPPRESS)
    args = cli.parse_args()
    plan,counts,build,_ = a.verify()
    if args.child is None:
        print(json.dumps(build),flush=True)
    if args.stage=="verify":
        return
    need(args.stage==build["mode"] and args.until and args.device_hash,"stage, deadline and GPU")
    stop = time.monotonic()+args.until-time.time()-plan["reserve"]

    def remaining():
        left = min(stop-time.monotonic(),args.until-time.time()-plan["reserve"])
        if left<1:
            raise TimeoutError("reserve 210 seconds to retrieve")
        return left

    remaining()
    folder = Path("results").resolve()
    need(not folder.is_relative_to(HERE),"output outside package")
    if args.child is not None:
        need(args.child>=0 and d.load(folder/"start.json")["build"]==build,"wrong process")
        child(args,folder,build,plan,counts,remaining)
        return
    folder.mkdir()
    b.save(folder/"start.json",dict(at_ns=time.time_ns(),stage=args.stage,build=build,
                                   device_hash=args.device_hash,until=args.until))
    status = {"exit":1}
    try:
        preflight(folder,"",args.device_hash,remaining)
        e.c.compile_libs(folder,remaining,{"cub_header":plan["cub_header"]})
        driver.instructions(folder,remaining)
        a.libraries(folder,plan)
        for i,job in enumerate(a.processes(plan,build)):
            need(remaining()>30,"not enough time to launch")
            cmd = [sys.executable,"-I","-B","-u",str(HERE/"trial.py"),args.stage,
                   "--child",str(i),"--until",str(args.until),"--device-hash",args.device_hash]
            start = time.time_ns()
            print("starting",i,job,flush=True)
            r = subprocess.run(cmd,timeout=remaining())
            b.save(folder/f"p{i}-exit.json",dict(command=cmd,code=r.returncode,
                       job=job,start_ns=start,end_ns=time.time_ns()))
            need(r.returncode==0,"subprocess failed")
            print("finished",i,flush=True)
        status["exit"] = 0
    except BaseException:
        status["traceback"] = traceback.format_exc()
        raise
    finally:
        b.save(folder/"exit.json",dict(ended_ns=time.time_ns(),**status))


if __name__=="__main__":
    main()
