"""Offline tests of the actual queue, cross-process query slots and indexed bounds."""
from collections import Counter
from contextlib import ExitStack
from datetime import timedelta
import json
import multiprocessing as mp
from time import monotonic, sleep

from capacity_input import ALERT_SUMMARY, BG_SERVICE, CASE_PROMPT, CROSSWALK, SCORER, log_ref, write_json, z
from dsh import prompt_for
from engine import enqueue, status, work
from indexed_logs import micros, validate_control_record
from queries import QueryBroker
from replay import Catalog, Rejected, canonical, decode, digest, utc
from store import Store

PRIVATE_FIELDS = {"source_scenario","verdict","action","mandatory","d","sev","dr_recommended","dr_actual",
                  "classification","review_note","chains","abstain_if","late_id","scorer_sha256","crosswalk_sha256"}
PRIVATE_VALUES = {"healthy","release","downstream","dual","related","unrelated","rollback","investigate",
                  "no_change","pause","d2","d3","d5","sev2","dr0","dr1"}
DIAGNOSES = ("baseline had a healthy checkout","candidate release introduced", "missing tax-client trust root", "post-deploy checkout is healthy",
             "identical timeouts affect", "candidate trust-root regression", "independent payments degradation",
             "post-cutoff diagnostic confirmation", "scorer-only.json", "evidence-crosswalk.json")


def assert_blind(value):
    if isinstance(value, dict):
        assert not PRIVATE_FIELDS.intersection(key.lower() for key in value), sorted(value)
        for child in value.values():
            assert_blind(child)
    elif isinstance(value, list):
        for child in value:
            assert_blind(child)
    elif isinstance(value, str):
        text=value.strip().lower()
        assert text not in PRIVATE_VALUES and not any(answer in text for answer in DIAGNOSES), value


def insist(rejection, operation):
    try:
        operation()
    except Rejected as error:
        assert error.code == rejection, error
    else:
        raise AssertionError(f"Expected {rejection}")


class FixtureAdapter:
    kind = "capacity_offline_fixture"

    def __init__(self, sample, notify=None, release=None):
        self.sample=sample
        self.notify=notify
        self.release=release

    def investigate(self, view, directory, broker):
        program="capacity-offline"
        broker.start_program(program)
        if self.notify is not None:
            actual=broker.read

            def blocked(*args):
                self.notify.put(("enter",broker.task["id"]))
                deadline = monotonic() + 8
                while not self.release.exists():
                    assert monotonic() < deadline, "Fixture gate was not released"
                    sleep(.01)
                return actual(*args)

            broker.read=blocked
            self.notify.put(("queued",broker.task["id"]))
        answer=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id=program,
                           tool="find_logs",args={"service":view.case["incident_service"],
                                                 "start_time":z(view.start),"end_time":z(view.cutoff),"limit":20})
        assert answer["ok"],answer
        assert set(self.sample["evidence_ids"]) <= {row["evidence_id"] for row in answer["records"]}
        return self.sample, {"answer_format":"compact_v1","source":"offline_fixture","fixture_only":True}


def child(root, identifier, sample, reports, release):
    s=Store(root)
    try:
        result=work(s,FixtureAdapter(sample,reports,release),identifier,tool_timeout_ms=8_000,total_timeout_ms=20_000)
        assert result["state"]=="delivered"
    finally:
        s.close()


def collect_until(queue, received, test, seconds=12):
    end=monotonic()+seconds
    while not test(received):
        received.append(queue.get(timeout=max(.05,end-monotonic())))


def verify_reads(queue, task, view, other_case):
    qb=QueryBroker(queue,queue.task(task),view)
    qb.start_program("indexed-scope")

    def call(tool, **args):
        return qb.call(case_id=view.case_id,snapshot_id=view.identity,program_id="indexed-scope",tool=tool,args=args)

    def read(service,a,b):
        return call("find_logs",service=service,start_time=z(a),end_time=z(b),limit=20)

    for code in (1,50_000,99_990,999_990):
        correct=call("get_evidence",evidence_id=f"{view.case_id}-E{code:08d}")
        assert correct["ok"],correct
    assert call("get_evidence",evidence_id=log_ref(view.case_id,1_000_011))["code"]=="evidence_unavailable"
    assert call("get_evidence",evidence_id=log_ref(other_case,1_000_005))["code"]=="scope_forbidden"
    assert qb.call(case_id=view.case_id,snapshot_id="0"*64,program_id="indexed-scope",
                   tool="get_evidence",args={"evidence_id":log_ref(view.case_id,1_000_005)})["code"]=="scope_forbidden"
    assert read(view.case["incident_service"],view.start,view.cutoff+timedelta(seconds=1))["code"]=="window_forbidden"
    empty=read(view.case["incident_service"],view.start+timedelta(seconds=1),view.start+timedelta(seconds=2))
    assert empty["ok"] and not empty["records"]
    visible=read(view.case["incident_service"],view.start,view.cutoff)
    assert visible["ok"] and log_ref(view.case_id,1_000_005) in {r["evidence_id"] for r in visible["records"]}
    assert call("get_evidence",evidence_id=log_ref(view.case_id,1_000_005))["ok"]
    assert call("get_evidence",evidence_id=log_ref(view.case_id,1_000_005))["code"]=="budget_exhausted"
    metrics=[e["data"] for e in queue.history(task) if e["kind"]=="query_finished"]
    assert 0 in {m["rows_read"] for m in metrics} and max(m["rows_read"] for m in metrics)<=11
    return metrics


