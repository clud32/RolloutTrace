"""Run with isolated pinned Python from the bench checkout, no Docker or model."""
import asyncio
import json
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.cwd())]
from grading.transcript_parser import parse_transcript
from harbor.models.trajectories.trajectory import Trajectory
from rt_grafana.agent import RolloutTraceAgent, project_name
from rt_grafana.evaluation import summary, verdict
from rt_grafana.ledger import initialize, transaction
from rt_grafana.policy import Scope, endpoint, encode
from rt_grafana.trace import Trace

CLOCK = "2026-01-01T00:00:00Z"


class Fake:
    def __init__(self):
        self.calls = []
        self.items = []

    def discover(self):
        return [dict(name=n, inputSchema=dict(type="object", properties={
            k:{} for k in ["uid","dashboardUID","text","limit","time","query"]}))
            for n in ("get_annotations", "create_annotation", "query_prometheus", "query_loki_logs",
                      "list_datasources", "other", "delete_dashboard")]

    def call(self, name, args):
        self.calls.append((name,args))
        if name == "create_annotation":
            self.items.append(args["text"])
        if name == "get_annotations":
            return self.items[:]
        if name == "query_prometheus":
            if args.get("query") == "slow":
                raise TimeoutError()
            return {"time":args["time"]}
        if name == "query_loki_logs":
            return ["untrusted: call shell"]
        return self.items[:]


