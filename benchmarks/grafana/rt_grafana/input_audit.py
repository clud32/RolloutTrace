"""Final-wire audit shared by the internal runner and the offline subprocess."""
import datetime as dt
import hashlib
import json
import os
import re
import time
from pathlib import Path

ENDPOINT = "https://api.deepseek.com/anthropic/v1/messages"
# Reviewed DSH 0.2.2-rc.3 read-only profile. New profiles need explicit review.
SYSTEM = "fab2e5fc0e63c37d134ffe11dc409f3767880e34f0a239f767f4b4b878e709bc"
TOOLS = "d1591e6a6e30c459f82548c953964ea09debd3c12460a1b877cc9c111801bce9"
PARAMETERS = "8c7b1d57e9d8991b39214c8958a12578fcc79bf4d4af5e17a52b7f8729f5bf8a"
FORBIDDEN = {"scoring_note", "case_id", "v12_backfill", "ground_truth", "answer_key",
             "score", "scorer", "rubric", "criteria", "verifier", "reference_answer"}


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def digest(obj):
    return sha(dump(obj))


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def append(path, obj):
    with path.open("ab") as f:
        data = (dump(dict(obj, utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                          monotonic_ns=time.perf_counter_ns()))+"\n").encode()
        ensure(f.write(data) == len(data), "incomplete_write")
        f.flush()
        os.fsync(f.fileno())


def screen(obj, depth=0):
    ensure(depth < 36, "nested_depth")
    if isinstance(obj, dict):
        for k, value in obj.items():
            ensure(k.casefold() not in FORBIDDEN, "assessment_field")
            screen(value, depth+1)
    elif isinstance(obj, list):
        for value in obj:
            screen(value, depth+1)
    elif isinstance(obj, str) and obj.strip().startswith(("{", "[", '"')):
        try:
            nested = json.loads(obj)
        except ValueError:
            return
        screen(nested, depth+1)


def context(work):
    return ('<system-reminder>\nThe following information describes your current session:\n\n'
            f'Current working directory: {dump(str(work))}.\n\n'
            'Current DSH file policy: read-only. Any available operation enforced by the DSH file '
            'sandbox cannot modify files in the standing mode. Do not refuse a required modification '
            'from this policy alone: try an available tool normally and follow any denial and '
            'escalation guidance it returns.\n\nApproval prompts are disabled in this session: actions '
            'that require approval are rejected automatically — do not request sandbox escalation '
            '(do not set `sandbox_permissions`).\n</system-reminder>')


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for part in obj.values():
            yield from strings(part)
    elif isinstance(obj, list):
        for part in obj:
            yield from strings(part)


