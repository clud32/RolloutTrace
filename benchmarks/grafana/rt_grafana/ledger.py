"""Host-side start journal. One shared path, never inside a job. No keys."""
import datetime as dt
import json
import os

from .policy import check, encode


def append(path, event):
    event["utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    with path.open("ab") as f:
        f.write(encode(event) + b"\n")
        f.flush()
        os.fsync(f.fileno())


def initialize(path, grant):
    """Only after external verification of both dedicated hard account limits.

    Include already spent and outstanding amounts (including product and retries).
    Each reservation covers the whole trial, including all judge attempts.
    """
    check(path.name == "grafana-start.json" and path.resolve() == path)
    check(all(grant.get(k) for k in ("owner_ref", "host_id", "run", "plan_sha256", "commit",
                                    "quota_evidence", "image_sha256", "slots")))
    check(grant["hard_caps_verified"] is True)
    keys = ["cap", "paid", "outstanding", "agent_remaining", "judge_remaining"]
    check(all(type(grant[k]) is int and grant[k] >= 0 for k in keys))
    check(0 < sum(grant[k] for k in keys[1:]) <= grant["cap"])
    check(len(grant["slots"]) == 64 and list(grant["slots"].values()).count("A") == 1
          and list(grant["slots"].values()).count("B") == 10
          and list(grant["slots"].values()).count("C") == 53)
    with path.open("xb") as f:
        f.write(encode(dict(grant=grant, utc=dt.datetime.now(dt.timezone.utc).isoformat())) + b"\n")
        f.flush()
        os.fsync(f.fileno())
    path.with_suffix(".ndjson").touch(exist_ok=False)


def transaction(path, grant, trial, *, task=None, job=None, agent=None, judge=None,
                finish=None):
    """Reserve once or append a terminal record. An abandoned lock requires review."""
    check(path.name == "grafana-start.json" and path.resolve() == path and trial)
    journal = path.with_suffix(".ndjson")
    lock = path.with_suffix(".lock")
    lock.touch(exist_ok=False)
    try:
        check(json.loads(path.read_bytes())["grant"] == grant and not journal.is_symlink())
        records = [json.loads(row) for row in journal.read_bytes().splitlines()]
        starts = {r["trial"]: r for r in records if r["op"] == "reserve"}
        ends = {r["trial"]: r for r in records if r["op"] == "close"}
        check(len(starts) + len(ends) == len(records) and ends.keys() <= starts.keys())
        if finish is not None:
            check(trial in starts and trial not in ends)
            check(finish.get("state") in {"graded", "judge_error", "failed", "halt"})
            check(type(finish.get("ptc")) is bool)
            append(journal, dict(op="close", trial=trial, result=finish))
            return
        check(trial not in starts and len(starts) == len(ends) < 192, "duplicate or unresolved")
        check(grant["slots"].get(task) == job and job in ("A", "B", "C"))
        check(all(r["result"]["state"] != "halt" for r in ends.values()))
        errors = [r["result"].get("fault") for r in ends.values() if r["result"].get("fault")]
        check(len(set(errors)) == len(errors), "repeated fault")
        check(len(starts) in {"A":range(3), "B":range(3,33), "C":range(33,192)}[job])
        if job != "A":
            check(any(ends[k]["result"]["ptc"] for k in starts if starts[k]["job"] == "A"))
        n = 1 + sum(r["task"] == task for r in starts.values())
        check(n <= 3)
        for provider, amount in (("agent", agent), ("judge", judge)):
            check(type(amount) is int and amount > 0)
            check(sum(r[provider] for r in starts.values()) + amount <= grant[provider+"_remaining"])
        row = dict(op="reserve", trial=trial, task=task, job=job, attempt=n, agent=agent, judge=judge)
        append(journal, row)
        return row
    finally:
        lock.unlink()