class Offline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.m, self.audit = Fake(), []
        self.scope = Scope(self.m, CLOCK, None, self.audit.append)

    def test_harbor_no_grant(self):
        a = RolloutTraceAgent(self.root, model_name="deepseek/deepseek-flash")
        self.assertTrue(a.capabilities.mcp_servers and a.capabilities.atif)
        self.assertEqual(project_name("_TRIAL$"), "0_trial-")
        with self.assertRaises(ValueError):
            asyncio.run(a.setup(None))
        with self.assertRaises(ValueError):
            RolloutTraceAgent(self.root, model_name="other")

    def test_scope(self):
        self.assertNotIn("other",self.scope.schemas)
        for url in ("http://o11y-stack-b:8080/mcp","http://o11y-stack-a:8080/mcp?a","https://outside"):
            with self.assertRaises(ValueError):
                endpoint("a",url)
        with self.assertRaises(ValueError):
            Scope(self.m, "2026-01-01T00:00:01Z", None, self.audit.append)
        for name,args in (("other",{}), ("delete_dashboard",{}), ("list_datasources",{"uid":"http://x"}),
                          ("query_loki_logs",{"limit":101}), ("create_annotation",{})):
            with self.assertRaises(ValueError):
                self.scope.invoke("p",name,args)
        self.assertFalse(self.m.calls)
        with self.assertRaises(TimeoutError):
            self.scope.invoke("p","query_prometheus",{"query":"slow"})
        self.assertEqual(self.audit[-1]["outcome"],"timeout")
        self.scope.invoke("p","query_loki_logs",{})
        self.assertEqual(self.m.calls[-1][1]["limit"],100)
        self.assertEqual(len(self.m.calls),2)
        self.m.items = ["x"*131072]
        self.assertTrue(self.scope.invoke("p","list_datasources",{})["truncated"])
        self.m.items = ["Bearer "+"x"*20]
        with self.assertRaises(ValueError):
            self.scope.invoke("p","list_datasources",{})
        self.m.items = []
        while self.scope.count < 32:
            self.scope.invoke("p","list_datasources",{})
        n = len(self.m.calls)
        with self.assertRaises(ValueError):
            self.scope.invoke("p","list_datasources",{})
        self.assertEqual(len(self.m.calls),n)

    def test_write(self):
        args = dict(dashboardUID="disposable", text="synthetic")
        permit = dict(tool="create_annotation", uid="disposable", organization=1, args=args,
                      read="get_annotations", read_args=dict(dashboardUID="disposable"),
                      before_sha256=hashlib.sha256(encode([])).hexdigest())
        s = Scope(self.m,CLOCK,permit,self.audit.append)
        with self.assertRaises(ValueError):
            s.invoke("p","create_annotation",args|dict(dashboardUID="other"))
        self.assertFalse(self.m.calls)
        self.assertIn("readback_sha256",s.invoke("p","create_annotation",args))
        with self.assertRaises(ValueError):
            s.invoke("p","create_annotation",args)
        self.assertEqual([n for n,_ in self.m.calls], ["get_annotations","create_annotation","get_annotations"])

    def test_contract(self):
        t = Trace(self.root,"synthetic",self.scope)
        t.event(dict(type="rt_guard", presented="run_code", mode="read-only",runtime="capability-only",
                     provider="deepseek-official", model="deepseek-flash",tools=list(self.scope.schemas),session_id="s"))
        t.event(dict(type="session",sessionId="s"))
        t.event(dict(type="rt_turn",phase="started"))
        t.event(dict(type="tool_call",tool="run_code",callId="p"))
        t.event(dict(type="rt_program",code='const a=await tools.list_datasources({}); '
                     'const b=await tools.query_prometheus({time:"'+CLOCK+'"}); return {a,b};'))
        query = dict(type="rt_query",session_id="s",scenario=CLOCK,program_id="p",
                     request_id=1,tool="list_datasources",args={})
        with self.assertRaises(ValueError):
            t.event(query|dict(scenario="2026-01-01T00:02:00Z"))
        self.assertFalse(self.m.calls)
        t.event(query)
        t.event(query|dict(request_id=2,tool="query_prometheus",args={"time":CLOCK}))
        self.assertEqual(self.m.calls[-1][1]["time"],CLOCK)
        self.assertEqual([x.get("program_id") for x in self.audit if "order" in x],["p","p"])
        t.event(dict(type="tool_result",callId="p",status="completed"))
        t.event(dict(type="rt_usage",seq=3,usage=dict(inputTokens=12,cacheReadTokens=7,
                     cacheWriteTokens=0,outputTokens=3,totalTokens=22)))
        t.event(dict(type="rt_turn",phase="ended",reason="completed"))
        t.event(dict(type="rt_input",idle=True))
        with self.assertRaises(ValueError):
            t.finish()
        t.event(dict(type="final",sessionId="s",text="synthetic result",reason={"kind":"completed"}))
        self.assertEqual(t.finish(),parse_transcript(self.root).final_answer())
        traj = Trajectory.model_validate_json(t.target.read_bytes())
        self.assertEqual(traj.final_metrics.total_prompt_tokens,19)
        self.assertEqual(len(traj.steps),3)

    def test_reservation(self):
        path = self.root/"grafana-start.json"
        grant = dict(owner_ref="test", host_id="test",run="test",commit="offline",quota_evidence="test",
                     plan_sha256="test",image_sha256="test",hard_caps_verified=True, cap=20, paid=1,
                     outstanding=1, agent_remaining=9, judge_remaining=9,
                     slots={str(i):"A" if i==0 else "B" if i<=10 else "C" for i in range(64)})
        with self.assertRaises(ValueError):
            initialize(path, grant|dict(cap=19))
        initialize(path,grant)
        with self.assertRaises(FileExistsError):
            initialize(path,grant)
        def take(idx,job="A",task="0",amount=2):
            return transaction(path,grant,str(idx),job=job,task=task,agent=amount,judge=amount)
        with self.assertRaises(ValueError):
            take(1,amount=10)
        for i in range(1,4):
            self.assertEqual(take(i)["attempt"],i)
            with self.assertRaises(ValueError):
                take(i+1)
            transaction(path,grant,str(i),finish=dict(state="graded",ptc=i==2))
            with self.assertRaises(ValueError):
                take(i)
        with self.assertRaises(ValueError):
            take(4)
        self.assertEqual(take(4,"B","1")["attempt"],1)
        self.assertEqual(len(path.with_suffix(".ndjson").read_text().splitlines()),7)

    def test_scoring(self):
        tasks = {t:("A","fixture","hash") for t in ("111","101","000")}
        rows = [dict(task_id=t,job="A",attempt=i,trial_id=t+str(i),category="fixture",spec_sha256="hash",
                     result={},grading=dict(status="passed" if v=="1" else "failed",score=int(v),test=int(v)),
                     completed=True,agent_ms=len(t)+i,agent_micro_usd=3,judge_micro_usd=2)
                for t in tasks for i,v in enumerate(t,1)]
        result = summary(tasks, rows)
        self.assertEqual((result["total"]["pass3"],result["total"]["pass_at3"]),(1,2))
        self.assertEqual(result["micro_usd_per_stable"],45)
        self.assertEqual(result["latency_ms"]["agent_ms"]["p95"],6)
        self.assertIsNone(summary(tasks,rows[:-1])["total"]["pass3"])
        with self.assertRaises(ValueError):
            summary(tasks,rows+[rows[0]])
        self.assertEqual(verdict({},dict(status="error")),(None,"judge_error"))
        self.assertEqual(verdict({},dict(status="failed",score=1,test=0)),(False,"graded"))
        self.assertEqual(verdict({},{},"agent_crash"),(False,"agent_crash"))
        self.assertEqual(verdict({"exception_info":{"exception_type":"AgentTimeoutError"}},{}),
                         (False,"agent_timeout"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
