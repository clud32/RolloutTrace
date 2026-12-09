"""The three scoped read capabilities exposed to DSH's program executor."""
from time import monotonic_ns
import re

from replay import Rejected, canonical, require, utc
from slots import slot

TOOLS = ("artifact_aggregate", "find_logs", "get_evidence")


class QueryBroker:
    def __init__(self, store, task, view, *, budget=8, tool_timeout_ms=300, total_timeout_ms=90_000, result_limit=20):
        self.store, self.task, self.view = store, task, view
        self.budget, self.tool_timeout_ms, self.result_limit = budget, tool_timeout_ms, result_limit
        self.deadline_ns = monotonic_ns() + total_timeout_ms * 1_000_000
        self.programs = set()
        self.calls = self.issued = self.successful_reads = 0
        self.returned_ids = set()
        self.first_candidate = False

    def log(self, kind, **data):
        self.store.event(kind, self.task["id"], self.task["attempt"], data)

    def start_program(self, identifier):
        require(isinstance(identifier, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,120}", identifier)
                and identifier not in self.programs and len(self.programs) < 32,
                "invalid_program", "Program transport identity missing or duplicated")
        self.programs.add(identifier)
        self.log("ptc_program_started", program_id=identifier)

    def window(self, args):
        start, end = utc(args.get("start_time")), utc(args.get("end_time"))
        require(self.view.start <= start <= end <= self.view.cutoff, "window_forbidden",
                "Query interval exceeds the frozen observation window")
        return start, end

    def arguments(self, tool, args):
        require(isinstance(args, dict) and tool in TOOLS, "tool_forbidden", "Unknown read capability")
        required = {
            "artifact_aggregate": {"artifact_id", "start_time", "end_time"},
            "find_logs": {"service", "start_time", "end_time", "limit"},
            "get_evidence": {"evidence_id"},
        }[tool]
        require(set(args) == required and all(isinstance(value, str) for key, value in args.items() if key != "limit"),
                "invalid_arguments", "Argument fields or types do not match tool")
        if tool == "get_evidence":
            require(bool(re.fullmatch(re.escape(self.view.case_id) + r"-E(?:[0-9]{4}|[0-9]{8})", args["evidence_id"])),
                    "scope_forbidden", "Evidence ID belongs outside the current case")
            return None
        start, end = self.window(args)
        if tool == "find_logs":
            require(args["service"] in self.view.services, "service_forbidden", "Service is outside this case")
            require(type(args["limit"]) is int and 1 <= args["limit"] <= self.result_limit,
                    "limit_forbidden", "Result limit exceeds the bound")
        else:
            require(args["artifact_id"] in (self.view.deploy["artifact_id"], self.view.deploy["previous_artifact_id"]),
                    "artifact_forbidden", "Artifact is outside this deployment")
        return start, end

    def call(self, *, case_id, snapshot_id, program_id, tool, args):
        self.calls += 1
        call_id = self.calls
        safe_tool = tool if isinstance(tool, str) and tool in TOOLS else "unrecognized"
        program = program_id if isinstance(program_id, str) and program_id in self.programs else None
        self.log("ptc_subcall", call_id=call_id, program_id=program, tool=safe_tool)
        try:
            require(case_id == self.view.case_id and snapshot_id == self.view.identity and program is not None,
                    "scope_forbidden", "Call is not bound to this case, snapshot and program")
            bounds = self.arguments(tool, args)
            require(self.issued < self.budget, "budget_exhausted", "Read budget for this attempt is exhausted")
        except Rejected as error:
            self.log("tool_rejected", call_id=call_id, code=error.code, detail=str(error), budget_used=self.issued)
            return {"ok": False, "code": error.code, "detail": str(error)}
        self.issued += 1
        waiting = monotonic_ns()
        self.log("query_queued", call_id=call_id, tool=safe_tool)
        try:
            with slot(self.store.root / "query-slots", ("0","1","2","3"), deadline_ns=self.deadline_ns,
                      code="query_gate_timeout") as token:
                return self.execute(call_id, tool, args, bounds, token, waiting)
        except Rejected as error:
            if error.code != "query_gate_timeout":
                raise
            self.log("tool_rejected", call_id=call_id, code=error.code, queue_ns=monotonic_ns()-waiting)
            return {"ok": False, "code": error.code, "detail": str(error)}

    def execute(self, call_id, tool, args, bounds, token, waiting):
        start = monotonic_ns()
        deadline = min(self.deadline_ns, start + self.tool_timeout_ms * 1_000_000)
        self.log("query_started", call_id=call_id, tool=tool, budget_used=self.issued, slot=token, queue_ns=start-waiting)
        scanned_rows = scanned_bytes = 0

        def count(row):
            nonlocal scanned_rows, scanned_bytes
            require(monotonic_ns() < deadline, "query_timeout", "Read timed out within the case budget")
            size = self.view.sizes.get(row["evidence_id"])
            if size is None:
                size = len(canonical(row))
            require(scanned_rows < 50_000 and scanned_bytes + size <= 32 * 1024**2,
                    "query_scan_limit", "Candidate row or record-byte budget reached")
            scanned_rows += 1
            scanned_bytes += size

        try:
            require(monotonic_ns() < deadline, "query_timeout", "Read timed out within the case budget")
            result = self.read(tool, args, bounds, count, deadline)
            require(monotonic_ns() < deadline, "query_timeout", "Read timed out within the case budget")
            refs = [row["evidence_id"] for row in result["records"]]
            returned = len(canonical({"ok": True, **result}))
            require(returned <= 64 * 1024, "query_return_limit", "Result exceeds the 64 KiB return budget")
            self.returned_ids.update(refs)
            self.successful_reads += 1 if scanned_rows else 0
            if refs and not self.first_candidate:
                self.first_candidate = True
                self.log("first_candidate_evidence", call_id=call_id, evidence_ids=refs)
            result = {"ok": True, **result}
            code = "ok"
        except Rejected as error:
            result = {"ok": False, "code": error.code, "detail": str(error)}
            code, refs, returned = error.code, [], 0
        self.log("query_finished", call_id=call_id, outcome=code, duration_ns=monotonic_ns() - start,
                 rows_read=scanned_rows, bytes_read=scanned_bytes, rows_returned=len(refs), bytes_returned=returned)
        return result

    def read(self, tool, args, bounds, count, deadline=None):
        if tool == "get_evidence":
            row = self.view.items.get(args["evidence_id"])
            if row is None and self.view.index:
                row = self.view.index.get(args["evidence_id"], count, deadline)
                require(row is not None, "evidence_unavailable", "Evidence is outside the frozen view or is absent")
                return {"records": [dict(row)]}
            require(row is not None, "evidence_unavailable", "Evidence is outside the frozen view or is absent")
            count(row)
            return {"records": [dict(row)]}
        start, end = bounds
        records = []
        if tool == "find_logs":
            if self.view.index:
                records = self.view.index.search(args["service"], bounds, args["limit"], count, deadline)
                return {"records": records, "limit_reached": len(records) == args["limit"]}
            for row in self.view.tables["logs.ndjson"]:
                count(row)
                if row["service"] == args["service"] and start <= utc(row["event_time"]) <= end:
                    records.append(dict(row))
                    if len(records) == args["limit"]:
                        break
            return {"records": records, "limit_reached": len(records) == args["limit"]}
        for row in self.view.tables["metrics.ndjson"]:
            count(row)
            if row["artifact_id"] == args["artifact_id"] and start <= utc(row["interval_start"]) <= utc(row["interval_end"]) <= end:
                records.append(dict(row))
        require(len(records) <= self.result_limit, "result_limit", "Metric interval returns too many observations")
        return {"records": records, "aggregate": {"requests": sum(r["requests"] for r in records),
                                                  "errors": sum(r["errors"] for r in records)}}
