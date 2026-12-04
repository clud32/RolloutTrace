"""Validate compact investigator output and render a local, deterministic report."""
from replay import require

VERDICTS = {"related": "与本次发布有关", "unrelated": "与本次发布无关", "insufficient_evidence": "现有证据不足以归因"}
ACTIONS = {
    "investigate": "继续调查",
    "no_change": "维持当前发布状态",
    "pause": "建议人工暂停发布",
    "rollback": "建议人工回滚",
}
GAPS = {
    "deployment_config": "缺少制品构建或配置变更记录",
    "previous_metrics": "缺少旧制品同期指标",
    "sample_coverage": "证据覆盖范围有限",
    "trace": "缺少链路追踪证据",
    "timeline": "缺少足以定序的时间证据",
    "artifact_scope": "部分证据的制品归属不清楚",
    "log_details": "缺少相关日志细节",
    "other": "有未归类的证据缺项",
}
FIELDS = {"verdict", "evidence_ids", "missing", "action"}


def validate_compact(answer, view, returned_ids):
    require(isinstance(answer, dict) and FIELDS <= answer.keys() <= FIELDS | {"reason"},
            "invalid_report", "Expected a compact conclusion object")
    verdict, action = answer["verdict"], answer["action"]
    require(isinstance(verdict, str) and verdict in VERDICTS and isinstance(action, str) and action in ACTIONS,
            "invalid_report", "Unknown conclusion or recommendation")
    ids, gaps, reason = answer["evidence_ids"], answer["missing"], answer.get("reason")
    require(isinstance(ids, list) and len(ids) <= 12 and all(isinstance(ref, str) for ref in ids)
            and len(set(ids)) == len(ids), "invalid_report", "Evidence references are malformed")
    require(all(ref in view.items and ref in returned_ids for ref in ids),
            "invalid_evidence_reference", "Evidence must be returned by a read of this snapshot")
    require(isinstance(gaps, list) and len(gaps) <= 6 and all(isinstance(code, str) and code in GAPS for code in gaps)
            and len(set(gaps)) == len(gaps), "invalid_report", "Missing evidence codes are malformed")
    require(reason is None or isinstance(reason, str) and reason.strip() and len(reason) <= 120
            and not any(ord(char) < 32 for char in reason), "invalid_report", "Expected a single short reason")
    if "other" in gaps:
        require(reason, "invalid_report", "An unclassified gap needs a short reason")
    if verdict == "insufficient_evidence":
        require(gaps, "invalid_report", "An insufficient verdict requires missing evidence")
    else:
        require(any(view.items[ref]["source"] != "bgl_background" for ref in ids),
                "invalid_evidence_reference", "An attribution verdict needs non-background evidence")


def evidence_line(row):
    if "message" in row:
        excerpt = row["message"]
    elif "requests" in row:
        excerpt = (f'{row["interval_start"]} 至 {row["interval_end"]} '
                   f'请求 {row["requests"]}，错误 {row["errors"]}，P95 {row["latency_p95_ms"]} ms')
    else:
        excerpt = row.get("summary") or f'部署 {row.get("deployment_id") or "未提供"}'
    return f'{row["evidence_id"]}｜{row["event_time"]}｜{row["service"] or "服务未提供"}｜' + (
        f'{row["artifact_id"] or "制品未标记"}｜{excerpt}')


def render_compact(answer, view):
    verdict = VERDICTS.get(answer["verdict"], "归因类别未知")
    action = ACTIONS.get(answer["action"], "建议动作未知")
    ids = answer["evidence_ids"]
    missing = [GAPS.get(code, f"未知缺项（{code}）") for code in answer["missing"]]
    reason = answer.get("reason")
    lines = [
        f"发布调查报告｜{view.case_id}", f"归因｜{verdict}",
        "证据｜" + ("见下列原始记录" if ids else "无可引用证据"),
        *(evidence_line(view.items[ref]) for ref in ids),
        "缺项｜" + ("；".join(missing) if missing else "未报告缺项"),
        f"建议｜{action}",
    ]
    if reason:
        lines.append(f"补充理由｜{reason}")
    return {
        "case_id": view.case_id, "snapshot_id": view.identity, "verdict": answer["verdict"],
        "rationale": verdict, "evidence_ids": ids, "missing": missing,
        "recommendation": {"action": answer["action"], "reason": action},
        "conclusion": answer, "display_zh": "\n".join(lines),
    }
