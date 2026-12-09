"""Persistent queue, per-task leases and event journal."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from time import monotonic_ns
from uuid import uuid4

from replay import Rejected, canonical, decode, require, stamp
from slots import slot

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    alert_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    snapshot TEXT NOT NULL,
    hashes TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt TEXT,
    report TEXT,
    receipt TEXT,
    error_code TEXT,
    UNIQUE(source, alert_id)
);
CREATE TABLE IF NOT EXISTS journal (
    seq INTEGER PRIMARY KEY,
    task_id TEXT REFERENCES tasks(id),
    attempt TEXT,
    kind TEXT NOT NULL,
    time_utc TEXT NOT NULL,
    monotonic_ns INTEGER NOT NULL,
    clock_id TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS validated_finals (
    task_id TEXT PRIMARY KEY REFERENCES tasks(id),
    attempt TEXT NOT NULL,
    body TEXT NOT NULL
);
"""
JSON_COLUMNS = ("payload", "hashes", "report", "receipt")


def json_text(value):
    return canonical(value).decode("utf-8")


class Store:
    def __init__(self, workspace):
        self.root = Path(workspace).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        settings = self.root / "queue-limits.json"
        self.workers = decode(settings.read_bytes()).get("workers") if settings.is_file() else 1
        require(type(self.workers) is int and 1 <= self.workers <= 16,
                "invalid_queue_limits", "Worker limit must be between 1 and 16")
        self.clock = uuid4().hex
        self.db = sqlite3.connect(self.root / "investigations.sqlite3", timeout=5, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def time(self):
        return stamp(), monotonic_ns(), self.clock

    def event(self, kind, task=None, attempt=None, data=None, moment=None):
        self.db.execute(
            "INSERT INTO journal(task_id,attempt,kind,time_utc,monotonic_ns,clock_id,data) VALUES(?,?,?,?,?,?,?)",
            (task, attempt, kind, *(moment or self.time()), json_text(data or {})),
        )

    def find_alert(self, source, alert_id):
        return self.db.execute("SELECT * FROM tasks WHERE source=? AND alert_id=?", (source, alert_id)).fetchone()

    def submit(self, alert, snapshot, received):
        payload = json_text(alert)
        with self.transaction():
            existing = self.find_alert(alert["source"], alert["alert_id"])
            if existing:
                return self.duplicate(existing, payload)
            identifier = "investigation-" + uuid4().hex
            self.db.execute(
                "INSERT INTO tasks(id,source,alert_id,payload,snapshot,hashes,state) VALUES(?,?,?,?,?,?,'queued')",
                (identifier, alert["source"], alert["alert_id"], payload, snapshot.identity, json_text(snapshot.hashes)),
            )
            self.event("received", identifier, moment=received)
            self.event("snapshot_bound", identifier, data={"snapshot_id": snapshot.identity})
            self.event("persisted", identifier)
        return {"status": "accepted", "investigation_id": identifier, "snapshot_id": snapshot.identity}

    def duplicate(self, existing, incoming):
        mismatch = existing["payload"] != incoming
        self.event("conflicting_delivery" if mismatch else "duplicate_delivery", existing["id"])
        return {"status": "conflict" if mismatch else "duplicate", "investigation_id": existing["id"],
                "snapshot_id": existing["snapshot"]}

    def task(self, identifier):
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
        require(row is not None, "unknown_investigation", "No persisted investigation with this ID")
        result = dict(row)
        for key in JSON_COLUMNS:
            result[key] = json.loads(result[key]) if result[key] is not None else None
        return result

    def claim(self, identifier=None):
        with self.transaction():
            if identifier:
                row = self.task(identifier)
            else:
                row = self.db.execute("SELECT id FROM tasks WHERE state IN ('report_ready','validated_final','running','queued') ORDER BY rowid LIMIT 1").fetchone()
                if row is None:
                    return None
                row = self.task(row["id"])
            identifier = row["id"]
            if row["state"] == "running":
                self.event("attempt_interrupted", identifier, row["attempt"], {"reason": "worker_restarted"})
            if row["state"] in ("queued", "running"):
                attempt = "attempt-" + uuid4().hex
                self.db.execute("UPDATE tasks SET state='running',attempt=? WHERE id=?", (attempt, identifier))
                self.event("processing_started", identifier, attempt)
            return self.task(identifier)

    def runnable(self):
        return tuple(row["id"] for row in self.db.execute(
            "SELECT id FROM tasks WHERE state IN ('report_ready','validated_final','running','queued') ORDER BY rowid"))

    def checkpoint_final(self, task, answer, runtime, returned_ids, moment):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET state='validated_final' WHERE id=? AND state='running' AND attempt=?",
                                     (task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Final cannot be saved for this attempt")
            self.db.execute("INSERT INTO validated_finals(task_id,attempt,body) VALUES(?,?,?)",
                            (task["id"], task["attempt"], json_text({"answer": answer, "runtime": runtime,
                                                                    "returned_ids": sorted(returned_ids)})))
            self.event("validated_final_received", task["id"], task["attempt"], {
                "session_id": runtime["session_id"], "answer_sha256": runtime["final_sha256"],
                "final_output_bytes": runtime["final_output_bytes"],
            }, moment=moment)

    def final(self, task):
        row = self.db.execute("SELECT body FROM validated_finals WHERE task_id=? AND attempt=?",
                              (task["id"], task["attempt"])).fetchone()
        require(row is not None, "missing_final_checkpoint", "Validated final is missing from its attempt")
        return json.loads(row["body"])

    def defer_final(self, task, code, reason):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET error_code=? WHERE id=? AND state='validated_final' AND attempt=?",
                            (code, task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Deferred final requires the active attempt")
            self.event("validated_final_deferred", task["id"], task["attempt"], {"code": code, "reason": reason})

    def invalidate_final(self, task, code):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET state='failed',error_code=? WHERE id=? "
                                     "AND state='validated_final' AND attempt=?", (code, task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Conflicting final cannot change this attempt")
            self.event("attempt_failed", task["id"], task["attempt"], {"code": code})

    def report_ready(self, task, report):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET state='report_ready',report=?,error_code=NULL "
                                     "WHERE id=? AND state IN ('running','validated_final') AND attempt=?",
                                     (json_text(report), task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Report cannot be prepared for this attempt")
            self.event("report_prepared", task["id"], task["attempt"])

    def prepare_receipt(self, task, receipt, report_moment, report_bytes):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET receipt=? WHERE id=? AND state='report_ready' AND receipt IS NULL AND attempt=?",
                            (json_text(receipt), task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Receipt requires the active attempt")
            self.event("report_saved", task["id"], task["attempt"], {
                "report_sha256": receipt["report_sha256"], "report_bytes": report_bytes,
            }, moment=report_moment)

    def delivered(self, task):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET state='delivered' WHERE id=? AND state='report_ready' AND receipt IS NOT NULL AND attempt=?",
                                     (task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Delivery cannot be recorded")
            self.event("receipt_written", task["id"], task["attempt"])

    def fail(self, task, code, reason):
        with self.transaction():
            cursor = self.db.execute("UPDATE tasks SET state='failed',error_code=? WHERE id=? AND state='running' AND attempt=?",
                            (code, task["id"], task["attempt"]))
            require(cursor.rowcount == 1, "unexpected_task_state", "Failure requires the active attempt")
            self.event("attempt_failed", task["id"], task["attempt"], {"code": code, "reason": reason})

    def history(self, identifier):
        rows = []
        for event in self.db.execute("SELECT * FROM journal WHERE task_id=? ORDER BY seq", (identifier,)):
            row = dict(event)
            row["data"] = json.loads(row["data"])
            rows.append(row)
        return rows


@contextmanager
def worker_lock(store, identifier=None):
    """Hold both a workspace worker token and the selected task's OS lease."""
    from contextlib import ExitStack

    with slot(store.root / "worker-slots", range_names(store.workers)):
        if identifier is not None:
            store.task(identifier)
        candidates = (identifier,) if identifier is not None else store.runnable()
        for task_id in candidates:
            with ExitStack() as lease:
                try:
                    lease.enter_context(slot(store.root / "task-leases", (task_id,), code="task_busy"))
                except Rejected:
                    if identifier is not None:
                        raise
                    continue
                yield store.claim(task_id)
                return
        yield None


def range_names(count):
    return tuple(str(number) for number in range(count))