def return_sample(truth):
    return {"verdict":truth["verdict"],"action":truth["action"],"evidence_ids":truth["mandatory"],"missing":[]}


def assess_observations(view, records, aggregates):
    artifacts = (view.deploy["previous_artifact_id"],view.deploy["artifact_id"])
    by_probe = {(row["operation"],row["artifact_id"]):row for row in records}
    tax = [by_probe["tax-http",artifact] for artifact in artifacts]
    edge = [by_probe["checkout-http",artifact] for artifact in artifacts]
    payments = [by_probe["payments-http",artifact] for artifact in artifacts]
    assert all(t["peer"]=="tax-gateway" and t["trace_group_id"]==e["trace_group_id"] for t,e in zip(tax,edge,strict=True))
    assert abs((utc(tax[0]["event_time"])-utc(tax[1]["event_time"])).total_seconds())<=20
    assert all(row["peer"]=="payments-gateway" for row in payments)
    assert {row["trace_group_id"] for row in tax}.isdisjoint(row["trace_group_id"] for row in payments)
    assert set(by_probe)=={(op,artifact) for op in ("release-probe","checkout-http","tax-http","payments-http","checkout-health")
                           for artifact in artifacts}
    tax_signature=tuple(row["error_code"] for row in tax)
    edge_status=tuple(row["status_code"] for row in edge)
    errors=tuple(aggregate["aggregate"]["errors"] for aggregate in aggregates)
    pressurized=all(row["status_code"]==503 and row["queue_ms"]>=200 for row in payments)
    chains={"tax":[row["evidence_id"] for row in tax]}
    if tax_signature==(None,None) and edge_status==(200,200) and errors==(0,0) and not pressurized:
        return ("healthy","unrelated","no_change",chains)
    if tax_signature==("ETIMEDOUT","ETIMEDOUT") and edge_status==(504,504) and errors[0]==errors[1]>0 and not pressurized:
        assert all(row["phase"]=="read" for row in tax)
        return ("downstream","unrelated","investigate",chains)
    assert tax_signature==(None,"CERTIFICATE_VERIFY_FAILED") and tax[0]["status_code"]==200
    assert tax[1]["phase"]=="tls_handshake" and errors[1]>errors[0] and edge_status[1]==502
    if pressurized:
        assert errors[0]>0 and edge_status[0]==503
        chains["payments"]=[row["evidence_id"] for row in payments]
        return ("dual","related","rollback",chains)
    assert errors[0]==0 and edge_status[0]==200
    return ("release","related","rollback",chains)


