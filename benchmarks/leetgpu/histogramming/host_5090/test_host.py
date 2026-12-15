"""CPU-only tests of the actual dispatcher with deferred copies and slot guards."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import host
import report


class Test(unittest.TestCase):
    def test_driver(self):
        class Event:
            def __init__(self):
                self.pending = None

            def record(self,stream):
                self.pending = stream,len(stream.work)

            def synchronize(self):
                stream,n = self.pending
                stream.finish(n)

            def elapsed_time(self,end):
                return .25

        class Stream:
            def __init__(self,ident):
                self.cuda_stream = ident
                self.work = []
                self.index = 0
                self.wait = 0

            def finish(self,n):
                while self.index<n:
                    self.work[self.index]()
                    self.index += 1

            def synchronize(self):
                self.finish(len(self.work))
                self.wait += 1

        @contextmanager
        def current(stream):
            active.append(stream)
            yield
            active.pop()

        class Buffer:
            def __init__(self,v):
                self.v = v

            def copy_(self,src,non_blocking=False):
                if non_blocking:
                    active[-1].work.append(lambda:np.copyto(self.v,src.v))
                else:
                    np.copyto(self.v,src.v)

        active = []
        for sizes in report.sizes()+[[4097]*4]:
            for mode in host.MODES:
                x = host.Histogram.__new__(host.Histogram)
                x.count = len(sizes)
                x.torch = SimpleNamespace(cuda=SimpleNamespace(stream=current))
                if not sizes:
                    x.failed = False
                    self.assertEqual(x([],mode),[])
                    continue
                x.done = [Event(),Event()]
                x.streams = [Stream(9),Stream(10)]
                x.clock = [Event(),Event()]
                cpu = [Buffer(np.full(n,10+j,np.int32)) for j,n in enumerate(sizes)]
                x.rows = [Buffer(np.full(256,-7,np.int32)) for _ in sizes]
                x.out = [Buffer(np.full(256,-7,np.int32)) for _ in sizes]
                slots = host.layout(mode,x.count)
                def buf():
                    space = [np.full(max(sizes),-1,np.int32) for _ in range(max(slots)+1)]
                    return [Buffer(space[i][:n]) for i,n in zip(slots,sizes)]
                x.views = {mode:buf()}
                x.inputs = {mode:cpu if mode=="resident" else buf()}
                def calculate(j):
                    def complete():
                        x.out[j].v[:] = np.bincount(x.inputs[mode][j].v,minlength=256)
                    active[-1].work.append(complete)
                x.calls = {mode:{"adaptive":[lambda j=j:calculate(j) for j in range(x.count)]}}
                streams = x.streams[:2 if mode=="pipeline" else 1]
                rows = x._run(cpu,mode,"adaptive",streams)
                self.assertEqual([a.v.tolist() for a in rows],
                                 [np.bincount(src.v,minlength=256).tolist() for src in cpu])
                self.assertEqual([a.wait for a in streams],[1]*len(streams))
                self.assertEqual(active,[])

    def test_protocol(self):
        for i in range(12):
            schedule = [v for v in report.schedule(i) if v[0]=="measured"]
            self.assertEqual(len(schedule),36)
            self.assertEqual(Counter((v[3],v[5]) for v in schedule if v[4]==0),
                             {(m,k):1 for m in host.MODES for k in host.METHODS})
        self.assertEqual(report.grid(50_000_000),1360)
        self.assertEqual(report.grid(4_747_963),580)
        self.assertEqual(host.layout("pipeline",5),[0,1,0,1,0])
        self.assertRaises(ValueError,host.layout,"wrong",4)
        fast = [[1,2,4]]*10+[[4,4,5]]*2
        slow = [[3,3,3]]*12
        self.assertTrue(report.compare(fast,slow)["consistent"])
        self.assertEqual(report.compare(fast,slow)["wins_36"],20)
        self.assertFalse(report.compare(fast[1:]+[[4,4,5]],slow)["consistent"])
        self.assertRaises(ValueError,report.compare,fast[1:],slow)

    def test_bad_results(self):
        bins = [[4097 if i==j else 0 for i in range(256)] for j in range(4)]
        data = dict(mode="pipeline",method="cub",slots=[0,1,0,1],synchronized=[7,8],
                    active_pinned_inputs=2,h2d_events=4,waits=2,input_ok=True,prefill=[-1,-7],
                    checked=[2,3],owner="pinned",actual=bins,wall_ns=1200,wall_us=1.2,batch_us=.3,
                    event_ms=None,event_us=None)
        def audit(row):
            report.check_window(row,"pipeline","cub",[7,8],bins)
        audit(data)
        for key,value in dict(synchronized=[7],active_pinned_inputs=4,h2d_events=2,waits=0,
                              batch_us=1.2,actual=bins[::-1],prefill=[0,0],checked=[3],
                              event_us=1,input_ok=False,owner="device",slots=[0,1,2,3]).items():
            with self.assertRaises(ValueError):
                audit(dict(data,**{key:value}))


if __name__=="__main__":
    unittest.main(verbosity=2)
