"""CPU fixtures for scheduling, single-thread sentinels and comparisons."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from contextlib import nullcontext
import unittest

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analysis_cpu as a
import trial


class Test(unittest.TestCase):
    def test_schedule(self):
        plan = json.loads((Path(__file__).parent/"010-G-plan.json").read_bytes())
        self.assertEqual(a.d.fh(Path(__file__).parent/"010-G-plan.json"),a.PLAN)
        development = a.processes(plan,dict(mode="dev"))
        fixed = a.processes(plan,dict(mode="fixed",chosen=8))
        self.assertEqual([x[1] for x in development],[1,4,8,16,24])
        self.assertEqual([x[1] for x in fixed],[None,8,8,None])
        for jobs,dev,total in [(development,True,240),(fixed,False,1152)]:
            count = 0
            for policy,t,lo,hi in jobs:
                for i in range(lo,hi):
                    seq = [key for key in a.schedule(i,dev) if key[0]=="measured"]
                    for mode in (["pipeline"] if dev else a.MODES):
                        for method in a.METHODS:
                            self.assertEqual(sum(k[3:]==(mode,0,method) for k in seq),2)
                    count += 2*len(seq)
            self.assertEqual(total,count)
        for spec in plan["sets"]:
            self.assertFalse(set(spec["seeds"])&set(spec["dev_seeds"]))

    def test_comparison(self):
        a1 = [[1,2,3,20]]*10 + [[8,9,10,11]]*2
        b = [[3,4,5,6]]*12
        result = a.compare(a1,b)
        self.assertEqual(result["wins_by_half"],[6,4])
        self.assertEqual(result["wins_48"],30)
        self.assertTrue(result["consistent"])
        self.assertFalse(a.compare(a1[1:]+[[20]*4],b)["consistent"])
        self.assertRaises(ValueError,a.compare,a1[:-1],b)
        row = {"raw":{"pipeline":{"cub":[4]*4,"adaptive":[1]*4}}}
        ranking = a.rank([dict(data={"u":[row]*3,"b":[row]*3},env={"torch_threads":n})
                          for n in (24,1)])
        self.assertEqual(ranking[0]["threads"],1)
        self.assertEqual(ranking[0]["geomean_us"],2)

    def test_sentinel(self):
        class Array:
            def __init__(self):
                self.arr = np.arange(257,dtype=np.int32)

            def fill_(self,v):
                self.arr.fill(v)

            def numpy(self):
                return self.arr

            def data_ptr(self):
                return self.arr.ctypes.data

            def numel(self):
                return self.arr.size

        for mode in a.MODES:
            mock = SimpleNamespace(torch=SimpleNamespace(cuda=SimpleNamespace(stream=lambda s:nullcontext())),
                     streams=[SimpleNamespace(synchronize=lambda:None) for _ in range(2)],
                     returned=Array(),slots=[Array(),Array()],stage=[Array(),Array()],
                     out=[Array() for _ in range(4)])
            trial.poison(mock,mode)
            self.assertTrue(all((v.arr==-7).all() for v in mock.out+[mock.returned]))
            self.assertTrue((mock.slots[0].arr==-1).all())
            self.assertEqual([(v.arr==-1).all() for v in mock.stage],
                             [mode!="direct",mode=="pipeline"])


if __name__=="__main__":
    unittest.main(verbosity=2)