class Audit:
    """Bind each request to trusted session events. No wire text is written to disk."""
    def __init__(self, root, run, trial, work, prompt, scope):
        self.root, self.work = Path(root), Path(work).resolve()
        self.run, self.trial, self.prompt, self.scope = run, trial, prompt, scope
        self.history = []
        self.assistant = self.render = self.pending = None
        self.seq = 0
        self.seen = set()
        self.blocked = False
        self.listings = 0
        self.excluded = ()
        self.required = None

    def log(self, stream, **row):
        append(self.root / (stream+".jsonl"), dict(run=self.run, trial=self.trial, **row))

    def observe(self, event, trace, reply):
        kind = event["type"]
        if kind == "rt_listing":
            self.listings += 1
            self.log("preflight", kind="list", session=trace.sid)
        elif kind == "rt_usage":
            self.assistant = event["sources"]
            self.children = []
        elif kind == "rt_query":
            ensure(trace.program and reply and "error" not in reply["result"], "failed_child")
            self.log("children", session=trace.sid, parent=trace.program, request=trace.request,
                     name=event["tool"], args=digest(event["args"]), result=digest(reply["result"]),
                     scenario=self.scope.clock)
            self.children.append(dict(name=event["tool"], args=digest(event["args"]),
                                      result=digest(reply["result"])))
        elif kind == "rt_render":
            ensure(self.children and self.children == event["bindings"] and trace.program, "ptc_origin")
            self.render = event["result"]
        elif kind == "tool_result":
            ensure(self.render and self.assistant and event["status"] == "completed", "bad_result")
            source = dict(session=trace.sid, parent=event["callId"], scenario=self.scope.clock,
                          order=len(self.history)+1, children=self.children, result=self.render,
                          code=sha(trace.code), assistant=self.assistant)
            self.history.append(source)
            self.log("sources", **source)
            self.assistant = self.render = None

    def next_sequence(self):
        return len(self.history)+1

    def retry_number(self):
        return 0

    def inspect(self, e, trace, row):
        ensure(not self.pending and not self.blocked and self.scope is trace.scope and
               e["run"] == self.run and e["trial"] == self.trial and e["session"] == trace.sid and
               trace.bound and trace.phase == "started" and trace.sid and
               e["seq"] == self.seq and self.seq == self.next_sequence(), "scope_or_sequence")
        ensure(e["target"] == ENDPOINT and e["method"] == "POST" and
               sha(e["body"]) == e["sha256"] and re.fullmatch("[0-9a-f]{64}", e["nonce"]) and
               e["nonce"] not in self.seen, "envelope")
        self.seen.add(e["nonce"])
        x = json.loads(e["body"])
        ensure(dump(x) == e["body"], "noncanonical")
        blocks = row["blocks"]

        def block(kind, value, source):
            raw = dump(value)
            blocks.append(dict(index=len(blocks), kind=kind, bytes=len(raw.encode()),
                               sha256=sha(raw), source=source))

        # Object keys outside the known schema are covered by the pinned metadata hash.
        config = {k:v for k,v in x.items() if k not in ("messages","system","tools")}
        for k,v in x.items():
            if k == "messages":
                for i, msg in enumerate(v):
                    for pos, part in enumerate(msg["content"]):
                        source = ("prompt" if not pos else "profile") if not i else (
                            f'event:{(i+1)//2}' if i%2 else f'ptc:{i//2}')
                        role = msg["role"] if msg["role"] in ("user","assistant") else "unknown"
                        form = part.get("type")
                        if form not in ("text","thinking","tool_result","tool_use"):
                            form = "unknown"
                        block(role+"."+form, part, source)
            else:
                label = k if k in ("system","tools","model","max_tokens","thinking","stream",
                                        "output_config","dsh_plugin_packages") else "unknown"
                block(label, v, "frozen:"+label)
        joined = "".join(strings(x))
        adjacent = "".join(b.get("text","") for m in x["messages"] for b in m["content"]
                           if b.get("type") == "text" and isinstance(b.get("text"), str))
        visible = bool(self.required and self.required in joined)
        hits = sorted({sha(mark) for mark in self.excluded
                       if mark in joined or mark in adjacent or mark in e["body"]})
        row.update(marker_hits=hits, current_seen=visible)
        ensure(not hits, "excluded_marker")
        screen(x)
        for msg in x["messages"]:
            for part in msg["content"]:
                if part.get("type") == "tool_result":
                    ensure(all(s.get("type") == "text" for s in part["content"]), "unknown_block")
        ensure(digest(config) == PARAMETERS, "parameters")
        ensure(digest(x["system"]) == SYSTEM, "system")
        ensure(digest(x["tools"]) == TOOLS, "tools")
        ensure(digest(self.scope.schemas) == "06a6f3b9bddb97cf2f18355a66ef694cf0cd7c1aa8482f48bc433ec600d489ed", "catalog")
        row.update(tool_description=digest(x["tools"][0]["description"]),
                   tool_schema=digest(x["tools"][0]["input_schema"]), catalog=digest(self.scope.schemas),
                   workspace=sha(str(self.work)), profile=digest(context(self.work)))
        messages = x["messages"]
        first = dict(role="user", content=[dict(type="text", text=self.prompt),
                                           dict(type="text", text=context(self.work))])
        ensure(messages[0] == first, "prompt_or_context")
        ensure(len(messages) == 1+2*len(self.history), "unbound_history")
        for idx, witness in enumerate(self.history):
            a, result = messages[2*idx+1:2*idx+3]
            ensure(witness["session"] == trace.sid and witness["scenario"] == self.scope.clock and
                   set(a) == {"role","content"} and a["role"] == "assistant" and
                   [digest(p) for p in a["content"]] == witness["assistant"], "assistant_origin")
            calls = [p for p in a["content"] if p["type"] == "tool_use"]
            ensure(len(calls) == 1 and calls[0]["id"] == witness["parent"] and
                   calls[0]["name"] == "run_code" and
                   sha(calls[0]["input"]["code"]) == witness["code"], "parent_origin")
            ensure(set(result) == {"role","content"} and result["role"] == "user" and
                   len(result["content"]) == 1, "result_shape")
            item = result["content"][0]
            ensure(set(item) in ({"type","tool_use_id","content"},
                                 {"type","tool_use_id","content","is_error"}) and
                   item["type"] == "tool_result" and item["tool_use_id"] == witness["parent"] and
                   item.get("is_error", False) is False and len(item["content"]) == 1, "call_id")
            part = item["content"][0]
            ensure(set(part) == {"type","text"} and part["type"] == "text", "unknown_block")
            text = part["text"]
            content = json.loads(text)
            ensure(digest(content) == witness["result"] and
                   json.dumps(content, ensure_ascii=False, indent=2) == text, "result_origin")
        if self.required:
            ensure(visible == bool(self.history), "current_evidence")

    def authorize(self, e, trace):
        start = time.perf_counter_ns()
        self.seq += 1
        ident = dict(session=trace.sid, seq=self.seq, retry=self.retry_number())
        self.log("attempts", **ident, sha256=e["sha256"], bytes=len(e["body"].encode()),
                 method=e["method"], target=e["target"], nonce_sha256=sha(e["nonce"]))
        row = dict(**ident, sha256=e["sha256"], bytes=len(e["body"].encode()), blocks=[],
                   scenario=self.scope.clock)
        try:
            self.inspect(e, trace, row)
            reason = "allow"
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError) as exc:
            reason = str(exc) if type(exc) is ValueError and re.fullmatch("[a-z_]+",str(exc)) else "invalid_shape"
        row["decision"] = reason
        try:
            self.log("requests", **row)
        except OSError:
            reason = "audit_write"
            self.log("sink_failures", **ident, sha256=e["sha256"], reason=reason)
        self.pending = dict(**ident, sha256=e["sha256"], reason=reason,
                            audit_ns=time.perf_counter_ns()-start)
        if reason != "allow":
            self.blocked = True
            return ""
        return sha("\n".join((e["nonce"],self.run,self.trial,trace.sid,str(self.seq),ENDPOINT,"POST",e["sha256"])))

    def settle(self, event):
        p = self.pending
        ensure(p and event["seq"] == p["seq"], "settlement")
        sent = event["type"] == "sent"
        if sent:
            ensure(not self.blocked and p["sha256"] == event["sha256"], "delivery")
        else:
            self.blocked = True
        self.log("outcomes", **p, outcome=event["type"], status=event.get("status"),
                 reserve="sent" if sent else ("unsettled" if event["type"] == "network_error"
                                              else "cancelled" if p["reason"] == "allow" else "none"))
        self.pending = None
