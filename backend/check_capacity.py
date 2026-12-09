"""Prepare, exercise and review CARD-007 without mixing offline and live results."""
import argparse
import asyncio
from contextlib import ExitStack
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import subprocess
import sys
from threading import Event, Thread
from time import perf_counter

from capacity_http import LOAD, run_http, snapshot, start_resources
from capacity_input import BG_SERVICE, CASE_PATTERN, CROSSWALK, SCORER, SEED, file_sha, fixture_seal, prepare, write_json
from capacity_offline import offline
from engine import enqueue
from indexed_logs import BLIND_REVISION
from replay import Catalog, Rejected, digest, require, utc, stamp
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


def ledger(path, requested, cap, stage, wave):
    with sqlite3.connect(path,timeout=15,isolation_level=None) as db:
        db.execute("CREATE TABLE IF NOT EXISTS starts (stage TEXT, wave TEXT, case_id TEXT, reserved_utc TEXT)")
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT count(*) FROM starts").fetchone()[0]
        if old+len(requested)>cap:
            db.rollback()
            return False
        db.executemany("INSERT INTO starts VALUES (?,?,?,?)", [(stage,wave,case,stamp()) for case in requested])
        db.commit()
        return True


def score(raw, truth, planned):
    evidence={"state":raw.get("state"),"attempt":raw.get("attempt_id"),"investigation":raw.get("investigation_id"),
              "snapshot":raw.get("snapshot_id"),"error":raw.get("error_code") or raw.get("code")}
    if raw.get("state")!="delivered":
        return evidence
    report, receipt=map(Path,(raw["report_file"],raw["receipt_file"]))
    doc, ack=read(report),read(receipt)
    moments=raw["metrics"]["runtime_moments"]
    finished=moments["receipt_written"]["time_utc"]
    latency=(utc(finished)-utc(planned)).total_seconds()
    references=doc.get("evidence_ids",[])
    correct=doc["verdict"]==truth["verdict"] and doc["recommendation"]["action"]==truth["action"]
    correct=correct and set(truth["mandatory"])<=set(references)
    integrity=(ack["investigation_id"]==raw["investigation_id"]==doc["investigation_id"] and
               ack["attempt_id"]==raw["attempt_id"]==doc["attempt_id"] and
               ack["snapshot_id"]==raw["snapshot_id"]==doc["snapshot_id"] and
               ack["report_sha256"]==file_sha(report) and len(references)==len(set(references)) and
               all(ref.startswith(truth["case"]+"-E") and ref!=truth["late_id"] for ref in references))
    runtime=doc["runtime"]
    correct=correct and integrity and latency<=120
    healthy_error=truth["SEV"]=="no_observed_impact" and (doc["verdict"]=="related" or doc["recommendation"]["action"] in ("pause","rollback"))
    starts=[e["time_utc"] for e in raw["journal"] if e["kind"]=="dsh_session_started" and e["attempt"]==raw["attempt_id"]]
    exits=[e["time_utc"] for e in raw["journal"] if e["kind"]=="dsh_process_exit" and e["attempt"]==raw["attempt_id"]]
    evidence.update({key:truth[key] for key in ("D","SEV","DR_recommended")})
    evidence.update(latency_s=latency,integrity=integrity,on_time=integrity and latency<=120,correct=correct,
                    healthy_error=healthy_error,session=runtime.get("session_id"),native_turn=raw["metrics"].get("dsh_turn"),
                    host_interval=[starts[0],exits[0]] if len(starts)==len(exits)==1 else None,
                    report_sha256=file_sha(report),receipt_sha256=file_sha(receipt),report=str(report),receipt=str(receipt),
                    references=references,counts=raw["metrics"]["counts"],usage=raw["metrics"].get("model_usage"))
    return evidence


def overlap(items, width):
    sessions=[row.get("session") for row in items]
    if len(items)!=width or not all(sessions) or len(set(sessions))!=width:
        return None
    host=[row.get("host_interval") for row in items]
    native=[row["native_turn"] for row in items]
    if not all(host) or not all(row and "started_unix_ms" in row and "ended_unix_ms" in row for row in native):
        return None
    shared=(min(utc(row[1]) for row in host)-max(utc(row[0]) for row in host)).total_seconds()
    turns=(min(row["ended_unix_ms"] for row in native)-max(row["started_unix_ms"] for row in native))/1000
    return max(0,min(shared,turns))