def verify_blind_views(source, plan, out):
    truth=json.loads((source/SCORER).read_bytes())
    crosswalk=json.loads((source/CROSSWALK).read_bytes())
    coverage=[]
    prompt_template=None
    bands=None
    assert Counter(case["classification"] for case in truth.values()) == Counter(
        {"healthy":4,"release":4,"downstream":4,"dual":4})
    with ExitStack() as sessions:
        for kind,expected_rows,minimum_mib in (("A",100_000,25),("B",1_000_000,250)):
            workspace=out/"broker-views"/kind
            workspace.mkdir(parents=True)
            store=Store(workspace)
            sessions.callback(store.close)
            catalog=Catalog.authorized(source/kind,source/f"{kind}-approval.json")
            for case in plan["case_ids"]:
                files,view=catalog.read(case)
                for file,body in files.items():
                    assert_blind(file)
                    for raw in body.splitlines():
                        assert_blind(decode(raw))
                assert_blind([case,str(catalog.root/"corpus"/"agent"/case)])
                assert view.case["prompt"]==CASE_PROMPT and view.alert["summary"]==ALERT_SUMMARY
                assert_blind(view.expected_alert())
                prompt=prompt_for(view)
                prefix, separator, prompt_input=prompt.partition("Input: ")
                assert separator
                if prompt_template is None:
                    prompt_template=prefix
                assert prefix==prompt_template
                assert_blind(json.loads(prompt_input))

                label=truth[case]
                required=set(label["mandatory"])
                link=crosswalk[case]
                assert label["case"]==case and link["new_case"]==case and label["late_id"] not in required
                assert required | {label["late_id"]} == {ref for refs in link["replacements"].values() for ref in refs}
                assert set(label["chains"]) == ({"tax","payments"} if label["D"]=="D5" else {"tax"})

                case_data=[]
                with view.index.connect() as db:
                    if bands is None:
                        bands={b:(n,size,first,last,available) for b,n,size,first,last,available in db.execute(
                            "SELECT band,count(*),sum(length(payload)),min(event),max(event),max(available) "
                            "FROM events WHERE scope='' GROUP BY band")}
                    for event,sequence,available,raw,source_hash in db.execute(
                            "SELECT event,seq,available,payload,sourcehash FROM events WHERE scope=? ORDER BY event,seq",(case,)):
                        row=view.index.project((event,sequence,available,raw))
                        validate_control_record(row)
                        assert_blind(row)
                        declared=row["fixture_sha256"]
                        assert declared==source_hash==digest(canonical({key:value for key,value in decode(raw).items()
                                                                      if key!="fixture_sha256"}))
                        assert (event,available)==(micros(utc(row["event_time"])),micros(utc(row["available_at"])))
                        assert row["service"]==view.case["incident_service"]
                        case_data.append(row)
                assert sum(n for n,_,_,_,_ in bands.values())==999_990
                allowed=[bands[b] for b in view.index.description["bands"]]
                assert all(micros(view.start)<=first<=last<=available<=micros(view.cutoff)
                           for _,_,first,last,available in allowed)
                visible=[row for row in case_data if view.start<=utc(row["event_time"])<=utc(row["available_at"])<=view.cutoff]
                assert len(case_data)==11 and len(visible)==10
                assert {row["evidence_id"] for row in case_data if row not in visible}=={label["late_id"]}
                total_rows=sum(n for n,_,_,_,_ in allowed)+len(visible)
                id_overhead=len(b',"evidence_id":'+canonical(log_ref(case,0)).rstrip(b"\n"))
                size=sum(size+n*id_overhead for n,size,_,_,_ in allowed)+sum(len(canonical(row)) for row in visible)
                assert total_rows==expected_rows==view.index.description["records"]
                assert size>=minimum_mib*1024**2 and size==view.index.description["normalized_bytes"]

                submitted=enqueue(store,catalog,view.expected_alert())
                task=store.task(submitted["investigation_id"])
                assert task["snapshot"]==view.identity
                broker=QueryBroker(store,task,view)
                broker.start_program("blind-fixture-check")

                def call(tool,**args):
                    reply=broker.call(case_id=case,snapshot_id=view.identity,program_id="blind-fixture-check",
                                      tool=tool,args=args)
                    assert_blind(reply)
                    return reply

                bounds={"start_time":z(view.start),"end_time":z(view.cutoff)}
                logs=call("find_logs",service=view.case["incident_service"],limit=20,**bounds)
                assert logs["ok"] and logs["records"]==visible
                single=[call("get_evidence",evidence_id=ref) for ref in label["mandatory"]]
                assert all(item["ok"] and len(item["records"])==1 for item in single)
                assert required=={item["records"][0]["evidence_id"] for item in single}
                aggregate=[call("artifact_aggregate",artifact_id=artifact,**bounds)
                           for artifact in (view.deploy["previous_artifact_id"],view.deploy["artifact_id"])]
                for item,artifact in zip(aggregate,(view.deploy["previous_artifact_id"],view.deploy["artifact_id"]),strict=True):
                    assert item["ok"] and len(item["records"])==1 and item["records"][0]["artifact_id"]==artifact
                    assert item["aggregate"]=={key:sum(row[key] for row in item["records"]) for key in ("requests","errors")}
                hidden=call("get_evidence",evidence_id=label["late_id"])
                assert hidden["code"]=="evidence_unavailable"
                order=[row["evidence_id"] for row in visible]
                tenth=(view.cutoff-view.start)/10
                assert any(ref in order[1:-1] and view.start+tenth<=utc(view.items[ref]["event_time"])<=view.cutoff-tenth
                           and utc(view.items[ref]["event_time"])<view.cutoff-timedelta(seconds=20)
                           for ref in required)
                classification,verdict,action,chains=assess_observations(view,logs["records"],aggregate)
                assert (classification,verdict,action,chains)==(label["classification"],label["verdict"],label["action"],label["chains"])
                proof={"kind":kind,"case":case,"snapshot":view.identity,"records":total_rows,"normalized_bytes":size,
                       "files":view.hashes,"control_visible":len(visible),"control_late":len(case_data)-len(visible),
                       "required_reads":len(single),"model_read_budget_used":broker.issued,"fixture_only":True}
                write_json(out/"responses"/kind/f"{case}.json",proof | {
                    "find_logs":logs,"get_evidence":single,"artifact_aggregate":aggregate,"late_query":hidden,
                    "prompt":prompt,"approved_metadata":view.case,"alert":dict(view.alert),
                })
                coverage.append(proof)
    write_json(out/"blind-views.json",{"passed":True,"views":coverage,"hits":0,"fixture_only":True,
                                       "revision":plan["fixture"],"index_seal":plan["index"]["seal"]})


