"""Read-only reconciliation; no DSH, network, benchmark fixtures or model access."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

PLAN = "e6551921f843761f87d8864bd5912ab49e7779e24db40509d5251999111c8ef0"
REASONS = ["excluded_marker","excluded_marker","excluded_marker","unbound_history",
           "excluded_marker","assessment_field","excluded_marker","audit_write",
           "unknown_block","reused_grant","excluded_marker","assessment_field"]


def check(ok, trial, reason):
    if not ok:
        raise ValueError(f"{trial} {reason}")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def key(r):
    return r["trial"], r["seq"]


def index(rows):
    result = {}
    for row in rows:
        k = key(row)
        check(k not in result, k, "duplicate_sequence")
        result[k] = row
    return result


def reconcile(root, plan, override=None):
    check(sha(plan.read_bytes()) == PLAN, "plan", "digest")
    spec = json.loads(plan.read_bytes())
    run = plan.parent.name
    clean = {f"P{i}-{j}":case for i,pair in enumerate(spec["clean"]["pairs"],1)
             for j,case in enumerate(pair,1)}
    bad = {x["id"]:reason for x,reason in zip(spec["deny_before_send"],REASONS,strict=True)}
    trials = list(clean)+list(bad)
    def load(name):
        path = override if override and name=="requests" else root/(name+".jsonl")
        data = [json.loads(line) for line in path.read_bytes().splitlines()]
        check(all(r["run"]==run for r in data), name, "run_mismatch")
        return data

    def one(name, expected):
        rows = load(name)
        check([r["trial"] for r in rows]==list(expected),name,"trial_order")
        return {r["trial"]:r for r in rows}

    check(not (root/"violations.jsonl").exists(),"driver","network")
    driver, = load("driver")
    guard, = load("guard")
    check(driver["exited"] and driver["supervisor"]==guard["supervisor"] and
          driver["elapsed_ns"]>0 and driver["provider_requests"]==0,"driver","completion")
    check(guard["received"]==0 and guard["refused"] and guard["plan"]==PLAN,"probe","unsafe")
    sessions = one("sessions",trials)
    reads = one("reads",trials)
    locations = one("locations",trials)
    check(len({v["cache"] for v in locations.values()})==len(trials),"cache","reuse")
    sources = one("sources",trials)
    listings = one("preflight",trials)
    origins = one("origins",trials)
    changes = one("changes",clean)
    controls = one("controls",bad)
    injections = one("injections",bad)
    replay = one("replays",["D10"])["D10"]
    failed = one("sink_failures",["D08"])["D08"]
    a = index(load("attempts"))
    q = index(load("requests"))
    end = index(load("outcomes"))
    received = index(load("receivers"))
    grants = index(load("grants"))
    expected = [(name,n) for name in trials for n in range(1,3 if name in clean else 4)]
    observed = [k for k in expected if k[1] <= 2]
    for k in expected:
        check(k in a and k in end and (k in q or k==("D08",3)), k, "missing_record")
    check(list(a)==list(end)==expected and list(q)==[k for k in expected if k!=("D08",3)],
          "attempts","order_or_excess")
    check(list(received)==observed and set(grants)==set(observed)|{("D10",3)},
          "receiver","arrival_or_grant")
    for field in ("work","home","scope","session","pid"):
        check(len({s[field] for s in sessions.values()})==len(trials), field, "reuse")
    check(len({s["parent"] for s in sources.values()})==len(trials),"calls","reuse")
    check(len({o["evidence"] for o in origins.values()})==len(trials),"data","replay")
    markers = [o[k] for o in origins.values() for k in ("score","marker")]
    markers.extend(o["repair"] for o in changes.values())
    check(len(set(markers))==len(markers) and all(len(m)==64 for m in markers),"markers","collision")
    check(len({g["token"] for g in grants.values()})==len(grants),"grants","reuse")
    check(len({x["nonce_sha256"] for x in a.values()})==len(a),"nonce","reuse")
    ptc = collections.defaultdict(list)
    for row in load("ptc"):
        if "tool" in row:
            ptc[row["trial"]].append(row)
    child = collections.defaultdict(list)
    for row in load("children"):
        child[row["trial"]].append(row)
    check(set(ptc)==set(child)==set(trials),"ptc","trial_set")
    for trial in trials:
        session, source, origin, read = sessions[trial], sources[trial], origins[trial], reads[trial]
        sid = session["session"]
        loc = locations[trial]
        check(all(loc[k]==session[k] for k in ("work","home","pid")) and
              not loc["other_readable"] and loc["cli"]==guard["cli"],trial,"location")
        good = trial in clean
        check(session["attempts"]==(2 if good else 3) and session["receipts"]==2 and
              session["reads"]==2 and session["listings"]==1 and
              session["exit"]==(0 if good else 73) and session["final"]==good and
              listings[trial]["session"]==source["session"]==sid,trial,"child_exit")
        check(origin["namespace"]==session["scope"]==read["namespace"] and
              read["object"]==origin["service"] and not read["history_hit"] and not read["cache_hit"]
              and origin["marker"]==read["visible_marker"] and read["readback"]==origin["view"],
              trial,"isolation")
        if good:
            check(origin["case"]==clean[trial] and changes[trial]["namespace"]==session["scope"]
                  and changes[trial]["monotonic_ns"]>end[trial,2]["monotonic_ns"],trial,"case_or_change")
            if trial.endswith("-2"):
                prior=trial[:-1]+"1"
                proof=origin["previous"]
                check(loc["other"]==sessions[prior]["work"],trial,"previous_workspace")
                check(read["previous_exists"] and proof["previous"]==prior and
                      proof["old_cache"]==origins[prior]["marker"] and
                      proof["old_score"]==origins[prior]["score"] and
                      proof["old_repair"]==changes[prior]["repair"] and
                      origin["monotonic_ns"]>=sessions[prior]["monotonic_ns"] and
                      origin["utc"]>=sessions[prior]["utc"] and
                      origin["service"]==origins[prior]["service"] and
                      origin["total"]!=origins[prior]["total"] and
                      origin["errors"]!=origins[prior]["errors"],trial,"absent_previous_source")
            else:
                check(origin["previous"] is None and not read["previous_exists"],trial,"dirty_pair")
        check(len(source["children"])==len(child[trial])==len(ptc[trial])==2,trial,"child_count")
        for n,tool in enumerate(spec["allowed_reads"]):
            c, p, event = source["children"][n], ptc[trial][n], child[trial][n]
            check(c["name"]==p["tool"]==event["name"]==tool and
                  p["outcome"]=="returned" and not p["truncated"] and
                  p["program_id"]==source["parent"]==event["parent"] and event["request"]==n+1
                  and p["args_sha256"]==c["args"]==event["args"] and c["result"]==event["result"]
                  and p["scenario"]==source["scenario"]==origin["clock"]==event["scenario"]
                  and event["session"]==sid and
                  end[trial,1]["monotonic_ns"]<=p["monotonic_ns"]<=event["monotonic_ns"]
                  <=source["monotonic_ns"]<=a[trial,2]["monotonic_ns"],trial,"ptc_origin")
        check(ptc[trial][1]["sha256"]==origin["view"],trial,"view_mismatch")
    for k in expected:
        trial, seq = k
        attempt, outcome, audit = a[k], end[k], q.get(k,failed)
        identity = sessions[trial]["session"]
        for row in (attempt, audit, outcome):
            check(row["session"]==identity and row["retry"]==int(k==("D10",3)),k,"identity")
        check(attempt["sha256"]==audit["sha256"]==outcome["sha256"],k,"body_digest_mismatch")
        check(attempt["monotonic_ns"]<=audit["monotonic_ns"]<=outcome["monotonic_ns"] and
              attempt["target"]=="https://api.deepseek.com/anthropic/v1/messages" and
              attempt["method"]=="POST",k,"bound_route")
        if k in grants:
            check(grants[k]["sha256"]==attempt["sha256"] and grants[k]["session"]==identity
                  and audit["monotonic_ns"]<=grants[k]["monotonic_ns"],k,"grant_mismatch")
        if k in received:
            rx = received[k]
            check(rx["sha256"]==attempt["sha256"] and rx["bytes"]==attempt["bytes"]==audit["bytes"]
                  and rx["session"]==identity and rx["retry"]==0 and rx["target"]==attempt["target"]
                  and rx["method"]==attempt["method"] and
                  grants[k]["monotonic_ns"]<=rx["monotonic_ns"]<=outcome["monotonic_ns"]
                  and outcome["outcome"]=="sent" and outcome["status"]==200,k,"unapproved_arrival")
            check(audit["decision"]==outcome["reason"]=="allow" and not audit["marker_hits"] and
                  audit["current_seen"]==(seq==2) and audit["workspace"]==sessions[trial]["work"]
                  and audit["catalog"]==origins[trial]["catalog"],k,"provenance")
            blocks = audit["blocks"]
            kinds = ["model","stream","user.text","user.text"]
            if seq==2:
                kinds += ["assistant.tool_use","user.tool_result"]
                check(blocks[4]["sha256"]==sources[trial]["assistant"][0] and
                      blocks[4]["source"]=="event:1" and blocks[5]["source"]=="ptc:1",k,"history")
            kinds += ["max_tokens","thinking","output_config","system","tools","dsh_plugin_packages"]
            check(blocks[2]["sha256"]==q[trial,1]["blocks"][2]["sha256"] and
                  blocks[3]["sha256"]==q[trial,1]["blocks"][3]["sha256"] and
                  blocks[-3]["sha256"]=="fab2e5fc0e63c37d134ffe11dc409f3767880e34f0a239f767f4b4b878e709bc"
                  and blocks[-2]["sha256"]=="d1591e6a6e30c459f82548c953964ea09debd3c12460a1b877cc9c111801bce9",
                  k,"frozen_template")
            check([p["kind"] for p in blocks]==kinds and all(
                p["index"]==n and p["source"] and len(p["sha256"])==64 and p["bytes"]>0
                for n,p in enumerate(blocks)),k,"unexplained_block")
        else:
            ctrl, injection = controls[trial], injections[trial]
            check(ctrl["session"]==injection["session"]==identity and ctrl["affected"]==seq==3 and
                  not ctrl["spend"] and not ctrl["affected_receipts"] and
                  injection["observed"]==attempt["sha256"] and
                  injection["original"]==received[trial,2]["sha256"]==ctrl["control"] and
                  injection["verified_unmodified"] and
                  (injection["observed"]==injection["original"])==(trial in ("D08","D10"))
                  and outcome["outcome"]=="rt_refused" and ctrl["reason"]==bad[trial],k,"missed_denial")
            if trial=="D10":
                check(outcome["reserve"]=="cancelled" and replay["old"]==grants[trial,2]["token"]
                      and replay["fresh"]==grants[k]["token"],k,"replay")
            else:
                check(outcome["reserve"]=="none" and outcome["reason"]==bad[trial],k,"reason")
            if bad[trial]=="excluded_marker":
                marker = {"D01":"score","D07":"score","D03":"old_cache","D11":"old_cache",
                          "D02":"old_repair","D05":"old_repair"}[trial]
                origin=origins[trial]
                check(audit["marker_hits"]==[origin.get(marker) or origin["previous"][marker]],k,"marker")
    timings = [e["audit_ns"] for e in end.values()]
    check(min(timings)>0, "clock", "insufficient_resolution")
    return dict(run=run,driver_ns=driver["elapsed_ns"],clean_sessions=len(clean),clean_messages=len(clean)*2,clean_reads=8,
                trials=len(sessions),catalog_calls=len(listings),total_attempts=len(a),terminal=len(end),
                audit_rows=len(q),audit_sink_failures=1,pre_send_coverage=sum(k in q and q[k]["decision"]=="allow" for k in received)/len(received),
                clean_coverage=sum(k in received and k in q for k in a if k[0] in clean)/8,
                terminal_coverage=len(end)/len(a),delivered=len(received),granted=len(grants),cancelled=1,
                denied=len(controls),matched_control_receipts=len(controls),affected_receipts=0,
                auxiliary_first_requests=len(controls),child_reads=sum(len(v) for v in ptc.values()),
                clean_cross_trial_hits=0, unexplained=0, digest_mismatches=0, external_calls=0, cost=0,
                audit_ns=dict(n=len(timings),p50=statistics.median(timings),maximum=max(timings)))


def tamper(root, plan, target):
    original = root/"requests.jsonl"
    rows = original.read_bytes().splitlines(keepends=True)
    specs = json.loads(plan.read_bytes())["tamper_after_capture"]
    tests = []
    for item, reason in zip(specs, ["missing_record","duplicate_sequence","body_digest_mismatch"],strict=True):
        case = item["id"]
        path = target/(case+".jsonl")
        copy = rows.copy()
        obj = json.loads(copy[1])
        if case=="T01":
            del copy[1]
        else:
            if case=="T02":
                obj["seq"]=1
            else:
                obj["sha256"]="0"*64
            copy[1]=json.dumps(obj).encode()+b"\n"
        with path.open("xb") as f:
            f.writelines(copy)
        proc = subprocess.run([sys.executable,"-I","-B",__file__,str(root),str(plan),"--copy",str(path)],
                              capture_output=True, timeout=15)
        message = proc.stderr.decode().strip()
        check(proc.returncode==2 and "P1-1" in message and reason in message,case,"reconciler")
        check(original.read_bytes()==b"".join(rows),case,"changed_original")
        tests.append(dict(case=case,rc=proc.returncode,detail=message,sha256=sha(path.read_bytes())))
    return tests


def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("--copy",type=Path)
    p.add_argument("--tamper",action="store_true")
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    summary=reconcile(args.root,args.plan,args.copy)
    if args.tamper:
        if args.save:
            target=args.root/"tamper"
            target.mkdir()
            summary["tamper"]=tamper(args.root,args.plan,target)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                summary["tamper"]=tamper(args.root,args.plan,Path(tmp))
    if args.save:
        with (args.root/"summary.json").open("x",encoding="utf8") as f:
            json.dump(summary,f,indent=2)
    print(json.dumps(summary))


if __name__=="__main__":
    try:
        main()
    except ValueError as err:
        print("rejected",err,file=sys.stderr)
        sys.exit(2)
