"""Investigation lifecycle, delivery receipts and journal-derived measurements."""
from time import monotonic_ns

from queries import QueryBroker
from replay import FILES, Rejected, Snapshot, atomic_put, canonical, digest, parse_alert, require, stamp, utc
from reporting import render_compact, validate_compact
from store import json_text, worker_lock


def enqueue(store, catalog, payload):
    received = store.time()
    try:
        alert = parse_alert(payload)
        existing = store.find_alert(alert["source"], alert["alert_id"])
        if existing:
            return store.duplicate(existing, json_text(alert))
        files, snapshot = catalog.read(alert["case_id"])
        snapshot.validate_alert(alert)
        catalog.stage(store.root, files, snapshot)
    except Rejected as error:
        store.event("intake_rejected", data={"code": error.code, "reason": str(error)})
        raise
    return store.submit(alert, snapshot, received)


def bounded_text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 1_200


def validate_answer(answer, view, broker):
    keys = {"case_id", "snapshot_id", "verdict", "rationale", "evidence_ids", "missing", "recommendation"}
    require(isinstance(answer, dict) and set(answer) == keys, "invalid_report", "Unexpected answer shape")
    require(answer["case_id"] == view.case_id and answer["snapshot_id"] == view.identity,
            "report_scope_mismatch", "Report is outside the bound replay view")
    require(answer["verdict"] in ("related", "unrelated", "insufficient_evidence") and bounded_text(answer["rationale"]),
            "invalid_report", "Verdict or rationale does not satisfy the contract")
    missing, references = answer["missing"], answer["evidence_ids"]
    require(isinstance(missing, list) and len(missing) <= 12 and all(bounded_text(item) for item in missing),
            "invalid_report", "Missing evidence list is malformed")
    require(isinstance(references, list) and len(references) <= 20 and all(isinstance(ref, str) for ref in references)
            and len(set(references)) == len(references), "invalid_report", "Evidence list is malformed")
    require(all(ref in view.items and ref in broker.returned_ids for ref in references),
            "invalid_evidence_reference", "Evidence was not returned by a read in this bound frozen snapshot")
    if answer["verdict"] == "insufficient_evidence":
        require(missing, "invalid_report", "An insufficient verdict requires concrete missing evidence")
    else:
        require(any(view.items[ref]["source"] != "bgl_background" for ref in references),
                "invalid_evidence_reference", "A causal verdict requires at least one non-background reference")
    recommendation = answer["recommendation"]
    require(isinstance(recommendation, dict) and set(recommendation) == {"action", "reason"} and
            recommendation["action"] in ("investigate", "no_change", "pause", "rollback") and bounded_text(recommendation["reason"]),
            "invalid_report", "Recommendation is malformed")


