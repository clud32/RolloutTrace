"""Unpaid regression and optional pinned Linux guard, never a model task."""
import argparse
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
import tempfile
from threading import Thread
from unittest.mock import patch

import dsh
import dsh_linux
from replay import Rejected

PROFILE = dict(runtime="linux-7c", provider=dsh.PROVIDER, model=dsh.MODEL, model_authorized=True)


def rejects(call, code):
    try:
        call()
    except Rejected as e:
        assert e.code == code
    else:
        raise AssertionError("Expected rejection")


def offline(root):
    with patch.dict(os.environ, {}, clear=True):
        rejects(dsh_linux.read_key, "dsh_model_unavailable")
    for options in (dict(model="other"), dict(runtime="desktop"), dict(model_authorized=1),
                    dict(provider="other"), dict(credentials_path="other")):
        rejects(lambda: dsh_linux.configuration(PROFILE | options, dsh.LOCK), "dsh_model_unavailable")
    with patch.object(sys, "platform", "win32"):
        rejects(lambda: dsh_linux.configuration(PROFILE, dsh.LOCK), "dsh_runtime_unavailable")
    with patch.object(sys, "platform", "linux"), patch.object(sys, "version", "3.10.0"):
        rejects(lambda: dsh_linux.configuration(PROFILE, dsh.LOCK), "dsh_runtime_unavailable")
    empty = root / "untrusted"
    empty.mkdir()
    rejects(lambda: dsh_linux.verify_tree(empty), "dsh_runtime_unavailable")
    fake = dict(exe=root / "node", cli=root / "cli", linux=True)
    with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-only", "ANTHROPIC_API_KEY": "test-only"}):
        env, overlay = dsh.prepare_profile(root / "probe", fake, "test", "0"*64, guard_only=True)
    assert not {"DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY", "ELECTRON_RUN_AS_NODE"}.intersection(env)
    assert env["CUDA_VISIBLE_DEVICES"] == "" and env["RT_GUARD_ONLY"] == "1"
    assert next(r for r in json.loads(overlay.read_bytes()) if r.get("id") == "credentials")["disabled"]
    for script, grace, code in [("raise SystemExit(3)", 3, "nonzero_exit"),
                                ("import time;time.sleep(12)", .1, "terminated_after_timeout")]:
        proc = subprocess.Popen([sys.executable, "-I", "-B", "-c", script], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, cwd=root, **dsh.child_options())
        reader = Thread(target=dsh.read_events, args=(proc.stdout, Queue()))
        reader.start()
        status = dsh.close_child(proc, reader, grace)
        assert status["outcome"] == code and proc.poll() is not None and not reader.is_alive()
    print("PASS offline: platform, version, model, credential isolation, root, process cleanup")


def guard(root):
    profile = dsh_linux.configuration(PROFILE, dsh.LOCK)
    case, snapshot = "RTLIVE-006-R", "0"*64
    env, overlay = dsh.prepare_profile(root / "guard", profile, case, snapshot, guard_only=True)
    print(json.dumps(dsh_linux.probe(profile, root, env, dsh.LOCK)))
    node = str(profile["exe"])
    calls = """const {compile}=await import(process.argv[1]);
    let n=0;
    const f=compile('const a = await tools.find_logs({limit:1}); const b = await tools.get_evidence({evidence_id:"x"}); return {a,b};');
    const result=await f((tool,args)=>({tool,n:++n}));
    if(n!==2 || result.a.n!==1 || result.b.n!==2) throw Error('pair');console.log('two offline reads');"""
    for command in ([node, str(Path(__file__).with_name("check_ptc.mjs").resolve())],
                    [node, "--input-type=module", "-e", calls, dsh.BRIDGE.as_uri()]):
        subprocess.run(command, cwd=root, env=env, check=True, timeout=15, stdin=subprocess.DEVNULL)
    cmd = dsh.headless_command(profile, overlay, "Isolated no-model preflight.")
    proc = subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **dsh.child_options())
    try:
        out = proc.communicate(timeout=25)[0]
    except subprocess.TimeoutExpired:
        dsh.stop_child_tree(proc)
        raise
    events = [json.loads(line) for line in out.splitlines() if line.startswith(b"{")]
    checked = [e for e in events if e.get("type") == "rt_guard"]
    assert len(checked) == 1
    item = checked[0]
    assert item["provider"] == dsh.PROVIDER and item["model"] == dsh.MODEL
    assert item["tools"] == dsh.TOOLS and item["presented"] == "run_code" and item["mode"] == "read-only"
    assert not any(x.get("type") in ("tool_call", "rt_usage", "rt_turn", "rt_query") for x in events)
    assert any(x.get("message") == "Preflight deliberately stops before model invocation" for x in events)
    print(json.dumps(dict(guard=item, expected_stop_code=proc.returncode, model_requests=0)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--guard", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        offline(Path(tmp))
        if args.guard:
            guard(Path(tmp))
