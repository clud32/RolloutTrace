"""Offline source approval, visibility and same-case regression checks."""
import argparse
from datetime import timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from live_catalog import build
from capture_http import capture_bytes
from queries import QueryBroker
from replay import Catalog, Rejected, Snapshot, canonical, digest, utc
from store import Store
from engine import enqueue

CLI = Path(__file__).with_name("cli.py").resolve()
CASE = "RTLIVE-006-R"


def reject(call, code):
    try:
        call()
    except Rejected as error:
        assert error.code == code, (error.code, code)
    else:
        raise AssertionError(f"Expected {code}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-case", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir()
    count_root = root / "long-capture"
    long_root = Path("\\\\?\\" + str(count_root)) if os.name == "nt" else count_root
    deeply_nested = long_root.joinpath(*["session-" + ("a" * 70)] * 3)
    deeply_nested.mkdir(parents=True)
    (deeply_nested / "events.ndjson").write_bytes(b"123456789\n")
    assert capture_bytes(count_root) == 10
    converted = root / "converted"
    proof = build(args.capture_case.resolve(), converted, accept_development=True)
    proposed = converted / "approval-proposal.json"
    approval = json.loads(proposed.read_bytes())
    source = Path(approval["root"])
    assert proof["case_id"] == CASE
    reject(lambda: Catalog(source).read(CASE), "manifest_hash_mismatch")
    reject(lambda: Catalog.authorized(root, proposed), "catalog_root_mismatch")
    catalog = Catalog.authorized(source, proposed)
    original, view = catalog.read(CASE)
    assert not view.excluded
    live_alert = subprocess.run([sys.executable, "-B", str(CLI), "make-alert", "--corpus", str(source),
                                 "--catalog-approval", str(proposed), "--case", CASE], cwd=root,
                                check=True, capture_output=True)
    assert json.loads(live_alert.stdout) == view.expected_alert()

    bad_source = root / "wrong-source.json"
    bad_source.write_bytes(canonical({**approval, "source": "other-loopback-source"}))
    reject(lambda: Catalog.authorized(source, bad_source).read(CASE), "catalog_source_mismatch")
    for fragment, code in (("corpus/agent/../case.json", "manifest_scope_mismatch"),
                           ("corpus/agent/NUL", "manifest_scope_mismatch")):
        cloned = root / fragment.replace("/", "_").replace(".", "_")
        cloned.mkdir()
        mimicked = (("a" * 64) + "  " + fragment + "\n").encode("ascii")
        (cloned / "AGENT-MANIFEST.sha256").write_bytes(mimicked)
        reject(lambda: Catalog(cloned, digest(mimicked)).read(CASE), code)

    for mutation, code in (("tamper", "snapshot_hash_mismatch"), ("extra", "snapshot_scope_mismatch")):
        modified = root / mutation
        shutil.copytree(source, modified)
        target = modified / "corpus" / "agent" / CASE
        file = target / ("logs.ndjson" if mutation == "tamper" else "unapproved.json")
        file.write_bytes(file.read_bytes() + b"\n" if file.exists() else b"{}\n")
        reject(lambda: Catalog(modified, approval["manifest_sha256"], approval["source"]).read(CASE), code)

    row = dict(view.tables["logs.ndjson"][0])
    row["evidence_id"] = CASE + "-E9999"
    row["available_at"] = (view.cutoff + timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    generated = {**original, "logs.ndjson": original["logs.ndjson"] + canonical(row)}
    late = Snapshot(CASE, generated, {k:digest(v) for k,v in generated.items()})
    assert row["evidence_id"] in late.excluded and row["evidence_id"] not in late.items
    db = Store(root / "worker")
    try:
        reject(lambda: catalog.stage(db.root, generated, late), "snapshot_scope_mismatch")
        identifier = enqueue(db, catalog, view.expected_alert())["investigation_id"]
        task = db.claim(identifier)
        broker = QueryBroker(db, task, view)
        broker.start_program("catalog-offline")
        bad = broker.call(case_id=CASE, snapshot_id=view.identity, program_id="catalog-offline",
                          tool="get_evidence", args={"evidence_id":"RTLIVE-006-H-E0100"})
        assert bad["code"] == "scope_forbidden"
        allowed = broker.call(case_id=CASE, snapshot_id=view.identity, program_id="catalog-offline",
                              tool="get_evidence", args={"evidence_id":view.tables["logs.ndjson"][0]["evidence_id"]})
        assert allowed["ok"] and len(allowed["records"]) == 1
    finally:
        db.close()
    print("Approved non-3A CLI input; wrong root, unapproved manifest/source, unsafe paths, tampering, extra files, cross-case and late evidence rejected.")
    print("Capture size accounting validates nested Windows session paths beyond MAX_PATH.")


if __name__ == "__main__":
    main()
