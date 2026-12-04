"""Exercise the formal worker with a local headless transport double and no model."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from check_offline import CASE, command
from dsh import DshPtcAdapter, LOCK, MODEL, PROVIDER, TOOLS, child_options, headless_command, prepare_profile
from engine import enqueue, work
from replay import Catalog, canonical, digest
from reporting import render_compact
from store import Store

SESSION = "test-session-1"
CALL = "test-run-code-1"
ANSWER = {"verdict": "related", "evidence_ids": [CASE + "-E0010", CASE + "-E0011"],
          "missing": ["deployment_config"], "action": "rollback"}


def send(record):
    print(json.dumps(record, ensure_ascii=True), flush=True)


def fixture(scenario, snapshot_id):
    send({"type": "rt_guard", "session_id": SESSION, "tools": TOOLS, "presented": "run_code",
          "mode": "read-only", "runtime": "capability-only", "provider": PROVIDER, "model": MODEL})
    send({"type": "session", "sessionId": SESSION})
    send({"type": "rt_turn", "session_id": SESSION, "phase": "started", "time_ms": 1000})
    if scenario == "no_final":
        return
    if scenario == "timeout":
        sys.stdin.read()
        return
    send({"type": "tool_call", "tool": "run_code", "callId": CALL})
    for n, evidence_id in enumerate(ANSWER["evidence_ids"], 1):
        send({"type": "rt_query", "request_id": n, "program_id": CALL, "tool": "get_evidence",
              "args": {"evidence_id": evidence_id}, "session_id": SESSION, "case_id": CASE, "snapshot_id": snapshot_id})
        reply = json.loads(sys.stdin.readline())
        assert reply["request_id"] == n and reply["result"]["ok"]
    send({"type": "tool_result", "callId": CALL, "status": "completed"})
    answer = ANSWER if scenario != "invalid_reference" else {**ANSWER, "evidence_ids": [CASE + "-E9001"]}
    text = json.dumps(answer, separators=(",", ":"))
    if scenario == "invalid_json":
        text = "this is an invalid response"
    usage = {"inputTokens": 90, "cacheReadTokens": 30, "cacheWriteTokens": 0, "outputTokens": 42, "totalTokens": 162}
    if scenario == "missing_usage":
        del usage["cacheWriteTokens"]
    send({"type": "rt_usage", "session_id": SESSION, "seq": 9, "usage": usage,
          "text_sha256": digest(text.encode())})
    reason = "error" if scenario == "failed_turn" else "completed"
    send({"type": "rt_turn", "session_id": SESSION, "phase": "ended", "time_ms": 1021, "reason": reason})
    send({"type": "rt_input", "session_id": SESSION, "idle": True})
    final = {"type": "final", "sessionId": SESSION if scenario != "wrong_session" else "wrong-session",
             "reason": {"kind": reason}, "text": text}
    send(final)
    if scenario == "duplicate":
        send(final)
    if scenario == "conflict":
        send({**final, "text": "{}"})
    # This is the known CARD-004 dependency: the parent must close the input to let the child finish.
    assert sys.stdin.read() == ""
    if scenario == "hang_after_close":
        time.sleep(30)


class TransportFixture(DshPtcAdapter):
    kind = "offline_headless_transport_fixture"

    def __init__(self, scenario):
        self.scenario = scenario
        self.cleanup_seconds = 0.25 if scenario in ("hang_after_close", "timeout") else 2

    def launch(self, view, directory, run_home, broker):
        return subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--fixture", self.scenario, view.identity],
                                cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                **child_options())


def run_tests(root, catalog):
    root.mkdir()
    _, view = catalog.read(CASE)
    expected = {
        "close_input": ("delivered", None),
        "no_final": ("failed", "dsh_no_valid_final"),
        "timeout": ("failed", "dsh_timeout"),
        "invalid_json": ("failed", "invalid_report"),
        "invalid_reference": ("failed", "invalid_evidence_reference"),
        "failed_turn": ("failed", "dsh_unsuccessful_final"),
        "wrong_session": ("failed", "dsh_protocol_error"),
        "duplicate": ("delivered", None),
        "conflict": ("failed", "dsh_conflicting_terminal"),
        "missing_usage": ("delivered", None),
        "hang_after_close": ("validated_final", "dsh_cleanup_incomplete"),
    }
    evidence = {}
    for scenario, pair in expected.items():
        directory = root / scenario
        store = Store(directory)
        case = enqueue(store, catalog, view.expected_alert())
        task_id = case["investigation_id"]
        try:
            timeout = 400 if scenario == "timeout" else 7000
            result = work(store, TransportFixture(scenario), task_id, total_timeout_ms=timeout)
            assert (result["state"], result["error_code"]) == pair, (scenario, result)
            kinds = [row["kind"] for row in result["journal"]]
            if scenario == "duplicate":
                assert kinds.count("dsh_duplicate_final") == 1
            if scenario == "missing_usage":
                usage = result["metrics"]["model_usage"]
                assert usage["totals"]["cacheWriteTokens"] is None and usage["missing_fields"]["cacheWriteTokens"]
            if result["state"] == "failed":
                assert result["report_file"] is None and Path(result["failure_receipt_file"]).is_file()
        finally:
            store.close()

        if scenario == "hang_after_close":
            assert result["report_file"] is None and result["receipt_file"] is None
            assert result["metrics"]["dsh_cleanup"]["outcome"] == "terminated_after_timeout"
            first_attempt = result["attempt_id"]
            # Reopen from the normal CLI without a profile. A new investigation/model session would fail.
            result = command(root, 0, "work", "--workspace", directory, "--id", task_id)
            assert result["attempt_id"] == first_attempt and result["investigation_id"] == task_id
            kinds = [row["kind"] for row in result["journal"]]
            assert kinds.count("adapter_entered") == kinds.count("validated_final_resumed") == 1

        if result["state"] == "delivered":
            report = Path(result["report_file"]).read_bytes()
            receipt = json.loads(Path(result["receipt_file"]).read_bytes())
            decoded = json.loads(report)
            assert digest(report) == receipt["report_sha256"]
            assert decoded["schema"] == "rollouttrace-report-v2" and "与本次发布有关" in decoded["display_zh"]
            assert "tax-root-4" in decoded["display_zh"] and "建议人工回滚" in decoded["display_zh"]
            assert result["metrics"]["report_bytes"] == len(report) and result["metrics"]["rendering"]["model_calls"] == 0
            assert result["metrics"]["dsh_turn"]["wall_ms"] == 21 and result["metrics"]["model_usage"]["final_output_tokens"] == 42
            if scenario == "close_input":
                assert result["metrics"]["dsh_cleanup"]["outcome"] == "exited" and result["metrics"]["dsh_cleanup"]["stdin_closed"]
                assert kinds.index("validated_final_received") < kinds.index("dsh_process_exit") < kinds.index("receipt_written")
        evidence[scenario] = {"id": task_id, "attempt": result["attempt_id"], "state": result["state"],
                              "observed_initial": pair, "error_code": result["error_code"], "counts": result["metrics"]["counts"]}

    views = {
        "related": "与本次发布有关", "unrelated": "与本次发布无关", "insufficient_evidence": "现有证据不足以归因",
    }
    for verdict, chinese in views.items():
        assert chinese in render_compact({**ANSWER, "verdict": verdict}, view)["display_zh"]
    unknown = render_compact({**ANSWER, "verdict": "new", "action": "new", "evidence_ids": [], "missing": ["x"]}, view)
    assert all(value in unknown["display_zh"] for value in ("归因类别未知", "建议动作未知", "无可引用证据", "未知缺项"))

    envelope = root / "duplicate-alert.json"
    envelope.write_bytes(canonical(view.expected_alert()))
    previous = evidence["close_input"]["id"]
    duplicate = command(root, 0, "enqueue", "--workspace", root / "close_input", "--corpus", catalog.root, "--input", envelope)
    assert duplicate["status"] == "duplicate" and duplicate["investigation_id"] == previous
    same = command(root, 0, "work", "--workspace", root / "close_input", "--id", previous)
    assert same["attempt_id"] == evidence["close_input"]["attempt"]
    status = command(root, 0, "status", "--workspace", root / "close_input", "--id", previous)
    assert sum(e["kind"] == "receipt_written" for e in status["journal"]) == 1
    proof = {"source": "offline_transport_fixture", "cases": evidence, "chinese_verdicts": list(views),
             "unknown_display": "passed", "duplicate_delivery": duplicate}
    (root / "summary.json").write_bytes(canonical(proof))
    print(f"Delivery regressions: {len(evidence)} transport cases, 3 Chinese verdicts, unknown display and CLI deduplication")
    print("Evidence:", root / "summary.json")


def preflight(root, catalog, profile_path):
    root.mkdir()
    files, view = catalog.read(CASE)
    catalog.stage(root, files, view)
    view_dir = root / "snapshots" / view.identity
    profile = DshPtcAdapter(profile_path).configuration()
    env, patch = prepare_profile(root / "runtime", profile, view.case_id, view.identity, guard_only=True)
    exe = str(profile["exe"])

    def launch(arguments):
        return subprocess.run(arguments, cwd=view_dir, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=20, **child_options())

    test = launch([exe, str(Path(__file__).with_name("check_ptc.mjs").resolve())])
    assert test.returncode == 0, test.stderr
    version = launch([exe, str(profile["cli"]), "--version"])
    node = launch([exe, "-p", "process.versions.node"])
    assert version.stdout.strip() == LOCK["dsh_version"] and node.stdout.strip() == LOCK["node_version"]
    probe = launch(headless_command(profile, patch, "Isolated no-model preflight."))
    lines = [json.loads(line) for line in probe.stdout.splitlines() if line.startswith("{")]
    guard = [event for event in lines if event.get("type") == "rt_guard"]
    assert len(guard) == 1 and guard[0]["tools"] == TOOLS and guard[0]["presented"] == "run_code" and probe.returncode == 1
    assert any(event.get("message") == "Preflight deliberately stops before model invocation" for event in lines)
    proof = {"source": "desktop_preflight_no_model", "guard": guard[0], "interpreter": test.stdout.strip(),
             "expected_headless_exit": probe.returncode, "node": node.stdout.strip(), "dsh": version.stdout.strip()}
    (root / "summary.json").write_bytes(canonical(proof))
    print(test.stdout.strip())
    print("Guard proved before model invocation. Evidence:", root / "summary.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--preflight-profile", type=Path)
    args = parser.parse_args()
    root, catalog = args.out.resolve(), Catalog(args.corpus)
    if args.preflight_profile:
        preflight(root, catalog, args.preflight_profile)
    else:
        run_tests(root, catalog)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fixture"]:
        fixture(*sys.argv[2:])
    else:
        main()
