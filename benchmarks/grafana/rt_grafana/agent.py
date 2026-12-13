"""Harbor adapter. Refuse to provision unverified images, grants or runtime trees."""
import hashlib
import json
import os
from pathlib import Path
import re
import tarfile
import tempfile
import time

from harbor.agents.base import BaseAgent
from harbor.agents.capabilities import AgentCapabilities
from harbor.models.trajectories.trajectory import Trajectory
from grading.transcript_parser import parse_transcript

from .ledger import transaction
from .policy import check, encode


SRC = Path(__file__).resolve().parent
DEST = "/app/rt"
FILES = ("runner.py", "trace.py", "policy.py", "bridge.mjs")
LOCK = {"node":"7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c",
        "files":"852c45ccfceec55757f806f5a4d70486e396434a246d6f660a046a0dd80c8cd7",
        "links":"f1674d472b7338c0d26af57d719e4bbb4e4dd6d7c8256b428090ea890b360a2f"}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pack(runtime, output):
    """Only the locked, credential-free dependency tree and four local modules."""
    root, node = runtime/"dsh", runtime/"node/bin/node"
    check(root.resolve() == root and node.resolve() == node and digest(node) == LOCK["node"])
    files, links = {}, {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            dest = path.resolve(strict=True)
            check(dest.is_dir() and dest.is_relative_to(root))
            links[name] = dest.relative_to(root).as_posix()
        elif not path.is_dir():
            check(path.is_file())
            files[name] = digest(path)
    for k, data in (("files", files), ("links", links)):
        check(hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() == LOCK[k])
    with tarfile.open(output, "x:gz") as tar:
        tar.add(node, "node")
        for name in FILES:
            check((SRC/name).resolve() == SRC/name)
            tar.add(SRC/name, name)
        for name in files:
            tar.add(root/name, "dsh/"+name)
        for name, target in links.items():
            link = tarfile.TarInfo("dsh/"+name)
            link.type = tarfile.SYMTYPE
            link.linkname = os.path.relpath(root/target, (root/name).parent)
            tar.addfile(link)


def project_name(session):
    name = session.lower()
    if not re.match(r"^[a-z0-9]", name):
        name = "0" + name
    return re.sub(r"[^a-z0-9_-]", "-", name)


class RolloutTraceAgent(BaseAgent):
    capabilities = AgentCapabilities(mcp_servers=True, atif=True)

    def __init__(self, logs_dir, model_name=None, reasoning_effort="default", **kwargs):
        check(model_name == "deepseek/deepseek-flash" and reasoning_effort == "default")
        super().__init__(logs_dir=logs_dir, model_name=model_name, **kwargs)

    @staticmethod
    def name():
        return "RolloutTrace"

    def version(self):
        return "1"

    async def setup(self, environment):
        check(os.name == "posix" and self.context_id and "RT_BENCH_GATE" in os.environ)
        self.gate = Path(os.environ["RT_BENCH_GATE"])
        check(self.gate.is_absolute() and self.gate.resolve() == self.gate
              and self.gate.stat().st_uid == os.geteuid() and self.gate.stat().st_mode & 0o077 == 0)
        self.trial = str(self.context_id)
        self.project = project_name(environment.session_id)
        self.grant = json.loads((self.gate/"grafana-start.json").read_bytes())["grant"]
        self.binding = json.loads((self.gate/"bindings"/self.trial).read_bytes())
        b = self.binding
        check(b["project"] == self.project and b["isolated_cpu_only"] is True and b["guard_verified"] is True)
        check(all(b[k] == self.grant[k] for k in ("host_id", "commit", "image_sha256", "run", "plan_sha256")))
        check(self.grant["sources"] == {n:digest(SRC/n) for n in (*FILES, "ledger.py", "agent.py", "__init__.py")})
        with tempfile.TemporaryDirectory(dir=self.gate) as temp:
            path = Path(temp)/"rt.tar.gz"
            pack(Path(self.grant["runtime"]), path)
            check((await environment.exec(command="umask 077 && mkdir /app/rt")).return_code == 0)
            await environment.upload_file(source_path=path, target_path=DEST+"/rt.tar.gz")
            cmd = ("cd /app/rt && umask 077 && echo '" + digest(path) +
                   "  rt.tar.gz' | sha256sum -c - && tar xzf rt.tar.gz && chmod 700 node"
                   " && test \"$(./node --version)\" = v24.21.0 && mkfifo -m 600 once")
            check((await environment.exec(command=cmd)).return_code == 0)

    async def run(self, instruction, environment, context):
        started = time.monotonic_ns()
        b = self.binding
        clock = os.environ["O11Y_SCENARIO_TIME_ISO"]
        check(clock == b["clock"] and project_name(environment.session_id) == self.project)
        check(hashlib.sha256(instruction.encode()).hexdigest() == b["instruction_sha256"])
        check(not b.get("permit") or self.grant.get("local_write") is True)
        payload = dict(instruction=instruction, clock=clock, project=self.project, permit=b.get("permit"))
        with tempfile.TemporaryDirectory(dir=self.gate) as temp:
            data = Path(temp)/"trial"
            data.write_bytes(encode(payload))
            await environment.upload_file(source_path=data, target_path=DEST+"/trial")
        row = transaction(self.gate/"grafana-start.json", self.grant, self.trial,
                          task=b["task"], job=b["job"], agent=b["agent"], judge=b["judge"])
        check(row["attempt"] == b["attempt"], "attempt mismatch, reconcile before continuing")
        result = await environment.exec(command="cd /app/rt && exec python3 -I -B runner.py",
                                        env={"MCP_URL":f"http://o11y-stack-{self.project}:8080/mcp",
                                             "O11Y_SCENARIO_TIME_ISO":clock})
        for name in ("trajectory.json","ptc.ndjson"):
            await environment.download_file(source_path="/logs/agent/"+name, target_path=self.logs_dir/name)
        check(result.return_code == 0, "runner failed, retain open reservation")
        trajectory = Trajectory.model_validate_json((self.logs_dir/"trajectory.json").read_bytes())
        last = trajectory.steps[-1]
        check(last.source == "agent" and last.message and not last.tool_calls)
        check(parse_transcript(self.logs_dir).final_answer() == last.message)
        fm = trajectory.final_metrics
        context.n_input_tokens = fm.total_prompt_tokens
        context.n_output_tokens = fm.total_completion_tokens
        context.n_cache_tokens = fm.total_cached_tokens
        context.cost_usd = fm.total_cost_usd
        context.metadata = dict(requested=self.model_name, effort="default", resolved_model=None,
                                actual_effort=None, elapsed_ns=time.monotonic_ns()-started,
                                session=trajectory.session_id, trajectory_sha256=digest(self.logs_dir/"trajectory.json"))
        # Only the supervisor with verifier and billing evidence may close a trial.
