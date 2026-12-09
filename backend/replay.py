"""Read and validate the signed development replay, then bind an isolated single-case view."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory
from types import MappingProxyType

MANIFEST_SHA256 = "3bb2f38e569be668bb9c345ce0588f5577e08bc604a843d326241e0296ef501b"
CASE = re.compile(r"[A-Z][A-Z0-9]{1,15}(?:-[A-Z0-9]{1,12}){1,4}")
SHA256 = re.compile(r"[0-9a-f]{64}")
ARTIFACT = re.compile(r"sha256:[0-9a-f]{64}")
CASE_FILE_LIMIT = 2_000_000
FILES = ("alert.json", "case.json", "deploy.json", "logs.ndjson", "metrics.ndjson")
ALERT_FIELDS = ("source", "alert_id", "case_id", "deployment_id", "artifact_id", "planned_delivery_at", "received_at")
COMMON = set("evidence_id event_time available_at service source artifact_id artifact_absence_reason trace_group_id".split())
FIELDS = {
    "alert.json": COMMON | set("alert_id planned_delivery_at delivered_at summary".split()),
    "deploy.json": COMMON | set("deployment_id previous_artifact_id target_environment traffic_split_percentages".split()),
    "logs.ndjson": COMMON | set("level message component".split()),
    "metrics.ndjson": COMMON | set("interval_start interval_end requests errors latency_p95_ms".split()),
}
META_FIELDS = set("case_id origin incident_service prompt observation_start snapshot_frozen_at visibility_rule "
                  "report_clock_starts_at report_clock_stops_on report_delivery_deadline".split())


class Rejected(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def require(condition, code, detail):
    if not condition:
        raise Rejected(code, detail)


def utc(text):
    require(isinstance(text, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", text),
            "invalid_time", "Expected an explicit UTC ISO timestamp ending in Z")
    try:
        return datetime.fromisoformat(text)
    except ValueError as error:
        raise Rejected("invalid_time", "Timestamp is not a calendar UTC instant") from error


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def digest(data):
    return sha256(data).hexdigest()


def _pairs(entries):
    value = dict(entries)
    require(len(value) == len(entries), "invalid_json", "Duplicate JSON key")
    return value


def decode(data):
    try:
        value = json.loads(data, object_pairs_hook=_pairs)
    except (UnicodeError, ValueError) as error:
        if isinstance(error, Rejected):
            raise
        raise Rejected("invalid_json", "Expected UTF-8 JSON") from error
    require(isinstance(value, dict), "invalid_json", "Expected a JSON object")
    return value


def atomic_put(path, data):
    """Stable publication on restart. Existing bytes can only be reused if they match."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == data, "artifact_conflict", f"Existing {path.name} differs")
        return
    with NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False) as output:
        temp = Path(output.name)
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def parse_alert(value):
    require(set(value) == set(ALERT_FIELDS), "invalid_alert", "Alert identity fields missing or unexpected")
    require(all(isinstance(val, str) and 0 < len(val) <= 160 and val == val.strip() for val in value.values()),
            "invalid_alert", "All seven alert fields must be nonempty strings")
    require(bool(CASE.fullmatch(value["case_id"])) and bool(ARTIFACT.fullmatch(value["artifact_id"])),
            "invalid_alert", "Invalid case or runtime artifact identifier")
    require(utc(value["planned_delivery_at"]) <= utc(value["received_at"]), "invalid_time", "Delivery before plan")
    return value


