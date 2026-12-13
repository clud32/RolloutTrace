"""Installed into the isolated verifier only after locking the trial task."""
from dataclasses import asdict
import json
from pathlib import Path
import time

from internal import JUDGE, digest, record, require, validate, stamp
from grading import verifier as v
from grading.judge import JUDGE_SYSTEM_PROMPT, build_request, JUDGE_TIMEOUT_SEC

out = Path("/logs/verifier")
original_checks, original_criteria = v.grade_checks, v.build_judge_criteria


def checks(*args, **kw):
    items = original_checks(*args, **kw)
    record(out/"checks.json", [asdict(item) for item in items])
    return items


def criteria(problem, ctx, cache, **kwargs):
    items = original_criteria(problem, ctx, cache, **kwargs)
    record(out/"facts.json", v.dump_truth(cache))
    record(out/"criteria.json", [asdict(item) for item in items])
    return items


def evaluate(transcript, model, judged):
    require(model == JUDGE)
    path = Path("/logs/agent/trajectory.json")
    text = transcript.to_text()
    packet = dict(system=JUDGE_SYSTEM_PROMPT, request=build_request(text, judged), ids=list(judged),
                  trajectory=digest(path.read_bytes()))
    record(out/"render.json", dict(**stamp(), text_sha256=digest(text.encode()),
                                    changed_text=False, excluded=["agent", "model", "metadata"]))
    record(out/"request.tmp", packet)
    (out/"request.tmp").rename(out/"judge.request")
    response = out/"judge.response"
    deadline = time.monotonic()+JUDGE_TIMEOUT_SEC
    while not response.exists():
        if time.monotonic() >= deadline:
            raise v.JudgeError("internal judge timeout")
        time.sleep(.1)
    try:
        rows = validate(json.loads(response.read_bytes()), list(judged),
                        transcript.final_answer(), v.quote_in_answer)
    except (ValueError, TypeError, KeyError) as exc:
        raise v.JudgeError("invalid judgment or unsupported quote") from exc
    return {i:v.Evaluation(x["score"], x["quote"], x["explanation"]) for i, x in rows.items()}


if __name__ == "__main__":
    v.grade_checks, v.build_judge_criteria, v.evaluate_with_llm = checks, criteria, evaluate
    v.main()
