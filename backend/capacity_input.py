"""Build sealed A/B snapshots over shared physical, provenance-bearing BGL records."""
from datetime import datetime, timedelta, timezone
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

from indexed_logs import SCHEMA, micros
from replay import FILES, canonical, digest

BASE = datetime(2026, 8, 7, tzinfo=timezone.utc)
SEED = 7007
A_BG, B_BG = 99_990, 999_990
SOURCE = "capacity-control"
BG_SERVICE = "bgl-background"


def z(dt):
    return dt.isoformat(timespec="microseconds").replace("+00:00", "Z")


def file_sha(path):
    with Path(path).open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(canonical(data))


def timestamp(offset):
    return BASE + timedelta(seconds=offset)


def payload(service, event, available, **data):
    return {"service": service, "event_time": z(event), "available_at": z(available), **data}


def row(scope, band, seq, normalization, source_hash):
    event = datetime.fromisoformat(normalization["event_time"].replace("Z", "+00:00"))
    available = datetime.fromisoformat(normalization["available_at"].replace("Z", "+00:00"))
    return (scope, band, seq, normalization["service"], micros(event), micros(available), canonical(normalization), source_hash)


INSERT = "INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?)"


def build_background(db, path, source_hash):
    amounts = {1: 0, 2: 0}
    seen = accepted = repeated = original_duplicates = non_utf8 = inversions = 0
    offset = 0
    last_time = None
    with ZipFile(path) as zipped, zipped.open("BGL.log") as body:
        for raw in body:
            raw_offset, offset = offset, offset + len(raw)
            seen += 1
            try:
                line = raw.decode("utf-8").rstrip("\r\n")
            except UnicodeDecodeError:
                non_utf8 += 1
                continue
            seq = accepted + 1
            band = 1 if seq <= A_BG else 2
            ordinal = (seq - 1) % A_BG
            if ordinal % 100 == SEED % 100:
                ordinal += 1
            mark = timestamp(ordinal / 100 + band / 1000)
            original = digest(raw)
            entry = payload(BG_SERVICE, mark, mark, source="bgl_background", artifact_id=None,
                            artifact_absence_reason="original BGL does not carry application artifacts",
                            level="BACKGROUND", message=line, raw_member="BGL.log", raw_offset=raw_offset,
                            raw_bytes=len(raw), raw_sha256=original, archive_sha256=source_hash)
            values = row("", band, seq, entry, original)
            if not db.execute(INSERT, values).rowcount:
                original_duplicates += 1
                continue
            accepted += 1
            inversions += int(last_time is not None and mark < last_time)
            last_time = mark
            amounts[band] += len(canonical(entry | {"evidence_id": f"RTCAP-01-E{seq:08d}"}))
            if accepted % 100 == SEED % 100:
                assert db.execute(INSERT, values).rowcount == 0
                repeated += 1
            if accepted == B_BG:
                break
    if accepted != B_BG:
        raise ValueError(f"BGL unique normalized rows insufficient: {accepted}")
    return amounts, {"archive_lines_consumed":seen,"physical_rows":accepted,"native_duplicates":original_duplicates,
                     "injected_duplicate_attempts":repeated,"excluded_non_utf8":non_utf8,
                     "observed_event_inversions":inversions,"seed":SEED,
                     "disturbance_rule":"1 in 100 ordinal shifted by one; 1 in 100 repeated; bands interleave in event time"}


def scenario(n):
    name = f"RTCAP-{n:02d}"
    service = "checkout-" + name[-2:]
    kind = (n-1)//4
    labels = ("healthy", "release", "downstream", "dual")
    diagnosis = ("Post-deploy checkout is healthy, stable tax success matches baseline.",
                 "Candidate release introduced missing tax-client trust root; prior artifact continues to succeed.",
                 "Identical timeouts affect previous and current artifacts from the independent tax upstream.",
                 "Candidate trust-root regression occurs while an independent payments upstream is saturated.")[kind]
    artifact = "sha256:" + digest((name+" candidate").encode())
    old = "sha256:" + digest((name+" baseline").encode())
    logs = []
    for j in range(11):
        event = timestamp((200+j*55) if j < 10 else 730)
        available = timestamp(1050) if j == 10 else event + timedelta(milliseconds=12)
        message = {
            0: "Baseline had a healthy checkout and tax request.",
            1: "Checkout deployment event observed.",
            4: diagnosis,
            5: "Independent payments degradation on both versions." if kind == 3 else "Correlated checkout observation.",
            9: "Late-window service heartbeat.",
            10: "Post-cutoff diagnostic confirmation, unavailable at alert time.",
        }.get(j, f"Distinct controlled checkpoint {j} for {service}.")
        log_service = "payments-noise" if j in (2,8) and kind == 3 else service
        logs.append(payload(log_service,event,available,source="controlled_capacity_fixture",
                            source_scenario=labels[kind],source_sequence=j,artifact_id=old if j==0 else artifact,
                            message=message,level="WARN" if kind and j in (4,5) else "INFO"))
    expected = {
        "case":name,"D":("D2","D2","D3","D5")[kind],"SEV":("no_observed_impact","SEV2","SEV2","SEV2")[kind],
        "DR_recommended":("DR0","DR1","DR0","DR1")[kind],"DR_actual":"none",
        "verdict":("unrelated","related","unrelated","related")[kind],
        "action":("no_change","rollback","investigate","rollback")[kind],
        "mandatory":[f"{name}-E01000005"] + ([f"{name}-E01000006"] if kind==3 else []),
        "abstain_if":"Required record unavailable or contradictory after scope validation",
        "late_id":f"{name}-E01000011",
    }
    return name,service,artifact,old,logs,expected


