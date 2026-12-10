"""Prepare, exercise and review CARD-007 without mixing offline and live results."""
import argparse
import asyncio
from contextlib import ExitStack, closing
import ctypes
from ctypes import wintypes
from itertools import groupby
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import subprocess
import sys
from threading import Event, Thread
from time import perf_counter, sleep

from capacity_authorization import budget_extension, equivalent_b1_runner
from capacity_http import (
    DiskCounters, LOAD, ResourceGuard, nearest, process_counters, run_http, sampling_error, snapshot, start_resources,
)
from capacity_input import BG_SERVICE, CASE_PATTERN, CROSSWALK, SCORER, SEED, file_sha, fixture_seal, prepare, write_json
from capacity_offline import offline
from dsh import DshPtcAdapter, stop_child_tree
from engine import enqueue, status
from indexed_logs import BLIND_REVISION
from replay import Catalog, Rejected, canonical, digest, require, utc, stamp
from slots import slot
from store import Store

STAGES={"smoke":("A",1,1),"A1":("A",1,2),"A4":("A",4,2),"B1":("B",1,2),
        "B4":("B",4,2),"B16":("B",16,2),"M":("B",16,1)}
CLI=Path(__file__).with_name("cli.py").resolve()


def read(path):
    return json.loads(path.read_bytes())


def scoring_file(root, relative, expected):
    file = root / relative
    require(file.resolve() == file and file.is_file(), "scoring_identity_mismatch",
            f"Expected a regular host-only scoring file: {relative.name}")
    raw = file.read_bytes()
    require(digest(raw) == expected, "scoring_identity_mismatch", f"Scoring hash differs: {relative.name}")
    return json.loads(raw)


def verify_blind_catalogs(path, plan):
    root = path.parent
    fixture = plan["fixture"]
    case_ids = plan["case_ids"]
    truth = scoring_file(root, SCORER, fixture["scorer_sha256"])
    crosswalk = scoring_file(root, CROSSWALK, fixture["crosswalk_sha256"])
    require(len(case_ids) == len(set(case_ids)) == 16 and set(case_ids) == set(truth) == set(crosswalk)
            and all(isinstance(case,str) and re.fullmatch(CASE_PATTERN,case) for case in case_ids),
            "scoring_identity_mismatch", "Approved catalog and scoring case sets differ")
    descriptor = {key:value for key,value in plan["index"].items() if key != "sha256"}
    require(Path(descriptor["path"]) == root/"index.sqlite3",
            "index_scope_mismatch", "The blind index is outside the prepared input root")
    for kind, bands in (("A",[1]),("B",[1,2])):
        approved = Catalog.authorized(root/kind, root/f"{kind}-approval.json")
        listed = plan["catalogs"][kind]
        require(approved.root == root/kind and approved.expected == listed["manifest_sha256"]
                and set(approved.load_manifest()) == set(case_ids),
                "catalog_identity_mismatch", "The blind catalog approval or case set differs")
        for case in case_ids:
            _, view = approved.read(case)
            expected = descriptor | {"bands":bands,"services":[view.case["incident_service"],BG_SERVICE],
                                     "records":listed["records_per_case"], "normalized_bytes":listed["normalized_bytes_per_case"][case]}
            require(view.index is not None and view.index.description == expected,
                    "catalog_identity_mismatch", "A blind snapshot differs from the sealed index or its view")
    with view.index.connect():
        pass


def verify_plan(path, *, require_blind=False):
    path = path.resolve()
    plan=read(path)
    if require_blind:
        fixture=plan.get("fixture")
        require(isinstance(fixture,dict) and fixture.keys()=={"revision","scorer_sha256","crosswalk_sha256"}
                and fixture["revision"]==BLIND_REVISION,
                "blind_fixture_required", f"Blind capacity fixture {BLIND_REVISION} required before investigation or fixture tests")
        require(plan.get("seed")==SEED and plan["index"].get("revision")==BLIND_REVISION and
                plan["index"].get("seal")==fixture_seal(plan["bgl"]["sha256"],fixture),
                "index_scope_mismatch", "Blind fixture identity and index seal differ")
    for role in ("bgl","index"):
        desc=plan[role]
        location=Path(desc["file"] if role=="bgl" else desc["path"])
        if file_sha(location)!=desc["sha256"]:
            raise ValueError(f"Sealed {role} SHA-256 mismatch")
    for kind in ("A","B"):
        if file_sha(path.parent/kind/"AGENT-MANIFEST.sha256")!=plan["catalogs"][kind]["manifest_sha256"]:
            raise ValueError(f"Sealed {kind} manifest mismatch")
    if require_blind:
        verify_blind_catalogs(path,plan)
    return plan