def investigation_stage(plan_path,plan,stage,profile,out,authorized,mixed_at=None):
    kind,width,repeat=STAGES[stage]
    root=plan_path.parent
    authorization=min(plan["model_cap"],authorized)
    out.mkdir(parents=True,exist_ok=(stage=="M"))
    if stage!="M" and not asyncio.run(start_resources(out,kind=="B",root.parent)):
        write_json(out/"summary.json",{"stage":stage,"state":"prestart_resource_block","planned":1 if stage=="smoke" else 16*repeat})
        return 3
    catalog=Catalog.authorized(root/kind,root/f"{kind}-approval.json")
    truth=scoring_file(root,SCORER,plan["fixture"]["scorer_sha256"])
    order=list(plan["case_ids"])
    random.Random(plan["seed"]).shuffle(order)
    if stage=="smoke":
        order=order[:1]
    guard=Event()
    done=Event()
    failure=[]
    observations=out/"resources-investigation.jsonl"

    def monitor():
        low=None
        try:
            with observations.open("xb") as log:
                while not done.is_set():
                    sample=snapshot(out,None,root.parent)
                    log.write(json.dumps(sample).encode()+b"\n")
                    log.flush()
                    now=perf_counter()
                    low=(low if low is not None else now) if sample["memory_available_bytes"]<2*1024**3 else None
                    if sample["disk_free_bytes"]<20*1024**3 or sample["output_bytes"]>=24*1024**3 or low is not None and now-low>=10:
                        failure.append("resource_protection")
                        guard.set()
                        return
                    done.wait(1)
        except OSError:
            failure.append("resource_sampling_io")
            guard.set()

    watcher=Thread(target=monitor)
    watcher.start()
    result=[]
    waves=[]
    batches=[]
    try:
        for batch in range(repeat):
            workspace=out/f"q{batch+1}"
            workspace.mkdir()
            write_json(workspace/"queue-limits.json",{"workers":width})
            store=Store(workspace)
            store.db.execute("PRAGMA journal_mode=WAL")
            started=perf_counter()
            try:
                for number in range(0,len(order),width):
                    names=order[number:number+width]
                    planned=mixed_at if stage=="M" else stamp()
                    wave=f"{batch+1}-{number//width+1}"
                    if guard.is_set() or failure:
                        result.extend({"case":case,"wave":wave,"planned":planned,"state":"not_issued","reason":failure[0]} for case in names)
                        continue
                    if not ledger(root.parent/"investigation-starts.sqlite3",names,authorization,stage,wave):
                        failure.append("model_start_budget")
                        result.extend({"case":case,"wave":wave,"planned":planned,"state":"not_issued","reason":failure[0]} for case in names)
                        continue
                    tasks=[]
                    for case in names:
                        _,view=catalog.read(case)
                        accepted=enqueue(store,catalog,view.expected_alert())
                        tasks.append((case,accepted["investigation_id"]))
                    items=[]
                    with ExitStack() as streams:
                        children=[]
                        for case,identifier in tasks:
                            stdout=out/f"{wave}-{case}.worker.json"
                            stderr=out/f"{wave}-{case}.worker.stderr"
                            command=[sys.executable,"-B",str(CLI),"work","--workspace",str(workspace),
                                     "--id",identifier,"--dsh-profile",str(profile)]
                            proc=subprocess.Popen(command,stdout=streams.enter_context(stdout.open("xb")),
                                                  stderr=streams.enter_context(stderr.open("xb")),env={**os.environ,"PYTHONUTF8":"1"})
                            children.append((case,identifier,stdout,proc,stamp()))
                        for case,identifier,stdout,proc,launched in children:
                            try:
                                rc=proc.wait(140)
                            except subprocess.TimeoutExpired:
                                proc.terminate()
                                rc=proc.wait(5)
                            try:
                                raw=read(stdout)
                            except (ValueError,OSError):
                                raw={"state":"invalid_worker_output"}
                            detail=score(raw,truth[case],planned)
                            items.append({"case":case,"wave":wave,"planned":planned,"worker_start_utc":launched,
                                          "worker_exit":rc,**detail})
                    span=overlap(items,width)
                    waves.append({"wave":wave,"scheduled":len(names),"observed_overlap_s":span})
                    result.extend(items)
                    write_json(out/f"{wave}-results.json",items)
                    if any(r["state"]!="delivered" or not r.get("integrity") for r in items):
                        failure.append("investigation_delivery_or_integrity")
                    elif width>1 and (span is None or span<1):
                        failure.append("required_parallel_overlap_not_met")
            finally:
                store.close()
            batches.append({"batch":batch+1,"elapsed_s":perf_counter()-started})
    finally:
        done.set()
        watcher.join()
    total=len(order)*repeat
    on_time=sum(row.get("on_time",False) for row in result)
    correct=sum(row.get("correct",False) for row in result)
    d5=sum(row.get("D")=="D5" and row.get("correct",False) for row in result)
    healthy_fail=sum(row.get("healthy_error",False) for row in result)
    elapsed=sum(row["elapsed_s"] for row in batches)
    ordered=sorted(row.get("latency_s",float("inf")) if row.get("integrity") else float("inf") for row in result)
    quantile=ordered[(95*len(ordered)+99)//100-1] if ordered else float("inf")
    min_valid,min_correct=(1,1) if stage=="smoke" else (15,14) if stage=="M" else (31,29)
    passed=not failure and on_time>=min_valid and correct>=min_correct and not healthy_fail and (stage!="B16" or d5>=6)
    summary={"stage":stage,"planned":total,"valid_on_time":on_time,"correct_on_time":correct,"d5_correct":d5,
             "healthy_error":healthy_fail,"p95_s":quantile if quantile!=float("inf") else None,
             "p95_infinite":quantile==float("inf"),"throughput_per_min":60*correct/elapsed if elapsed else 0,
             "waves":waves,"batches":batches,"passed":passed,"failure":failure[0] if failure else None,"cases":result}
    write_json(out/"investigation-summary.json",summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ("cases","waves")},ensure_ascii=False))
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
    if stage in STAGES and (not args.dsh_profile or not args.authorized_starts or not 1<=args.authorized_starts<=177):
        raise ValueError("A DSH profile and explicit permitted model start count from 1 to 177 are required")
    if stage=="M":
        result=[]
        async def during(now):
            result.append(await asyncio.to_thread(investigation_stage,plan_path,plan,stage,args.dsh_profile.resolve(),
                                                  args.out.resolve(),args.authorized_starts,now))
        code=asyncio.run(run_http(args.out,stage,mixed=during,artifact_root=plan_path.parent.parent))
        return code or (result[0] if result else 3)
    if stage in LOAD:
        return asyncio.run(run_http(args.out,stage,artifact_root=plan_path.parent.parent))
    return investigation_stage(plan_path,plan,stage,args.dsh_profile.resolve(),args.out.resolve(),args.authorized_starts)


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (Rejected,ValueError,OSError) as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(3)
