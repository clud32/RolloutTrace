"""Build sealed A/B snapshots over shared physical, provenance-bearing BGL records."""
from datetime import datetime, timedelta, timezone
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

from indexed_logs import BLIND_REVISION, SCHEMA, micros, observation_message
from replay import FILES, canonical, digest

BASE = datetime(2026, 8, 7, tzinfo=timezone.utc)
SEED = 7007
A_BG, B_BG = 99_990, 999_990
SOURCE = "capacity-control"
BG_SERVICE = "bgl-background"
SCORER = Path("scoring/scorer-only.json")
CROSSWALK = Path("scoring/evidence-crosswalk.json")
CASE_PATTERN = r"RTCAP-[A-F0-9]{8}"
ALERT_SUMMARY = "Controlled exercise: checkout monitor sample and release marker share an observation window."
CASE_PROMPT = "Compare the two checkout artifacts and the observed dependency requests within the sampled window."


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
            amounts[band] += len(canonical(entry | {"evidence_id": log_ref("RTCAP-00000000",seq)}))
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


def log_ref(case, sequence):
    return f"{case}-E{sequence:08d}"


def observation(service, artifact, offset, operation, peer, trace, status=200, *,
                phase="response", error=None, elapsed=28, queue=0, available_offset=None):
    event = timestamp(offset)
    available = timestamp(available_offset) if available_offset is not None else event + timedelta(milliseconds=12)
    record = payload(service, event, available, source="controlled_capacity_fixture", artifact_id=artifact,
                     trace_group_id=trace, operation=operation, peer=peer, phase=phase, status_code=status,
                     error_code=error, elapsed_ms=elapsed, queue_ms=queue,
                     level="WARN" if error or status is not None and status >= 400 else "INFO")
    return record | {"message": observation_message(record)}


def scenario(n):
    old_case = f"RTCAP-{n:02d}"
    name = "RTCAP-" + digest(canonical([BLIND_REVISION, SEED, n]))[:8].upper()
    service = "checkout"
    kind = (n-1)//4
    artifact = "sha256:" + digest((name+" candidate").encode())
    old = "sha256:" + digest((name+" baseline").encode())
    traces = [digest(canonical([name, i]))[:16] for i in range(8)]
    old_http, new_http = ((200,200), (200,502), (504,504), (503,502))[kind]
    timed_out = {"status":None,"phase":"read","error":"ETIMEDOUT","elapsed":800}
    tls_error = {"status":None,"phase":"tls_handshake","error":"CERTIFICATE_VERIFY_FAILED","elapsed":32}
    tax_old = timed_out if kind == 2 else {}
    tax_new = ({}, tls_error, timed_out, tls_error)[kind]
    payments = {"status":503,"error":"QUEUE_LIMIT","elapsed":280,"queue":240} if kind == 3 else {}
    logs = [
        observation(service, old, 200, "release-probe", "checkout", traces[0]),
        observation(service, artifact, 255, "release-probe", "checkout", traces[1]),
        observation(service, old, 365, "checkout-http", "checkout", traces[2], old_http,
                    elapsed=64 if old_http == 200 else 840 if old_http == 504 else 300),
        observation(service, artifact, 380, "checkout-http", "checkout", traces[3], new_http,
                    elapsed=70 if new_http == 200 else 840 if new_http == 504 else 54),
        observation(service, old, 420, "tax-http", "tax-gateway", traces[2], **tax_old),
        observation(service, artifact, 435, "tax-http", "tax-gateway", traces[3], **tax_new),
        observation(service, old, 530, "payments-http", "payments-gateway", traces[4], **payments),
        observation(service, artifact, 545, "payments-http", "payments-gateway", traces[5], **payments),
        observation(service, old, 640, "checkout-health", "checkout", traces[6]),
        observation(service, artifact, 695, "checkout-health", "checkout", traces[7]),
        observation(service, artifact, 730, "checkout-health", "checkout", traces[7], available_offset=1050),
    ]
    tax = [log_ref(name, j) for j in (1_000_005,1_000_006)]
    chains = {"tax": tax}
    if kind == 3:
        chains["payments"] = [log_ref(name, j) for j in (1_000_007,1_000_008)]
    mandatory = [reference for chain in chains.values() for reference in chain]
    expected = {
        "case":name,"D":("D2","D2","D3","D5")[kind],"SEV":("no_observed_impact","SEV2","SEV2","SEV2")[kind],
        "DR_recommended":("DR0","DR1","DR0","DR1")[kind],"DR_actual":"none",
        "verdict":("unrelated","related","unrelated","related")[kind],
        "action":("no_change","rollback","investigate","rollback")[kind],
        "classification":("healthy","release","downstream","dual")[kind],
        "review_note":("Both artifacts complete the observed tax requests without a significant checkout signal.",
                       "Only the current artifact fails at TLS with comparable calls to the same tax peer.",
                       "Both artifacts time out while reading from the same tax peer.",
                       "A current-only tax TLS failure and a cross-artifact payments queue failure have distinct traces.")[kind],
        "mandatory":mandatory,"chains":chains,
        "abstain_if":"Required record unavailable or contradictory after scope validation",
        "late_id":log_ref(name,1_000_011),
    }
    crosswalk = {"old_case":old_case,"new_case":name,
                 "replacements":{log_ref(old_case,1_000_005):tax,log_ref(old_case,1_000_011):[expected["late_id"]]}}
    if kind == 3:
        crosswalk["replacements"][log_ref(old_case,1_000_006)] = chains["payments"]
    baseline = ((0,105),(0,105),(120,840),(90,340))[kind]
    candidate = ((0,110),(120,340),(120,840),(180,365))[kind]
    return name,service,artifact,old,logs,(baseline,candidate),expected,crosswalk


