"""Loopback-only fixed-arrival HTTP workload for capacity acceptance."""
import argparse
import asyncio
from collections import Counter
import ctypes
from ctypes import wintypes
from datetime import timedelta
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Lock
from time import perf_counter, process_time, sleep

from capacity_input import write_json
from capture_http import capture_bytes, memory_state, process_memory, cpu_ticks
from replay import canonical, stamp, utc

HOST = "127.0.0.1"
GIB = 1024**3
LOAD = {"H0": (20,60,8,0,0,None), "H1": (100,300,32,0.100,8,0.250),
        "H2": (250,600,64,0.150,32,0.350), "M": (250,300,64,0.150,32,0.350)}
PREFIX = b"GET /capacity HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Request-ID: "
END = b"\r\nConnection: keep-alive\r\n\r\n"


class ResourceGuard:
    def __init__(self):
        self.reason = None
        self.low_since = None
        self.lock = Lock()

    def stop(self, reason):
        with self.lock:
            if self.reason is None:
                self.reason = reason

    def observe(self, sample):
        with self.lock:
            if self.reason is not None:
                return
            now = perf_counter()
            if sample["memory_available_bytes"] < 2 * GIB:
                if self.low_since is None:
                    self.low_since = now
                if now - self.low_since >= 10:
                    self.reason = "memory_protection"
            else:
                self.low_since = None
            if sample["disk_free_bytes"] < 20 * GIB or sample["output_bytes"] >= 24 * GIB:
                self.reason = "disk_or_artifact_protection"


def process_counters(pid):
    if not pid:
        return None
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    opened = kernel.OpenProcess(0x1000, False, pid)
    if not opened:
        return None
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        counts = (ctypes.c_ulonglong * 6)()
        cpu = sum((t.dwHighDateTime << 32) | t.dwLowDateTime for t in times[2:]) if (
            kernel.GetProcessTimes(opened, *(ctypes.byref(t) for t in times))) else None
        io = dict(zip(("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes"), counts)) if (
            kernel.GetProcessIoCounters(opened, ctypes.byref(counts))) else None
        return {"pid":pid,"cpu_100ns":cpu,"io_cumulative":io,"memory":process_memory(pid)}
    finally:
        kernel.CloseHandle(opened)


class DiskCounters:
    """Project-volume counters. These do not attribute disk reads to a query."""
    def __init__(self, path):
        self.api = ctypes.WinDLL("pdh")
        handle = ctypes.c_void_p
        self.handle = handle()
        self.counters = {}
        self.api.PdhOpenQueryW.argtypes = [wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(handle)]
        self.api.PdhAddEnglishCounterW.argtypes = [handle, wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(handle)]
        self.api.PdhCollectQueryData.argtypes = [handle]
        self.api.PdhGetFormattedCounterValue.argtypes = [handle, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
        self.api.PdhCloseQuery.argtypes = [handle]
        if self.api.PdhOpenQueryW(None, 0, ctypes.byref(self.handle)):
            return
        for column, name in (("read_latency_s","Avg. Disk sec/Read"),("queue_length","Current Disk Queue Length"),
                             ("read_bytes_s","Disk Read Bytes/sec")):
            counter = handle()
            counter_path = f"\\LogicalDisk({path.drive})\\{name}"
            if not self.api.PdhAddEnglishCounterW(self.handle,counter_path,0,ctypes.byref(counter)):
                self.counters[column] = counter

    def sample(self):
        class Value(ctypes.Structure):
            _fields_ = [("status", wintypes.DWORD), ("number", ctypes.c_double)]

        result = dict.fromkeys(("read_latency_s","queue_length","read_bytes_s"))
        if self.counters and not self.api.PdhCollectQueryData(self.handle):
            for column, counter in self.counters.items():
                value = Value()
                if not self.api.PdhGetFormattedCounterValue(counter, 0x200, None, ctypes.byref(value)) and value.status in (0,1):
                    result[column] = value.number
        return result

    def close(self):
        if self.handle.value:
            self.api.PdhCloseQuery(self.handle)


async def serve(out, wait):
    raw = (out/"server.jsonl").open("xb", buffering=512*1024)
    active = set()

    async def handle(reader, writer):
        active.add(writer)
        try:
            while True:
                header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=15)
                if not header.startswith(PREFIX) or not header.endswith(END):
                    break
                text = header[len(PREFIX):-len(END)]
                if not text.isdigit() or len(text)>9:
                    break
                identifier = int(text)
                arrived = stamp()
                arrival_clock = perf_counter()
                if wait:
                    await asyncio.sleep(wait)
                    remaining = wait - (perf_counter() - arrival_clock)
                    if remaining > 0:
                        await asyncio.to_thread(sleep, remaining)
                code = 503 if identifier % 101 == 100 else 200
                raw.write(canonical({"id":identifier,"received_utc":arrived,"status":code,
                                     "service_wait_s":perf_counter()-arrival_clock}))
                status = b"200 OK" if code == 200 else b"503 Controlled"
                writer.write(b"HTTP/1.1 "+status+b"\r\nContent-Length: 0\r\nConnection: keep-alive\r\n\r\n")
                await writer.drain()
        except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass
        finally:
            active.discard(writer)
            writer.close()

    try:
        sock = await asyncio.start_server(handle,HOST,0,limit=4096,backlog=128)
        async with sock:
            write_json(out/"service-ready.json",{"port":sock.sockets[0].getsockname()[1],"pid":os.getpid(),"utc":stamp()})
            await asyncio.to_thread(sys.stdin.buffer.readline)
        for writer in active:
            writer.close()
    finally:
        raw.close()