class StartLedger:
    """One shared budget. Only confirmed unlaunched reservations are refunded."""

    def __init__(self, path, cap, run_id, stage):
        self.path, self.cap, self.run_id, self.stage = path, cap, run_id, stage
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS starts (
                run_id TEXT NOT NULL, stage TEXT NOT NULL, wave TEXT NOT NULL, case_id TEXT NOT NULL,
                reserved_utc TEXT NOT NULL, state TEXT NOT NULL, investigation_id TEXT NOT NULL,
                pid INTEGER, session_id TEXT, observed_utc TEXT,
                PRIMARY KEY(run_id,wave,case_id))""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=15, isolation_level=None)

    def remaining(self, db):
        spent = db.execute("SELECT count(*) FROM starts WHERE state <> 'not_spawned'").fetchone()[0]
        return max(0, self.cap - spent)

    def available(self):
        with closing(self.connect()) as db:
            return self.remaining(db)

    def reserve(self, wave, tasks):
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            if self.remaining(db) < len(tasks):
                db.rollback()
                return False
            db.executemany("""INSERT INTO starts
                (run_id,stage,wave,case_id,reserved_utc,state,investigation_id) VALUES (?,?,?,?,?,'reserved',?)""",
                [(self.run_id,self.stage,wave,case,stamp(),identifier) for case,identifier in tasks.items()])
            db.commit()
            return True

    def observe(self, wave, case, state, *, pid=None, session=None):
        with closing(self.connect()) as db:
            count = db.execute("""UPDATE starts SET state=?,pid=COALESCE(?,pid),session_id=?,observed_utc=?
                WHERE run_id=? AND wave=? AND case_id=?""",
                (state,pid,session,stamp(),self.run_id,wave,case)).rowcount
            require(count == 1,"ledger_mismatch","Worker does not match a single shared-budget reservation")


def plan_waves(plan, stage):
    _,width,repeats = STAGES[stage]
    order = list(plan["case_ids"])
    random.Random(plan["seed"]).shuffle(order)
    if stage == "smoke":
        order = order[:1]
    return [(batch,f"{batch}-{start//width+1}",order[start:start+width])
            for batch in range(1,repeats+1) for start in range(0,len(order),width)]


def read_transcript(path):
    if path is None or not path.is_file():
        return []
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def case_runtime(raw, workspace, view, hard):
    events = [row for row in raw["journal"] if row["attempt"] == raw["attempt_id"]]
    starts = [row for row in events if row["kind"] == "dsh_session_started"]
    exits = [row for row in events if row["kind"] == "dsh_process_exit"]
    receipts = [row for row in raw["journal"] if row["kind"] == "receipt_written"]
    transcript = workspace/"runtime"/raw["attempt_id"]/"events.ndjson" if raw["attempt_id"] else None
    if len(receipts)>1 or len(starts)>1 or len(exits)>1:
        hard.append("duplicate_delivery_or_session")
    try:
        native = read_transcript(transcript)
    except (ValueError,OSError):
        native = []
        hard.append("unreadable_runtime_transcript")
    session = starts[0]["data"]["session_id"] if len(starts)==1 else None
    matching = [row for row in native if row.get("type")=="session" and row.get("sessionId")==session]
    native_begin = [row for row in native if row.get("type")=="rt_turn" and row.get("phase")=="started"]
    native_end = [row for row in native if row.get("type")=="rt_turn" and row.get("phase")=="ended"]
    turn = None
    if session and len(matching)==len(native_begin)==len(native_end)==1:
        first,last=native_begin[0],native_end[0]
        if (first["session_id"]==last["session_id"]==session and type(first["time_ms"]) is int
                and type(last["time_ms"]) is int and 0<first["time_ms"]<=last["time_ms"]):
            turn={"started_unix_ms":first["time_ms"],"ended_unix_ms":last["time_ms"],"reason":last.get("reason")}
    host = [starts[0]["time_utc"],exits[0]["time_utc"]] if len(starts)==len(exits)==1 else None
    queries = [row for row in native if row.get("type")=="rt_query" and row.get("ok")]
    returned = {ref for query in queries for ref in query.get("evidence_ids",())}
    if any(query.get("case_id")!=view.case_id or query.get("snapshot_id")!=view.identity for query in queries):
        hard.append("cross_case_query_response")
    if any(not ref.startswith(view.case_id+"-E") or ref==view.case_id+"-E01000011" for ref in returned):
        hard.append("cross_case_or_late_evidence")
    usage = raw["metrics"]["model_usage"]
    recorded_usage = [(row["seq"],row["usage"]) for row in native if row.get("type")=="rt_usage"
                      and row.get("session_id")==session]
    journal_usage = [(row["native_seq"],row["usage"]) for row in usage["requests"]]
    token_verified = (bool(recorded_usage) and recorded_usage==journal_usage
                      and all(row.get("outputTokens") is not None for _,row in recorded_usage))
    query_starts = {row["data"]["call_id"]:row for row in events if row["kind"]=="query_started"}
    query_intervals = []
    if len(query_starts)>8:
        hard.append("query_budget_exceeded")
    for row in events:
        if row["kind"]!="query_finished":
            continue
        data=row["data"]
        started=query_starts.get(data["call_id"])
        if started is None or row["monotonic_ns"]<started["monotonic_ns"]:
            hard.append("query_timing_unpaired")
            continue
        if (data["rows_read"]>50_000 or data["bytes_read"]>32*1024**2 or data["rows_returned"]>20
                or data["bytes_returned"]>64*1024 or data["outcome"]=="ok" and data["duration_ns"]>300_000_000):
            hard.append("query_bounds_exceeded")
        query_intervals.append([started["monotonic_ns"],row["monotonic_ns"]])
    if len(query_intervals)<len(query_starts):
        hard.append("query_timing_unpaired")
    return {"session":session,"native_turn":turn,"native_turn_started":bool(native_begin),"host_interval":host,
            "native_transcript":str(transcript) if transcript and transcript.is_file() else None,
            "queries_with_records":sum(bool(query.get("evidence_ids")) for query in queries),
            "query_intervals":query_intervals,"token_verified":token_verified,"usage":usage,
            "counts":raw["metrics"]["counts"],"duration_metrics":raw["metrics"]["durations"],
            "runtime_moments":raw["metrics"]["runtime_moments"],"cleanup":raw["metrics"]["dsh_cleanup"]}, receipts, returned