def make_view(out, kind, item, index_descriptor, count, bytes_total):
    name,service,artifact,old,logs,truth = item
    cutoff=z(timestamp(1000))
    metadata={"case_id":name,"origin":"capacity_replay_v1","incident_service":service,
              "prompt":"Investigate the controlled checkout signal using bounded evidence.",
              "observation_start":z(BASE),"snapshot_frozen_at":cutoff,"visibility_rule":"event_and_availability_at_or_before_freeze",
              "report_clock_starts_at":cutoff,"report_clock_stops_on":"receipt_written","report_delivery_deadline":z(timestamp(1120)),
              "indexed_logs":index_descriptor | {"bands":[1] if kind=="A" else [1,2],
               "services":[service,BG_SERVICE,"payments-noise"],"records":count,"normalized_bytes":bytes_total}}
    common={"service":service,"artifact_id":artifact,"event_time":cutoff,"available_at":cutoff}
    alert=common | {"evidence_id":name+"-E0001","source":SOURCE,"alert_id":name+"-alert",
                    "planned_delivery_at":cutoff,"delivered_at":cutoff,
                    "summary":"Controlled checkout monitor observed a change near a new release. Determine whether release action is supported."}
    deploy=common | {"evidence_id":name+"-E0002","source":SOURCE,"deployment_id":name+"-deploy","previous_artifact_id":old}
    metrics=common | {"evidence_id":name+"-E0003","source":SOURCE,"interval_start":z(timestamp(300)),
                      "interval_end":z(timestamp(850)),"requests":500,"errors":0 if truth["SEV"]=="no_observed_impact" else 120,
                      "latency_p95_ms":105 if truth["SEV"]=="no_observed_impact" else 340}
    blobs={"case.json":canonical(metadata),"alert.json":canonical(alert),"deploy.json":canonical(deploy),
           "logs.ndjson":b"","metrics.ndjson":canonical(metrics)}
    assert set(FILES)==set(blobs)
    rel=Path("corpus/agent")/name
    parent=out/rel
    parent.mkdir(parents=True)
    for file,body in blobs.items():
        (parent/file).write_bytes(body)
    return [f"{digest(body)}  {(rel/file).as_posix()}\n" for file,body in blobs.items()]


def prepare(bgl, out):
    bgl,out=bgl.resolve(),out.resolve()
    out.mkdir()
    data_sha=file_sha(bgl)
    seal=sha256(canonical({"bgl":data_sha,"seed":SEED,"schema":1})).hexdigest()
    idx=out/"index.sqlite3"
    cases=[scenario(n) for n in range(1,17)]
    with sqlite3.connect(idx) as db:
        db.executescript("PRAGMA journal_mode=DELETE; PRAGMA synchronous=NORMAL; PRAGMA cache_size=-24000;"+SCHEMA)
        db.execute("INSERT INTO identity VALUES(?)",(seal,))
        background, bg_counts=build_background(db,bgl,data_sha)
        controlled={}
        truth={}
        for name,service,artifact,old,logs,label in cases:
            total=0
            for j,entry in enumerate(logs,1):
                seq=1_000_000+j
                native=canonical(entry)
                indexed=entry | {"fixture_sha256":digest(native)}
                db.execute(INSERT,row(name,0,seq,indexed,digest(native)))
                if j<=10:
                    total+=len(canonical(indexed | {"evidence_id":f"{name}-E{seq:08d}"}))
            controlled[name]=total
            truth[name]=label
        db.commit()
        explain=[p[-1] for p in db.execute("EXPLAIN QUERY PLAN SELECT payload FROM events INDEXED BY event_range "
                                           "WHERE scope=? AND band=? AND service=? AND event BETWEEN ? AND ?",
                                           ("",1,BG_SERVICE,0,1))]
    authority={"path":str(idx),"seal":seal,"bytes":idx.stat().st_size,"mtime_ns":idx.stat().st_mtime_ns}
    catalogs={}
    for kind,bg_n,bg_bytes,minimum in (("A",A_BG,background[1],25),("B",B_BG,sum(background.values()),250)):
        catalog=out/kind
        entries=[]
        sizes={}
        for item in cases:
            n=item[0]
            view_bytes=bg_bytes+controlled[n]
            assert view_bytes >= minimum * 1024**2
            sizes[n]=view_bytes
            entries.extend(make_view(catalog,kind,item,authority,bg_n+10,view_bytes))
        manifest="".join(sorted(entries)).encode("ascii")
        (catalog/"AGENT-MANIFEST.sha256").write_bytes(manifest)
        write_json(out/f"{kind}-approval.json",{"root":str(catalog),"manifest_sha256":digest(manifest),"source":SOURCE})
        catalogs[kind]={"records_per_case":bg_n+10,"normalized_bytes_per_case":sizes,"manifest_sha256":digest(manifest)}
    write_json(out/"scorer-only.json",truth)
    plan={"seed":SEED,"case_ids":list(truth),"index":authority | {"sha256":file_sha(idx)},"bgl":{"file":str(bgl),"sha256":data_sha},
          "catalogs":catalogs,"production_background":bg_counts,"controlled_rows_physical":16*11,
          "controlled_rows_visible_per_case":10,"late_controlled_rows_per_case":1,"query_plan":explain,
          "query_limits":{"global":4,"per_case":8,"items":20,"output_bytes":65536,"candidate_rows":50000,
                          "candidate_bytes":33554432,"execution_ms":300,"investigation_ms":90000},
          "model_cap":177}
    write_json(out/"plan.json",plan)
    return plan
