"""On-demand, read-only log ranges for host-approved capacity snapshots."""
from contextlib import contextmanager
from heapq import merge
from pathlib import Path
import re
import sqlite3
from time import monotonic_ns

from replay import Rejected, canonical, decode, require

SCHEMA = """
CREATE TABLE identity (seal TEXT PRIMARY KEY);
CREATE TABLE events (
    scope TEXT NOT NULL, band INTEGER NOT NULL, seq INTEGER NOT NULL,
    service TEXT NOT NULL, event INTEGER NOT NULL, available INTEGER NOT NULL,
    payload BLOB NOT NULL, sourcehash TEXT NOT NULL,
    PRIMARY KEY(scope, seq), UNIQUE(scope, sourcehash)
) WITHOUT ROWID;
CREATE INDEX event_range ON events(scope, band, service, event, seq);
"""
RANGE_SQL = """SELECT event,seq,available,payload FROM events INDEXED BY event_range
WHERE scope=? AND band=? AND service=? AND event BETWEEN ? AND ? ORDER BY event,seq"""


def micros(dt):
    return round(dt.timestamp() * 1_000_000)


class IndexedLogs:
    def __init__(self, view, descriptor):
        required = {"path", "seal", "bytes", "mtime_ns", "bands", "services", "records", "normalized_bytes"}
        require(isinstance(descriptor, dict) and descriptor.keys() == required and
                isinstance(descriptor["path"], str) and isinstance(descriptor["seal"], str) and
                isinstance(descriptor["services"], list) and len(descriptor["services"]) <= 64 and
                all(isinstance(s, str) for s in descriptor["services"]) and descriptor["bands"] in ([1], [1, 2]),
                "invalid_index_descriptor", "Unexpected host-approved index descriptor")
        self.view, self.description = view, descriptor
        self.path = Path(descriptor["path"])
        self.start, self.cutoff = micros(view.start), micros(view.cutoff)

    @contextmanager
    def connect(self, deadline=None):
        d = self.description
        require(self.path.is_absolute() and not self.path.is_symlink() and self.path.resolve() == self.path,
                "index_scope_mismatch", "Index must be the host-approved absolute file")
        stat = self.path.stat()
        require((stat.st_size, stat.st_mtime_ns) == (d["bytes"], d["mtime_ns"]),
                "index_scope_mismatch", "Index size or timestamp differs from the sealed input")
        db = None
        try:
            db = sqlite3.connect(self.path.as_uri()+"?mode=ro&immutable=1", uri=True)
            if deadline is not None:
                db.set_progress_handler(lambda: int(monotonic_ns() >= deadline), 200)
            row = db.execute("SELECT seal FROM identity").fetchone()
            require(row == (d["seal"],), "index_scope_mismatch", "Index identity differs from the sealed input")
            yield db
        except sqlite3.Error as error:
            code = "query_timeout" if deadline is not None and monotonic_ns() >= deadline else "index_read_failed"
            raise Rejected(code, "SQLite did not complete the indexed read") from error
        finally:
            if db is not None:
                db.close()

    def project(self, entry):
        _, seq, _, raw = entry
        return decode(raw) | {"evidence_id": f"{self.view.case_id}-E{seq:08d}"}

    def remember(self, row):
        key = row["evidence_id"]
        self.view.items[key] = row
        self.view.sizes[key] = len(canonical(row))

    def search(self, service, bounds, limit, count, deadline):
        scopes = [(self.view.case_id, 0), *(("", b) for b in self.description["bands"])]
        result = []

        def measured(cursor):
            for event in cursor:
                row = self.project(event)
                count(row)
                yield event, row

        with self.connect(deadline) as db:
            windows = [db.execute(RANGE_SQL, (scope,band,service,*map(micros,bounds))) for scope,band in scopes]
            for event, row in merge(*map(measured, windows), key=lambda pair:(pair[0][0],pair[0][1])):
                if event[0] <= event[2] <= self.cutoff:
                    self.remember(row)
                    result.append(row)
                    if len(result) == limit:
                        break
        return result

    def get(self, evidence_id, count=None, deadline=None):
        prefix = self.view.case_id + "-E"
        if not evidence_id.startswith(prefix) or not re.fullmatch(r"\d{8}", evidence_id[len(prefix):]):
            return None
        seq = int(evidence_id[len(prefix):])
        scope = "" if seq <= 1_000_000 else self.view.case_id
        with self.connect(deadline) as db:
            found = db.execute("SELECT event,seq,available,payload,band FROM events WHERE scope=? AND seq=?",
                               (scope,seq)).fetchone()
        if found is None or scope == "" and found[4] not in self.description["bands"]:
            return None
        row = self.project(found[:4])
        if count:
            count(row)
        if not self.start <= found[0] <= self.cutoff or not found[0] <= found[2] <= self.cutoff:
            return None
        self.remember(row)
        return row
