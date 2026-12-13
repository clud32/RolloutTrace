"""Isolated Windows-side semantic evaluator. No SDK credentials, retry or session reuse."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from .internal import MODEL, RUN, SCHEMA, SLOTS, clean, digest, judge_request, record, require, stamp, validate


def command(schema):
    base = [shutil.which("codex.exe"), "exec", "--ephemeral", "--ignore-user-config",
            "--ignore-rules", "--sandbox", "read-only", "--skip-git-repo-check",
            "-m", MODEL, "--output-schema", str(schema.resolve()), "--json", "--color", "never"]
    for option in ('model_reasoning_effort="high"', 'approval_policy="never"',
                   'web_search="disabled"', 'project_doc_max_bytes=0',
                   'forced_login_method="chatgpt"', 'model_provider="openai"',
                   'history.persistence="none"', 'memories.use_memories=false',
                   'memories.generate_memories=false', 'mcp_servers={}',
                   'skills.bundled.enabled=false', 'tools.update_plan.enabled=false', 'skills.include_instructions=false'):
        base += ["-c", option]
    for option in ("apps", "plugins", "memories", "shell_tool", "multi_agent", "multi_agent_v2",
                   "in_app_browser", "sleep_tool", "skill_mcp_dependency_install", "unified_exec",
                   "code_mode", "shell_snapshot", "hooks", "view_image", "recommended_plugins", "mcp_connection_sharing"):
        base += ["--disable", option]
    return base+["--enable", "skip_host_skill_discovery", "-"]


def _development_notice():
    # This CLI emits a pre-turn warning as an unclassified error item.
    return ("Under-development features enabled: skip_host_skill_discovery. "
            "Under-development features are incomplete and may behave unpredictably. "
            "To suppress this warning, set `suppress_unstable_features_warning = true` in "
            + str(Path.home()/".codex/config.toml") + ".")


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON field")
    return result


def _parse(raw):
    return json.loads(raw, object_pairs_hook=_unique)


def _quarantine(folder, slot, events, ids, meta):
    """Preserve a safe final candidate independently of transport acceptance."""
    finals = [e.get("item", {}) for e in events if e.get("type") == "item.completed"
              and isinstance(e.get("item"), dict) and e["item"].get("type") == "agent_message"]
    meta["final_count"] = len(finals)
    if len(finals) != 1:
        return
    try:
        obj = _parse(finals[0].get("text"))
        validate(obj, ids)
        for row in obj["evaluations"]:
            clean(row["quote"])
    except (ValueError, TypeError, KeyError):
        return
    path = folder/(slot+".unverified.json")
    record(path, obj)
    meta["candidate_sha256"] = digest(path.read_bytes())


def _identity(obj):
    for field in ("model", "model_slug"):
        require(obj.get(field, MODEL) == MODEL, "wrong model")
    require(obj.get("reasoning_effort", "high") == "high", "wrong effort")


def check_events(lines):
    text, usage, thread = None, None, None
    phase = "initial"
    types = []
    for raw in lines:
        event = _parse(raw)
        require(isinstance(event, dict), "malformed event")
        kind = event.get("type")
        item = event.get("item", {})
        require(isinstance(item, dict) and phase != "done", "invalid event order")
        _identity(event)
        _identity(item)
        types.append(kind)
        if kind == "thread.started":
            require(phase == "initial" and not item, "duplicate thread")
            thread = event.get("thread_id")
            require(isinstance(thread, str) and thread.strip(), "missing thread")
            phase = "before_turn"
            continue
        require(thread and event.get("thread_id", thread) == thread, "unexpected thread")
        if kind == "error" or item.get("type") in ("error", "warning"):
            note = (item or event).get("message", "")
            require(isinstance(note, str) and note.strip(), "missing notice")
            require(not re.search("quota|limit reached|billing|credit|payment|model .*unavailable|"
                                  "falling back|fallback|switched|unsupported model|"
                                  "authenticat|login required|not supported|not allowed", note, re.I),
                    "unsafe CLI notice")
            if kind == "error":
                require(not item and phase == "active" and note.startswith("Reconnecting...")
                        and text is None, "unexpected CLI error")
            else:
                known = (item["type"] == "error" and item.get("severity") is None
                         and note == _development_notice())
                warning = (item.get("severity") == "warning" or
                           (item["type"] == "warning" and item.get("severity") is None))
                require(kind == "item.completed" and phase == "before_turn" and (known or warning),
                        "unrecognized CLI notice")
            continue
        if kind == "turn.started":
            require(phase == "before_turn" and not item, "unexpected turn")
            phase = "active"
        elif kind in ("item.started", "item.completed", "item.updated"):
            require(phase == "active" and item.get("type") in ("agent_message", "reasoning"),
                    "unexpected tool or item")
            if kind == "item.completed" and item["type"] == "agent_message":
                require(text is None and isinstance(item.get("text"), str), "invalid final count")
                text = item["text"]
        elif kind == "turn.completed":
            require(phase == "active" and text and not item, "incomplete turn")
            usage = event.get("usage")
            phase = "done"
        else:
            raise ValueError("unrecognized event")
    require(phase == "done", "incomplete stream")
    return _parse(text), dict(thread=thread, usage=usage, types=types)


def _capture(folder, slot, stdout, ids, meta):
    lines = stdout.splitlines()
    events = []
    malformed = 0
    for raw in lines:
        try:
            e = _parse(raw)
            require(isinstance(e, dict) and isinstance(e.get("item", {}), dict))
        except (ValueError, TypeError):
            malformed += 1
            continue
        events.append(e)
    meta.update(event_count=len(lines), malformed_count=malformed)
    _quarantine(folder, slot, events, ids, meta)
    meta["events"] = []
    for e in events:
        item = e.get("item", {})
        meta["events"].append(dict(kind=e.get("type"), item=item.get("type"),
                                   severity=item.get("severity")))
        if e.get("type") == "turn.completed" and isinstance(e.get("usage"), dict):
            meta["usage"] = {k:v for k,v in e["usage"].items()
                             if k.endswith("_tokens") and type(v) is int and v >= 0}
        if e.get("type") == "thread.started":
            meta["thread"] = e.get("thread_id")
        note = item.get("message", "") if item else e.get("message", "")
        if note and isinstance(note, str):
            meta.setdefault("notices", []).append(dict(digest=digest(note.encode()),
                known_development_warning=note == _development_notice(),
                tags=[s for s in ("Reconnecting", "config", "feature", "warning", "model",
                     "quota", "credit", "billing", "usage limit", "login") if s.lower() in note.lower()]))
    return lines


def windows():
    return os.name == "nt"


def run(root, slot, schema, packet, timeout=295):
    require(windows() and root.parent.name == RUN and slot in ("synthetic", *SLOTS))
    require(digest(schema.read_bytes()) == SCHEMA)
    request = judge_request(packet["system"], packet["request"], packet["ids"])
    cmd = command(schema)
    folder = root/"judge"
    with tempfile.TemporaryDirectory(prefix="rt7e-") as temp:
        env = {k:v for k,v in os.environ.items() if k.upper() in {
            "SYSTEMROOT","COMSPEC","WINDIR","PATH","USERPROFILE","APPDATA","LOCALAPPDATA",
            "HOMEDRIVE","HOMEPATH","TEMP","TMP","PROGRAMDATA","PROGRAMFILES","USERNAME"}}
        # Keep the machine's existing loopback HTTPS transport only. No provider redirect.
        from urllib.parse import urlsplit
        proxy = urlsplit(os.getenv("HTTPS_PROXY", ""))
        if proxy.hostname in ("localhost", "127.0.0.1", "::1") and not proxy.username and not proxy.password:
            env["HTTPS_PROXY"] = os.environ["HTTPS_PROXY"]
        auth = subprocess.run([cmd[0],"login","status"], cwd=temp, env=env, capture_output=True, timeout=10)
        require(auth.returncode == 0 and b"Logged in using ChatGPT" in auth.stdout+auth.stderr)
        require(not any(Path(temp).iterdir()))
        public_schema = Path(temp)/"evaluation.json"
        public_schema.write_bytes(schema.read_bytes())
        cmd = command(public_schema)
        record(folder/(slot+".start"), dict(**stamp(), cmd=["<schema>" if x==str(public_schema) else x for x in cmd[1:]], chatgpt=True,
                                            request_sha256=digest(request.encode()), ids=packet["ids"]))
        start = time.monotonic()
        meta = dict(model=MODEL, effort="high", source="locked CLI arguments", status="judge_error")
        try:
            meta["stage"] = "transport"
            try:
                res = subprocess.run(cmd, cwd=temp, env=env, input=request.encode(), capture_output=True,
                                     timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired as exc:
                meta["stage"] = "timeout"
                _capture(folder, slot, exc.stdout or b"", packet["ids"], meta)
                raise
            lines = _capture(folder, slot, res.stdout, packet["ids"], meta)
            err = res.stderr.decode("utf8","replace")
            meta["rc"] = res.returncode
            meta["issues"] = [kind for kind in ("schema", "auth", "login", "credits", "limit",
                              "failed", "config", "connect", "billing", "timed out", "unknown", "windows")
                              if kind in err.lower()]
            flags = re.findall(r"(?i)fallback|falling back|payment required|buy credits|out of credits|"
                               r"usage limit|quota exceeded|insufficient_quota|unknown feature|"
                               r"invalid config|missing field|not supported|not available|rate limit", err)
            meta["flags"] = flags
            require(res.returncode == 0 and not flags, "CLI unavailable or mismatch")
            meta["stage"] = "events"
            obj, _ = check_events(lines)
            meta["stage"] = "schema"
            validate(obj, packet["ids"])
            require("candidate_sha256" in meta, "unsafe or ambiguous candidate")
            record(folder/(slot+".json"), obj)
            meta.update(status="returned", stage="returned")
            return obj
        finally:
            record(folder/(slot+".end"), dict(**stamp(), **meta, elapsed_s=time.monotonic()-start))