def score(raw, truth, planned, workspace, view):
    hard = []
    error = raw.get("error_code")
    evidence = {"state":raw["state"],"attempt":raw["attempt_id"],"investigation":raw["investigation_id"],
                "snapshot":raw["snapshot_id"],"error":error,"actual_delivery":None,"valid_delivery":False,
                "latency_s":None,"on_time":False,"correct":False,"healthy_error":False,"hard_reasons":hard,
                **{key:truth[key] for key in ("D","SEV","DR_recommended")}}
    if raw["snapshot_id"]!=view.identity or raw["alert"]!=view.expected_alert():
        hard.append("task_snapshot_or_alert_mismatch")
    if error in ("delivery_verification_failed","invalid_evidence_reference","report_scope_mismatch",
                 "snapshot_hash_mismatch","snapshot_scope_mismatch"):
        hard.append(error)
    runtime,receipts,returned = case_runtime(raw,workspace,view,hard)
    evidence.update(runtime)
    if raw["state"]!="delivered":
        evidence["failure_class"]="ordinary_non_delivery"
        if receipts:
            hard.append("receipt_state_mismatch")
        return evidence
    try:
        report,receipt=map(Path,(raw["report_file"],raw["receipt_file"]))
        delivery_root=(workspace/"delivery").resolve()
        require(report.resolve().parent==receipt.resolve().parent==delivery_root,
                "delivery_scope_mismatch","Delivery paths are outside the queue")
        doc,ack=read(report),read(receipt)
        refs=doc["evidence_ids"]
        identities=(ack["investigation_id"]==raw["investigation_id"]==doc["investigation_id"]
                    and ack["attempt_id"]==raw["attempt_id"]==doc["attempt_id"]
                    and ack["snapshot_id"]==raw["snapshot_id"]==doc["snapshot_id"]
                    and ack["case_id"]==view.case_id==doc["case_id"] and ack["report_file"]==report.name)
        verified_refs=(len(refs)==len(set(refs)) and set(refs)<=returned
                       and all(ref.startswith(view.case_id+"-E") and ref!=truth["late_id"]
                               and (ref in view.items or view.index.get(ref) is not None) for ref in refs))
        if not verified_refs:
            hard.append("cross_case_late_or_unreturned_report_reference")
        report_sha,receipt_sha = file_sha(report),file_sha(receipt)
        if not identities or ack["report_sha256"]!=report_sha or len(receipts)!=1 or receipts[0]["attempt"]!=raw["attempt_id"]:
            hard.append("report_receipt_identity_or_hash")
        if doc["runtime"].get("session_id")!=runtime["session"] or doc["runtime"].get("source")!="live_dsh":
            hard.append("report_session_mismatch")
        if len(receipts)!=1:
            return evidence
        finished=receipts[0]["time_utc"]
        latency=(utc(finished)-utc(planned)).total_seconds()
        if latency<0:
            hard.append("delivery_clock_regressed")
        on_time=not hard and latency<=120
        action=doc["recommendation"]["action"]
        verdict=doc["verdict"]
        correct=on_time and verdict==truth["verdict"] and action==truth["action"] and set(truth["mandatory"])<=set(refs)
        healthy_error=truth["SEV"]=="no_observed_impact" and (verdict=="related" or action in ("pause","rollback"))
        evidence.update(actual_delivery=finished,valid_delivery=not hard,latency_s=latency,on_time=on_time,correct=correct,
                        healthy_error=healthy_error,verdict=verdict,action=action,references=refs,
                        report_sha256=report_sha,receipt_sha256=receipt_sha,report=str(report),receipt=str(receipt),
                        failure_class=None if correct else "late_delivery" if latency>120 else "incorrect_or_invalid_delivery")
    except (KeyError,TypeError,ValueError,OSError):
        hard.append("missing_or_unreadable_report_receipt")
    return evidence