class Snapshot:
    def __init__(self, case_id, files, hashes):
        require(isinstance(case_id, str) and CASE.fullmatch(case_id), "invalid_case_identity", "Invalid case identity")
        self.case_id = case_id
        self.hashes = dict(hashes)
        self.identity = digest(canonical({"case_id": case_id, "files": self.hashes}))
        self.source_load_bytes = sum(map(len, files.values()))
        require(set(files) == set(FILES) and all(digest(files[key]) == hashes.get(key) for key in FILES),
                "snapshot_hash_mismatch", "Case bytes do not match the approved manifest")
        self.case = decode(files["case.json"])
        require(META_FIELDS <= self.case.keys() <= META_FIELDS | {"indexed_logs"} and self.case["case_id"] == case_id,
                "case_mismatch", "Snapshot metadata differs from selected case")
        self.start = utc(self.case["observation_start"])
        self.cutoff = utc(self.case["snapshot_frozen_at"])
        require(self.start < self.cutoff, "invalid_time", "Observation window is inverted")
        self.items, self.sizes, self.tables, self.excluded = {}, {}, {}, set()
        seen = set()
        for name, allowed in FIELDS.items():
            raw = files[name].splitlines() if name.endswith(".ndjson") else [files[name]]
            rows = []
            for data in raw:
                row = decode(data)
                require(set(row) <= allowed and COMMON - {"trace_group_id", "artifact_absence_reason"} <= set(row),
                        "snapshot_schema_mismatch", "A record contains fields outside its source schema")
                key = row["evidence_id"]
                require(isinstance(key, str) and re.fullmatch(re.escape(case_id) + r"-E[0-9]{4}", key) and key not in seen,
                        "invalid_evidence_identity", "Evidence ID outside this case or duplicated")
                seen.add(key)
                event, available = utc(row["event_time"]), utc(row["available_at"])
                require(event <= available, "invalid_time", "Evidence availability precedes event time")
                if not self.start <= event <= available <= self.cutoff:
                    self.excluded.add(key)
                    continue
                require(isinstance(row["service"], str) and isinstance(row["source"], str) and
                        (row["artifact_id"] is None and bool(row.get("artifact_absence_reason")) or
                         isinstance(row["artifact_id"], str) and ARTIFACT.fullmatch(row["artifact_id"])),
                        "snapshot_schema_mismatch", "Missing evidence provenance")
                record = MappingProxyType(row)
                self.items[key], self.sizes[key] = record, len(data)
                rows.append(record)
            self.tables[name] = tuple(rows)
        require(len(self.tables["deploy.json"]) == len(self.tables["alert.json"]) == 1,
                "identity_not_visible", "The snapshot lacks a visible deployment or alert")
        self.deploy = self.tables["deploy.json"][0]
        self.alert = self.tables["alert.json"][0]
        require(self.alert["delivered_at"] == self.case["snapshot_frozen_at"] == self.alert["available_at"],
                "invalid_time", "Snapshot freeze must equal alert delivery and availability")
        require(self.alert["planned_delivery_at"] == self.case["report_clock_starts_at"],
                "invalid_time", "Alert plan differs from the replay clock anchor")
        self.services = {row["service"] for row in self.items.values()}
        self.index = None
        if "indexed_logs" in self.case:
            from indexed_logs import IndexedLogs
            require(self.case["origin"] == "capacity_replay_v1" and not self.tables["logs.ndjson"],
                    "index_scope_mismatch", "Indexed snapshots require the capacity source and an empty inline log")
            self.index = IndexedLogs(self, self.case["indexed_logs"])
            self.services.update(self.index.description["services"])

    def expected_alert(self):
        return {
            "source": self.alert["source"], "alert_id": self.alert["alert_id"], "case_id": self.case_id,
            "deployment_id": self.deploy["deployment_id"], "artifact_id": self.deploy["artifact_id"],
            "planned_delivery_at": self.alert["planned_delivery_at"], "received_at": self.alert["delivered_at"],
        }

    def validate_alert(self, alert):
        require(alert == self.expected_alert(), "alert_case_mismatch",
                "Source, alert, deployment, runtime artifact or delivery timestamp differs from the approved case")

    @classmethod
    def reopen(cls, directory, case_id, hashes):
        return cls(case_id, _read_files(directory), hashes)


def _read_files(directory):
    require(directory.is_dir() and directory.resolve() == directory, "unknown_case", "Case directory is unavailable")
    require({entry.name for entry in directory.iterdir()} == set(FILES), "snapshot_scope_mismatch",
            "Case directory must contain exactly the five approved files")
    files = {}
    for name in FILES:
        path = directory / name
        require(path.is_file() and not path.is_symlink() and path.resolve().parent == directory.resolve(),
                "snapshot_file_missing", f"Approved input file is unavailable: {name}")
        with path.open("rb") as handle:
            files[name] = handle.read(CASE_FILE_LIMIT + 1)
        require(len(files[name]) <= CASE_FILE_LIMIT, "snapshot_too_large", f"Replay file exceeds local bound: {name}")
    return files


