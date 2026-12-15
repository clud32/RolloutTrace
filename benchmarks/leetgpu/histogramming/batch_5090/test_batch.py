"""Device-free protocol checks. Synthetic observations never enter real ledgers."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import batch
import stats


class Array:
    def __init__(self, v):
        self.v = v

    def fill_(self, value):
        self.v.fill(value)

    def copy_(self, src, non_blocking=False):
        assert non_blocking
        np.copyto(self.v, src.v)

    def __getitem__(self, k):
        return Array(self.v[k])

    def cpu(self):
        return self

    def numpy(self):
        return self.v

    def tolist(self):
        return self.v.tolist()


class Test(unittest.TestCase):
    def test_modes(self):
        class Stream:
            def __init__(self, index):
                self.cuda_stream = index
                self.syncs = 0

            def synchronize(self):
                self.syncs += 1

        class Event:
            def record(self, stream):
                assert stream.cuda_stream == 11

            def elapsed_time(self, other):
                return .12

        @contextmanager
        def enter(stream):
            active.append(stream.cuda_stream)
            yield
            active.pop()

        def invoke(mode, j):
            self.assertEqual(active[-1], 11 + (j % 2 if mode == "double" else 0))
            self.assertTrue(np.all(x.output[mode][j].v == -7))
            x.output[mode][j].v[:] = np.bincount(x.gpu[mode][j].v, minlength=256)

        self.assertEqual(batch.slots_for("double",5),[0,1,0,1,0])
        self.assertEqual(batch.slots_for("single",3),[0,0,0])
        self.assertRaises(ValueError,batch.slots_for,"unknown",2)
        for sizes in stats.probe_sizes()+[[4097]*4]:
            active = []
            x = batch.Batch.__new__(batch.Batch)
            x.torch = SimpleNamespace(cuda=SimpleNamespace(stream=enter),
                                      equal=lambda a,b: np.array_equal(a.v,b.v))
            x.count = len(sizes)
            x.lengths = sizes
            if not sizes:
                self.assertEqual(x.window("double","cub"),[])
                continue
            x.streams = [Stream(11),Stream(12)]
            x.events = [Event(),Event()]
            x.host = [Array(np.full(n,1+j,np.int32)) for j,n in enumerate(sizes)]
            x.actual_host = Array(np.empty((x.count,256),np.int32))
            x.host_rows = [x.actual_host[j] for j in range(x.count)]
            x.reference = [Array(a.v.copy()) for a in x.host]
            x.gpu, x.output, x.bound = {}, {}, {}
            for mode in stats.MODES:
                slots = batch.slots_for(mode,x.count)
                storage = [Array(np.empty(max(sizes),np.int32)) for _ in range(max(slots)+1)]
                x.gpu[mode] = [storage[k][:n] for k,n in zip(slots,sizes)]
                x.output[mode] = [Array(np.empty(256,np.int32)) for _ in sizes]
                x.bound[mode] = {m:[lambda j=j,mode=mode: invoke(mode,j) for j in range(x.count)]
                                 for m in stats.METHODS}
            x.prepare()
            for mode in stats.MODES:
                for m in stats.METHODS:
                    before = [v.syncs for v in x.streams]
                    row = x.window(mode,m)
                    self.assertTrue(row["input_ok"])
                    self.assertEqual(row["actual"], [stats.reference(a.v)["bins"] for a in x.host])
                    self.assertEqual([v.syncs-n for v,n in zip(x.streams,before)],
                                     [2,2 if mode=="double" else 0])
                if mode!="resident" and min(sizes)>=256:
                    self.assertEqual(x.window(mode,"copy")["copy_hash"],
                                     [stats.reference(a.v)["sample_hash"] for a in x.host])

    def test_generation(self):
        p, counts = stats.spec()
        self.assertEqual(sum(a>0 for a in counts),151)
        cfg = p["configs"][1]
        # The public frequency table alone is sufficient.
        hashes = []
        for x in stats.inputs(cfg, counts, cfg["seeds"][0]):
            r = stats.reference(x)
            self.assertEqual(r["bins"],counts)
            hashes.append(r["sha256"])
        self.assertEqual(len(set(hashes)),4)
        self.assertEqual(hashes,[stats.reference(x)["sha256"]
                                 for x in stats.inputs(cfg,counts,cfg["seeds"][0])])

    def test_pairs(self):
        cfg = {"name":"uniform","n":512,"seeds":list(range(12))}
        env = {"streams":[11,12],"device_hash":"fixture"}
        groups = []
        for i in range(12):
            base = dict(seed=i,index=i,n=512,env=env,error=None)
            state = dict(state={"gpu":{"device_hash":"fixture"}},memory={"free_bytes":100})
            refs = [stats.reference(x) for x in stats.inputs(cfg,None,i)]
            hashes = [r["sha256"] for r in refs]
            rows = [dict(base,type="setup",refs=refs,generate_us=[1]*4,
                         pin_copy_us=[1]*4,cpu_us=[1]*4,**state)]
            for phase,rnd,pos,mode,slot,variant in stats.schedule(i):
                streams = env["streams"][:2 if mode=="double" else 1]
                w = (100 if variant=="candidate" else 125) * (100 if rnd==2 else 1)
                record = dict(base,type="window",phase=phase,round=rnd,mode_position=pos,
                              mode=mode,position=slot,variant=variant,streams=streams,completed=streams,
                              input_sha256=hashes,input_ok=True,prefill=-7,wall_us=w,wall_ns=1000*w,
                              batch_us=w/4,event_us=125 if mode=="resident" else None,event_ms=.125 if mode=="resident" else None,
                              checked_indices={"resident":[0,1,2,3],"single":[3],"double":[2,3]}[mode],
                              actual=[v["bins"].copy() for v in refs],copy_hash=[v["sample_hash"] for v in refs])
                rows.append(record)
            rows.append(dict(base,type="end",sha256_after=hashes,**state))
            groups.append(stats.validate(rows,env,cfg,None,i,True))
        r = stats.aggregate(groups,cfg)
        self.assertEqual(r["modes"]["resident"]["candidate"]["us"],25)
        self.assertAlmostEqual(r["modes"]["double"]["comparison"]["median_paired_reduction"],.2)
        self.assertFalse(stats.compare([1]*9+[3]*3,[2]*12)["consistent"])
        self.assertTrue(stats.compare([1]*10+[3]*2,[2]*12)["consistent"])
        self.assertEqual(sum(k[0]=="measured" for k in stats.schedule(0))*24,432)
        for mode in range(3):
            order = Counter(k[5] for i in range(12) for k in stats.schedule(i)
                            if k[0]=="measured" and k[3]==stats.MODES[mode] and k[4]==0)
            self.assertEqual(order,{"candidate":18,"cub":18})
        for fail in (lambda a:a.pop(20),lambda a:a.insert(20,a[20]),lambda a:a[20].update(wall_us=0),
                     lambda a:a[20].update(actual=a[20]["actual"][::-1]),
                     lambda a:a[20].update(completed=[]),lambda a:a[20].update(input_ok=False),
                     lambda a:a[20].update(batch_us=5),lambda a:a[20].update(index=77),
                     lambda a:a[20].update(checked_indices=[]),
                     lambda a:a[20].update(env={"device_hash":"other"})):
            bad=deepcopy(rows)
            fail(bad)
            with self.assertRaises(ValueError):
                stats.validate(bad,env,cfg,None,11,True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    unittest.main(verbosity=2)