def metrics(events, attempt):
    relevant = [e for e in events if e["attempt"] == attempt]
    kinds = ("received", "persisted", "processing_started", "first_candidate_evidence", "validated_final_received",
             "dsh_process_exit", "report_rendered", "report_saved", "receipt_written")
    moments = {}
    for kind in kinds:
        matches = events if kind in ("received", "persisted") else relevant
        hit = next((e for e in matches if e["kind"] == kind), None)
        moments[kind] = {k: hit[k] for k in ("time_utc", "clock_id", "monotonic_ns")} if hit else None

    def duration(first, last):
        a, b = moments[first], moments[last]
        if a is None or b is None:
            return {"value_ms": None, "reason": "event_not_observed"}
        if a["clock_id"] == b["clock_id"]:
            return {"value_ms": (b["monotonic_ns"] - a["monotonic_ns"]) / 1_000_000, "source": "same_process_monotonic"}
        value = (utc(b["time_utc"]) - utc(a["time_utc"])).total_seconds() * 1000
        return {"value_ms": value, "source": "paired_runtime_utc"} if value >= 0 else {"value_ms": None, "reason": "wall_clock_regressed"}

    started = [e["data"] for e in relevant if e["kind"] == "query_started"]
    finished = [e["data"] for e in relevant if e["kind"] == "query_finished"]
    loaded = next((e["data"]["local_file_bytes"] for e in relevant if e["kind"] == "snapshot_loaded"), 0)

    def last(kind):
        return next((e["data"] for e in reversed(relevant) if e["kind"] == kind), {})

    requests = [e["data"] for e in relevant if e["kind"] == "dsh_model_request_usage"]
    final = last("validated_final_received")
    usage_fields = ("inputTokens", "cacheReadTokens", "cacheWriteTokens", "outputTokens", "totalTokens")
    totals = {field: sum(row["usage"][field] for row in requests)
              if requests and all(row["usage"].get(field) is not None for row in requests) else None for field in usage_fields}
    final_usage = next((row["usage"]["outputTokens"] for row in reversed(requests)
                        if final and row["text_sha256"] == final["answer_sha256"]), None)
    return {
        "attempt_id": attempt, "runtime_moments": moments,
        "durations": {
            "receive_to_persist": duration("received", "persisted"),
            "persist_to_worker": duration("persisted", "processing_started"),
            "worker_to_first_candidate": duration("processing_started", "first_candidate_evidence"),
            "receive_to_receipt": duration("received", "receipt_written"),
            "final_to_receipt": duration("validated_final_received", "receipt_written"),
        },
        "counts": {
            "outer_programs": sum(e["kind"] == "ptc_program_started" for e in relevant),
            "ptc_subcalls": sum(e["kind"] == "ptc_subcall" for e in relevant),
            "query_attempts": len(started),
            "queries_succeeded": sum(q["outcome"] == "ok" for q in finished),
            "queries_failed": sum(q["outcome"] != "ok" for q in finished),
            "queries_without_finish": len(started) - len(finished),
            "rejected_before_query": sum(e["kind"] == "tool_rejected" for e in relevant),
            "query_retries": 0,
        },
        "query_finished": finished,
        "local_file_bytes": loaded,
        "cached_scan_rows": sum(q["rows_read"] for q in finished),
        "cached_scan_source_bytes": sum(q["bytes_read"] for q in finished),
        "returned_rows": sum(q["rows_returned"] for q in finished),
        "returned_payload_bytes": sum(q["bytes_returned"] for q in finished),
        "loki_backend_scan_bytes": {"value": None, "reason": "local_replay_has_no_loki_query"},
        "first_correct_evidence_ms": {"value": None, "reason": "no_posthoc_scoring_in_this_card"},
        "model_tokens": {"value": totals["totalTokens"], "reason": None if totals["totalTokens"] is not None
                         else "verified_provider_usage_unavailable"},
        "model_usage": {"source": "dsh_native_assistant_message" if requests else None,
                        "observed_requests": len(requests) if requests else None, "requests": requests, "totals": totals,
                        "missing_fields": {field: "provider_field_missing" for field in usage_fields if totals[field] is None},
                        "final_output_tokens": final_usage,
                        "final_output_tokens_reason": None if final_usage is not None else "final_provider_usage_unavailable"},
        "dsh_turn": last("dsh_turn_completed") or {"wall_ms": None, "reason": "event_not_observed"},
        "dsh_cleanup": last("dsh_process_exit") or {"duration_ms": None, "reason": "event_not_observed"},
        "rendering": last("report_rendered") or {"duration_ms": None, "reason": "event_not_observed"},
        "final_output_bytes": final.get("final_output_bytes"),
        "report_bytes": last("report_saved").get("report_bytes"),
        "cost_usd": {"value": None, "reason": "no_verified_usage_and_rates"},
        "process_memory_bytes": {"value": None, "reason": "no_isolated_runtime_memory_measurement"},
    }


def _paths(store, identifier):
    delivery = store.root / "delivery"
    return delivery / f"{identifier}.report.json", delivery / f"{identifier}.receipt.json"


def status(store, identifier):
    task = store.task(identifier)
    events = store.history(identifier)
    report, receipt = _paths(store, identifier)
    return {
        "investigation_id": identifier, "state": task["state"], "attempt_id": task["attempt"],
        "alert": task["payload"], "snapshot_id": task["snapshot"], "error_code": task["error_code"],
        "report_file": str(report) if report.is_file() else None,
        "receipt_file": str(receipt) if receipt.is_file() else None,
        "failure_receipt_file": str(store.root / "failures" / f"{identifier}.json") if task["state"] == "failed" else None,
        "metrics": metrics(events, task["attempt"]), "journal": events,
    }


def _deliver(store, task):
    identifier = task["id"]
    report_path, receipt_path = _paths(store, identifier)
    body = canonical(task["report"])
    atomic_put(report_path, body)
    saved = store.time()
    if task["receipt"] is None:
        store.prepare_receipt(task, {
            "delivery_id": "local-" + identifier,
            "investigation_id": identifier, "case_id": task["payload"]["case_id"], "snapshot_id": task["snapshot"],
            "attempt_id": task["attempt"], "delivery_channel": "local_file",
            "receipt_prepared_at": stamp(), "report_sha256": digest(body), "report_file": report_path.name,
            "delivery_state_authority": "sqlite receipt_written event and delivered task state",
        }, saved, len(body))
        task = store.task(identifier)
    atomic_put(receipt_path, canonical(task["receipt"]))
    require(digest(report_path.read_bytes()) == task["receipt"]["report_sha256"] and
            receipt_path.read_bytes() == canonical(task["receipt"]),
            "delivery_verification_failed", "The written report and receipt could not be verified")
    store.delivered(task)