def overlap(items, width):
    sessions=[row.get("session") for row in items]
    if len(items)!=width or not all(sessions) or len(set(sessions))!=width:
        return None
    intervals=[]
    for row in items:
        host,native=row.get("host_interval"),row.get("native_turn")
        if not host or not native:
            return None
        intervals.extend(((utc(host[0]).timestamp(),utc(host[1]).timestamp()),
                          (native["started_unix_ms"]/1000,native["ended_unix_ms"]/1000)))
    start=max(begin for begin,_ in intervals)
    end=min(end for _,end in intervals)
    return {"seconds":max(0,end-start),"start_unix_s":start,"end_unix_s":end}


def peak_queries(items):
    active = peak = 0
    events = [(time,delta) for row in items for a,b in row.get("query_intervals",())
              if a<b for time,delta in ((a,1),(b,-1))]
    for _,delta in sorted(events):
        active+=delta
        peak=max(peak,active)
    return peak


def assess(stage, cases, waves, batches, *, expected, reference=None, stop=None):
    on_time = sum(row.get("on_time",False) for row in cases)
    correct = sum(row.get("correct",False) for row in cases)
    d5 = sum(row.get("D")=="D5" and row.get("correct",False) for row in cases)
    healthy = sum(row.get("healthy_error",False) for row in cases)
    errors = sorted({reason for row in cases for reason in row.get("hard_reasons",())})
    identities = {(row["wave"],row["case"]) for row in cases}
    if len(cases)!=expected or len(identities)!=len(cases):
        errors.append("missing_or_duplicate_planned_task")
    peak=peak_queries(cases)
    if peak>4:
        errors.append("query_concurrency_exceeded")
    latencies = [row["latency_s"] if row.get("valid_delivery") else float("inf") for row in cases]
    latencies.extend([float("inf")]*max(0,expected-len(cases)))
    p95 = nearest(latencies,.95)
    elapsed = sum(row["elapsed_s"] for row in batches)
    throughput=60*correct/elapsed if elapsed else 0
    thresholds=(1,1) if stage=="smoke" else (15,14) if stage=="M" else (31,29)
    reasons=[reason for reason,failed in (
        (stop,bool(stop)), ("hard_integrity_failure",bool(errors)),
        ("required_parallel_overlap_not_met",STAGES[stage][1]>1 and
          (len(waves)!=expected//STAGES[stage][1] or any((wave.get("overlap") or {}).get("seconds",0)<1 for wave in waves))),
        ("on_time_delivery_below_threshold",on_time<thresholds[0]), ("correct_below_threshold",correct<thresholds[1]),
        ("healthy_case_unsafe_recommendation",bool(healthy)), ("d5_below_threshold",stage=="B16" and d5<6),
        ("p95_above_threshold",stage in ("B4","B16") and p95>120),
        ("throughput_below_b1_ratio",stage in ("B4","B16") and
          (not reference or throughput<reference*(2 if stage=="B4" else 4))),
        ("smoke_native_usage_or_ptc_missing",stage=="smoke" and any(not
          (row.get("session") and row.get("native_turn") and row.get("token_verified") and row.get("queries_with_records",0)>=1)
          for row in cases)),
    ) if failed]
    return {"stage":stage,"planned":expected,"valid_on_time":on_time,"correct_on_time":correct,"d5_correct":d5,
            "healthy_error":healthy,"p95_s":p95 if p95!=float("inf") else None,"p95_infinite":p95==float("inf"),
            "throughput_per_min":throughput,"throughput_ratio_to_B1":throughput/reference if reference else None,
            "waves":waves,"batches":batches,"peak_queries":peak,"passed":not reasons,"failure":reasons[0] if reasons else None,
            "failure_reasons":reasons,"hard_reasons":errors,"cases":cases}


class ProcessEntry(ctypes.Structure):
    _fields_ = [("size",wintypes.DWORD),("usage",wintypes.DWORD),("pid",wintypes.DWORD),
                ("heap",ctypes.c_size_t),("module",wintypes.DWORD),("threads",wintypes.DWORD),
                ("parent",wintypes.DWORD),("priority",wintypes.LONG),("flags",wintypes.DWORD),
                ("name",wintypes.WCHAR*260)]


def process_tree(roots):
    if not roots:
        return []
    kernel = ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes=[wintypes.DWORD,wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype=wintypes.HANDLE
    for method in (kernel.Process32FirstW,kernel.Process32NextW):
        method.argtypes=[wintypes.HANDLE,ctypes.POINTER(ProcessEntry)]
        method.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.CreateToolhelp32Snapshot(2,0)
    if handle==ctypes.c_void_p(-1).value:
        return [{"reason":"process_tree_snapshot_unavailable","worker_roots":sorted(roots)}]
    processes={}
    try:
        entry=ProcessEntry()
        entry.size=ctypes.sizeof(entry)
        ok=kernel.Process32FirstW(handle,ctypes.byref(entry))
        while ok:
            processes[entry.pid]=(entry.parent,entry.name)
            ok=kernel.Process32NextW(handle,ctypes.byref(entry))
    finally:
        kernel.CloseHandle(handle)
    members=set(roots)
    while True:
        children={pid for pid,(parent,_) in processes.items() if parent in members} - members
        if not children:
            break
        members.update(children)
    return [{"pid":pid,"parent":processes.get(pid,(None,None))[0],"image":processes.get(pid,(None,None))[1],
             "counters":process_counters(pid)} for pid in sorted(members)]


def monitor_stage(out, artifact_root, guard, done, active):
    disk=None
    previous=None
    operation="resource_disk_sampler_open"
    try:
        disk=DiskCounters(out)
        operation="resource_log_open"
        with (out/"resources-investigation.jsonl").open("xb") as log:
            while not done.is_set():
                operation="host_snapshot"
                sample=snapshot(out,None,artifact_root)
                ticks=sample["host_cpu_ticks"]
                if ticks and previous and ticks[1]>previous[1]:
                    sample["host_cpu_busy_percent"]=100*(1-(ticks[0]-previous[0])/(ticks[1]-previous[1]))
                previous=ticks
                guard.observe(sample)
                sample["guard"]=guard.reason
                operation="disk_performance_sample"
                sample["disk_volume"]=disk.sample()
                operation="worker_process_sample"
                active_pids={pid for pid,proc in active.copy().items() if proc.poll() is None}
                sample["worker_roots"]=sorted(active_pids)
                sample["worker_process_tree"]=process_tree(active_pids)
                operation="resource_log_write"
                log.write(canonical(sample))
                log.flush()
                done.wait(1)
    except OSError as error:
        guard.stop("resource_sampling_io")
        detail=sampling_error(error,operation)
        try:
            write_json(out/"resource-failure.json",detail)
        except OSError:
            print(json.dumps(detail,ensure_ascii=True),file=sys.stderr)
    finally:
        if disk is not None:
            disk.close()


def worker_result(store, workspace, case, identifier, view, label, planned):
    try:
        raw=status(store,identifier)
    except (OSError,sqlite3.Error,Rejected):
        return {"state":"missing_task","investigation":identifier,"hard_reasons":["task_not_reconciled"]}
    return score(raw,label,planned,workspace,view)


def run_wave(out, workspace, store, catalog, names, truth, wave, planned, guard, active, ledger, profile):
    views={}
    tasks={}
    queued={}
    for case in names:
        _,view=catalog.read(case)
        receipt=enqueue(store,catalog,view.expected_alert())
        require(receipt["status"]=="accepted","duplicate_wave_task","Expected one independent investigation per wave case")
        views[case]=view
        tasks[case]=receipt["investigation_id"]
        queued[case]=next(row["time_utc"] for row in store.history(tasks[case]) if row["kind"]=="received")
    if guard.reason:
        return [{"case":case,"wave":wave,"planned":planned,"state":"not_started",
                 "investigation":tasks[case],"actual_enqueued":queued[case],"reason":guard.reason} for case in names]
    require(ledger.reserve(wave,tasks),"model_start_budget","Insufficient budget during an admitted wave")
    started={}
    launched={}
    launch_errors={}
    stop_time=perf_counter()+115
    with ExitStack() as streams:
        try:
            for case,identifier in tasks.items():
                if guard.reason:
                    ledger.observe(wave,case,"not_spawned")
                    continue
                stdout=streams.enter_context((out/f"{wave}-{case}.worker.json").open("xb"))
                stderr=streams.enter_context((out/f"{wave}-{case}.worker.stderr").open("xb"))
                command=[sys.executable,"-B",str(CLI),"work","--workspace",str(workspace),
                         "--id",identifier,"--dsh-profile",str(profile)]
                try:
                    proc=subprocess.Popen(command,stdout=stdout,stderr=stderr,env={**os.environ,"PYTHONUTF8":"1"})
                except OSError as error:
                    launch_errors[case]=type(error).__name__
                    ledger.observe(wave,case,"spawn_outcome_uncertain")
                    continue
                started[case]=proc
                launched[case]=stamp()
                active[proc.pid]=proc
                ledger.observe(wave,case,"worker_spawned",pid=proc.pid)
            while any(proc.poll() is None for proc in started.values()):
                if guard.reason or perf_counter() >= stop_time:
                    break
                sleep(.05)
        finally:
            for proc in started.values():
                try:
                    if proc.poll() is None:
                        stop_child_tree(proc)
                finally:
                    active.pop(proc.pid,None)
    items=[]
    for case,identifier in tasks.items():
        proc=started.get(case)
        detail=worker_result(store,workspace,case,identifier,views[case],truth[case],planned)
        if proc:
            outcome="native_turn_observed" if detail.get("native_turn_started") else "session_observed" if detail.get("session") else "worker_exit_unconfirmed_model"
            ledger.observe(wave,case,outcome,pid=proc.pid,session=detail.get("session"))
        elif case not in launch_errors:
            detail.update(state="not_started",reason=guard.reason)
        items.append({"case":case,"wave":wave,"planned":planned,"actual_enqueued":queued[case],
                      "worker_start_utc":launched.get(case),"worker_pid":proc.pid if proc else None,
                      "worker_exit":proc.returncode if proc else None,"launch_error":launch_errors.get(case),**detail})
    return items


def absent_cases(schedule, reason):
    return [{"case":case,"wave":wave,"state":"not_issued","reason":reason}
            for _,wave,names in schedule for case in names]


def investigation_stage(plan_path,plan,stage,profile,out,ledger,guard,reference=None,mixed_at=None):
    kind,width,_=STAGES[stage]
    root=plan_path.parent
    schedule=plan_waves(plan,stage)
    expected=sum(len(names) for _,_,names in schedule)
    out.mkdir(parents=True,exist_ok=(stage=="M"))
    tested_files=("check_capacity.py","capacity_http.py","capture_http.py","dsh.py","dsh_bridge.mjs","reporting.py",
                  "runtime-lock.json")
    write_json(out/"run-identity.json",{"stage":stage,"plan_sha256":file_sha(plan_path),
               "index_sha256":plan["index"]["sha256"],"revision":plan["fixture"],
               "catalogs":plan["catalogs"],"budget_path":str(ledger.path),"budget_limit":ledger.cap,
               "admission_balance":ledger.available(),"profile_path":str(profile),"profile_sha256":file_sha(profile),
               "source_sha256":{file:file_sha(CLI.with_name(file)) for file in tested_files}})
    write_json(out/"schedule.json",{"stage":stage,"mixed_plan_utc":mixed_at,
               "waves":[{"batch":batch,"wave":wave,"cases":cases} for batch,wave,cases in schedule]})
    if stage!="M" and not asyncio.run(start_resources(out,kind=="B",ledger.path.parent)):
        summary=assess(stage,absent_cases(schedule,"prestart_resource_block"),[],[],expected=expected,
                       reference=reference,stop="prestart_resource_block")
        write_json(out/"investigation-summary.json",summary)
        return 3
    catalog=Catalog.authorized(root/kind,root/f"{kind}-approval.json")
    truth=scoring_file(root,SCORER,plan["fixture"]["scorer_sha256"])
    done=Event()
    active={}
    watcher=Thread(target=monitor_stage,args=(out,ledger.path.parent,guard,done,active))
    watcher.start()
    result=[]
    waves=[]
    batches=[]
    stop=None
    try:
        for batch, work in groupby(schedule,key=lambda row:row[0]):
            if stop or guard.reason:
                result.extend(absent_cases(work,stop or guard.reason))
                continue
            workspace=out/f"q{batch}"
            workspace.mkdir()
            write_json(workspace/"queue-limits.json",{"workers":width})
            with closing(Store(workspace)) as store:
                store.db.execute("PRAGMA journal_mode=WAL")
                started=perf_counter()
                first_planned=None
                for _,wave,names in work:
                    if stop or guard.reason:
                        result.extend(absent_cases([(batch,wave,names)],stop or guard.reason))
                        continue
                    planned=mixed_at or stamp()
                    if first_planned is None:
                        first_planned=planned
                    try:
                        items=run_wave(out,workspace,store,catalog,names,truth,wave,planned,guard,active,ledger,profile)
                    except (OSError,sqlite3.Error,Rejected,subprocess.TimeoutExpired) as error:
                        stop=error.code if isinstance(error,Rejected) else type(error).__name__
                        items=absent_cases([(batch,wave,names)],stop)
                        for row in items:
                            row["hard_reasons"]=["wave_requires_task_and_ledger_reconciliation"]
                    shared=overlap(items,width)
                    waves.append({"wave":wave,"scheduled":len(names),"planned":planned,"overlap":shared})
                    write_json(out/f"{wave}-results.json",items)
                    result.extend(items)
                    if any(row.get("hard_reasons") for row in items) or peak_queries(items)>4:
                        stop=stop or "hard_integrity_failure"
                    elif width>1 and not guard.reason and (not shared or shared["seconds"]<1):
                        stop="required_parallel_overlap_not_met"
                batches.append({"batch":batch,"first_planned":first_planned,"sealed_at":stamp(),
                                "elapsed_s":perf_counter()-started})
    finally:
        done.set()
        watcher.join()
    summary=assess(stage,result,waves,batches,expected=expected,reference=reference,stop=stop or guard.reason)
    write_json(out/"investigation-summary.json",summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ("cases","waves")},ensure_ascii=False))
    return 0 if summary["passed"] else 3


def run_model_stage(args, plan_path, plan):
    stage=args.stage
    require(args.dsh_profile and args.budget_ledger and args.authorized_starts is not None
            and args.authorized_starts>=1,"model_authorization_required",
            "An approved DSH profile, explicit cumulative count and shared budget ledger are required")
    ledger_path=args.budget_ledger.absolute()
    out=args.out.resolve()
    require(ledger_path.resolve()==ledger_path and ledger_path.name=="investigation-starts.sqlite3"
            and out.is_relative_to(ledger_path.parent) and not ledger_path.is_relative_to(plan_path.parent)
            and not out.is_relative_to(plan_path.parent),
            "budget_ledger_scope","Use a shared absolute ledger above the output and outside the frozen input")
    grant_path=getattr(args,"budget_extension",None)
    grant=budget_extension(grant_path,stage,args.authorized_starts,plan["model_cap"],file_sha(plan_path),ledger_path)
    profile=args.dsh_profile.resolve()
    DshPtcAdapter(profile).configuration()
    reference=None
    if stage in ("B4","B16"):
        baseline=read(args.b1_summary) if args.b1_summary else {}
        identity=args.b1_summary.parent/"run-identity.json" if args.b1_summary else None
        require(baseline.get("stage")=="B1" and baseline.get("passed") and baseline.get("throughput_per_min")
                and identity.is_file(),"b1_reference_required","A passed equivalent B1 summary is required")
        reference_identity=read(identity)
        require(reference_identity["plan_sha256"]==file_sha(plan_path)
                and equivalent_b1_runner(args.b1_summary,identity,reference_identity["source_sha256"],
                                         Path(__file__),grant_path,grant)
                and reference_identity["budget_path"]==str(ledger_path)
                and reference_identity["profile_sha256"]==file_sha(profile),
                "b1_reference_mismatch","B1 used a different plan, runner, profile or ledger")
        reference=baseline["throughput_per_min"]
    require(not out.exists(),"capacity_output_exists","Use a new investigation output directory")
    schedule=plan_waves(plan,stage)
    expected=sum(len(names) for _,_,names in schedule)
    with slot(ledger_path.parent,("investigation-stage.lock",),code="investigation_stage_busy"):
        ledger=StartLedger(ledger_path,args.authorized_starts,str(out),stage)
        remaining=ledger.available()
        if remaining<expected:
            out.mkdir(parents=True)
            summary=assess(stage,absent_cases(schedule,"model_start_budget"),[],[],expected=expected,stop="model_start_budget")
            write_json(out/"investigation-summary.json",summary | {"remaining":remaining,"ledger":str(ledger_path)})
            print(f"Stage {stage} requires {expected} starts; only {remaining} remain")
            return 3
        guard=ResourceGuard()
        if stage!="M":
            return investigation_stage(plan_path,plan,stage,profile,out,ledger,guard,reference)

        async def during(planned):
            await asyncio.to_thread(investigation_stage,plan_path,plan,stage,profile,out,ledger,guard,None,planned)

        http_code=asyncio.run(run_http(out,stage,mixed=during,artifact_root=ledger_path.parent,guard=guard))
        summary_file=out/"investigation-summary.json"
        http=read(out/"summary.json")
        if not summary_file.is_file():
            reason=http.get("status") or http.get("guard") or "mix_investigations_not_launched"
            write_json(summary_file,assess(stage,absent_cases(schedule,reason),[],[],expected=expected,stop=reason))
        investigation=read(summary_file)
        shared=next((row["overlap"] for row in investigation["waves"] if row.get("overlap")),None)
        inside=bool(shared and http.get("started_utc") and http.get("ended_utc")
                    and utc(http["started_utc"]).timestamp()<=shared["start_unix_s"]
                    and shared["end_unix_s"]<=utc(http["ended_utc"]).timestamp())
        passed=not http_code and investigation["passed"] and inside
        write_json(out/"mixed-verdict.json",{"passed":passed,"http_passed":not http_code,
                   "investigation_passed":investigation["passed"],"native_overlap_inside_http":inside,
                   "guard":guard.reason})
        return 0 if passed else 3


def command():
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest="command",required=True)
    make=cmds.add_parser("prepare")
    make.add_argument("--bgl",type=Path,required=True)
    for name in ("offline","run","report"):
        sub=cmds.add_parser(name)
        sub.add_argument("--plan",type=Path,required=True)
        if name=="run":
            sub.add_argument("--stage",choices=tuple(LOAD)+tuple(k for k in STAGES if k not in LOAD),required=True)
            sub.add_argument("--dsh-profile",type=Path)
            sub.add_argument("--authorized-starts",type=int)
            sub.add_argument("--budget-ledger",type=Path)
            sub.add_argument("--budget-extension",type=Path)
            sub.add_argument("--b1-summary",type=Path)
        if name=="report":
            sub.add_argument("--runs",type=Path,required=True)
    for sub in cmds.choices.values():
        sub.add_argument("--out",type=Path,required=True)
    return parser.parse_args()


