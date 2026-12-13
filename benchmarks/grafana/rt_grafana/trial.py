"""Single Linux authority for the internal run. No scheduler, retries or public submission."""
import asyncio
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

from harbor.trial.trial import Trial
from harbor.models.trial.config import TrialConfig
from .agent import project_name, digest
from .internal import RUN, PLAN, SLOTS, JUDGE, record, stamp, require, claim
from .supervisor import docker, channel, InternalAgent

ROOT = Path("/root/rt-7e") / RUN
SRC = ROOT / "src"


def tree(root):
    return {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}


def task_copy(job, synthetic):
    source = SRC/"tasks/incident-triage"
    target = job/"incident-triage"
    shutil.copytree(source, target)
    spec = target/"task.toml"
    old = spec.read_text()
    spec.write_text(old.replace('ANTHROPIC_API_KEY = "$'+'{ANTHROPIC_API_KEY}"\n', '')
                    .replace("claude-haiku-5-5@high", JUDGE))
    require("ANTHROPIC" not in spec.read_text() and JUDGE in spec.read_text())
    if synthetic:
        (target/"instruction.md").write_text("Synthetic read only test\n")
        (target/"environment/setup.json").write_text("{}\n")
    if synthetic:
        (target/"tests/problem.yaml").write_text(
            "id: synthetic\ncategory: investigation\nstatement: Test color\n"
            "rubric:\n  - criterion: The answer identifies blue as the test color.\n    weight: 1\n")
    for name in ("internal.py", "grade_bridge.py"):
        shutil.copyfile(Path(__file__).parent/name, target/"tests"/name)
    test = target/"tests/test.sh"
    test.write_text(test.read_text().replace("uv run /tests/verifier.py", "PYTHONPATH=/tmp/rt-verifier python3 -B /tests/grade_bridge.py"))
    a, b = tree(source), tree(target)
    delta = {p:[a.get(p), b.get(p)] for p in a.keys() | b.keys() if a.get(p) != b.get(p)}
    allowed = {"task.toml","tests/test.sh","tests/internal.py","tests/grade_bridge.py"}
    if synthetic:
        allowed.update(("instruction.md","environment/setup.json","tests/problem.yaml"))
    require(set(delta) == allowed)
    record(job/"diff.json", dict(source=a, changes=delta))
    return target


async def judge_watch(trial, b, job):
    directory = trial.paths.trial_dir/"verifier"
    request = directory/"judge.request"
    while not request.exists():
        await asyncio.sleep(.15)
    require((job/"answer.json").is_file())
    packet = json.loads(request.read_bytes())
    require(packet["trajectory"] == json.loads((job/"answer.json").read_bytes())["trajectory_sha256"])
    if b["synthetic"]:
        reply = (ROOT/"fixture.json").read_bytes()
    else:
        reply = await asyncio.to_thread(channel, b, "judge", packet=packet)
    record(directory/"answer.tmp", json.loads(reply))
    (directory/"answer.tmp").rename(directory/"judge.response")


async def start(slot, revision):
    require(Path.cwd() == ROOT and os.getenv("DOCKER_HOST") == "unix:///root/rt-7d/docker.sock")
    require(digest(ROOT/"plan.json") == PLAN)
    plan = json.loads((ROOT/"plan.json").read_bytes())
    synthetic = bool(re.fullmatch(r"synthetic[0-9]+", slot))
    require(synthetic or slot in SLOTS)
    require(not docker("ps", "-aq") and docker("context","inspect","rt7d","--format",
            "{{.Endpoints.docker.Host}}") == os.environ["DOCKER_HOST"])
    images = [docker("image", "inspect", "o11y-bench-"+n+":latest", "--format", "{{.Id}}")
              for n in ("main","o11y-stack")]
    require(images == plan["image_ids"])
    require(digest(SRC/plan["task"]["path"]) == plan["task"]["sha256"])
    job = ROOT/"jobs"/slot
    job.mkdir(parents=True)
    if not synthetic:
        lock = json.loads((ROOT/"freeze.json").read_bytes())
        require(lock["revision"] == revision and lock["sources"] == tree(ROOT/"adapter"))
        require(lock["runtime"] == digest(ROOT/"runtime.tgz") and lock["deps"] == digest(ROOT/"verifier.tgz"))
        require(lock["task"] == tree(SRC/"tasks/incident-triage"))
        require(all(digest(SRC/p) == h for p,h in json.loads((ROOT/"locked.json").read_bytes())["files"].items()))
        for previous in SLOTS[:SLOTS.index(slot)]:
            require((ROOT/"jobs"/previous/"closed.json").exists())
    target = task_copy(job, synthetic)
    clock = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:00Z")
    os.environ["O11Y_SCENARIO_TIME_ISO"] = clock
    name = "rt7e-"+slot.lower()+"-"+RUN[-6:]
    config = TrialConfig(task={"path":target}, trial_name=name, trials_dir=job,
                         environment={"type":"docker","delete":True},
                         agent={"import_path":"rt_grafana.supervisor:InternalAgent",
                                "model_name":"deepseek/deepseek-flash"},
                         verifier={"disable":False}, timeout_multiplier=1)
    trial = await Trial.create(config)
    agent = trial.agent
    require(isinstance(agent, InternalAgent) and agent.context_id == trial.id)
    require(trial.agent_timeout_sec == trial.verifier_timeout_sec == trial.environment_build_timeout_sec == 600)
    b = dict(run=RUN, slot=slot, trial=str(trial.id), project=project_name(trial.agent_environment.session_id),
             images=images, task=plan["task"]["id"], spec=plan["task"]["sha256"], revision=revision,
             runtime=digest(ROOT/"runtime.tgz"), clock=clock, synthetic=synthetic, **stamp())
    if not synthetic:
        claim(ROOT, slot, b)
        print("RT7E "+json.dumps(dict(kind="claim", binding=b)), flush=True)
    record(job/"binding.json", b)
    agent.gate, agent.binding, agent.job = ROOT, b, job
    watcher = asyncio.create_task(judge_watch(trial, b, job))
    try:
        result = await trial.run()
        if watcher.done():
            watcher.result()
        from reporting.report_data import classify_trial_artifact, is_invalid_infra_trial, grading_counts_as_pass
        path = trial.paths.trial_dir
        raw = json.loads((path/"result.json").read_bytes())
        grading = path/"verifier/grading_details.json"
        detail = json.loads(grading.read_bytes()) if grading.exists() else {}
        record(job/"outcome.json", dict(**stamp(), error=raw.get("exception_info", None) is not None,
               classification=classify_trial_artifact(path, raw), infra=is_invalid_infra_trial(raw,path),
               passed=grading_counts_as_pass(raw,detail) if detail else None))
        require(result.exception_info is None and not docker("ps","-aq"), "incomplete or cleanup")
        if not synthetic:
            require(detail and detail.get("status") in ("passed","failed"))
        record(job/"closed.json", dict(**stamp(), remaining_containers=[]))
    finally:
        watcher.cancel()


if __name__ == "__main__":
    os.umask(0o077)
    with (ROOT/"supervisor.lock").open("a") as exclusive:
        fcntl.flock(exclusive, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(start(*sys.argv[1:]))
