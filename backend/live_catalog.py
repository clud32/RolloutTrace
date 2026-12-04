"""Verify native loopback capture and create one host-approvable case catalog."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import timedelta
import json
from pathlib import Path

from capture_http import CASES, read_rows
from replay import CASE_FILE_LIMIT, Catalog, FILES, Rejected, canonical, decode, digest, require, utc

SOURCE = "rollouttrace-loopback-test"
ORIGIN = "loopback_http_test"
SERVICE = "test-checkout"


def json_file(path):
    return decode(path.read_bytes())


def publish(path, value):
    path.write_bytes(canonical(value))


def check(condition, message):
    require(condition, "capture_integrity", message)


def verify_capture(case_dir, accept_development=False):
    summary = json_file(case_dir / "capture.json")
    event = json_file(case_dir / "event.json")
    plan = json_file(case_dir.parent / "plan.json")
    case_id = summary["case_id"]
    check(case_id == case_dir.name == event["case_id"] and summary["result"] == "captured", "Capture case is incomplete")
    check(plan["development"] is accept_development, "Unexpected development capture provenance")
    check(event["source"] == SOURCE and dict(CASES)[case_id] == summary["controlled_case"], "Unexpected event source or case control")
    for filename, manifest in summary["collected_files"].items():
        check(Path(filename).name == filename and not (case_dir / filename).is_symlink(), "Capture path escapes its case")
        body = (case_dir / filename).read_bytes()
        check(len(body) == manifest["size"] and digest(body) == manifest["sha256"], f"Captured bytes have changed: {filename}")

    deployments = {}
    for slot in ("baseline", "candidate"):
        start = json_file(case_dir / f"{slot}-start.json")
        exit_state = json_file(case_dir / f"{slot}-exit.json")
        cfg = (case_dir / f"{slot}-deployment.json").read_bytes()
        artifact = "sha256:" + digest(canonical({"test_service.py": plan["programs"]["test_service.py"],
                                                "deployment.json": digest(cfg)}))
        check(start["deployment"] == decode(cfg) and start["deployment"]["case_id"] == case_id and
              start["code_sha256"] == plan["programs"]["test_service.py"] and start["config_sha256"] == digest(cfg) and
              start["artifact_id"] == artifact and start["bind"] == "127.0.0.1", "Runtime artifact differs from capture plan")
        check(exit_state["code"] == 0 and exit_state["port_closed"] and exit_state["pid"] == start["pid"] and
              exit_state["port"] == start["port"], "Service did not shut down cleanly")
        deployments[slot] = start

    requests = read_rows(case_dir / "requests.ndjson")
    sent = {request["request_id"]: request for request in requests if "sent_at" in request}
    check(len({r["request_id"] for r in requests}) == len(requests), "Duplicate request plans")
    phases = defaultdict(list)
    source_map, starts = {}, {}
    checked_rows = read_rows(case_dir / "collected.ndjson")
    with ExitStack() as open_files:
        raw = {slot:open_files.enter_context((case_dir / f"{slot}-server.ndjson").open("rb"))
               for slot in deployments}
        by_filename = {f"{slot}-server.ndjson": slot for slot in deployments}
        for record in checked_rows:
            slot = by_filename.get(record["raw_file"])
            check(slot is not None, "Unexpected native log file")
            file = raw[slot]
            check(file.tell() == record["raw_offset"], "Missing or overlapping native offsets")
            line = file.readline()
            fact = record["event"]
            check(len(line) == record["raw_bytes"] and digest(line) == record["raw_sha256"] and decode(line) == fact,
                  "Collector record differs from the actual service bytes")
            check(utc(fact["event_time"]) <= utc(record["first_read_at"]), "Collection availability predates native event")
            check(fact["artifact_id"] == deployments[slot]["artifact_id"], "Unexpected artifact identity in native log")
            if fact["type"] == "deployment_start":
                check(slot not in starts and fact == deployments[slot], "Native startup does not match the launched artifact")
                starts[slot] = record
            elif fact["type"] == "deployment_stop":
                check(fact["pid"] == deployments[slot]["pid"], "Unexpected stop identity")
            else:
                request_id = fact.get("request_id")
                driver = sent.get(request_id)
                check(fact["type"] == "request" and driver and request_id not in source_map and fact["path"] == "/checkout",
                      "Unexpected or duplicate test service request")
                check((driver["phase"] == "baseline") == (slot == "baseline"), "Request reached the wrong deployment")
                if driver["result"] == "http_response":
                    check(driver["status"] == fact["status"] == driver["body"]["status"] and
                          driver["artifact_id"] == fact["artifact_id"] == driver["body"]["artifact"] and
                          driver["body"]["message"] == fact["message"] and fact["response_written"],
                          "HTTP response does not correspond to its native log")
                source_map[request_id] = record
                phases[driver["phase"]].append(record)
        check(set(starts) == set(raw) and all(not file.read() for file in raw.values()), "Collector missed native bytes")
    check(all(r["request_id"] in source_map for r in requests if r["result"] == "http_response"),
          "At least one actual HTTP response is absent from native collection")
    basis = sent.get(event["basis_request_id"])
    check(basis and basis["phase"] == "sustain" and basis["result"] == "http_response" and
          basis["status"] == event["basis_http_status"] and basis["request_id"] in source_map and
          event["candidate_deployment_id"] == deployments["candidate"]["deployment"]["deployment_id"],
          "Monitor event lacks an actual sustained HTTP response")
    check((event["kind"] == "http_5xx_monitor" and basis["status"] >= 500) if summary["controlled_case"]
          else (event["kind"] == "deployment_verification" and basis["status"] == 200), "Event does not match its monitor")
    for stage in summary["phases"]:
        case_rows = phases[stage["phase"]]
        check(len(case_rows) == stage["service_received"] and sum(r["raw_bytes"] for r in case_rows) == stage["raw_request_bytes"] and
              dict(Counter(str(r["event"]["status"]) for r in case_rows)) == stage["log_statuses"],
              f"Native count or bytes differ for {stage['phase']}")
    return summary, event, deployments, starts, phases, source_map


def common(case, index, time, available, source, artifact):
    return {"evidence_id": f"{case}-E{index:04d}", "event_time": time, "available_at": available,
            "service": SERVICE, "source": source, "artifact_id": artifact}


def raw_ref(record):
    event = record["event"]
    return {**{name: record[name] for name in ("raw_file", "raw_offset", "raw_bytes", "raw_sha256", "first_read_at")},
            "event_time": event["event_time"], "request_id": event.get("request_id")}


def build(case_dir, out_dir, *, accept_development=False):
    summary, trigger, deployments, starts, phases, source_map = verify_capture(case_dir, accept_development)
    case = summary["case_id"]
    cutoff = trigger["generated_at"]
    start = deployments["baseline"]["event_time"]
    candidate = deployments["candidate"]
    old_artifact, new_artifact = (deployments[slot]["artifact_id"] for slot in ("baseline", "candidate"))
    timeline = {row["phase"]: row for row in summary["phases"]}
    available = summary.get("aggregate_available_at")
    if accept_development and available is None:
        available = cutoff
    check(available is not None and utc(start) < utc(available) <= utc(cutoff), "Missing in-window captured aggregate time")
    last_slice_start = utc(timeline["sustain"]["phase_start"]) + timedelta(seconds=max(0, timeline["sustain"]["planned_duration_s"] - 20))
    refs = {}
    deploy = {
        **common(case, 1, candidate["event_time"], starts["candidate"]["first_read_at"], "loopback_deployment", new_artifact),
        "deployment_id": candidate["deployment"]["deployment_id"], "previous_artifact_id": old_artifact,
        "target_environment": "local_loopback_test", "traffic_split_percentages": {"previous": 0, "current": 100},
    }
    alert = {
        **common(case, 2, cutoff, cutoff, SOURCE, new_artifact),
        "alert_id": f"{case}-A01", "planned_delivery_at": cutoff, "delivered_at": cutoff,
        "summary": "Test checkout monitor recorded HTTP 5xx on the candidate" if trigger["kind"] == "http_5xx_monitor"
                   else "Scheduled loopback deployment validation completed with recorded checkout requests",
    }
    refs[deploy["evidence_id"]] = {"kind": "native_deployment", "record": raw_ref(starts["candidate"])}
    refs[alert["evidence_id"]] = {"kind": "actual_monitor_event", "event_file": "event.json",
                                 "event_sha256": digest((case_dir / "event.json").read_bytes()),
                                 "request": raw_ref(source_map[trigger["basis_request_id"]])}
    projected = []
    for number, (phase, row) in enumerate(((p, record) for p, records in phases.items() for record in records), 100):
        check(number < 10_000, "Case log evidence identity exhausted")
        event = row["event"]
        body = {**common(case, number, event["event_time"], row["first_read_at"], "loopback_http_server", event["artifact_id"]),
                "level": "ERROR" if event["status"] >= 500 else "INFO", "component": "test_checkout_handler",
                "message": f'{event["status"]} GET {event["path"]} [{event["request_id"]}] {event["message"]}'}
        projected.append((phase, row, body, canonical(body)))
    eligible = [(phase, row, body, blob) for phase, row, body, blob in projected
                if utc(start) <= utc(body["event_time"]) <= utc(body["available_at"]) <= utc(cutoff)]
    use_slice = sum(len(blob) for _, _, _, blob in eligible) > CASE_FILE_LIMIT
    log_lines = []
    exclusions = defaultdict(list)
    for phase, row, body, blob in projected:
        event = utc(body["event_time"])
        within = utc(start) <= event <= utc(body["available_at"]) <= utc(cutoff)
        if not within or (use_slice and phase not in ("baseline", "smoke") and (phase != "sustain" or event < last_slice_start)):
            reason = "late_or_outside_observation" if not within else "time_slice"
            exclusions[(phase, reason)].append((body["event_time"], row["raw_bytes"], len(blob)))
            continue
        log_lines.append(blob)
        refs[body["evidence_id"]] = {"kind": "native_http_request", "phase": phase, "record": raw_ref(row)}
    logs = b"".join(log_lines)
    check(0 < len(logs) <= CASE_FILE_LIMIT, "Selected log slice does not fit the file budget")

    metrics = []
    for number, phase, artifact in ((10, "baseline", old_artifact), (11, "sustain", new_artifact)):
        all_rows = phases[phase]
        visible = [row for row in all_rows if utc(start) <= utc(row["event"]["event_time"]) <= utc(row["first_read_at"]) <= utc(available)]
        check(visible, "An aggregate lacks visible requests")
        stage = timeline[phase]
        latencies = sorted(r["event"]["handler_ns"] / 1_000_000 for r in visible)
        errors = sum(r["event"]["status"] >= 500 for r in visible)
        times = [r["event"]["event_time"] for r in visible]
        metric = {
            **common(case, number, max(times), available, "loopback_http_aggregate", artifact),
            "interval_start": min(times), "interval_end": max(times), "requests": len(visible),
            "errors": errors, "latency_p95_ms": latencies[(len(latencies) * 95 + 99) // 100 - 1],
        }
        if len(visible) == len(all_rows) and not accept_development:
            check((min(times), max(times), metric["latency_p95_ms"]) ==
                  (stage["first_server_at"], stage["last_server_at"], stage["server_latency_p95_ms"]),
                  "Snapshot aggregate differs from pre-alert counts")
        metrics.append(canonical(metric))
        refs[metric["evidence_id"]] = {
            "kind": "native_request_aggregate", "phase": phase, "capture_summary": "capture.json",
            "capture_summary_sha256": digest((case_dir / "capture.json").read_bytes()), "requests": [raw_ref(r) for r in visible],
        }

    meta = {"case_id": case, "origin": ORIGIN, "incident_service": SERVICE,
            "prompt": "Use this frozen loopback release test to distinguish a rollout regression from a healthy validation.",
            "observation_start": start, "snapshot_frozen_at": cutoff, "visibility_rule": "event_and_actual_first_read_in_window",
            "report_clock_starts_at": cutoff, "report_clock_stops_on": "receipt_written",
            "report_delivery_deadline": (utc(cutoff) + timedelta(seconds=90)).isoformat(timespec="microseconds").replace("+00:00", "Z")}
    files = {"case.json": canonical(meta), "deploy.json": canonical(deploy), "alert.json": canonical(alert),
             "logs.ndjson": logs, "metrics.ndjson": b"".join(metrics)}
    check(set(files) == set(FILES), "Incomplete case files")
    out_dir.mkdir()
    catalog_dir = out_dir / "agent-catalog"
    case_output = catalog_dir / "corpus" / "agent" / case
    case_output.mkdir(parents=True)
    lines = []
    for name, data in sorted(files.items()):
        (case_output / name).write_bytes(data)
        lines.append(f"{digest(data)}  corpus/agent/{case}/{name}\n")
    manifest = "".join(lines).encode("ascii")
    (catalog_dir / "AGENT-MANIFEST.sha256").write_bytes(manifest)
    proposed = {"root": str(catalog_dir), "manifest_sha256": digest(manifest), "source": SOURCE}
    publish(out_dir / "approval-proposal.json", proposed)
    _, verified = Catalog(catalog_dir, proposed["manifest_sha256"], SOURCE).read(case)
    check(not verified.excluded, "Built snapshot contains evidence excluded by the frozen window")
    exclusion_counts = [{"phase": phase, "reason": reason, "earliest_event": min(row[0] for row in values),
                         "latest_event": max(row[0] for row in values), "rows": len(values),
                         "raw_bytes": sum(row[1] for row in values), "projected_bytes": sum(row[2] for row in values)}
                        for (phase, reason), values in sorted(exclusions.items())]
    publish(out_dir / "evidence-index.json", {"source_directory": str(case_dir), "case_id": case, "snapshot_id": verified.identity,
                                              "location": "raw offsets are zero-based byte offsets", "evidence": refs})
    publish(out_dir / "scorer-only.json", {
        "case_id": case, "source": "predeclared deployment configuration and independent response correlation",
        "expected_verdict": "related" if summary["controlled_case"] else "unrelated",
        "candidate_tax_trust_root": candidate["deployment"]["tax_trust_root"], "expected_action": "rollback" if summary["controlled_case"] else "no_change",
        "basis": trigger["basis_request_id"], "actual_sustained_status_counts": timeline["sustain"]["log_statuses"],
        "old_artifact": old_artifact, "new_artifact": new_artifact,
    })
    result = {"case_id": case, "manifest_sha256": proposed["manifest_sha256"], "snapshot_id": verified.identity,
              "files": {name: len(data) for name, data in files.items()}, "start": start, "cutoff": cutoff,
              "prospective_slice": {"used": use_slice, "last_sustain_slice_start": last_slice_start.isoformat(),
                                    "rule": "all eligible when within the file limit; otherwise baseline, candidate smoke and final 20 seconds of sustain"},
              "log_rows_included": len(log_lines), "log_rows_since_start": len(projected),
              "eligible_before_slice": len(eligible), "exclusions": exclusion_counts,
              "sustained_requests": timeline["sustain"]["service_received"], "source_files_verified": summary["collected_files"]}
    publish(out_dir / "conversion.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-case", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    try:
        outcome = build(args.capture_case.resolve(), args.out.resolve(), accept_development=args.development)
    except (OSError, Rejected) as error:
        print(f"Conversion rejected: {error}")
        return 2
    print(json.dumps({k: outcome[k] for k in ("case_id", "manifest_sha256", "snapshot_id", "files", "exclusions")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
