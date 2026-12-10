"""Offline capacity runner checks. No model process or external service is started."""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone
import errno
from functools import partial
import os
from pathlib import Path
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import patch

import check_capacity as runner
from capture_http import capture_bytes
from capacity_http import ResourceGuard, run_http
from capacity_input import SCORER, file_sha, write_json
from replay import Catalog, canonical


def cohort(width, batches, *, valid, correct):
    rows = []
    waves = []
    for start in range(0, 16*batches, width):
        wave = str(start//width+1)
        items = []
        for i in range(start,start+width):
            items.append({"case":f"case-{i}","wave":wave,"state":"delivered" if i<valid else "failed",
                          "valid_delivery":i<valid,"on_time":i<valid,"correct":i<correct,"latency_s":40 if i<valid else None,
                          "D":"D5","session":f"session-{i}",
                          "host_interval":["2026-12-09T00:00:00Z","2026-12-09T00:00:08Z"],
                          "native_turn":{"started_unix_ms":1796774401000,"ended_unix_ms":1796774407000}})
        rows.extend(items)
        waves.append({"wave":wave,"overlap":runner.overlap(items,width)})
    return rows,waves,[{"elapsed_s":120}]*batches


def thresholds():
    for stage,width,batches,valid,correct in (("A4",4,2,31,29),("M",16,1,15,14),("B16",16,2,31,29)):
        expected=16*batches
        def result(v,c):
            return runner.assess(stage,*cohort(width,batches,valid=v,correct=c),expected=expected,reference=1)
        assert result(valid,correct)["passed"]
        assert result(valid-1,correct)["failure"]=="on_time_delivery_below_threshold"
        assert result(valid,correct-1)["failure"]=="correct_below_threshold"
    rows,waves,batches=cohort(16,2,valid=31,correct=29)
    assert rows[-1]["state"]=="failed" and waves[-1]["overlap"]["seconds"]==6
    ordinary=runner.assess("B16",rows,waves,batches,expected=32,reference=1)
    assert ordinary["passed"] and ordinary["p95_s"]==40
    over_time=deepcopy(rows)
    over_time[-1].update(valid_delivery=True,latency_s=123)
    assert runner.assess("B16",over_time,waves,batches,expected=32,reference=1)["passed"]
    assert runner.assess("B16",rows,waves,batches,expected=32,reference=3)["failure"]=="throughput_below_b1_ratio"
    rows[-1]["native_turn"]=None
    waves[-1]["overlap"]=runner.overlap(rows[-16:],16)
    assert runner.assess("B16",rows,waves,batches,expected=32,reference=1)["failure"]=="required_parallel_overlap_not_met"
    assert "missing_or_duplicate_planned_task" in runner.assess("B16",rows[:-1],waves,batches,expected=32,
                                                                  reference=1)["hard_reasons"]
    assert runner.peak_queries([{"query_intervals":[[1,4]]*4},{"query_intervals":[[4,5]]}])==4
    assert runner.peak_queries([{"query_intervals":[[1,4]]*4},{"query_intervals":[[3,5]]}])==5
    return {"thresholds":True,"ordinary_failure_still_overlaps":True,"missing_turn_rejected":True,
            "missing_task_rejected":True,"late_delivery_kept_in_denominator":True,"throughput_gate":True}


def delivery(plan_path, plan, out):
    name=plan["case_ids"][0]
    catalog=Catalog.authorized(plan_path.parent/"A",plan_path.parent/"A-approval.json")
    _,view=catalog.read(name)
    truth=runner.read(plan_path.parent/SCORER)[name]
    when="2026-12-09T00:00:00Z"
    later="2026-12-09T00:00:05Z"
    attempt,session="fixture-attempt","fixture-session"
    native_path=out/"runtime"/attempt/"events.ndjson"
    native_path.parent.mkdir(parents=True)
    evidence=truth["mandatory"]
    usage={"outputTokens":222}
    native_path.write_bytes(b"".join(map(canonical,[
        {"type":"session","sessionId":session},
        {"type":"rt_turn","session_id":session,"phase":"started","time_ms":1796774400000},
        {"type":"rt_query","case_id":name,"snapshot_id":view.identity,"ok":True,"evidence_ids":evidence},
        {"type":"rt_usage","session_id":session,"seq":2,"usage":usage},
        {"type":"rt_turn","session_id":session,"phase":"ended","time_ms":1796774404000},
    ])))
    journal=[{"kind":kind,"attempt":attempt,"time_utc":time,"data":data} for kind,time,data in (
        ("dsh_session_started",when,{"session_id":session}),("dsh_process_exit",later,{}),("receipt_written",later,{}))]
    report,receipt=out/"delivery/report.json",out/"delivery/receipt.json"
    raw={"state":"delivered","attempt_id":attempt,"investigation_id":"x","snapshot_id":view.identity,"alert":view.expected_alert(),
         "journal":journal,"report_file":str(report),"receipt_file":str(receipt),
         "metrics":{"model_usage":{"requests":[{"native_seq":2,"usage":usage}]},"counts":{},"durations":{},
                    "runtime_moments":{},"dsh_cleanup":{}}}
    doc={"evidence_ids":evidence,"case_id":name,"snapshot_id":view.identity,"investigation_id":"x","attempt_id":attempt,
         "runtime":{"session_id":session,"source":"live_dsh"},"verdict":truth["verdict"],
         "recommendation":{"action":truth["action"]}}
    ack={"case_id":name,"snapshot_id":view.identity,"investigation_id":"x","attempt_id":attempt,"report_file":report.name}
    write_json(report,doc)
    write_json(receipt,ack | {"report_sha256":file_sha(report)})
    assert runner.score(raw,truth,when,out,view)["correct"]
    repeated=raw | {"journal":journal+[journal[-1]]}
    assert "duplicate_delivery_or_session" in runner.score(repeated,truth,when,out,view)["hard_reasons"]
    receipt.write_bytes(canonical(ack | {"report_sha256":"0"*64}))
    assert "report_receipt_identity_or_hash" in runner.score(raw,truth,when,out,view)["hard_reasons"]
    for ref in (plan["case_ids"][-1]+"-E01000005",truth["late_id"]):
        report.write_bytes(canonical(doc | {"evidence_ids":[ref]}))
        receipt.write_bytes(canonical(ack | {"report_sha256":file_sha(report)}))
        assert "cross_case_late_or_unreturned_report_reference" in runner.score(raw,truth,when,out,view)["hard_reasons"]
    return {"native_token_correlation":True,"report_receipt_hash":True,"duplicate_receipt":True,
            "cross_case_and_late":True}


def budget(plan_path, plan, out):
    out.mkdir()
    path=out/"investigation-starts.sqlite3"
    a=runner.StartLedger(path,4,"first","A4")
    b=runner.StartLedger(path,4,"second","A4")
    gate=Barrier(2)

    def race(book):
        gate.wait()
        return book.reserve("wave",{f"case-{n}":f"investigation-{n}" for n in range(3)})

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(race,(a,b)))==[False,True]
    assert a.available()==b.available()==1
    options=SimpleNamespace(stage="M",authorized_starts=17,budget_ledger=path,dsh_profile=out/"unused",
                            out=out/"new-run")
    with (patch.object(runner.DshPtcAdapter,"configuration"),
          patch.object(runner,"investigation_stage") as model, patch.object(runner,"run_http") as http,
          patch.object(runner.subprocess,"Popen") as spawn):
        assert runner.run_model_stage(options,plan_path,plan)==3
        for guard in (model,http,spawn):
            guard.assert_not_called()
    summary=runner.read(options.out/"investigation-summary.json")
    assert summary["remaining"]==14 and summary["planned"]==16 and len(summary["cases"])==16
    return {"atomic_reservation":True,"whole_stage_admission":True,"real_model_processes":0}


