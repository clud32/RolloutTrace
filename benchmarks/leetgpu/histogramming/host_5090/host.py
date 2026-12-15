"""Host batch interface and the sole execution path for host measurements."""
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if not (HERE/"BUILD.json").exists():
    sys.path.extend(str(HERE.parent/sub) for sub in
                    ("adaptive_5090","batch_5090","cuda_5090","bench_5090"))
import adaptive
import bridge
import candidate
import run as b
from summary import require

MODES = ("resident","direct","staged","pipeline")
METHODS = ("adaptive","fixed29","cub")


def layout(mode, count):
    require(mode in MODES and type(count) is int and count>=0, "invalid mode or count")
    return [j if mode=="resident" else j%2 if mode=="pipeline" else 0 for j in range(count)]


class Histogram:
    """Reusable single-caller object. Output rows are borrowed until the next call."""
    def __init__(self, libraries, sizes, *, resident=False):
        import torch
        self.torch = torch
        self.sizes = tuple(sizes)
        self.count = len(sizes)
        self.ready = None
        self.failed = False
        self.timing = {}
        self.info = {}
        if not self.count:
            return
        require(all(type(n) is int and 0<n<=500_000_000 for n in sizes), "input lengths")
        self.streams = [torch.cuda.Stream(device=0) for _ in range(2)]
        ids = [a.cuda_stream for a in self.streams]
        require(len(set(ids))==2 and all(ids), "two non-default streams")
        self.done = [torch.cuda.Event() for _ in self.streams]
        self.clock = b.timers(torch,self.streams[0]) if resident else None
        for ev,stream in zip(self.done,self.streams):
            ev.record(stream)
        device = self.streams[0].device
        cap = max(sizes)
        start = time.perf_counter_ns()
        self.stage = [torch.empty(cap,dtype=torch.int32,pin_memory=True) for _ in range(2)]
        self.returned = torch.empty((self.count,256),dtype=torch.int32,pin_memory=True)
        self.rows = list(self.returned.unbind())
        pinned_us = (time.perf_counter_ns()-start)/1000
        require(all(t.is_pinned() for t in self.stage+self.rows),"pinned buffers")
        bridge.disjoint(*self.rows,*self.stage)
        start = time.perf_counter_ns()
        self.slots = [torch.empty(cap,device=device,dtype=torch.int32) for _ in range(2)]
        self.loaded = [torch.empty(n,device=device,dtype=torch.int32) for n in sizes] if resident else []
        self.out = [torch.empty(256,device=device,dtype=torch.int32) for _ in sizes]
        bridge.disjoint(*self.slots,*self.loaded,*self.out)
        self.workspace = torch.empty(0,dtype=torch.uint8,device=device)
        device_us = (time.perf_counter_ns()-start)/1000
        self.calls,self.views,self.inputs = {},{},{}
        self.binding = {}
        # Direct and staged share a stream, device addresses, output rows and all callable objects.
        for mode in (["resident"] if resident else [])+["direct","pipeline"]:
            self.inputs[mode] = []
            self.views[mode] = []
            self.binding[mode] = []
            self.calls[mode] = {v:[] for v in METHODS}
            for j,slot in enumerate(layout(mode,self.count)):
                stream = self.streams[slot if mode=="pipeline" else 0]
                n,dst = sizes[j],self.out[j]
                x = self.loaded[j] if mode=="resident" else self.slots[slot][:n]
                self.inputs[mode].append(x)
                if mode!="resident":
                    self.views[mode].append(self.stage[slot][:n])
                with torch.cuda.stream(stream):
                    lib,ref = libraries
                    args = (lib,x,dst,self.workspace,stream)
                    new,u = b.timed(lambda:adaptive.frozen(*args))
                    fixed,v = b.timed(lambda:candidate.Bound(*args,adaptive.CONFIG))
                    cub,w = b.timed(lambda:bridge.CubCall(ref,torch,x,dst,stream))
                require(new.args[:-1]==fixed.args[:-1] and new.args[0]==x.data_ptr() and
                        new.args[1]==dst.data_ptr() and new.args[5]==stream.cuda_stream and
                        new.args[6]==9 and cub.stream==stream.cuda_stream,"binding")
                for key,call in zip(METHODS,(new,fixed,cub)):
                    self.calls[mode][key].append(call)
                self.binding[mode].append(dict(adaptive_us=u,fixed29_us=v,cub_us=w,
                    cub_bytes=cub.size,alignment=x.data_ptr()%16,adaptive=new.args[-1],
                    fixed29=fixed.args[-1],stream=stream.cuda_stream))
        bridge.disjoint(*(call.storage for row in self.calls.values() for call in row["cub"]))
        self.views["staged"] = self.views["direct"]
        self.calls["staged"] = self.calls["direct"]
        self.inputs["staged"] = self.inputs["direct"]
        self.binding["staged"] = self.binding["direct"]
        torch.cuda.synchronize(device)
        self.info = dict(binding=self.binding,streams=ids,pin_allocate_us=pinned_us,
                         device_allocate_us=device_us,device_inputs=2,resident_inputs=len(self.loaded),
                         pinned_inputs=2,pinned_input_bytes=8*cap,pinned_output_bytes=1024*self.count,
                         pinned_output=self.returned.is_pinned(),independent_rows=True,
                         cub_workspaces=(2+int(resident))*self.count,cuda_workspace_bytes=0)

    def check(self, host):
        require(not self.failed and len(host)==self.count, "failed object or batch count")
        if self.count:
            require(all(not x.is_cuda and x.device.type=="cpu" and x.dtype==self.torch.int32
                        and x.is_contiguous() and x.ndim==1 and x.numel()==n and not x.is_pinned()
                        for x,n in zip(host,self.sizes)), "use ordinary contiguous CPU int32 rows")
            bridge.disjoint(*host,*self.rows,*self.stage)

    def preload(self, host):
        """Opt-in resident control only. Never used by direct, staged or pipeline."""
        self.check(host)
        require(self.count and self.loaded, "enable resident control first")
        stream = self.streams[0]
        with self.torch.cuda.stream(stream):
            for x,src in zip(self.loaded,host):
                x.copy_(src,non_blocking=True)
        stream.synchronize()
        self.ready = tuple(x.data_ptr() for x in host)

    def poison(self, mode):
        """Benchmark setup, excluded from elapsed time. Never pre-stage real input."""
        self.returned.fill_(-7)
        count = 2 if mode=="pipeline" else 1
        if mode in ("staged","pipeline"):
            for slot in self.stage[:count]:
                slot.fill_(-1)
        for i,stream in enumerate(self.streams[:count]):
            with self.torch.cuda.stream(stream):
                if mode!="resident":
                    self.slots[i].fill_(-1)
                for dst in self.out[i::count]:
                    dst.fill_(-7)
            stream.synchronize()

    def __call__(self, host, mode="pipeline", method="adaptive"):
        self.check(host)
        require(mode in MODES and method in METHODS, "unknown request")
        if not self.count:
            return []
        if mode=="resident":
            require(self.ready==tuple(x.data_ptr() for x in host), "preload first")
        streams = self.streams[:2 if mode=="pipeline" else 1]
        try:
            return self._run(host,mode,method,streams)
        except BaseException:
            self.failed = True
            for stream in streams:
                stream.synchronize()
            raise

    def _run(self, host, mode, method, streams):
        calls = self.calls[mode][method]
        slots = layout(mode,self.count)
        x = self.inputs[mode]
        staged = mode in ("staged","pipeline")
        if mode=="resident":
            with self.torch.cuda.stream(streams[0]):
                self.clock[0].record(streams[0])
                start = time.perf_counter_ns()
                for call in calls:
                    call()
                self.clock[1].record(streams[0])
                streams[0].synchronize()
                ns = time.perf_counter_ns()-start
            event = self.clock[0].elapsed_time(self.clock[1])
            result = self.out
        else:
            depth = len(streams)
            views = self.views[mode]
            start = time.perf_counter_ns()
            for j,src in enumerate(host):
                slot = slots[j]
                stream = streams[slot]
                if staged:
                    if j>=depth:
                        self.done[slot].synchronize()
                    views[j].copy_(src)
                    src = views[j]
                with self.torch.cuda.stream(stream):
                    x[j].copy_(src,non_blocking=True)
                    if staged:
                        self.done[slot].record(stream)
                    calls[j]()
                    self.rows[j].copy_(self.out[j],non_blocking=True)
            for stream in streams:
                stream.synchronize()
            ns = time.perf_counter_ns()-start
            result = self.rows
            event = None
        self.timing = dict(wall_ns=ns,wall_us=ns/1000,batch_us=ns/1000/self.count,
                           event_ms=event,event_us=None if event is None else event*1000,
                           slots=slots,active_pinned_inputs=len(streams) if staged else 0,
                           h2d_events=self.count if staged else 0,
                           waits=max(0,self.count-len(streams)) if staged else 0,
                           synchronized=[v.cuda_stream for v in streams])
        return result
