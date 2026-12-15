"""CPU fixtures, separate from all device measurements."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import protocol as p
from protocol import adaptive as a, s
import score


class Test(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(a.grid(1000000,16,170,None)["idle"],871)
        self.assertEqual(a.grid(1000000,16,170,1)["launched"],489)
        for k in (None,1,2,4):
            for addr in (4,16):
                for n in (0,1,3,4,2047,2048,2049,4095,4096,4097,524289,10**6,50*10**6,500*10**6):
                    self.assertEqual(a.grid(n,addr,170,k),score.expected_grid(n,addr%16,k))
            self.assertEqual(a.grid(50_000_000,16,170,k)["launched"],1360)
        for args in [(-1,16,170,1),(0,2,170,2),(100,16,170,3),(100,16,0,4)]:
            self.assertRaises(ValueError,a.grid,*args)

    def test_edges(self):
        total = 0
        for v,shift,label in p.edges():
            total += 1
            digest,counts = p.edge_reference(v)
            self.assertEqual(sum(counts),int(((v>=0)&(v<256)).sum()))
            for k in (None,1,2,4):
                self.assertEqual(a.grid(len(v),16+4*shift,170,k),score.expected_grid(len(v),shift,k))
        self.assertEqual(total,32)

    def test_design(self):
        plan = p.plan()
        for stage,count in zip(p.STAGES,[1152,486,486,45,495]):
            cases,seeds,order,r = p.design(plan,stage)
            self.assertEqual(len(cases)*len(seeds)*len(order)*r,count)
            seq = [key for i in range(len(seeds)) for key in p.schedule(order,i,r,False)
                   if key[0]=="measured"]
            for x in order:
                for j in range(len(order)):
                    self.assertEqual(sum(v[2:]==(j,x) for v in seq),len(seeds)*r//len(order))
        self.assertEqual(plan["first"]["order"],list(reversed(plan["repeat"]["order"])))
        self.assertEqual(len(set(plan["tune"]["seeds"]+plan["first"]["seeds"]+
                                 plan["repeat"]["seeds"])),15)
        med = dict(fixed29=[2]*3,k1=[2]*3,k2=[1]*3,k4=[1]*3)
        rank = score.ranking([{"wall_us":{"seed_medians":med}}]*12)
        self.assertEqual([x["k"] for x in rank],[2,4,1])

    def test_damage(self):
        env = dict(gpu=p.GPU,device_hash="fixture",stream=7,seeds=[17],rounds=9,stage="first",
                   build={"k":1},order=["adaptive","fixed29","cub"])
        state = dict(state={"gpu":{"device_hash":"fixture","name":p.GPU}},
                     seconds_left=300,memory={"peak_bytes":7000,"free_bytes":1000})
        base = dict(error=None,index=0,env=env,at_ns=1)
        rows = [dict(base,type="start",**state)]
        h,bins = s.reference(s.generate(4097,"uniform",17))
        meta = dict(n=4097,sha256=h,seed=17,case=0,shift=0,alignment=0,distribution="uniform",
                    stream=7,generation_us=5)
        grids = {k:score.expected_grid(4097,0,v) for k,v in (("fixed29",None),("adaptive",1))}
        rows.append(dict(base,type="setup",reference=bins,grids=grids,workspace_bytes=0,
                         cub_bytes=200,bind_us={k:3 for k in env["order"]},cpu_us=4,
                         allocation_us=1,**meta))
        for phase,rnd,pos,key in p.schedule(env["order"],0,9,False):
            rows.append(dict(base,type="call",phase=phase,round=rnd,position=pos,variant=key,
                             prefill=-7,argument=grids.get(key,{}).get("argument"),bins=bins.copy(),
                             total=sum(bins),input_equal=True,wall_us=42 if key=="adaptive" else 60,
                             event_ms=.02,event_us=20,**meta))
        rows.append(dict(base,type="verified",**meta))
        rows.append(dict(base,type="end",**state))
        def audit(x):
            return score.cell(x,env,0,(4097,"uniform"),True)
        self.assertEqual(audit(rows)["wall_us"]["comparisons"]["cub"]["wins"],9)
        for change in (lambda r:r.pop(12),lambda r:r.insert(12,r[12]),
                       lambda r:r[12].update(variant="cub"),lambda r:r[12].update(position=2),
                       lambda r:r[11].update(argument=1360),lambda r:r[11].update(event_us=.02),
                       lambda r:r[11].update(bins=[0]*256),lambda r:r[11].update(sha256="bad"),
                       lambda r:r[11].update(env=dict(env,stage="dev")),
                       lambda r:r[11].update(env=dict(env,device_hash="different")),
                       lambda r:r[11].update(stream=19),lambda r:r[11].update(input_equal=False)):
            bad = deepcopy(rows)
            change(bad)
            with self.assertRaises(ValueError):
                audit(bad)


if __name__=="__main__":
    unittest.main(verbosity=2)