def artifact_sampling(out):
    inventory=out/"inventory"
    inventory.mkdir(parents=True)
    (inventory/"stable.bin").write_bytes(b"durable")
    (inventory/"transient.tmp").write_bytes(b"temporary")
    scandir=os.scandir

    def disappearing(path):
        with scandir(path) as entries:
            available=list(entries)
        for position,entry in enumerate(available):
            if entry.name=="transient.tmp":
                os.unlink(entry.path)
                available[position]=SimpleNamespace(path=entry.path,stat=partial(os.stat,entry.path))
        return nullcontext(iter(available))

    with patch("capture_http.os.scandir",side_effect=disappearing):
        assert capture_bytes(inventory)==7
    try:
        capture_bytes(inventory/"missing")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("A missing artifact root must fail closed")
    log_dir=out/"monitor"
    log_dir.mkdir()
    guard=ResourceGuard()
    with patch.object(runner,"snapshot",side_effect=PermissionError(errno.EACCES,"fixture denial","restricted")):
        runner.monitor_stage(log_dir,inventory,guard,Event(),{})
    detail=runner.read(log_dir/"resource-failure.json")
    assert guard.reason=="resource_sampling_io" and detail["error"]=="PermissionError"
    assert detail["operation"]=="host_snapshot" and detail["errno"]==errno.EACCES
    return {"disappearing_artifact_handled":True,"absent_root_rejected":True,"real_io_guard_preserves_error":True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True)
    path=args.plan.resolve()
    plan=runner.verify_plan(path,require_blind=True)
    results=thresholds() | delivery(path,plan,out) | budget(path,plan,out/"budget") | artifact_sampling(out)
    guard=ResourceGuard()
    guard.stop("offline_protection_fixture")
    fired=[]

    async def mixed(planned):
        fired.append(planned)

    http_out=out/"guard-http"
    code=asyncio.run(run_http(http_out,"M",diagnostic=(1,1,1,0,0,None),mixed=mixed,guard=guard))
    summary=runner.read(http_out/"summary.json")
    assert code==3 and not fired and summary["guard"]==guard.reason and summary["received"]==0
    assert summary["latency_denominator"]==1 and summary["service_exit_code"]==0
    write_json(out/"summary.json",results | {"passed":True,"fixture_only":True,"shared_http_stop":True,
               "frozen_index_sha256":plan["index"]["sha256"],"scorer_sha256":plan["fixture"]["scorer_sha256"]})
    print("Capacity thresholds, integrity, native overlap, atomic budget and HTTP protection passed.")


if __name__=="__main__":
    main()