def offline(plan_path,plan,out):
    root=plan_path.parent
    out.mkdir(parents=True)
    verify_blind_views(root,plan,out)
    truth=json.loads((root/SCORER).read_bytes())
    workspace=out/"queue"
    workspace.mkdir()
    write_json(workspace/"queue-limits.json",{"workers":8})
    s=Store(workspace)
    s.db.execute("PRAGMA journal_mode=WAL")
    catalog=Catalog.authorized(root/"B",root/"B-approval.json")
    try:
        ids=[]
        samples={}
        for case in plan["case_ids"][:5]:
            _,v=catalog.read(case)
            alert=v.expected_alert()
            submitted=enqueue(s,catalog,alert)
            ids.append(submitted["investigation_id"])
            samples[ids[-1]]=return_sample(truth[case])
            same=enqueue(s,catalog,alert)
            assert same["status"]=="duplicate" and same["investigation_id"]==ids[-1]
            conflicting=enqueue(s,catalog,alert | {"deployment_id":"changed"})
            assert conflicting["status"]=="conflict"
        ctx=mp.get_context("spawn")
        releases=out / "release-fixture-gate"
        signals=ctx.Queue()
        processes={i:ctx.Process(target=child,args=(workspace,i,samples[i],signals,releases)) for i in ids}
        received=[]
        try:
            for p in processes.values():
                p.start()
            collect_until(signals,received,lambda rows:sum(a=="queued" for a,_ in rows)==5 and sum(a=="enter" for a,_ in rows)==4)
            first={i for kind,i in received if kind=="enter"}
            assert len(first)==4 and len(set(ids)-first)==1
            victim=sorted(first)[0]
            old=s.task(victim)
            insist("task_busy",lambda:work(s,FixtureAdapter(samples[victim]),victim))
            assert s.task(victim)["attempt"]==old["attempt"]
            processes[victim].terminate()
            processes[victim].join(5)
            assert not processes[victim].is_alive()
            collect_until(signals,received,lambda rows:sum(a=="enter" for a,_ in rows)==5)
            assert received[-1][1]==next(iter(set(ids)-first))
            releases.touch()
            for i,p in processes.items():
                p.join(6)
                assert not p.is_alive() and (i==victim or p.exitcode==0)
            survivor=work(s,FixtureAdapter(samples[victim]),victim)
            assert survivor["state"]=="delivered" and survivor["attempt_id"]!=old["attempt"]
            insist("unexpected_task_state",lambda:s.report_ready(old,{}))
            assert s.task(victim)["state"]=="delivered"
            for i in ids:
                assert status(s,i)["state"]=="delivered"
                assert sum(x["kind"]=="receipt_written" for x in s.history(i))==1
        finally:
            releases.touch()
            for p in processes.values():
                if p.pid is not None and p.is_alive():
                    p.terminate()
                    p.join(5)
            signals.close()
        _,v=catalog.read(plan["case_ids"][0])
        metrics=verify_reads(s,ids[0],v,plan["case_ids"][-1])
        proof={"passed":True,"race":"task_busy while owner held live lease","queued_workers":5,"simultaneous_query_slots":4,
               "waiting_worker_entered_after_termination":received[-1][1],"terminated_task":victim,
               "old_attempt":old["attempt"],"new_attempt":survivor["attempt_id"],"delivered":ids,
               "query_metrics":metrics,"plan":str(plan_path),"fixture_only":True,"blind_case_views":32,"public_answer_hits":0}
        write_json(out/"summary.json",proof)
        print("Indexed scope/empty window, five workers/four reads, crash recovery, stale rejection and single delivery passed.")
        return proof
    finally:
        s.close()
