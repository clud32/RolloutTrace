"""DSH stdout is untrusted. Persist only scoped actions, usage and completed text."""
import datetime as dt
import hashlib
import os
import re
import time

if __package__:
    from .policy import check, encode
else:
    from policy import check, encode


def safe(value):
    check(isinstance(value, str) and value.strip() and
          not re.search(r"(?i)(sk-[a-z0-9_-]{16,}|bearer\s+\S+|api[_-]?key\s*[:=])", value))
    return value


class Trace:
    def __init__(self, root, prompt, scope):
        self.root, self.scope = root, scope
        self.target = root/"trajectory.json"
        check(not self.target.exists())
        self.sid = self.bound = self.phase = self.program = self.answer = None
        self.idle = False
        self.ids, self.usage, self.calls = set(), [], []
        self.request = 0
        self.doc = dict(schema_version="ATIF-v1.7", steps=[],
                        agent=dict(name="RolloutTrace", version="1", model_name="deepseek/deepseek-flash"))
        self.step("user", safe(prompt))

    def step(self, source, message, **fields):
        steps = self.doc["steps"]
        steps.append(dict(source=source, step_id=len(steps)+1, message=message,
                          timestamp=dt.datetime.now(dt.timezone.utc).isoformat(), **fields))
        temp = self.target.with_suffix(".part")
        with temp.open("xb") as f:
            f.write(encode(self.doc))
            f.flush()
            os.fsync(f.fileno())
        temp.replace(self.target)

    def event(self, e):
        kind = e["type"]
        check(self.answer is None and kind not in ("rt_guard_failure", "error"))
        if kind == "rt_guard":
            check(not self.sid and e["presented"] == "run_code" and e["mode"] == "read-only"
                  and e["runtime"] == "capability-only" and e["provider"] == "deepseek-official"
                  and e["model"] == "deepseek-flash" and e["tools"] == list(self.scope.schemas))
            self.sid = self.doc["session_id"] = safe(e["session_id"])
            self.scope.log(dict(kind=kind, session=self.sid, at_ns=time.monotonic_ns(), tools=e["tools"]))
            return
        if kind == "session":
            check(self.sid and not self.bound and self.sid == e["sessionId"])
            self.bound = True
            return
        if kind not in ("rt_turn", "rt_usage", "rt_input", "tool_call", "tool_result",
                        "rt_program", "rt_query", "final"):
            return
        check(self.bound and e.get("session_id", self.sid) == self.sid)
        if kind == "rt_turn":
            check((self.phase, e["phase"]) in ((None,"started"), ("started","ended")))
            self.phase = e["phase"]
            check(self.phase == "started" or (not self.program and e["reason"] == "completed"))
            self.scope.log(dict(kind=kind, phase=self.phase, at_ns=time.monotonic_ns()))
        elif kind == "rt_input":
            check(self.phase == "ended" and e["idle"] is True and not self.idle)
            self.idle = True
        elif kind == "final":
            check(self.idle and e["sessionId"] == self.sid and e["reason"]["kind"] == "completed")
            self.answer = safe(e["text"])
            self.doc["final_metrics"] = self.metrics()
            self.step("agent", self.answer)
            self.scope.log(dict(kind=kind, sha256=hashlib.sha256(self.answer.encode()).hexdigest(),
                                at_ns=time.monotonic_ns()))
        else:
            check(self.phase == "started")
            if kind == "rt_usage":
                u = e.get("usage") or {}
                row = {k:u.get(k) for k in ("inputTokens","cacheReadTokens","cacheWriteTokens",
                                            "outputTokens","totalTokens")}
                check(all(v is None or type(v) is int and v >= 0 for v in row.values()))
                check(type(e["seq"]) is int and (not self.usage or e["seq"] > self.usage[-1]["seq"]))
                self.usage.append(dict(seq=e["seq"], **row))
                self.scope.log(dict(kind=kind, **self.usage[-1]))
            if kind == "tool_call":
                check(not self.program and e["tool"] == "run_code" and e["callId"] not in self.ids)
                self.program, self.code, self.calls = safe(e["callId"]), None, []
                self.ids.add(self.program)
            if kind == "rt_program":
                check(self.program and not self.code)
                self.code = safe(e["code"])
            if kind == "rt_query":
                check(self.program and self.code and e["scenario"] == self.scope.clock
                      and e["program_id"] == self.program and e["session_id"] == self.sid
                      and e["request_id"] == self.request+1)
                self.request += 1
                try:
                    result = self.scope.invoke(self.program, e["tool"], e["args"])
                except (ValueError, TimeoutError, OSError) as exc:
                    result = {"error":type(exc).__name__}
                self.calls.append(dict(tool=e["tool"], result_sha256=hashlib.sha256(encode(result)).hexdigest()))
                return dict(type="rt_query_result", request_id=self.request, result=result)
            if kind == "tool_result":
                check(self.program and e["callId"] == self.program and e["status"] in ("completed","error"))
                check(self.code or e["status"] == "error")
                tool = dict(tool_call_id=self.program, function_name="run_code",
                            arguments={"code":self.code} if self.code else {})
                result = dict(source_call_id=self.program, content=encode(dict(status=e["status"],
                              children=self.calls)).decode(), extra={"is_error":e["status"]=="error"})
                self.step("agent", "", tool_calls=[tool], observation={"results":[result]})
                self.program = None

    def metrics(self):
        def total(key):
            values = [row[key] for row in self.usage]
            return sum(values) if values and None not in values else None
        tok = [total(k) for k in ("inputTokens","cacheReadTokens","cacheWriteTokens")]
        return dict(total_prompt_tokens=sum(tok) if None not in tok else None,
                    total_cached_tokens=tok[1], total_completion_tokens=total("outputTokens"),
                    total_cost_usd=None)

    def finish(self):
        check(self.answer, "missing DSH final")
        return self.answer
