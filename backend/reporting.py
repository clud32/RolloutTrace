"""Validate compact investigator output and render a local, deterministic report."""
from itertools import product
import json
import re

from replay import Rejected, decode, require, utc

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
REFERENCE_LIMIT = 12
PAIRED_OBSERVATION_SECONDS = 60


def decode_compact_final(text, view, *, recover=False):
    """Accept a bounded terminal object and normalize only unambiguous envelope details."""
    changes = []
    try:
        answer = decode(text.encode("utf-8"))
    except Rejected as error:
        if not recover:
            raise Rejected("invalid_report", "Model final is not one compact JSON object") from error
        fenced = re.fullmatch(r"\s*```(?:json)?[ \t]*\r?\n(.*?)\r?\n```\s*", text, re.I | re.S)
        if fenced:
            terminal = fenced[1]
            changes.append("json_fence_removed")
        else:
            parts = re.split(r"\r?\n[ \t]*\r?\n", text.rstrip(), maxsplit=1)
            prefix, terminal = parts if len(parts) == 2 else ("", "")
            decoder = json.JSONDecoder()
            for start in re.finditer(r"\{", prefix):
                try:
                    earlier, _ = decoder.raw_decode(prefix, start.start())
                except ValueError:
                    continue
                if isinstance(earlier, dict):
                    raise Rejected("invalid_report", "Multiple candidate JSON objects in model final") from error
            if not prefix.strip() or not terminal.lstrip().startswith("{"):
                raise Rejected("invalid_report", "Model final is not one compact JSON object") from error
            changes.append("leading_text_removed")
        try:
            answer = decode(terminal.encode("utf-8"))
        except Rejected as malformed:
            raise Rejected("invalid_report", "Model final is not one compact JSON object") from malformed
    if recover and "case_id" in answer:
        require(answer.pop("case_id") == view.case_id, "report_scope_mismatch",
                "Redundant model case identity does not match the bound snapshot")
        changes.append("bound_case_id_removed")
    if recover and "missing" not in answer and answer.get("verdict") in ("related", "unrelated"):
        answer["missing"] = ["other"] if answer.get("reason") is not None else []
        changes.append("omitted_missing_normalized")
    return answer, changes


def paired_dependency_references(answer, view, returned_ids):
    """Preserve comparable old/new observations already obtained by the model."""
    previous, current = view.deploy["previous_artifact_id"], view.deploy["artifact_id"]
    refs = list(answer["evidence_ids"])
    present = set(refs)
    groups = {}
    for ref in sorted(returned_ids):
        row = view.items[ref]
        peer, operation, artifact = row.get("peer"), row.get("operation"), row["artifact_id"]
        if (not peer or peer == row["service"] or not operation or artifact not in (previous, current)
                or "status_code" not in row or "error_code" not in row):
            continue
        groups.setdefault((row["service"], peer, operation), {}).setdefault(artifact, []).append(
            (utc(row["event_time"]), ref))
    for key in sorted(groups):
        versions = groups[key]
        pairs = []
        for (old_time, old_ref), (new_time, new_ref) in product(versions.get(previous, ()), versions.get(current, ())):
            distance = abs((old_time - new_time).total_seconds())
            if distance <= PAIRED_OBSERVATION_SECONDS:
                selected = int(old_ref in present) + int(new_ref in present)
                pairs.append((-selected, distance, old_ref, new_ref))
        if pairs:
            _, _, old_ref, new_ref = min(pairs)
            unseen = [ref for ref in (old_ref, new_ref) if ref not in present]
            if len(refs) + len(unseen) <= REFERENCE_LIMIT:
                refs.extend(unseen)
                present.update(unseen)
    return refs[len(answer["evidence_ids"]):]


def validate_compact(answer, view, returned_ids):
    require(isinstance(answer, dict) and FIELDS <= answer.keys() <= FIELDS | {"reason"},
            "invalid_report", "Expected a compact conclusion object")
    verdict, action = answer["verdict"], answer["action"]
    require(isinstance(verdict, str) and verdict in VERDICTS and isinstance(action, str) and action in ACTIONS,
            "invalid_report", "Unknown conclusion or recommendation")
    ids, gaps, reason = answer["evidence_ids"], answer["missing"], answer.get("reason")
    require(isinstance(ids, list) and len(ids) <= REFERENCE_LIMIT and all(isinstance(ref, str) for ref in ids)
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
