"""Exercise indexed-model final handling through a persistent offline investigation."""
import argparse
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path

from capacity_input import write_json
from check_capacity import verify_plan
from dsh import HeadlessSession, prompt_for
from engine import enqueue, status, work
from replay import Catalog, canonical, digest
from store import Store


class AnswerFixture:
    kind = "offline_capacity_answer_fixture"

    def __init__(self, scenario):
        self.scenario = scenario

    def investigate(self, view, directory, broker):
        broker.start_program("offline-model-final")
        bounds={"start_time":view.case["observation_start"],"end_time":view.case["snapshot_frozen_at"]}
        metric=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id="offline-model-final",
                           tool="artifact_aggregate",args=bounds|{"artifact_id":view.deploy["artifact_id"]})
        logs=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id="offline-model-final",
                         tool="find_logs",args=bounds|{"service":view.case["incident_service"],"limit":10})
        self.records=logs["records"]
        refs=[metric["records"][0]["evidence_id"]]
        answer={"verdict":"unrelated","action":"investigate","missing":[],"evidence_ids":refs}
        if self.scenario=="cross_case_ref":
            answer["evidence_ids"]=["ELSEWHERE-01-E0001"]
        if self.scenario=="unread_ref":
            answer["evidence_ids"]=[view.case_id+"-E01000011"]
        if self.scenario=="scope_mismatch":
            answer["case_id"]="ELSEWHERE-01"
        if self.scenario=="unsupported_key":
            answer["notes"]="extra"
        if self.scenario=="missing_reason":
            answer.update(verdict="insufficient_evidence")
            del answer["missing"]
        if self.scenario=="recover_format":
            answer["case_id"]=view.case_id
            answer["reason"]="Same symptom across both observed versions."
            del answer["missing"]
        text=canonical(answer).decode().strip()
        if self.scenario=="recover_format":
            text="{metrics: paired observations}\n\n"+text
        if self.scenario=="multiple_objects":
            text='{"verdict":"related"}\n\n'+text
        if self.scenario=="duplicate_key":
            text=text[:-1]+',"action":"rollback"}'
        transcript=BytesIO()
        session=HeadlessSession(view,broker,None,transcript)
        session.session="offline-answer-fixture"
        session.native_end="completed"
        session.input_idle=True
        session.completed_programs.add("offline-model-final")
        session.accept_final({"reason":{"kind":"completed"},"text":text},broker.store.time())
        answer,runtime=session.final
        self.transcript=[json.loads(line) for line in transcript.getvalue().splitlines()]
        return answer, runtime | {"source":"offline_fixture"}


def checks(plan_path, out):
    plan=verify_plan(plan_path,require_blind=True)
    root=plan_path.parent
    approved=Catalog.authorized(root/"A",root/"A-approval.json")
    _,view=approved.read(plan["case_ids"][0])
    prompt=prompt_for(view)
    assert all(text in prompt for text in ("previous artifact","shared dependency","BOTH versions","Always include missing"))
    expected={"recover_format":None,"normal":None,"scope_mismatch":"report_scope_mismatch",
              "cross_case_ref":"invalid_evidence_reference","unread_ref":"invalid_evidence_reference",
              "missing_reason":"invalid_report","multiple_objects":"invalid_report",
              "duplicate_key":"invalid_report","unsupported_key":"invalid_report"}
    proof={}
    for case,error in expected.items():
        with closing(Store(out/case)) as store:
            task=enqueue(store,approved,view.expected_alert())["investigation_id"]
            fixture=AnswerFixture(case)
            terminal=work(store,fixture,task)
            assert terminal["error_code"]==error,(case,terminal["error_code"])
            assert terminal["state"]==("failed" if error else "delivered")
            if error:
                assert not terminal["report_file"] and not terminal["receipt_file"]
                proof[case]={"state":"failed","error":error}
                continue
            report_data=Path(terminal["report_file"]).read_bytes()
            report=json.loads(report_data)
            receipt=json.loads(Path(terminal["receipt_file"]).read_bytes())
            formats=fixture.transcript[0]["format_changes"]
            inserted=fixture.transcript[0]["paired_references"]
            if case=="recover_format":
                assert formats==["leading_text_removed","bound_case_id_removed","omitted_missing_normalized"]
                assert report["conclusion"]["missing"]==["other"]
            assert report["verdict"]=="unrelated" and report["recommendation"]["action"]=="investigate"
            assert inserted and set(inserted)=={row["evidence_id"] for row in fixture.records if row["peer"]!=row["service"]}
            assert all(ref in report["evidence_ids"] for ref in inserted)
            assert receipt["report_sha256"]==digest(report_data)
            assert all(receipt[key]==report[key] for key in ("investigation_id","attempt_id","snapshot_id","case_id"))
            assert enqueue(store,approved,view.expected_alert())["status"]=="duplicate"
            assert work(store,fixture,task)["attempt_id"]==terminal["attempt_id"]
            reopened=status(store,task)
            assert sum(event["kind"]=="receipt_written" for event in reopened["journal"])==1
            proof[case]={"state":"delivered","format_changes":formats,"paired_references":len(inserted)}
    write_json(out/"summary.json",{"fixture_only":True,"model_starts":0,"cases":proof})
    print(f"{len(proof)} indexed final, evidence and queue cases passed without a model.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    options=parser.parse_args()
    options.out.mkdir(parents=True)
    checks(options.plan.resolve(),options.out)
