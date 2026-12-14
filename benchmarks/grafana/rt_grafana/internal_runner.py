"""Container side. All control messages are generated here, never parsed from model text."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from policy import MCP, Scope, check, encode
from runner import profile, DISABLED

DISABLED.append("llm-retry")
from trace import Trace
from input_audit import Audit


def emit(**message):
    print(encode(dict(**message, ns=time.monotonic_ns())).decode(), flush=True)


def simulate(scope, env):
    script = """
    import {ReplayRuntime} from './bridge.mjs';
    import {readFileSync} from 'node:fs';
    import {createInterface} from 'node:readline';
    const input=createInterface({input:process.stdin})[Symbol.asyncIterator]();
    const schemas=JSON.parse(readFileSync(process.env.RT_TOOL_SCHEMAS));
    const functions=Object.fromEntries(Object.keys(schemas).map(name=>[name,async args=>{
      console.log(JSON.stringify({name,args}));
      return JSON.parse((await input.next()).value);
    }]));
    const program="const a=await tools.list_datasources({}); const b=await tools.search_dashboards({}); return {a,b};";
    const response=await ReplayRuntime.prototype.run({program,bindings:[{global:'tools',functions}]});
    if (!response.value?.a?.data || !response.value?.b?.data) throw Error("PTC failed");
    """
    with subprocess.Popen([str(ROOT/"node"), "--input-type=module", "-e", script],
                          cwd=ROOT, env=env, stdin=-1, stdout=-1) as p:
        check(json.loads(p.stdout.readline())["type"] == "rt_program")
        for name in ("list_datasources", "search_dashboards"):
            obj = json.loads(p.stdout.readline())
            check(obj == dict(name=name, args={}))
            p.stdin.write(encode(scope.invoke("synthetic", name, {})) + b"\n")
            p.stdin.flush()
        check(json.loads(p.stdout.readline())["type"] == "rt_render")
        p.stdin.close()
        check(p.wait(timeout=6) == 0)


def session(scope, trace, prompt, guard, synthetic):
    work = ROOT/"work"
    work.mkdir(mode=0o700)
    cmd, env = profile(work, scope, guard)
    if not guard:
        binding = json.loads((ROOT/"trial").read_bytes())
        env.update(RT_AUDIT_RUN=binding["run"], RT_AUDIT_TRIAL=binding["trial"])
        audit = Audit(trace.root, binding["run"], binding["trial"], work, prompt, scope)
    readfd, grant = os.pipe()
    env["RT_GRANT"] = str(readfd)
    p = subprocess.Popen([cmd[0], "--import", str(ROOT/"live.mjs"), *cmd[1:], prompt],
                         cwd=work, env=env, stdin=-1, stdout=-1, pass_fds=(readfd,),
                         stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(readfd)
    try:
        if not guard:
            emit(kind="reader", pid=p.pid)
        while raw := p.stdout.readline(2**21):
            check(raw.endswith(b"\n"))
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            kind = e["type"]
            if guard:
                check(kind not in ("tool_call", "rt_usage", "rt_turn", "rt_query", "final",
                                   "rt_guard_failure", "reserve", "sent", "network_error"))
                if kind == "rt_guard":
                    trace.event(e)
                continue
            if kind == "rt_attempt":
                token = audit.authorize(e, trace)
                if not token:
                    os.write(grant, b"0"*64)
                    continue
                emit(kind="reserve", seq=audit.seq, session=trace.sid, model="deepseek-flash",
                     max_tokens=8192, run=audit.run, trial=audit.trial, sha256=e["sha256"])
                check(sys.stdin.buffer.readline(8) == b"yes\n")
                check(os.write(grant, token.encode()) == 64)
                continue
            if kind in ("sent", "network_error", "rt_refused"):
                audit.settle(e)
                check(trace.bound and trace.phase == "started")
                emit(kind=kind, seq=e["seq"], session=trace.sid,
                     model=e.get("model"), max_tokens=e.get("max_tokens"), status=e.get("status"))
                continue
            reply = trace.event(e)
            audit.observe(e, trace, reply)
            if kind == "rt_usage":
                emit(kind="usage", usage=e["usage"], session=trace.sid)
            if kind == "rt_guard":
                emit(kind="bound", session=trace.sid)
            if reply:
                trace.calls[-1]["result"] = reply["result"]
                p.stdin.write(encode(reply) + b"\n")
                p.stdin.flush()
            if trace.answer:
                p.stdin.close()
                break
        rc = p.wait(timeout=6)
        if guard:
            check(trace.sid and rc != 0)
            if synthetic:
                simulate(scope, env)
            # A fresh home on the exact same path, same pinned client, patch and tools.
            work.rename(ROOT/"guard-home")
            emit(kind="guard", session=trace.sid, rc=rc, requests=0, count=scope.count)
        else:
            trace.finish()
            check(rc == 0)
            emit(kind="final", session=trace.sid, count=scope.count)
    finally:
        os.close(grant)
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(timeout=5)
        p.stdout.close()
        p.stdin.close()


def main():
    os.umask(0o077)
    c = json.loads((ROOT/"trial").read_bytes())
    check(not any(k in os.environ for k in ("DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY")))
    check(os.environ["STACK_HOST"] == "o11y-stack-"+c["project"])
    check(os.environ["O11Y_SCENARIO_TIME_ISO"] == c["clock"])
    logs = Path("/logs/agent")
    with (logs/"ptc.ndjson").open("xb") as f:
        def log(item):
            f.write(encode(item)+b"\n")
            f.flush()
        scope = Scope(MCP(c["project"], os.environ["MCP_URL"]), c["clock"], None, log)
        probe = ROOT/"probe"
        probe.mkdir()
        prompt = c["instruction"]+"\n\nO11Y_SCENARIO_TIME_ISO="+c["clock"]
        session(scope, Trace(probe, prompt, scope), prompt, True, c["synthetic"])
        if not c["synthetic"]:
            session(scope, Trace(logs, prompt, scope), prompt, False, False)


if __name__ == "__main__":
    main()