class Catalog:
    def __init__(self, root, expected=MANIFEST_SHA256, source=None):
        self.root = root.resolve()
        self.expected = expected
        self.source = source
        self.manifest = None

    @classmethod
    def authorized(cls, root, approval):
        if approval is None:
            return cls(root)
        require(approval.is_file() and approval.stat().st_size <= 4096, "invalid_catalog_approval",
                "Expected a small host-approved catalog specification")
        value = decode(approval.read_bytes())
        require(set(value) == {"root", "manifest_sha256", "source"} and isinstance(value["root"], str) and
                isinstance(value["manifest_sha256"], str) and SHA256.fullmatch(value["manifest_sha256"]) and
                isinstance(value["source"], str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{1,79}", value["source"]),
                "invalid_catalog_approval", "The host must approve a root, manifest SHA-256 and data source")
        approved_root = Path(value["root"])
        require(approved_root.is_absolute() and approved_root.resolve() == root.resolve(), "catalog_root_mismatch",
                "The requested corpus is outside the approved root")
        return cls(approved_root, value["manifest_sha256"], value["source"])

    def load_manifest(self):
        try:
            path = self.root / "AGENT-MANIFEST.sha256"
            require(not path.is_symlink() and path.resolve().parent == self.root, "manifest_scope_mismatch",
                    "Agent manifest must be inside the approved catalog")
            with path.open("rb") as handle:
                raw = handle.read(1_000_001)
        except OSError as error:
            raise Rejected("manifest_missing", "Cannot open approved Agent manifest") from error
        require(len(raw) <= 1_000_000 and digest(raw) == self.expected,
                "manifest_hash_mismatch", "Agent manifest differs from approved identity")
        manifest = {}
        for line in raw.splitlines():
            match = re.fullmatch(rb"([0-9a-f]{64})  corpus/agent/([A-Z0-9-]+)/([A-Za-z.]+)", line)
            require(match, "manifest_scope_mismatch",
                    "Only case-local visible files may appear in the manifest")
            checksum, case, file = (field.decode("ascii") for field in match.groups())
            require(CASE.fullmatch(case), "invalid_case_identity", "Invalid case identity in the manifest")
            entries = manifest.setdefault(case, {})
            require(file in FILES and file not in entries, "manifest_scope_mismatch", "Duplicate or extra file")
            entries[file] = checksum
        require(manifest and all(set(files) == set(FILES) for files in manifest.values()),
                "manifest_scope_mismatch", "Each manifest case must enumerate exactly five files")
        return manifest

    def read(self, case_id):
        require(isinstance(case_id, str) and CASE.fullmatch(case_id), "invalid_case_identity", "Invalid case identity")
        if self.manifest is None:
            self.manifest = self.load_manifest()
        require(case_id in self.manifest, "unknown_case", "Case is absent from the approved Agent manifest")
        files = _read_files(self.root / "corpus" / "agent" / case_id)
        view = Snapshot(case_id, files, self.manifest[case_id])
        require(self.source is None or view.alert["source"] == self.source,
                "catalog_source_mismatch", "Alert source does not match the host approval")
        return files, view

    def stage(self, workspace, files, snapshot):
        require(not snapshot.excluded, "snapshot_scope_mismatch", "A signed first-report input contains out-of-window records")
        home = workspace / "snapshots"
        home.mkdir(parents=True, exist_ok=True)
        require(home.resolve().parent == workspace.resolve(), "snapshot_scope_mismatch", "Snapshot root escapes the local workspace")
        directory = home / snapshot.identity
        if not directory.exists():
            with TemporaryDirectory(prefix="snapshot-", dir=home, ignore_cleanup_errors=True) as temporary:
                content = Path(temporary) / "view"
                content.mkdir()
                for name in FILES:
                    with (content / name).open("xb") as handle:
                        handle.write(files[name])
                        handle.flush()
                        os.fsync(handle.fileno())
                try:
                    content.rename(directory)
                except OSError:
                    if not directory.is_dir():
                        raise
        require(directory.resolve().parent == home.resolve() and {path.name for path in directory.iterdir()} == set(FILES), "snapshot_scope_mismatch",
                "Unexpected files in isolated single-case view")
        require(Snapshot.reopen(directory, snapshot.case_id, snapshot.hashes).identity == snapshot.identity,
                "snapshot_hash_mismatch", "Staged view differs from signed snapshot")
        return directory
