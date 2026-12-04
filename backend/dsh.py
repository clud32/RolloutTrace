"""DSH/PTC process adapter. The CLI never substitutes a fixture for this adapter."""
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import signal
import subprocess
from threading import Thread
from time import monotonic_ns

from replay import Rejected, canonical, decode, require

LOCK = json.loads(Path(__file__).with_name("runtime-lock.json").read_text(encoding="utf-8"))
MAX_LINE = 256 * 1024
MAX_MESSAGES = 120
HOST_ENV = ("SYSTEMROOT", "WINDIR", "COMSPEC")


class DshPtcAdapter:
    kind = "deepseek-harness-ptc"

    def __init__(self, profile=None):
        self.profile = Path(profile).resolve() if profile else None

    def configuration(self):
        require(self.profile is not None and self.profile.is_file(), "dsh_profile_unavailable",
                "No authorized isolated RolloutTrace DSH profile was supplied")
        value = decode(self.profile.read_bytes())
        fields = {"node", "package_root", "bootstrap", "model", "model_authorized"}
        require(set(value) == fields and value["model_authorized"] is True, "dsh_model_unavailable",
                "A project-authorized model and isolated profile are required")
        require(isinstance(value["model"], str) and re.fullmatch(r"[A-Za-z0-9./_-]{1,100}", value["model"]),
                "dsh_model_unavailable", "Model identifier is missing or invalid")
        for key in ("node", "package_root", "bootstrap"):
            require(isinstance(value[key], str) and Path(value[key]).is_absolute(),
                    "dsh_runtime_unavailable", "Approved runtime paths must be absolute")
        require(Path(value["node"]).is_file() and Path(value["package_root"]).is_dir() and Path(value["bootstrap"]).is_file(),
                "dsh_runtime_unavailable", "Standalone Node/DSH packages or the approved bootstrap are unavailable")
        return value

    def investigate(self, view, directory, broker):
        profile = self.configuration()
        run_home = broker.store.root / "runtime" / broker.task["attempt"]
        run_home.mkdir(parents=True, exist_ok=False)
        env = {name: os.environ[name] for name in HOST_ENV if name in os.environ}
        system_dirs = [str(Path(env[name]) / "System32") for name in ("SYSTEMROOT",) if name in env]
        env.update({
            "PATH": os.pathsep.join([str(Path(profile["node"]).parent), *system_dirs]),
            "HOME": str(run_home), "USERPROFILE": str(run_home), "TMP": str(run_home), "TEMP": str(run_home),
        })
        command = [profile["node"], str(Path(__file__).with_name("dsh_bridge.mjs")), str(self.profile)]
        broker.log("dsh_launch", version=LOCK["dsh_version"], model=profile["model"])
        try:
            proc = subprocess.Popen(command, cwd=directory, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, start_new_session=os.name != "nt")
        except OSError as error:
            broker.log("dsh_launch_failed", code="entry_unavailable")
            raise Rejected("dsh_runtime_unavailable", "The locked DSH bridge could not start") from error

        messages = Queue(maxsize=MAX_MESSAGES + 2)

        def read_messages():
            for _ in range(MAX_MESSAGES):
                line = proc.stdout.readline(MAX_LINE + 1)
                messages.put(line)
                if not line or len(line) > MAX_LINE:
                    return
            messages.put(b"")

        reader = Thread(target=read_messages, daemon=True)
        reader.start()

        def send(payload):
            try:
                proc.stdin.write(canonical(payload))
                proc.stdin.flush()
            except OSError as error:
                raise Rejected("dsh_protocol_error", "DSH bridge closed before request delivery") from error

        session = None
        try:
            send({
                "type": "start", "case_id": view.case_id, "snapshot_id": view.identity,
                "snapshot_dir": str(directory), "model": profile["model"], "prompt": view.case["prompt"],
                "observation_start": view.case["observation_start"], "snapshot_frozen_at": view.case["snapshot_frozen_at"],
                "deploy": dict(view.deploy), "alert": dict(view.alert),
            })
            for _ in range(MAX_MESSAGES):
                remaining = (broker.deadline_ns - monotonic_ns()) / 1_000_000_000
                require(remaining > 0, "dsh_timeout", "DSH session exceeded its host deadline")
                try:
                    line = messages.get(timeout=remaining)
                except Empty as error:
                    raise Rejected("dsh_timeout", "DSH session exceeded its host deadline") from error
                require(line and len(line) <= MAX_LINE, "dsh_protocol_error", "DSH bridge ended or returned an oversized event")
                event = decode(line)
                kind = event.get("type")
                if kind == "blocked":
                    code = event.get("code")
                    allowed = ("dsh_runtime_unavailable", "dsh_model_unavailable", "dsh_sandbox_unavailable", "dsh_session_failed")
                    raise Rejected(code if isinstance(code, str) and code in allowed else "dsh_protocol_error",
                                   "DSH closed before a successful constrained investigation")
                if kind == "session":
                    candidate = event.get("session_id")
                    require(session is None and isinstance(candidate, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,120}", candidate)
                            and event.get("version") == LOCK["dsh_version"] and event.get("mode") == "ptc"
                            and event.get("model") == profile["model"] and event.get("sandbox") == "read-only",
                            "dsh_protocol_error", "Session, runtime version, model, or confinement differs")
                    session = candidate
                    broker.log("dsh_session_started", session_id=session, version=LOCK["dsh_version"], model=profile["model"])
                    continue
                require(session is not None and event.get("session_id") == session, "dsh_protocol_error", "DSH event outside session")
                if kind == "program":
                    broker.start_program(event.get("program_id"))
                elif kind == "query":
                    request_id = event.get("request_id")
                    require(type(request_id) is int, "dsh_protocol_error", "Query request ID is missing")
                    reply = broker.call(case_id=event.get("case_id"), snapshot_id=event.get("snapshot_id"),
                                        program_id=event.get("program_id"), tool=event.get("tool"), args=event.get("args"))
                    send({"type": "query_result", "request_id": request_id, "result": reply})
                elif kind == "result":
                    require(broker.programs and broker.successful_reads >= 2 and len(broker.returned_ids) >= 2,
                            "dsh_ptc_evidence_incomplete", "At least two actual bound PTC reads with evidence are required")
                    remaining = (broker.deadline_ns - monotonic_ns()) / 1_000_000_000
                    require(remaining > 0 and proc.wait(timeout=remaining) == 0,
                            "dsh_session_failed", "DSH session did not exit successfully")
                    return event.get("answer"), {"adapter": self.kind, "mode": "ptc", "source": "live_dsh",
                                                 "version": LOCK["dsh_version"], "model": profile["model"], "session_id": session}
                else:
                    raise Rejected("dsh_protocol_error", "Unexpected event in constrained DSH transport")
            raise Rejected("dsh_protocol_error", "DSH event budget exhausted")
        except subprocess.TimeoutExpired as error:
            raise Rejected("dsh_timeout", "DSH child did not exit within the host deadline") from error
        finally:
            if proc.poll() is None:
                stop_child_tree(proc)
            proc.stdin.close()
            reader.join(timeout=1)
            proc.stdout.close()
            broker.log("dsh_process_exit", exit_code=proc.returncode)



def stop_child_tree(proc):
    if os.name == "nt":
        try:
            system = Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"
            subprocess.run([str(system), "/PID", str(proc.pid), "/T", "/F"], timeout=5,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        except (KeyError, OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=5)