def snapshot(root, pid, whole=None):
    avail, total = memory_state()
    return {"utc":stamp(),"memory_available_bytes":avail,"memory_total_bytes":total,"disk_free_bytes":shutil.disk_usage(root).free,
            "output_bytes":capture_bytes(whole or root),"host_cpu_ticks":cpu_ticks(),"driver_cpu_s":process_time(),
            "driver_process":process_counters(os.getpid()),"service_process":process_counters(pid)}


def sampling_error(error, operation):
    return {"utc":stamp(),"operation":operation,"error":type(error).__name__,
            "message":str(error),"errno":error.errno,"winerror":getattr(error,"winerror",None),
            "filename":error.filename,"guard":"resource_sampling_io"}


async def start_resources(out, high, whole):
    first = await asyncio.to_thread(snapshot,out,None,whole)
    await asyncio.sleep(30)
    second = await asyncio.to_thread(snapshot,out,None,whole)
    write_json(out/"resources-start.json",{"samples":[first,second],"gap_s":30})
    memory,disk = (6,40) if high else (4,25)
    return all(q["memory_available_bytes"]>=memory*GIB and q["disk_free_bytes"]>=disk*GIB for q in (first,second))


async def collect(out, label, ready, *, profile=None, mixed=None, artifact_root=None, guard=None):
    rate,duration,cap,wait,floor,p95_limit=profile or LOAD[label]
    guard = guard or ResourceGuard()
    inflight=0
    peak=0
    status=[]
    idle=asyncio.Queue()
    for _ in range(cap):
        idle.put_nowait(None)
    pending=set()
    log=(out/"client.jsonl").open("wb",buffering=512*1024)
    resource=(out/"resources.jsonl").open("wb",buffering=32*1024)
    mixed_task=None
    disk=DiskCounters(out)
    origin=perf_counter()
    workload_started_utc=stamp()

    async def sample():
        prev_cpu=None
        while True:
            try:
                current=await asyncio.to_thread(snapshot,out,ready["pid"],artifact_root)
            except OSError as error:
                guard.stop("resource_sampling_io")
                resource.write(canonical(sampling_error(error,"host_snapshot")))
                return
            now=perf_counter()
            current.update(elapsed_s=now-origin,inflight=inflight)
            current["disk_volume"]=disk.sample()
            cpu=current["host_cpu_ticks"]
            if cpu and prev_cpu:
                work=cpu[1]-prev_cpu[1]
                current["host_cpu_busy_percent"]=None if not work else 100*(1-(cpu[0]-prev_cpu[0])/work)
            prev_cpu=cpu
            resource.write(canonical(current))
            guard.observe(current)
            await asyncio.sleep(max(0,origin+(math.floor(now-origin)+1)-perf_counter()))

    async def request(identifier, conn, started):
        nonlocal inflight
        code=None
        try:
            async with asyncio.timeout(3.0):
                if conn is None:
                    conn=await asyncio.open_connection(HOST,ready["port"],limit=4096)
                reader,writer=conn
                writer.write(PREFIX+str(identifier).encode()+END)
                await writer.drain()
                response=await reader.readuntil(b"\r\n\r\n")
                code=int(response.split(b" ",2)[1])
            outcome="http" if code == (503 if identifier % 101 == 100 else 200) else "unexpected_http"
        except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ValueError, IndexError) as err:
            if conn:
                conn[1].close()
            conn=None
            outcome="timeout" if isinstance(err,asyncio.TimeoutError) else "transfer_error"
        finally:
            inflight-=1
            idle.put_nowait(conn)
        latency=perf_counter()-started
        status.append((outcome,code,latency,identifier))
        log.write(canonical({"id":identifier,"result":outcome,"status":code,"send_elapsed_s":started-origin,
                             "end_elapsed_s":perf_counter()-origin,"latency_s":latency}))

    monitor=asyncio.create_task(sample())
    try:
        for i in range(rate*duration):
            due=origin+i/rate
            delay = due - perf_counter()
            if delay > 0:
                await asyncio.to_thread(sleep, delay)
            if monitor.done():
                monitor.result()
            if guard.reason:
                break
            if mixed and i==rate*60:
                scheduled=(utc(workload_started_utc)+timedelta(seconds=60)).isoformat().replace("+00:00","Z")
                mixed_task=asyncio.create_task(mixed(scheduled))
            try:
                conn=idle.get_nowait()
            except asyncio.QueueEmpty:
                status.append(("not_issued",None,None,i))
                log.write(canonical({"id":i,"result":"not_issued","due_elapsed_s":i/rate}))
                continue
            if perf_counter()>due+1/rate:
                idle.put_nowait(conn)
                status.append(("scheduler_missed",None,None,i))
                log.write(canonical({"id":i,"result":"scheduler_missed","due_elapsed_s":i/rate}))
                continue
            inflight+=1
            peak=max(peak,inflight)
            task=asyncio.create_task(request(i,conn,perf_counter()))
            pending.add(task)
            task.add_done_callback(pending.discard)
        if not guard.reason:
            await asyncio.to_thread(sleep, max(0,origin+duration-perf_counter()))
        await asyncio.gather(*pending)
        while not idle.empty():
            conn = idle.get_nowait()
            if conn is not None:
                conn[1].close()
        ended=perf_counter()
        workload_ended_utc=stamp()
        if mixed_task:
            await mixed_task
    finally:
        monitor.cancel()
        await asyncio.gather(monitor,return_exceptions=True)
        log.close()
        resource.close()
        disk.close()
    return status,peak,guard.reason,ended-origin,workload_started_utc,workload_ended_utc


