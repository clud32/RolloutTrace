"""Deterministic offline checks; fixtures are injected here only, never by cli.py."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import engine
from engine import enqueue, status, work
from replay import Catalog, Rejected, Snapshot, canonical
from store import Store

CASE = "RT3A-01"
GAP = "RT3A-02"
CLI = Path(__file__).with_name("cli.py").resolve()


class Fixture:
    kind = "offline_test_double"

    def __init__(self, behavior="related"):
        self.behavior = behavior

    def investigate(self, view, directory, broker):
        assert set(p.name for p in directory.iterdir()) == {"alert.json", "case.json", "deploy.json", "logs.ndjson", "metrics.ndjson"}
        program = "fixture-program-1"
        broker.start_program(program)
        bounds = {"start_time": view.case["observation_start"], "end_time": view.case["snapshot_frozen_at"]}

        def read(tool, args, case_id=None):
            return broker.call(case_id=case_id or view.case_id, snapshot_id=view.identity, program_id=program, tool=tool, args=args)

        if self.behavior == "invalid_reference":
            assert read("get_evidence", {"evidence_id": "RT3A-03-E0010"}, case_id="RT3A-03")["code"] == "scope_forbidden"
            outside = {**bounds, "end_time": "2026-08-02T00:00:00Z"}
            assert read("find_logs", {"service": "checkout", **outside, "limit": 2})["code"] == "window_forbidden"
            assert read("find_logs", {"service": "checkout", **bounds, "limit": 21})["code"] == "limit_forbidden"
        metrics = read("artifact_aggregate", {"artifact_id": view.deploy["artifact_id"], **bounds})
        if not metrics["ok"]:
            raise Rejected(metrics["code"], metrics["detail"])
        primary = read("get_evidence", {"evidence_id": view.case_id + "-E0010"})
        if not primary["ok"]:
            raise Rejected(primary["code"], primary["detail"])
        relevant = [row["evidence_id"] for row in primary["records"]]
        if self.behavior == "insufficient":
            late = read("get_evidence", {"evidence_id": view.case_id + "-E9001"})
            assert late["code"] == "evidence_unavailable"
            gap = read("find_logs", {"service": "trace-receiver", **bounds, "limit": 4})
            assert gap["ok"] and gap["records"]
            relevant.extend(q["evidence_id"] for q in gap["records"])
        else:
            old = read("get_evidence", {"evidence_id": view.case_id + "-E0011"})
            assert old["ok"]
            relevant.extend(q["evidence_id"] for q in old["records"])
        if self.behavior == "invalid_reference":
            relevant = ["RT3A-03-E0010"]
        insufficient = self.behavior == "insufficient"
        return {
            "case_id": view.case_id, "snapshot_id": view.identity,
            "verdict": "insufficient_evidence" if insufficient else "related",
            "rationale": "Downstream trace group is not yet available." if insufficient else "The new artifact lacks the tax trust root and the previous artifact reaches the same endpoint.",
            "evidence_ids": relevant,
            "missing": ["downstream child span at the frozen cutoff"] if insufficient else [],
            "recommendation": {"action": "investigate", "reason": "Keep the current release controls and review the available evidence."},
        }, {"adapter": self.kind, "mode": "ptc", "source": "offline_fixture", "session_id": None}


def command(where, expected, *args):
    result = subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)], cwd=where, capture_output=True, text=True,
                            encoding="utf-8", timeout=30)
    assert result.returncode == expected, (args[:1], result.returncode, result.stderr, result.stdout[:400])
    return json.loads(result.stdout)


def verify_positive(root, catalog_path):
    cwd = root / "outside_backend"
    cwd.mkdir()
    workspace = root / "positive"
    alert = command(cwd, 0, "make-alert", "--corpus", catalog_path, "--case", CASE)
    envelope = cwd / "alert.json"
    envelope.write_bytes(canonical(alert))
    received = command(cwd, 0, "enqueue", "--workspace", workspace, "--corpus", catalog_path, "--input", envelope)
    identifier = received["investigation_id"]
    assert received["status"] == "accepted"
    db = Store(workspace)
    try:
        result = work(db, Fixture(), identifier)
    finally:
        db.close()
    assert result["state"] == "delivered"
    queried = command(cwd, 0, "status", "--workspace", workspace, "--id", identifier)
    report = json.loads(Path(queried["report_file"]).read_bytes())
    receipt = json.loads(Path(queried["receipt_file"]).read_bytes())
    assert report["runtime"]["source"] == "offline_fixture" and report["verdict"] == "related"
    assert report["deployment_id"] == alert["deployment_id"] and report["artifact_id"] == alert["artifact_id"]
    assert report["evidence_ids"] == [CASE + "-E0010", CASE + "-E0011"]
    assert receipt["report_sha256"] == sha256(Path(queried["report_file"]).read_bytes()).hexdigest()
    counts = Counter(e["kind"] for e in queried["journal"])
    m = queried["metrics"]
    finishes = [e["data"] for e in queried["journal"] if e["kind"] == "query_finished"]
    assert m["counts"]["outer_programs"] == counts["ptc_program_started"] == 1
    assert m["counts"]["ptc_subcalls"] == counts["ptc_subcall"] == 3
    assert m["counts"]["query_attempts"] == counts["query_started"] == len(finishes) == 3
    assert m["cached_scan_rows"] == sum(e["rows_read"] for e in finishes)
    assert m["returned_payload_bytes"] == sum(e["bytes_returned"] for e in finishes)
    a, b = (m["runtime_moments"][name] for name in ("processing_started", "first_candidate_evidence"))
    assert m["durations"]["worker_to_first_candidate"]["value_ms"] == (b["monotonic_ns"] - a["monotonic_ns"]) / 1_000_000
    assert m["model_tokens"]["value"] is None and m["cost_usd"]["value"] is None and m["process_memory_bytes"]["value"] is None

    repeat = command(cwd, 0, "enqueue", "--workspace", workspace, "--corpus", cwd / "catalog-not-mounted", "--input", envelope)
    assert repeat["status"] == "duplicate" and repeat["investigation_id"] == identifier
    envelope.write_bytes(canonical({**alert, "deployment_id": "different"}))
    conflict = command(cwd, 2, "enqueue", "--workspace", workspace, "--corpus", catalog_path, "--input", envelope)
    assert conflict["status"] == "conflict" and conflict["investigation_id"] == identifier
    replay = command(cwd, 0, "work", "--workspace", workspace, "--id", identifier)
    assert replay["state"] == "delivered" and replay["attempt_id"] == result["attempt_id"]
    assert len(list((workspace / "delivery").iterdir())) == 2
    database = Store(workspace)
    try:
        assert database.db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 1
    finally:
        database.close()
    return queried


def with_case(root, catalog, case, operation):
    db = Store(root)
    try:
        _, view = catalog.read(case)
        item = enqueue(db, catalog, view.expected_alert())
        return operation(db, item["investigation_id"])
    finally:
        db.close()


def rejection(root, catalog):
    db = Store(root / "reject")
    try:
        _, view = catalog.read(CASE)
        base = view.expected_alert()
        attempts = [
            ({**base, "case_id": "RT3A-99"}, "unknown_case"),
            ({**base, "received_at": "2026-99-01T00:00:00Z"}, "invalid_time"),
            ({**base, "artifact_id": "sha256:" + "f" * 64}, "alert_case_mismatch"),
            ({k: v for k, v in base.items() if k != "deployment_id"}, "invalid_alert"),
        ]
        for payload, code in attempts:
            try:
                enqueue(db, catalog, payload)
            except Rejected as error:
                assert error.code == code
            else:
                raise AssertionError(code)
        assert db.db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0
        assert db.db.execute("SELECT COUNT(*) FROM journal WHERE kind='intake_rejected'").fetchone()[0] == 4
        files, snapshot = catalog.read(GAP)
        canary = {**dict(snapshot.tables["logs.ndjson"][-1]), "evidence_id": GAP + "-E8001",
                  "event_time": "2026-08-01T09:11:00Z", "available_at": "2026-08-01T09:12:46Z"}
        dirty = {**files, "logs.ndjson": files["logs.ndjson"] + canonical(canary)}
        altered = Snapshot(GAP, dirty, {name: sha256(data).hexdigest() for name, data in dirty.items()})
        assert canary["evidence_id"] in altered.excluded and canary["evidence_id"] not in altered.items
        try:
            catalog.stage(db.root, dirty, altered)
        except Rejected as error:
            assert error.code == "snapshot_scope_mismatch"
        else:
            raise AssertionError("Late record could enter the physical mount")
        tampered = root / "tampered" / "corpus" / "agent" / CASE
        tampered.mkdir(parents=True)
        (root / "tampered" / "AGENT-MANIFEST.sha256").write_bytes((catalog.root / "AGENT-MANIFEST.sha256").read_bytes())
        for name, payload in catalog.read(CASE)[0].items():
            (tampered / name).write_bytes(payload + (b" " if name == "logs.ndjson" else b""))
        try:
            enqueue(db, Catalog(root / "tampered"), base)
        except Rejected as error:
            assert error.code == "snapshot_hash_mismatch"
        else:
            raise AssertionError("Tampered replay could be staged")
    finally:
        db.close()


def recovery(root, catalog):
    db = Store(root)
    _, view = catalog.read(CASE)
    nid = enqueue(db, catalog, view.expected_alert())["investigation_id"]
    stranded = db.claim(nid)["attempt"]
    put = engine.atomic_put

    def interrupt(path, data):
        if path.name.endswith(".receipt.json"):
            raise OSError("test interruption after saving the report")
        put(path, data)

    try:
        with patch("engine.atomic_put", side_effect=interrupt):
            try:
                work(db, Fixture(), nid)
            except OSError:
                assert db.task(nid)["state"] == "report_ready"
            else:
                raise AssertionError("Expected a simulated delivery interruption")
        ready = db.task(nid)
        assert ready["attempt"] != stranded
    finally:
        db.close()
    db = Store(root)
    try:
        recovered = work(db, Fixture(), nid)
    finally:
        db.close()
    assert recovered["state"] == "delivered" and recovered["attempt_id"] == ready["attempt"]
    counts = Counter(event["kind"] for event in recovered["journal"])
    assert counts["attempt_interrupted"] == counts["report_saved"] == counts["receipt_written"] == 1
    return recovered


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    catalog = Catalog(args.corpus)
    positive = verify_positive(root, catalog.root)
    rejection(root, catalog)
    negative = with_case(root / "gap", catalog, GAP, lambda db, nid: work(db, Fixture("insufficient"), nid))
    assert negative["state"] == "delivered"
    assert json.loads(Path(negative["report_file"]).read_bytes())["verdict"] == "insufficient_evidence"
    assert any(item["outcome"] == "evidence_unavailable" for item in negative["metrics"]["query_finished"])
    error_codes = {}
    for name, behavior, budget, timeout, expected in (
        ("invalid_reference", "invalid_reference", 8, 300, "invalid_evidence_reference"),
        ("quota", "related", 1, 300, "budget_exhausted"),
        ("timeout", "related", 8, 0, "query_timeout"),
    ):
        result = with_case(root / name, catalog, CASE, lambda db, nid: work(db, Fixture(behavior), nid, budget=budget, tool_timeout_ms=timeout))
        assert result["state"] == "failed" and result["error_code"] == expected
        assert result["report_file"] is None and Path(result["failure_receipt_file"]).is_file()
        assert result["metrics"]["counts"]["query_attempts"] > 0
        error_codes[name] = expected
    recovered = recovery(root / "recovery", catalog)
    product = root / "product"
    _, view = catalog.read(CASE)
    envelope = root / "product-alert.json"
    envelope.write_bytes(canonical(view.expected_alert()))
    item = command(root, 0, "enqueue", "--workspace", product, "--corpus", catalog.root, "--input", envelope)
    result = command(root, 3, "work", "--workspace", product, "--id", item["investigation_id"])
    assert result["state"] == "failed" and result["error_code"] == "dsh_profile_unavailable"
    assert result["metrics"]["counts"]["outer_programs"] == result["metrics"]["counts"]["query_attempts"] == 0
    assert not any(e["kind"] == "dsh_session_started" for e in result["journal"])
    proof = {
        "positive_id": positive["investigation_id"], "positive_report": positive["report_file"],
        "positive_receipt": positive["receipt_file"], "positive_metrics": positive["metrics"],
        "insufficient_id": negative["investigation_id"], "recovered_id": recovered["investigation_id"],
        "tested_failures": error_codes, "live_path": result["error_code"], "test_runtime": "offline_fixture",
        "test_coverage": ["valid_delivery", "late_snapshot_rejection", "unknown_case", "tampered_snapshot",
                          "duplicate_alert", "conflicting_alert", "restart_read", "restart_delivery",
                          "cross_case_query", "out_of_window_query", "overlarge_query", "invalid_report_reference",
                          "exhausted_budget", "query_timeout", "default_dsh_without_prerequisites"],
    }
    (root / "summary.json").write_bytes(canonical(proof))
    print(f"Offline checks: {len(proof['test_coverage'])} behaviors; fixture delivered {positive['investigation_id']}")
    print("Positive counts:", json.dumps(positive["metrics"]["counts"], sort_keys=True))
    print("Product path:", proof["live_path"], "| no DSH session or live program ran")
    print("Evidence:", root / "summary.json")


if __name__ == "__main__":
    main()