def make_view(out, kind, item, index_descriptor, count, bytes_total):
    name,service,artifact,old,_,metric_samples,_,_ = item
    cutoff=z(timestamp(1000))
    metadata={"case_id":name,"origin":"capacity_replay_v1","incident_service":service,
              "prompt":CASE_PROMPT,
              "observation_start":z(BASE),"snapshot_frozen_at":cutoff,"visibility_rule":"event_and_availability_at_or_before_freeze",
              "report_clock_starts_at":cutoff,"report_clock_stops_on":"receipt_written","report_delivery_deadline":z(timestamp(1120)),
              "indexed_logs":index_descriptor | {"bands":[1] if kind=="A" else [1,2],
               "services":[service,BG_SERVICE],"records":count,"normalized_bytes":bytes_total}}
    common={"service":service,"artifact_id":artifact,"event_time":cutoff,"available_at":cutoff}
    alert=common | {"evidence_id":name+"-E0001","source":SOURCE,"alert_id":name+"-alert",
                    "planned_delivery_at":cutoff,"delivered_at":cutoff,
                    "summary":ALERT_SUMMARY}
    deploy=common | {"evidence_id":name+"-E0002","source":SOURCE,"deployment_id":name+"-deploy","previous_artifact_id":old,
                     "event_time":z(timestamp(240)),"available_at":z(timestamp(241))}
    metrics=[]
    for i,(observed_artifact,(errors,p95)) in enumerate(zip((old,artifact),metric_samples, strict=True),3):
        metrics.append(common | {"evidence_id":f"{name}-E{i:04d}","source":SOURCE,"artifact_id":observed_artifact,
                                "event_time":z(timestamp(850)),"available_at":z(timestamp(851)),
                                "interval_start":z(timestamp(300)),"interval_end":z(timestamp(850)),
                                "requests":500,"errors":errors,"latency_p95_ms":p95})
    blobs={"case.json":canonical(metadata),"alert.json":canonical(alert),"deploy.json":canonical(deploy),
           "logs.ndjson":b"","metrics.ndjson":b"".join(map(canonical,metrics))}
    assert set(FILES)==set(blobs)
    rel=Path("corpus/agent")/name
    parent=out/rel
    parent.mkdir(parents=True)
    for file,body in blobs.items():
        (parent/file).write_bytes(body)
    return [f"{digest(body)}  {(rel/file).as_posix()}\n" for file,body in blobs.items()]


def fixture_seal(data_sha, fixture):
    return digest(canonical({"bgl":data_sha,"seed":SEED,"schema":2,"fixture":fixture}))


def prepare(bgl, out):
    bgl,out=bgl.resolve(),out.resolve()
    out.mkdir()
    data_sha=file_sha(bgl)
    cases=[scenario(n) for n in range(1,17)]
    scoring={item[0]:item[-2] for item in cases}
    crosswalk={item[0]:item[-1] for item in cases}
    assert len(scoring) == len(crosswalk) == 16
    write_json(out/SCORER,scoring)
    write_json(out/CROSSWALK,crosswalk)
    fixture={"revision":BLIND_REVISION,"scorer_sha256":file_sha(out/SCORER),"crosswalk_sha256":file_sha(out/CROSSWALK)}
    seal=fixture_seal(data_sha,fixture)
    idx=out/"index.sqlite3"
    with sqlite3.connect(idx) as db:
        db.executescript("PRAGMA journal_mode=DELETE; PRAGMA synchronous=NORMAL; PRAGMA cache_size=-24000;"+SCHEMA)
        db.execute("ALTER TABLE identity ADD COLUMN revision TEXT NOT NULL DEFAULT ''")
        db.execute("INSERT INTO identity VALUES(?,?)",(seal,BLIND_REVISION))
        background, bg_counts=build_background(db,bgl,data_sha)
        controlled={}
        for name,_,_,_,logs,_,_,_ in cases:
            total=0
            for j,entry in enumerate(logs,1):
                seq=1_000_000+j
                native=canonical(entry)
                indexed=entry | {"fixture_sha256":digest(native)}
                db.execute(INSERT,row(name,0,seq,indexed,digest(native)))
                if j<=10:
                    total+=len(canonical(indexed | {"evidence_id":log_ref(name,seq)}))
            controlled[name]=total
        db.commit()
        explain=[p[-1] for p in db.execute("EXPLAIN QUERY PLAN SELECT payload FROM events INDEXED BY event_range "
                                           "WHERE scope=? AND band=? AND service=? AND event BETWEEN ? AND ?",
                                           ("",1,BG_SERVICE,0,1))]
    authority={"path":str(idx),"seal":seal,"bytes":idx.stat().st_size,"mtime_ns":idx.stat().st_mtime_ns,
               "revision":BLIND_REVISION}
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
    plan={"seed":SEED,"fixture":fixture,"case_ids":[item[0] for item in cases],
          "index":authority | {"sha256":file_sha(idx)},"bgl":{"file":str(bgl),"sha256":data_sha},
          "catalogs":catalogs,"production_background":bg_counts,"controlled_rows_physical":16*11,
          "controlled_rows_visible_per_case":10,"late_controlled_rows_per_case":1,"query_plan":explain,
          "query_limits":{"global":4,"per_case":8,"items":20,"output_bytes":65536,"candidate_rows":50000,
                          "candidate_bytes":33554432,"execution_ms":300,"investigation_ms":90000},
          "model_cap":177}
    write_json(out/"plan.json",plan)
    return plan