def _failure_file(store, task):
    outcome = status(store, task["id"])
    recorded = [event for event in outcome["journal"] if event["kind"] == "attempt_failed"]
    path = store.root / "failures" / f"{task['id']}.json"
    body = dict(outcome)
    body["journal"] = [e for e in outcome["journal"] if e["seq"] <= recorded[-1]["seq"]]
    atomic_put(path, canonical(body))


def work(store, adapter, identifier=None, *, budget=8, tool_timeout_ms=300, total_timeout_ms=90_000):
    with worker_lock(store, identifier) as task:
        if task is None:
            return {"state": "idle"}
        identifier = task["id"]
        if task["state"] in ("failed", "delivered"):
            if task["state"] == "failed" and not (store.root / "failures" / f"{identifier}.json").exists():
                _failure_file(store, task)
            return status(store, identifier)
        if task["state"] == "report_ready":
            _deliver(store, task)
            return status(store, identifier)
        view_dir = store.root / "snapshots" / task["snapshot"]
        try:
            require(view_dir.resolve().parent == store.root / "snapshots" and {item.name for item in view_dir.iterdir()} == set(FILES),
                    "snapshot_scope_mismatch", "Bound snapshot contains unexpected files")
            view = Snapshot.reopen(view_dir, task["payload"]["case_id"], task["hashes"])
            require(view.identity == task["snapshot"], "snapshot_hash_mismatch", "Persisted snapshot changed")
            require(not view.excluded, "snapshot_scope_mismatch", "Bound view contains out-of-window records")
            view.validate_alert(task["payload"])
            if task["state"] == "validated_final":
                checkpoint = store.final(task)
                answer, runtime = checkpoint["answer"], checkpoint["runtime"]
                if view.index:
                    for evidence_id in answer["evidence_ids"]:
                        if evidence_id not in view.items:
                            view.index.get(evidence_id)
                validate_compact(answer, view, set(checkpoint["returned_ids"]))
                cleanup = next((e["data"]["outcome"] for e in reversed(store.history(identifier))
                                if e["kind"] == "dsh_process_exit" and e["attempt"] == task["attempt"]), "unconfirmed")
                runtime = {**runtime, "cleanup": cleanup, "resumed_final": True}
                store.event("validated_final_resumed", identifier, task["attempt"], {"cleanup": cleanup})
            else:
                broker = QueryBroker(store, task, view, budget=budget, tool_timeout_ms=tool_timeout_ms, total_timeout_ms=total_timeout_ms)
                broker.log("snapshot_loaded", local_file_bytes=view.source_load_bytes)
                broker.log("adapter_entered", adapter=adapter.kind, mode="ptc")
                answer, runtime = adapter.investigate(view, view_dir, broker)
            compact = runtime.get("answer_format") == "compact_v1"
            if compact:
                start = monotonic_ns()
                answer = render_compact(answer, view)
                store.event("report_rendered", identifier, task["attempt"], {
                    "duration_ms": (monotonic_ns() - start) / 1_000_000,
                    "display_bytes": len(answer["display_zh"].encode("utf-8")), "model_calls": 0,
                })
            else:
                validate_answer(answer, view, broker)
            report = {
                "schema": "rollouttrace-report-v2" if compact else "rollouttrace-report-v1",
                "investigation_id": identifier, "attempt_id": task["attempt"],
                "investigation_status": "completed", "deployment_id": task["payload"]["deployment_id"],
                "artifact_id": task["payload"]["artifact_id"], "alert_id": task["payload"]["alert_id"],
                "snapshot_frozen_at": view.case["snapshot_frozen_at"], "runtime": runtime,
                "measurement_reference": "status command for this investigation_id",
                **answer,
            }
            store.report_ready(task, report)
        except (OSError, Rejected) as error:
            code = error.code if isinstance(error, Rejected) else "local_io_failure"
            detail = str(error) if isinstance(error, Rejected) else "Cannot read a bound view or operate its local adapter"
            current = store.task(identifier)
            if current["state"] == "validated_final":
                store.defer_final(current, code, detail)
                return status(store, identifier)
            if current["state"] != "failed":
                store.fail(task, code, detail)
            _failure_file(store, task)
            return status(store, identifier)
        _deliver(store, store.task(identifier))
        return status(store, identifier)
