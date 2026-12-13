"""Private Linux main-container entry point. No direct LLM/HTTP fallback."""
import hashlib
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
if __package__:
    from .policy import MCP, Scope, check, encode
    from .trace import Trace
else:
    sys.path.insert(0, str(HERE))
    from policy import MCP, Scope, check, encode
    from trace import Trace


DISABLED = """
tool-plugin-manager plugin-manager session-log-deepseek remote-access session-title-llm
deepseek-account llm-deepseek-account llm-pi-ai otel session-telemetry-otel
tool-working-directory tool-bash tool-pwsh tool-jobs tool-fs tool-fs-search tool-skill
agent-instructions skill-filesystem subagent agent-team subagent-spawn-in-process
subagent-fork-in-process tool-agent-team tool-subagent-control tool-subagent tool-subagent-fork
workflow-ptc tool-workflow tool-todo tool-goal web web-search-deepseek web-deepseek-api
web-fetch-http tool-web mcp-resources tool-executor-native ptc-runtime credentials
""".split()


def profile(root, scope, guard):
    home = root/"home"
    folder = home/"profiles/headless"
    folder.mkdir(parents=True)
    for name in ("cordis.yml", "cordis.patch.yml"):
        (folder/name).write_text("[]\n")
    schemas = root/"schemas.json"
    schemas.write_bytes(encode(scope.schemas))
    patch = root/"patch.yml"
    patch.write_bytes(encode([dict(id=name, disabled=True) for name in DISABLED] + [
        {"insert":[dict(id="rollouttrace-grafana", name=(HERE/"bridge.mjs").as_uri())]},
        {"id":"headless-runner", "inject":["headlessStartup", "ptcRuntime"]},
        {"id":"tool-executor-ptc", "disabled":False},
    ]))
    cli = HERE/"dsh/node_modules/@deepseek-ai/dsh/lib/bin.js"
    env = dict(PATH=str(HERE), HOME=str(home), DSH_HOME=str(home), TMPDIR=str(root),
               RT_EMBEDDED_CLI=str(cli), RT_TOOL_SCHEMAS=str(schemas), LANG="C.UTF-8",
               DSH_PERMISSION_MODE="read-only", RT_GUARD_ONLY="1" if guard else "0",
               CUDA_VISIBLE_DEVICES="", O11Y_SCENARIO_TIME_ISO=scope.clock,
               NO_UPDATE_NOTIFIER="1", NODE_DISABLE_COMPILE_CACHE="1",
               OTEL_SDK_DISABLED="true", DO_NOT_TRACK="1")
    return [str(HERE/"node"), str(cli), "headless", "--patch", str(patch), "--json",
            "--permission-mode", "read-only", "--approval-policy", "never"], env


def key_from_pipe():
    # A separate authorized host writer must supply exactly one key after the guard.
    fd = os.open(HERE/"once", os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb", buffering=0) as f:
        check(stat.S_ISFIFO(os.fstat(fd).st_mode) and select.select([f], [], [], 10)[0])
        key = f.read(513)
    check(re.fullmatch(rb"[!-~]{16,512}", key or b""))
    return key.decode("ascii")


def drive(scope, prompt, trace, guard):
    work = HERE/("probe" if guard else "work")
    work.mkdir(mode=0o700)
    cmd, env = profile(work, scope, guard)
    if not guard:
        env["DEEPSEEK_API_KEY"] = key_from_pipe()
    p = subprocess.Popen([*cmd, prompt], cwd=work, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    env.clear()
    try:
        while line := p.stdout.readline(2**21):
            check(line.endswith(b"\n"))
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if guard:
                check(e["type"] not in ("tool_call","rt_usage","rt_turn","rt_query","final","rt_guard_failure"))
                if e["type"] == "rt_guard":
                    trace.event(e)
                continue
            reply = trace.event(e)
            if reply:
                p.stdin.write(encode(reply) + b"\n")
                p.stdin.flush()
            if trace.answer:
                p.stdin.close()
                break
        rc = p.wait(timeout=5)
        if guard:
            check(trace.sid and rc != 0, "guard did not stop as expected")
        else:
            trace.finish()
            check(rc == 0, "headless cleanup failed")
    finally:
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait(timeout=5)
        p.stdout.close()
        p.stdin.close()


def main():
    os.umask(0o077)
    check(not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("DEEPSEEK_API_KEY"))
    info = json.loads((HERE/"trial").read_bytes())
    text = info["instruction"]
    project = info["project"]
    clock = info["clock"]
    check(os.environ["STACK_HOST"] == "o11y-stack-" + project)
    check(os.environ["O11Y_SCENARIO_TIME_ISO"] == clock)
    mcp = MCP(project, os.environ["MCP_URL"])
    permit = info.get("permit")
    if permit:
        check(permit["instruction_sha256"] == hashlib.sha256(text.encode()).hexdigest()
              and permit["project"] == project and permit["explicit"] is True)
    logs = Path("/logs/agent")
    with (logs/"ptc.ndjson").open("xb") as f:
        def log(item):
            f.write(encode(item) + b"\n")
            f.flush()
        scope = Scope(mcp, clock, permit, log)
        probe = HERE/"no-key"
        probe.mkdir()
        drive(scope, "guard only", Trace(probe, "guard only", scope), True)
        log(dict(kind="guard_ok", at_ns=time.monotonic_ns()))
        prompt = text + "\n\nO11Y_SCENARIO_TIME_ISO=" + clock
        drive(scope, prompt, Trace(logs, prompt, scope), False)


if __name__ == "__main__":
    main()
