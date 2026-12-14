"""Internal-only Harbor adapter. The Linux supervisor retains the sole spend ledger."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from .agent import RolloutTraceAgent, project_name, digest, Trajectory, parse_transcript
from .internal import Account, require, stamp, record

MODULES = ("internal_runner.py", "key_writer.py", "meter.mjs", "live.mjs", "input_audit.py")


def docker(*cmd):
    return subprocess.check_output(["docker", *cmd], timeout=30).decode().strip()


def inventory(project, root, images, clock):
    ids = docker("ps", "-q", "--filter", "label=com.docker.compose.project="+project).split()
    require(len(ids) == 2 and set(ids) == set(docker("ps", "-aq").split()))
    rows = {}
    for box in json.loads(docker("inspect", *ids)):
        cfg = box["HostConfig"]
        name = box["Config"]["Labels"]["com.docker.compose.service"]
        mounts = [(x["Source"], x["Destination"], x["RW"]) for x in box["Mounts"]]
        require(not cfg["DeviceRequests"] and not cfg["Devices"] and not cfg["Privileged"]
                and not cfg["PortBindings"] and not cfg["PublishAllPorts"])
        require(all(Path(src).resolve().is_relative_to(root) and "sock" not in src
                    and dest in ("/task/setup.json", "/logs/agent", "/logs/verifier",
                                 "/logs/artifacts", "/logs/user", "/logs") for src, dest, _ in mounts))
        net = box["NetworkSettings"]["Networks"]
        require("o11y-bench-shared" in net and len(net) <= 2)
        require("O11Y_SCENARIO_TIME_ISO="+clock in box["Config"]["Env"])
        rows[name] = dict(id=box["Id"], image=box["Image"], cpu=cfg["NanoCpus"],
                          memory=cfg["Memory"], devices=cfg["DeviceRequests"],
                          ports=cfg["PortBindings"], storage=cfg.get("StorageOpt"),
                          mounts=mounts, networks=list(net), clock=clock)
    main, side = rows["main"], rows["o11y-stack"]
    require([main["image"], side["image"]] == images)
    require(main["cpu"] == 10**9 and main["memory"] == 2048*1024**2)
    rows["mcp"] = docker("exec", side["id"], "/usr/local/bin/mcp-grafana", "--version")
    require(rows["mcp"] == "2.0.2")
    return rows


def channel(binding, kind, **kwargs):
    event = dict(kind=kind, run=binding["run"], trial=binding["trial"], slot=binding["slot"],
                 project=binding["project"], **kwargs)
    print("RT7E "+json.dumps(event), flush=True)
    raw = sys.stdin.buffer.readline(1024*1024)
    require(raw.endswith(b"\n"), "no supervisor reply")
    return raw.strip()


async def deliver(container, pid, binding, job):
    proc = await asyncio.create_subprocess_exec(
        "docker", "exec", "-i", container, "python3", "-I", "-B", "/app/rt/key_writer.py", str(pid),
        stdin=-1, stdout=-1)
    try:
        att = json.loads(await asyncio.wait_for(proc.stdout.readline(), 10))
        require(att["reader"] == pid and att["verified"] is True)
        record(job/"reader.json", dict(**stamp(), **att, container=container))
        data = await asyncio.wait_for(asyncio.to_thread(channel, binding, "reader",
                                                       att=att, container=container), 10)
        require(0 < len(data) < 128)
        out, _ = await asyncio.wait_for(proc.communicate(data), 6)
        require(not out and proc.returncode == 0)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


class InternalAgent(RolloutTraceAgent):
    async def setup(self, environment):
        b = self.binding
        require(b["trial"] == str(self.context_id) and project_name(environment.session_id) == b["project"])
        self.boxes = inventory(b["project"], self.job, b["images"], b["clock"])
        record(self.job/"containers.json", self.boxes)
        self.box = self.boxes["main"]["id"]
        require((await environment.exec(command="umask 077; mkdir /app/rt")).return_code == 0)
        path = self.gate/"runtime.tgz"
        require(digest(path) == b["runtime"])
        await environment.upload_file(source_path=path, target_path="/app/rt/runtime.tgz")
        cmds = ["cd /app/rt", "umask 077", "echo '"+b["runtime"]+"  runtime.tgz' | sha256sum -c -",
                "tar xzf runtime.tgz", "sha256sum --quiet -c checksums", "chmod 700 node",
                "test \"$(./node --version)\" = v24.21.0", "mkfifo -m 600 once"]
        for name in MODULES:
            p = Path(__file__).parent/name
            await environment.upload_file(source_path=p, target_path="/app/rt/"+name)
            cmds.append("echo '"+digest(p)+"  "+name+"' | sha256sum -c -")
        result = await environment.exec(command=" && ".join(cmds))
        require(result.return_code == 0, "invalid runtime")
        record(self.job/"install.json", dict(**stamp(), runtime=b["runtime"], checks=result.stdout))

    async def run(self, instruction, environment, context):
        b, job = self.binding, self.job
        require(project_name(environment.session_id) == b["project"] and str(self.context_id) == b["trial"])
        require(instruction.strip() == (job/"incident-triage/instruction.md").read_text().strip())
        record(job/"input.json", dict(instruction=instruction, clock=b["clock"], run=b["run"], trial=b["trial"],
                                       project=b["project"], synthetic=b["synthetic"]))
        await environment.upload_file(source_path=job/"input.json", target_path="/app/rt/trial")
        account = None if b["synthetic"] else Account(self.gate/"ledger.jsonl", b)
        proc = await asyncio.create_subprocess_exec(
            "docker", "exec", "-i", "-w", "/app/rt", self.box, "python3", "-I", "-B",
            "internal_runner.py", stdin=-1, stdout=-1)
        phase, sid, sent = "initial", None, False
        try:
            while line := await proc.stdout.readline():
                msg = json.loads(line)
                kind = msg["kind"]
                record(job/"control.jsonl", dict(**stamp(), message=msg), True)
                if kind == "guard":
                    require(phase == "initial" and msg["requests"] == 0 and msg["rc"] == 1)
                    phase = "done" if b["synthetic"] and msg["count"] == 2 else "guard"
                elif kind == "reader":
                    require(account and phase == "guard")
                    require(inventory(b["project"], job, b["images"], b["clock"]) == self.boxes)
                    await deliver(self.box, msg["pid"], b, job)
                    phase = "keyed"
                elif kind == "bound":
                    require(phase == "keyed")
                    phase, sid = "active", msg["session"]
                else:
                    require(phase == "active" and sid == msg["session"])
                    if kind == "reserve":
                        require(msg["run"] == b["run"] and msg["trial"] == b["trial"] and
                                len(bytes.fromhex(msg["sha256"])) == 32 and not sent)
                        account.reserve(msg)
                        proc.stdin.write(b"yes\n")
                        await proc.stdin.drain()
                    elif kind == "sent":
                        require(account.open and not sent and msg["seq"] == account.seq)
                        account.log("sent", status=msg["status"])
                        require(msg["status"] == 200)
                        sent = True
                    elif kind == "usage":
                        require(sent)
                        account.settle(msg["usage"])
                        sent = False
                    else:
                        require(kind == "final" and account.seq and not account.open)
                        phase = "done"
            require(await proc.wait() == 0 and phase == "done", "agent transport incomplete")
        finally:
            if account and account.open:
                account.log("unsettled")
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        record(job/"agent-exit.json", dict(**stamp(), phase=phase, sid=sid))
        deps = self.gate/"verifier.tgz"
        await environment.upload_file(source_path=deps, target_path="/tmp/deps.tgz")
        install = await environment.exec(command="cd /tmp && mkdir rt-verifier && echo '"
            +digest(deps)+"  deps.tgz' | sha256sum -c - && tar xzf deps.tgz -C rt-verifier"
            +" && PYTHONPATH=/tmp/rt-verifier python3 -B -c 'import pydantic,yaml,promql_parser'")
        require(install.return_code == 0, "locked verifier dependency check")
        path = self.logs_dir/"trajectory.json"
        if b["synthetic"]:
            record(path, dict(schema_version="ATIF-v1.7", session_id="synthetic", agent={
                "name":"fixture","version":"1"}, steps=[dict(step_id=1,source="user",message="State the test color."),
                dict(step_id=2,source="agent",message="The test color is blue.")]))
            record(job/"answer.json", dict(synthetic=True, trajectory_sha256=digest(path)))
        else:
            trajectory = Trajectory.model_validate_json(path.read_bytes())
            last = trajectory.steps[-1]
            require(trajectory.session_id == sid and last.source == "agent" and last.message
                    and parse_transcript(self.logs_dir).final_answer().strip() == last.message.strip())
            fm = trajectory.final_metrics
            context.n_input_tokens = fm.total_prompt_tokens
            context.n_output_tokens = fm.total_completion_tokens
            context.n_cache_tokens = fm.total_cached_tokens
            context.metadata = dict(session=sid, trajectory_sha256=digest(path), effort="default")
            record(job/"answer.json", dict(**stamp(), **context.metadata, answer=last.message))
