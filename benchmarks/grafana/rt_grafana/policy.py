"""Only the current disposable Compose stack can service this trial."""
import datetime as dt
import hashlib
import http.client
import json
import re
import signal
import time
from contextlib import contextmanager

READ = set("""
list_datasources get_datasource search_dashboards get_dashboard_by_uid get_dashboard_summary
get_dashboard_property get_dashboard_panel_queries get_annotations query_loki_logs
list_loki_label_names list_loki_label_values query_loki_stats query_prometheus
list_prometheus_metric_names list_prometheus_metric_metadata list_prometheus_label_names
list_prometheus_label_values search_tempo_traces get_tempo_trace query_tempo_metrics
list_tempo_attribute_names list_tempo_attribute_values get_tempo_traceql_docs
""".split())
WRITE = {"update_dashboard", "create_annotation"}
LIMIT = 128 * 1024


def check(flag, reason="scope refused"):
    if not flag:
        raise ValueError(reason)


def encode(x):
    return json.dumps(x, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode()


def endpoint(project, url):
    check(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,119}", project))
    host = "o11y-stack-" + project
    check(url == f"http://{host}:8080/mcp")
    return host


@contextmanager
def deadline():
    def expire(*_):
        raise TimeoutError("MCP deadline")
    prev = signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, 20)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, prev)


class MCP:
    def __init__(self, project, url):
        self.host = endpoint(project, url)
        self.number = 0
        self.headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}

    def rpc(self, method, params):
        self.number += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not method.startswith("notifications/"):
            msg["id"] = self.number
        conn = http.client.HTTPConnection(self.host, 8080, timeout=19)
        with deadline():
            try:
                conn.request("POST", "/mcp", encode(msg), self.headers)
                res = conn.getresponse()
                check(res.status in (200, 202), "MCP HTTP failure or redirect")
                if method == "initialize" and res.getheader("Mcp-Session-Id"):
                    self.headers["Mcp-Session-Id"] = res.getheader("Mcp-Session-Id")
                if "id" not in msg:
                    return {}
                if "text/event-stream" in res.getheader("Content-Type", ""):
                    left = 2**20
                    while True:
                        line = res.readline(left + 1)
                        left -= len(line)
                        check(line and left >= 0, "SSE EOF or over limit")
                        if line.startswith(b"data:"):
                            raw = line[5:].strip()
                            break
                else:
                    raw = res.read(2**20 + 1)
                    check(len(raw) <= 2**20, "response truncated at wire limit")
                reply = json.loads(raw)
                check(reply.get("id") == self.number and "result" in reply, "uncorrelated MCP result")
                return reply["result"]
            finally:
                conn.close()

    def discover(self):
        result = self.rpc("initialize", dict(protocolVersion="2025-03-26", capabilities={},
                                              clientInfo=dict(name="RolloutTrace", version="1")))
        check(result.get("protocolVersion") in ("2025-03-26", "2025-06-18", "2025-11-25"))
        self.headers["MCP-Protocol-Version"] = result["protocolVersion"]
        self.rpc("notifications/initialized", {})
        return self.rpc("tools/list", {})["tools"]

    def call(self, name, args):
        result = self.rpc("tools/call", dict(name=name, arguments=args))
        check(not result.get("isError"), "MCP tool error")
        return result.get("structuredContent", result.get("content", []))


class Scope:
    def __init__(self, transport, clock, permit, log):
        check(dt.datetime.strptime(clock, "%Y-%m-%dT%H:%M:00Z").strftime("%Y-%m-%dT%H:%M:00Z") == clock)
        self.transport, self.clock, self.permit, self.log = transport, clock, permit, log
        self.count = 0
        self.schemas = {}
        for tool in transport.discover():
            name = tool["name"]
            if name in READ or (name in WRITE and permit and name == permit.get("tool")):
                schema = tool["inputSchema"]
                check(name not in self.schemas and schema.get("type") == "object")
                self.schemas[name] = schema
        check(self.schemas, "no supported tools")

    def invoke(self, program, name, args):
        if name not in WRITE:
            return self._one(program, name, args)
        # Host-approved exact mutation with an independently bound before/after read.
        spec = self.permit or {}
        if not (name == spec.get("tool") and args == spec.get("args") and self.count <= 29
                and spec.get("read") == {"create_annotation":"get_annotations",
                                          "update_dashboard":"get_dashboard_by_uid"}[name]
                and spec.get("organization") == 1 and spec.get("uid")
                and args.get("dashboardUID", args.get("uid")) == spec["uid"]
                and spec["uid"] in spec.get("read_args", {}).values()):
            return self._one(program, name, args, denied=True)
        self.permit = None
        before = self._one(program, spec["read"], spec["read_args"])
        check(not before["truncated"] and hashlib.sha256(encode(before["data"])).hexdigest() == spec.get("before_sha256"))
        change = self._one(program, name, args, writing=True)
        after = self._one(program, spec["read"], spec["read_args"])
        check(not after["truncated"] and before != after, "mutation not verified")
        return {"mutation": change, "readback_sha256": hashlib.sha256(encode(after)).hexdigest()}

    def _one(self, program, name, args, writing=False, denied=False):
        self.count += 1
        start = time.monotonic_ns()
        item = dict(program_id=program, tool=name, order=self.count, start_ns=start, scenario=self.clock,
                    outcome="rejected", scanned_bytes=None, bytes=None, truncated=False)
        try:
            check(self.count <= 32 and name in self.schemas and not denied and (writing or name in READ))
            schema = self.schemas[name]
            check(isinstance(args, dict) and set(args) <= set(schema.get("properties", {})))
            check(set(schema.get("required", ())) <= set(args))
            check(not re.search(r'(?i)(://|"(?:url|host|orgid|org_id|headers|endpoint|project|apiKey)"\s*:)', encode(args).decode()))
            if name == "query_loki_logs":
                limit = args.get("limit", 100)
                check(type(limit) is int and 1 <= limit <= 100)
                args = {**args, "limit": limit}
            item["range"] = {k: args[k] for k in ("start", "end", "from", "to", "startRfc3339",
                                                   "endRfc3339", "limit") if k in args}
            item["args_sha256"] = hashlib.sha256(encode(args)).hexdigest()
            answer = self.transport.call(name, args)
            raw = encode(answer)
            if name == "query_loki_logs" and isinstance(answer, list) and len(answer) > limit:
                item.update(truncated=True, bytes=len(raw))
                raise ValueError("log limit")
            item.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            check(time.monotonic_ns()-start <= 20_000_000_000, "tool timed out")
            check(not re.search(rb'(?i)(?:sk-[a-z0-9_-]{16,}|api[_-]?key\s*[:=]|Bearer\s+\S+)', raw))
            reply = {"data": answer, "truncated": False}
            if len(encode(reply)) > LIMIT:
                reply = {"truncated": True, "bytes": len(raw), "reason": "narrow the query"}
            item.update(outcome="returned", truncated=reply["truncated"], returned_bytes=len(encode(reply)))
            return reply
        except TimeoutError:
            item["outcome"] = "timeout"
            raise
        finally:
            item["duration_ns"] = time.monotonic_ns()-start
            self.log(item)