def nearest(samples, p):
    return sorted(samples)[math.ceil(p*len(samples))-1] if samples else None


async def run_http(out, label, *, mixed=None, diagnostic=None, artifact_root=None, guard=None):
    out=out.resolve()
    out.mkdir(parents=True)
    profile=diagnostic or LOAD[label]
    rate,duration,cap,wait,floor,latency=profile
    ready=False
    if diagnostic is None and not await start_resources(out,label in ("H2","M"),artifact_root):
        write_json(out/"summary.json",{"stage":label,"status":"prestart_resource_block","planned":rate*duration,"received":0})
        return 3
    env={**os.environ,"PYTHONUTF8":"1"}
    proc=subprocess.Popen([sys._base_executable,"-B",str(Path(__file__).resolve()),"--serve",str(out),"--delay",str(wait)],
                         env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            try:
                ready=json.loads((out/"service-ready.json").read_bytes())
                break
            except (FileNotFoundError, json.JSONDecodeError):
                await asyncio.sleep(0.025)
        if ready is False:
            raise RuntimeError("Loopback service did not bind")
        status,peak,stopped,elapsed,started_utc,ended_utc=await collect(
            out,label,ready,profile=profile,mixed=mixed,artifact_root=artifact_root,guard=guard)
    finally:
        if proc.poll() is None:
            proc.stdin.write(b"\n")
            proc.stdin.flush()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(5)
        proc.stdin.close()
    counts=Counter(r[0] for r in status)
    sent={i:code for kind,code,_,i in status if kind=="http"}
    observed = {}
    duplicates = 0
    downstream_waits = []
    with (out/"server.jsonl").open("rb") as stream:
        for line in stream:
            item = json.loads(line)
            duplicates += item["id"] in observed
            observed[item["id"]] = item["status"]
            downstream_waits.append(item["service_wait_s"])
    joint=sum(observed.get(i)==status for i,status in sent.items())
    during=[row["inflight"] for line in (out/"resources.jsonl").read_bytes().splitlines()
            if 10<=(row:=json.loads(line)).get("elapsed_s",-1)<=duration-10]
    completed={identifier:dt for kind,_,dt,identifier in status if kind=="http"}
    samples=[completed.get(identifier,3.0) for identifier in range(rate*duration)]
    p50=nearest(during,0.50)
    p95=nearest(samples,0.95)
    bad=sum(counts[key] for key in ("unexpected_http","timeout","transfer_error"))
    success=proc.returncode==0 and stopped is None and bool(observed) and not duplicates and elapsed>=duration
    if latency is not None:
        success=success and len(observed)>=rate*duration*.99 and bad<=rate*duration*.005
        success=success and p50 is not None and p50>=floor and p95 is not None and p95<=latency
    summary={"stage":label,"diagnostic":diagnostic is not None,"passed":success and joint/len(observed)>=.999,
             "planned":rate*duration,"elapsed_s":elapsed,"issue_rate":rate,"nominal_duration_s":duration,"max_inflight":peak,
             "steady_inflight_p50":p50,"latency_p95_s":p95,"received":len(observed),"correlated":joint,"outcomes":dict(counts),
             "server_status":dict(Counter(observed.values())),"duplicate_server_ids":duplicates,
             "started_utc":started_utc,"ended_utc":ended_utc,
             "downstream_wait_config_s":wait,"downstream_wait_p50_s":nearest(downstream_waits,.50),
             "downstream_wait_p95_s":nearest(downstream_waits,.95),
             "unplanned_due_protection":rate*duration-len(status),"latency_denominator":len(samples),
             "guard":stopped,"service":ready,"service_exit_code":proc.returncode}
    write_json(out/"summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False))
    return 0 if summary["passed"] else 3


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--serve",type=Path,required=True)
    parser.add_argument("--delay",type=float,required=True)
    args=parser.parse_args()
    asyncio.run(serve(args.serve,args.delay))
