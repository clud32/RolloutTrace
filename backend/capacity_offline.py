"""Offline tests of the actual queue, cross-process query slots and indexed bounds."""
from datetime import timedelta
import multiprocessing as mp
from time import monotonic, sleep

from capacity_input import write_json, z
from engine import enqueue, status, work
from queries import QueryBroker
from replay import Catalog, Rejected
from store import Store


def insist(rejection, operation):
    try:
        operation()
    except Rejected as error:
        assert error.code == rejection, error
    else:
        raise AssertionError(f"Expected {rejection}")


class FixtureAdapter:
    kind = "capacity_offline_fixture"

    def __init__(self, notify=None, release=None):
        self.notify=notify
        self.release=release

    def investigate(self, view, directory, broker):
        program="capacity-offline"
        row_id=view.case_id+"-E01000005"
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
                           tool="get_evidence",args={"evidence_id":row_id})
        assert answer["ok"],answer
        verdict={"healthy":"unrelated","release":"related","downstream":"unrelated","dual":"related"}
        action={"healthy":"no_change","release":"rollback","downstream":"investigate","dual":"rollback"}
        kind=answer["records"][0]["source_scenario"]
        return {"verdict":verdict[kind],"action":action[kind],"evidence_ids":[row_id],"missing":[]}, {
            "answer_format":"compact_v1","source":"offline_fixture"}


def child(root, identifier, reports, release):
    s=Store(root)
    try:
        result=work(s,FixtureAdapter(reports,release),identifier,tool_timeout_ms=8_000,total_timeout_ms=20_000)
        assert result["state"]=="delivered"
    finally:
        s.close()


def collect_until(queue, received, test, seconds=12):
    end=monotonic()+seconds
    while not test(received):
        received.append(queue.get(timeout=max(.05,end-monotonic())))


def verify_reads(queue, task, view):
    qb=QueryBroker(queue,queue.task(task),view)
    qb.start_program("indexed-scope")

    def call(tool, **args):
        return qb.call(case_id=view.case_id,snapshot_id=view.identity,program_id="indexed-scope",tool=tool,args=args)

    def read(service,a,b):
        return call("find_logs",service=service,start_time=z(a),end_time=z(b),limit=20)

    for code in (1,50_000,99_990,999_990):
        correct=call("get_evidence",evidence_id=f"{view.case_id}-E{code:08d}")
        assert correct["ok"],correct
    assert call("get_evidence",evidence_id=f"{view.case_id}-E01000011")["code"]=="evidence_unavailable"
    assert call("get_evidence",evidence_id="RTCAP-16-E01000005")["code"]=="scope_forbidden"
    empty=read(view.case["incident_service"],view.start+timedelta(seconds=1),view.start+timedelta(seconds=2))
    assert empty["ok"] and not empty["records"]
    visible=read(view.case["incident_service"],view.start,view.cutoff)
    assert visible["ok"] and f"{view.case_id}-E01000005" in {r["evidence_id"] for r in visible["records"]}
    metrics=[e["data"] for e in queue.history(task) if e["kind"]=="query_finished"]
    assert 0 in {m["rows_read"] for m in metrics} and max(m["rows_read"] for m in metrics)<=11
    return metrics


def offline(plan_path,out):
    root=plan_path.parent
    out.mkdir(parents=True)
    workspace=out/"queue"
    workspace.mkdir()
    write_json(workspace/"queue-limits.json",{"workers":8})
    s=Store(workspace)
    s.db.execute("PRAGMA journal_mode=WAL")
    catalog=Catalog.authorized(root/"B",root/"B-approval.json")
    try:
        ids=[]
        for n in range(1,6):
            _,v=catalog.read(f"RTCAP-{n:02d}")
            alert=v.expected_alert()
            submitted=enqueue(s,catalog,alert)
            ids.append(submitted["investigation_id"])
            same=enqueue(s,catalog,alert)
            assert same["status"]=="duplicate" and same["investigation_id"]==ids[-1]
            conflicting=enqueue(s,catalog,alert | {"deployment_id":"changed"})
            assert conflicting["status"]=="conflict"
        ctx=mp.get_context("spawn")
        releases=out / "release-fixture-gate"
        signals=ctx.Queue()
        processes={i:ctx.Process(target=child,args=(workspace,i,signals,releases)) for i in ids}
        received=[]
        try:
            for p in processes.values():
                p.start()
            collect_until(signals,received,lambda rows:sum(a=="queued" for a,_ in rows)==5 and sum(a=="enter" for a,_ in rows)==4)
            first={i for kind,i in received if kind=="enter"}
            assert len(first)==4 and len(set(ids)-first)==1
            victim=sorted(first)[0]
            old=s.task(victim)
            insist("task_busy",lambda:work(s,FixtureAdapter(),victim))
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
            survivor=work(s,FixtureAdapter(),victim)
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
        _,v=catalog.read("RTCAP-01")
        metrics=verify_reads(s,ids[0],v)
        proof={"passed":True,"race":"task_busy while owner held live lease","queued_workers":5,"simultaneous_query_slots":4,
               "waiting_worker_entered_after_termination":received[-1][1],"terminated_task":victim,
               "old_attempt":old["attempt"],"new_attempt":survivor["attempt_id"],"delivered":ids,
               "query_metrics":metrics,"plan":str(plan_path),"fixture_only":True}
        write_json(out/"summary.json",proof)
        print("Indexed scope/empty window, five workers/four reads, crash recovery, stale rejection and single delivery passed.")
        return proof
    finally:
        s.close()
