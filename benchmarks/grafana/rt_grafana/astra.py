"""Isolated Windows-side semantic evaluator. No SDK credentials, retry or session reuse."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from .internal import MODEL, RUN, SCHEMA, SLOTS, digest, judge_request, record, require, stamp, validate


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


def check_events(lines):
    text, usage, thread = None, None, None
    types = []
    for raw in lines:
        event = json.loads(raw)
        kind = event["type"]
        types.append(kind)
        item = event.get("item", {})
        if kind == "error" or item.get("type") in ("error", "warning"):
            note = (item or event).get("message", "")
            require(not re.search("quota|limit reached|billing|credit|payment|model .*unavailable|"
                                  "falling back to model|model .*fallback|switched|unsupported model|"
                                  "authenticat|login required|not supported|not allowed", note, re.I))
            if kind == "error":
                require(note.startswith("Reconnecting...") and text is None)
            else:
                require(kind == "item.completed" and "turn.started" not in types
                        and (item.get("severity") == "warning" or item["type"] == "warning"))
            continue
        require(kind in ("thread.started", "turn.started", "turn.completed",
                         "item.started", "item.completed", "item.updated"))
        for field in ("model", "model_slug"):
            require(event.get(field, MODEL) == MODEL, "wrong model")
        require(event.get("reasoning_effort", "high") == "high")
        if kind == "thread.started":
            require(not thread)
            thread = event["thread_id"]
        if kind.startswith("item."):
            item = event["item"]
            require(item["type"] in ("agent_message", "reasoning"), "unexpected tool")
            if kind == "item.completed" and item["type"] == "agent_message":
                require(not text)
                text = item["text"]
        if kind == "turn.completed":
            usage = event.get("usage")
    require(thread and text and types[-1] == "turn.completed" and types.count("turn.started") == 1)
    return json.loads(text), dict(thread=thread, usage=usage, types=types)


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
            res = subprocess.run(cmd, cwd=temp, env=env, input=request.encode(), capture_output=True,
                                 timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            err = res.stderr.decode("utf8","replace")
            meta.update(rc=res.returncode, event_count=len(res.stdout.splitlines()))
            meta["issues"] = [kind for kind in ("schema", "auth", "login", "credits", "limit",
                              "failed", "config", "connect", "billing", "timed out", "unknown", "windows")
                              if kind in err.lower()]
            data = [json.loads(line) for line in res.stdout.splitlines()]
            meta["events"] = [dict(kind=e["type"], item=e.get("item", {}).get("type"),
                              severity=e.get("item", {}).get("severity")) for e in data]
            for e in data:
                if e["type"] == "turn.completed":
                    meta["usage"] = e.get("usage")
                if e["type"] == "thread.started":
                    meta["thread"] = e.get("thread_id")
                note = e.get("item", {}).get("message","") if "item" in e else e.get("message","")
                if note:
                    meta.setdefault("notices", []).append(dict(digest=digest(note.encode()),
                        tags=[s for s in ("Reconnecting", "config", "feature", "warning", "model",
                             "quota", "credit", "billing", "usage limit", "login") if s.lower() in note.lower()]))
            flags = re.findall(r"(?i)fallback|falling back|payment required|buy credits|out of credits|"
                               r"usage limit|quota exceeded|insufficient_quota|unknown feature|"
                               r"invalid config|missing field|not supported|not available|rate limit", err)
            meta["flags"] = flags
            require(res.returncode == 0 and not flags, "CLI unavailable or mismatch")
            obj, details = check_events(res.stdout.splitlines())
            meta.update(details)
            validate(obj, packet["ids"])
            record(folder/(slot+".json"), obj)
            meta.update(status="returned")
            return obj
        finally:
            record(folder/(slot+".end"), dict(**stamp(), **meta, elapsed_s=time.monotonic()-start))