def main():
    args=command()
    if args.command=="prepare":
        expected=args.out/"plan.json"
        plan=verify_plan(expected, require_blind=True) if expected.exists() else prepare(args.bgl,args.out)
        if file_sha(args.bgl)!=plan["bgl"]["sha256"]:
            raise ValueError("Prepared input belongs to a different BGL archive")
        print(json.dumps({"catalogs":plan["catalogs"],"index":plan["index"],"query_plan":plan["query_plan"]},ensure_ascii=False))
        return 0
    plan_path=args.plan.resolve()
    require_blind=args.command=="offline" or (args.command=="run" and args.stage in STAGES)
    plan=verify_plan(plan_path,require_blind=require_blind)
    if args.command=="offline":
        offline(plan_path,plan,args.out)
        return 0
    if args.command=="report":
        args.out.mkdir(parents=True)
        statuses={}
        for stage in (*LOAD,*(k for k in STAGES if k not in LOAD)):
            base=args.runs/stage
            found=[read(p) for p in (base/"summary.json",base/"investigation-summary.json") if p.exists()]
            statuses[stage]=found if found else "not_run"
        b1=statuses["B1"]
        ratios={}
        if isinstance(b1,list) and b1[0].get("throughput_per_min"):
            for label in ("B4","B16"):
                if isinstance(statuses[label],list) and statuses[label][0].get("throughput_per_min"):
                    ratios[label]=statuses[label][0]["throughput_per_min"]/b1[0]["throughput_per_min"]
        write_json(args.out/"summary.json",{"catalogs":plan["catalogs"],"stages":statuses,"throughput_ratios_to_B1":ratios})
        return 0
    stage=args.stage
    if stage in LOAD and stage not in STAGES:
        return asyncio.run(run_http(args.out,stage,artifact_root=plan_path.parent.parent))
    return run_model_stage(args,plan_path,plan)


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (Rejected,ValueError,OSError) as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(3)
