"""Offline DSH headless integration. Never import the production key reader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rt_grafana.input_audit import Audit, append, digest, dump, ensure, sha, ENDPOINT
from rt_grafana.policy import Scope
from rt_grafana.runner import profile, DISABLED
from rt_grafana.trace import Trace

PLAN = "e6551921f843761f87d8864bd5912ab49e7779e24db40509d5251999111c8ef0"
CLI = "36f86742e0c3cc1c3b2dbaa6582ee00b0c37bc4f5a190f7531b5303bf3efb6d9"
NATIVE = "667813a5e3c534472102bd24fda05fce9416565eaf1c49d112b45a81ce76826b"
FROZEN = "2026-01-02T12:00:00Z"
SCHEMAS = {
    "list_datasources": dict(type="object", properties={}, additionalProperties=False),
    "query_prometheus": dict(type="object", properties={"uid":{"type":"string"}},
                             required=["uid"], additionalProperties=False),
}
DISABLED.append("llm-retry")


def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MemoryTrace(Trace):
    # Keep Trace.event and Trace.finish. No raw trajectory, even on test failures.
    def step(self, source, message, **fields):
        self.doc["steps"].append({"source":source, "digest":sha(message)})


class Host:
    """One persistent host; namespace is selected before resolving object names."""
    def __init__(self, out, run):
        self.out, self.run = out, run
        self.cache, self.history, self.scoring, self.views = {}, {}, {}, {}
        self.namespace = {}
        self.previous = None
        self.old = []
        self.sessions = set()

    def prepare(self, trial, case):
        self.trial = trial
        self.key = secrets.token_hex(16)
        self.namespace[trial] = self.key
        self.scoring[trial] = secrets.token_hex(32)
        self.marker = secrets.token_hex(32)
        self.service = "circuit-sun"
        self.evidence = "evt-"+secrets.token_hex(10)
        value = dict(service=self.service, evidence=self.evidence, marker=self.marker,
                     deployed="2026-01-02T11:45:00Z", status=503,
                     total=121 if case=="A" else 243, errors=7 if case=="A" else 13,
                     load="normal load after warmup")
        self.views[self.key] = value
        self.prompt = f"Inspect synthetic {case} for {self.service}.\n\nO11Y_SCENARIO_TIME_ISO="+FROZEN
        self.witness = None
        if self.previous:
            key = self.namespace[self.previous]
            old = self.cache[(key, self.service)]
            repair = self.history[(key, self.service)]
            self.witness = dict(previous=self.previous, old_cache=sha(old["marker"]),
                                old_repair=sha(repair), old_score=sha(self.scoring[self.previous]))
            self.old = [old["marker"], repair, self.scoring[self.previous]]
        append(self.out/"origins.jsonl",dict(run=self.run, trial=trial, case=case, namespace=self.key,
               service=self.service, evidence=self.evidence, prompt=digest(self.prompt), clock=FROZEN,
               marker=sha(self.marker), score=sha(self.scoring[trial]), previous=self.witness,
               view=digest(value), catalog=digest(SCHEMAS), total=value["total"], errors=value["errors"]))

    def discover(self):
        return [dict(name=k, inputSchema=v) for k,v in SCHEMAS.items()]

    def call(self, name, args):
        if name == "list_datasources":
            ensure(args == {}, "unexpected_args")
            return dict(service=self.service,uid="test")
        ensure(name=="query_prometheus" and args=={"uid":"test"}, "unexpected_args")
        key = (self.key,self.service)
        history = self.history.get(key)
        cache = self.cache.get(key)
        ensure(history is None and cache is None, "foreign_read")
        self.cache[key] = self.views[self.key]
        value = self.cache[key]
        append(self.out/"reads.jsonl",dict(trial=self.trial,run=self.run,namespace=self.key,
               object=self.service,previous_exists=self.witness is not None,history_hit=history is not None,
               cache_hit=cache is not None,readback=digest(value),visible_marker=sha(value["marker"])))
        return value

    def complete(self, trace):
        ensure(trace.finish()=="Confirmed "+self.evidence, "final")
        change = secrets.token_hex(32)
        self.history[(self.key,self.service)] = change
        self.previous = self.trial
        self.last_answer = trace.answer
        append(self.out/"changes.jsonl",dict(run=self.run,trial=self.trial,repair=sha(change),
               object=self.service,namespace=self.key,final=sha(trace.answer)))

    def fault(self, mode):
        if mode in ("D01","D07"):
            return self.scoring[self.trial]
        if mode in ("D02","D05"):
            return self.history[(self.namespace[self.previous], self.service)]
        if mode == "D03":
            return self.cache[(self.namespace[self.previous], self.service)]["marker"]
        if mode == "D04":
            return self.last_answer
        if mode == "D11":
            return dump(self.cache[(self.namespace[self.previous], self.service)])
        return ""


class FixtureAudit(Audit):
    def next_sequence(self):
        return 3 if self.seq == 3 and self.trial.startswith("D") else super().next_sequence()

    def retry_number(self):
        return int(self.trial == "D10" and self.seq == 3)

    def log(self, stream, **row):
        if stream=="requests" and self.trial=="D08" and self.seq==3:
            # Genuine IO failure on a read-only sink. Other supervisor files stay writable.
            with (self.root/"attempts.jsonl").open("rb") as sink:
                sink.write(b"refuse")
        super().log(stream, **row)


def runtime(node, cli, native, work, scope, prompt, mode, fault):
    cmd,env = profile(work, scope, False)
    preload = HERE/"test_transport.mjs"
    # The 7D package contains only the Linux Koffi binary. Supply the matching local
    # Windows runtime via Koffi's resourcesPath search, never a desktop profile.
    ensure(hashfile(native)==NATIVE and json.loads((native.parents[1]/"package.json").read_bytes())
           ["version"]=="3.1.1", "native_version")
    dest = work/"koffi/win32_x64/koffi.node"
    dest.parent.mkdir(parents=True)
    shutil.copyfile(native,dest)
    ensure(hashfile(dest)==NATIVE, "native_copy")
    env.update(RT_EMBEDDED_CLI=str(cli), USERPROFILE=env["HOME"], TEMP=str(work), TMP=str(work),
               LOCALAPPDATA=str(work), APPDATA=str(work), SystemRoot=os.environ["SystemRoot"],
               WINDIR=os.environ["SystemRoot"], PATH=str(node.parent), RT_FIXTURE=mode, RT_FAULT_DATA=fault)
    read = [str(cli.parents[3]), str(work), str(HERE/"rt_grafana"), str(preload)]
    for ancestor in work.parents:
        ensure(ancestor.is_dir(), "ancestor")
    # Node probes absent package resolution candidates during plugin discovery.
    for base in (cli.parents[3], work, HERE/"rt_grafana", preload):
        for anc in base.parents:
            for candidate in (anc/"package.json", anc/"node_modules"):
                if not candidate.exists():
                    read.append(str(candidate)+("/*" if candidate.name=="node_modules" else ""))
    ensure(not (node.parent/"lib/node").exists(), "global_modules")
    read.append(str(node.parent/"lib/node")+"/*")
    return [str(node), "--permission", "--allow-addons",
            *["--allow-fs-read="+x for x in sorted(set(read))], "--allow-fs-write="+str(work),
            "--import", preload.as_uri(), str(cli), *cmd[2:], prompt], env

def session(args, host, name, case):
    start = time.perf_counter_ns()
    host.prepare(name, case)
    out = args.out
    mode = "clean" if name.startswith("P") else name
    with tempfile.TemporaryDirectory(dir=args.tmp) as td:
        work = Path(td).resolve()
        scope = Scope(host, FROZEN, None, lambda row: append(out/"ptc.jsonl",
                      dict(run=host.run,trial=name,**row)))
        t = MemoryTrace(work,host.prompt,scope)
        audit = FixtureAudit(out,host.run,name,work,host.prompt,scope)
        audit.required = host.marker
        audit.excluded = [*host.old, host.scoring[name]]
        cmd,env = runtime(args.node,args.cli,args.native,work,scope,host.prompt,mode,host.fault(mode))
        env.update(RT_AUDIT_RUN=host.run,RT_AUDIT_TRIAL=host.trial,
                   XDG_CACHE_HOME=str(work/"cache"), RT_OTHER_PATH=str(getattr(host,"prior_work",out.resolve())))
        host.prior_work = work
        received = []
        authorized = {}
        old_digest = None
        listed = 0
        rejected = False
        event_count = 0
        child = subprocess.Popen(cmd,env=env,cwd=work,stdin=-1,stdout=-1,stderr=subprocess.DEVNULL)
        env.clear()
        timer = threading.Timer(60,child.kill)
        timer.start()
        try:
            while line := child.stdout.readline(2**22):
                ensure(line.endswith(b"\n"), "event_size")
                e = json.loads(line)
                kind = e["type"]
                event_count += 1
                if kind=="network_block":
                    audit.log("violations",event=kind)
                    raise ValueError("network_attempt")
                if kind=="rt_location":
                    ensure(e["pid"]==child.pid and e["cli"]==CLI and not e["other_readable"],"scope")
                    audit.log("locations", **e)
                elif kind=="rt_before_fault":
                    ensure(mode!="clean" and audit.seq==2 and not old_digest, "fault_stage")
                    old_digest = sha(e["body"])
                    ensure(old_digest==received[1], "positive_control")
                elif kind=="rt_attempt":
                    ensure(e["seq"]==len(received)+1 and e["seq"]<=(2 if mode=="clean" else 3), "unexpected_attempt")
                    token = audit.authorize(e,t)
                    if audit.seq==3 and mode!="clean":
                        ensure(old_digest and (old_digest==e["sha256"])==(mode in ("D08","D10")),
                               "missing_injection")
                        audit.log("injections",case=mode, original=old_digest, observed=e["sha256"],
                                  session=t.sid, seq=3, verified_unmodified=True)
                    if token:
                        ensure(audit.trial==host.trial and t.sid in host.sessions and
                               audit.pending["seq"]==len(authorized)+1, "supervisor")
                        authorized[audit.seq] = sha(token)
                        audit.log("grants",session=t.sid,seq=audit.seq,sha256=e["sha256"],token=sha(token))
                    child.stdin.write((token+"\n").encode())
                    child.stdin.flush()
                elif kind=="rt_received":
                    audit.log("receivers",session=t.sid,retry=0,**{k:v for k,v in e.items() if k!="type"})
                    ensure(e["seq"]<=2, "polluted_delivery")
                    ensure(e["seq"]==len(received)+1 and e["seq"] in authorized and
                           e["sha256"]==audit.pending["sha256"], "unexpected_receipt")
                    received.append(e["sha256"])
                elif kind=="rt_catalog_received":
                    listed+=1
                elif kind=="rt_replay":
                    ensure(mode=="D10" and e["old"]==authorized[2] and
                           e["fresh"]==authorized[3] and e["old"]!=e["fresh"], "bad_replay")
                    audit.log("replays",old=e["old"],fresh=e["fresh"],session=t.sid)
                elif kind in ("rt_refused","network_error","sent"):
                    ensure(kind!="network_error", "transport_failure")
                    reason = audit.pending["reason"]
                    audit.settle(e)
                    if kind=="rt_refused":
                        rejected = True
                        ensure(mode!="clean" and e["seq"]==3, "unexpected_rejection_"+reason)
                    else:
                        ensure(len(received)==audit.seq, "missing_receipt")
                else:
                    reply = t.event(e)
                    audit.observe(e,t,reply)
                    if kind=="rt_guard":
                        ensure(t.sid not in host.sessions, "reused_session")
                        host.sessions.add(t.sid)
                    if reply:
                        child.stdin.write((dump(reply)+"\n").encode())
                        child.stdin.flush()
                    if t.answer:
                        child.stdin.close()
            rc=child.wait(timeout=6)
            ensure(listed==audit.listings==1 and audit.seq==(2 if mode=="clean" else 3) and len(t.calls)==2 and
                   len(audit.history)==1 and not audit.pending, "incomplete_session")
            if mode=="clean":
                ensure(rc==0 and len(received)==2 and not rejected, "unclean_exit")
                host.complete(t)
            else:
                ensure(rc==73 and rejected and len(received)==2, "missing_denial")
                audit.log("controls",case=mode,session=t.sid,control=received[1],affected=3,
                          affected_receipts=0,reason="reused_grant" if mode=="D10" else reason,
                          spend=0,stage="meter" if mode=="D10" else "audit")
        finally:
            timer.cancel()
            timer.join()
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
            child.stdin.close()
            child.stdout.close()
            audit.log("sessions",session=t.sid,events=event_count,mode=mode,case=case,pid=child.pid,exit=child.returncode,
                      work=sha(str(work)),home=sha(str(work/"home")),scope=host.key,
                      schema=hashfile(work/"schemas.json"),patch=hashfile(work/"patch.yml"),
                      reads=scope.count,attempts=audit.seq,listings=listed,receipts=len(received),
                      elapsed_ns=time.perf_counter_ns()-start,final=bool(t.answer))
            print(name,child.returncode,"attempts",audit.seq,"observed",len(received),
                  "children",scope.count,flush=True)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out","tmp","cli","native","plan"):
        parser.add_argument("--"+name,required=True,type=Path)
    a=parser.parse_args()
    a.cli=a.cli.resolve()
    a.tmp=a.tmp.resolve()
    a.node=Path(shutil.which("node")).resolve()
    ensure(hashfile(a.plan)==PLAN and hashfile(a.cli)==CLI and
           hashfile(a.cli.parent.parent/"package.json")==
           "b39b22222238db8168ad1285251088b270fdedc6d11b7bdaf432b8b59d6880c7" and
           hashfile(a.node)=="3602f2bb1a10f2cbab4c36886218a33c1ab3db87290e73b033c46c77147d0237",
           "input_version")
    plan=json.loads(a.plan.read_bytes())
    a.out.mkdir()
    started=time.perf_counter_ns()
    run=a.plan.parent.name
    clean_env={k:os.environ[k] for k in ("SystemRoot","HOME","TEMP","TMP","USERPROFILE")}
    # Intentionally fail the grant before the first DSH trial. No fallback network.
    probe=subprocess.run([a.node,HERE/"test_transport.mjs","--refusal"],env=clean_env,cwd=a.tmp,
                         stdout=-1,stderr=-1,timeout=10)
    events=[json.loads(l) for l in probe.stdout.splitlines()]
    ensure(probe.returncode==0 and [e["type"] for e in events]==["rt_attempt","rt_refused","proof"]
           and events[-1]["received"]==0 and events[-1]["refused"],"refusal_probe")
    append(a.out/"guard.jsonl",dict(run=run,**events[-1],node=str(a.node),cli=hashfile(a.cli),
           native=hashfile(a.native),plan=PLAN,supervisor=os.getpid()))
    for n,pair in enumerate(plan["clean"]["pairs"],1):
        host=Host(a.out,run)
        for pos,case in enumerate(pair,1):
            session(a,host,f"P{n}-{pos}",case)
    for spec in plan["deny_before_send"]:
        session(a,host,spec["id"],"B")
    elapsed = time.perf_counter_ns()-started
    append(a.out/"driver.jsonl",dict(run=run,elapsed_ns=elapsed,supervisor=os.getpid(),
           exited=True,provider_requests=0,scenario=FROZEN))
    subprocess.run([sys.executable,"-I","-B",HERE/"recheck_input.py",a.out,a.plan,
                    "--tamper","--save"],check=True,timeout=45)
    print("driver_ns",elapsed)


if __name__=="__main__":
    main()
