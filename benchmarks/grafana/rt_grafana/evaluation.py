"""Score only reconciled and sealed trials, never infer a grade from a reward."""
from collections import Counter
from math import ceil, isfinite

from reporting.report_data import grading_counts_as_pass, is_agent_timeout_trial
from .policy import check


def verdict(trial, grading, failure=None):
    if failure in ("agent_crash", "agent_error", "agent_timeout") or is_agent_timeout_trial(trial):
        return False, failure or "agent_timeout"
    if grading.get("status") == "error":
        return None, "judge_error"
    if failure or trial.get("exception_info"):
        return None, failure or "infrastructure"
    if grading.get("status") not in ("passed", "failed") or not isinstance(grading.get("score"), (int, float)):
        return None, "ungraded"
    passed = grading_counts_as_pass(trial, grading)
    if passed != (grading["status"] == "passed"):
        return None, "conflict"
    return passed, "graded"


def distribution(rows, field):
    vals = sorted(x[field] for x in rows if x.get(field) is not None)
    check(all(isfinite(v) and v >= 0 for v in vals))
    n = len(vals)
    return dict(n=n, missing=len(rows)-n, p50=vals[ceil(.50*n)-1] if n else None,
                p95=vals[ceil(.95*n)-1] if n else None)


def summary(plan, rows):
    """plan maps task to (batch, category, YAML digest). rows are checked artifact joins."""
    trials, seen, passes = set(), set(), {task:[None]*3 for task in plan}
    states = Counter()
    for row in rows:
        task, attempt, trial = row["task_id"], row["attempt"], row["trial_id"]
        check(trial and trial not in trials and (task, attempt) not in seen)
        check(type(attempt) is int and 1 <= attempt <= 3 and task in plan)
        check(plan[task] == (row["job"], row["category"], row["spec_sha256"]))
        trials.add(trial)
        seen.add((task, attempt))
        val, state = verdict(row["result"], row["grading"], row.get("failure"))
        states[state] += 1
        passes[task][attempt-1] = val

    def count(tasks):
        whole = [passes[k] for k in tasks if None not in passes[k]]
        complete = len(whole) == len(tasks) and bool(tasks)
        return dict(tasks=len(tasks), complete=len(whole),
                    pass3=sum(map(all, whole)) if complete else None,
                    pass_at3=sum(map(any, whole)) if complete else None)

    total = count(plan)
    cats = {c:count([k for k in plan if plan[k][1] == c]) for _, c, _ in plan.values()}
    if total["pass3"] is not None:
        for metric in ("pass3", "pass_at3"):
            check(sum(c[metric] for c in cats.values()) == total[metric])
    cost = [x.get(field) for x in rows for field in ("agent_micro_usd", "judge_micro_usd")]
    check(all(c is None or type(c) is int and c >= 0 for c in cost))
    amount = sum(cost) if None not in cost else None
    valid = sum(x is not None for v in passes.values() for x in v)
    return dict(started=len(rows), completed=sum(x.get("completed") is True for x in rows),
                valid=valid, pending_regrade=states["judge_error"], missing=3*len(plan)-valid,
                unstarted=3*len(plan)-len(rows), states=dict(states), total=total,
                categories=cats, sequences=passes,
                latency_ms={k:distribution(rows,k) for k in ("evidence_ms","agent_ms","judge_ms","wall_ms")},
                micro_usd=amount, micro_usd_per_stable=amount/total["pass3"]
                if total["pass3"] and amount is not None else None)
