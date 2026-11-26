"""漂移检测（只读）。每项一行 [OK] / [WARN] / [DRIFT] / [SKIP]，有 DRIFT 时退出码 1。

ENV    requirements.lock 与登记一致，pip freeze 包含 lock 的每一行
DATA   data/MANIFEST.sha256 与登记一致，清单内每个文件校验通过（"size:N" 行只比大小）
CODE   工作区干净，HEAD 是登记标签的后继
AUTH   authority/AUTHORITY.md 与登记一致；规则表每条都有检查方式
RES    results/ 下每个结果文件 dirty=false、上游版本与登记一致；登记了的结果 payload 一致
TRACE  results/number_trace.csv 每行的数字按书写位数与指标包一致；阶段到 G3 后为空即 DRIFT
REPORT 报告源码中无 TODO、无内部编号；裸写的小数给 WARN（应改成宏）
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.common import AUTHORITY, ROOT, git, payload_sha256, registered, sha256_file, snapshot, table_rows  # noqa: E402

STAGES = ["G0", "G1", "G2", "G3", "G4", "G5", "DONE"]
PACKS = {"IV": "results/indicators.json", "CV": "results/conclusions.json"}
INTERNAL_ID = re.compile(r"\b(?:RV|IV|CV|DEC|CARD|ISSUE|ERR|CLAIM|R|I|C)-[A-Za-z0-9-]*\d\b")


def stage_at_least(snap, g):
    s = snap.get("STAGE", {}).get("version", "G0")
    return s in STAGES and STAGES.index(s) >= STAGES.index(g)


def check_env(snap):
    lock = snap.get("LOCK")
    if not registered(lock):
        return "SKIP", "LOCK 未登记"
    path = ROOT / "requirements.lock"
    if not path.exists() or sha256_file(path) != lock["identity"]:
        return "DRIFT", "requirements.lock 缺失或 sha256 与登记不一致"
    pinned = {l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, encoding="utf-8")
    installed = {l.strip() for l in freeze.stdout.splitlines() if l.strip()}
    missing = sorted(pinned - installed)
    if missing:
        return "DRIFT", f"环境缺少或版本不同：{missing[:5]}{' …' if len(missing) > 5 else ''}"
    return "OK", f"{lock['version']}，{len(pinned)} 个包，Python {sys.version.split()[0]}"


def check_data(snap):
    row = snap.get("DATA")
    if not registered(row):
        return "SKIP", "DATA 未登记"
    man = ROOT / "data" / "MANIFEST.sha256"
    if not man.exists() or sha256_file(man) != row["identity"]:
        return "DRIFT", "data/MANIFEST.sha256 缺失或与登记不一致"
    n = 0
    for line in man.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        digest, rel = line.split(maxsplit=1)
        target = ROOT / rel.lstrip("*").strip()
        if not target.exists():
            return "DRIFT", f"{rel} 缺失"
        if digest.startswith("size:"):
            if target.stat().st_size != int(digest[5:]):
                return "DRIFT", f"{rel} 大小不符"
        elif sha256_file(target) != digest:
            return "DRIFT", f"{rel} 校验值不符"
        n += 1
    return "OK", f"{row['version']}，{n} 个文件"


def check_code(snap):
    tag = snap.get("CODE_TAG")
    if not registered(tag):
        return "SKIP", "CODE_TAG 未登记"
    st = git("status", "--porcelain").stdout.strip()
    if st:
        return "DRIFT", "工作区有未提交改动：" + " ".join(st.split())[:200]
    if git("rev-parse", "--verify", "-q", f"refs/tags/{tag['version']}").returncode != 0:
        return "DRIFT", f"标签 {tag['version']} 不存在"
    if git("merge-base", "--is-ancestor", tag["version"], "HEAD").returncode != 0:
        return "DRIFT", f"HEAD 不是 {tag['version']} 的后继"
    return "OK", f"干净，HEAD {git('rev-parse', '--short', 'HEAD').stdout.strip()} 是 {tag['version']} 的后继"


def check_auth(snap):
    row = snap.get("AUTH")
    if not registered(row):
        return "SKIP", "AUTH 未登记"
    if not AUTHORITY.exists() or sha256_file(AUTHORITY) != row["identity"]:
        return "DRIFT", "AUTHORITY.md 缺失或 sha256 与登记不一致"
    rules = table_rows(AUTHORITY.read_text(encoding="utf-8"), "6.")
    unchecked = [r[0] for r in rules if len(r) < 3 or r[2] in ("", "-", "无")]
    if unchecked:
        return "DRIFT", f"规则没有检查方式：{unchecked}"
    return "OK", f"AUTHORITY {row['version']}；{len(rules)} 条规则都有检查方式"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def check_res(snap):
    files = sorted((ROOT / "results").rglob("*.json")) if (ROOT / "results").exists() else []
    files = [f for f in files if "superseded" not in f.parts]
    for f in files:
        meta = json.loads(f.read_text(encoding="utf-8")).get("_meta", {})
        rel = f.relative_to(ROOT).as_posix()
        if meta.get("dirty") is not False:
            return "DRIFT", f"{rel} 的 dirty 不是 false（工作区不干净时生成）"
        for field, obj in (("data_version", "DATA"), ("lock", "LOCK")):
            if field in meta and registered(snap.get(obj)) and meta[field] != snap[obj]["version"]:
                return "DRIFT", f"{rel} 的 {field}={meta[field]} ≠ 现行 {snap[obj]['version']}"
    checked = 0
    for obj, row in snap.items():
        if not registered(row) or not (obj.startswith("RV") or obj in PACKS):
            continue
        path = PACKS.get(obj, f"results/rv/{row['version']}.json")
        if not (ROOT / path).exists():
            return "DRIFT", f"登记的 {row['version']} 找不到 {path}"
        if payload_sha256(load(path)["payload"]) != row["identity"]:
            return "DRIFT", f"{path} 的 payload 与登记的 {row['version']} 不一致"
        checked += 1
    if not files and not checked:
        return "SKIP", "还没有结果文件"
    return "OK", f"{len(files)} 个结果文件；登记的 {checked} 个 payload 一致"


def check_trace(snap):
    path = ROOT / "results" / "number_trace.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8", newline=""))) if path.exists() else []
    if not rows:
        return ("DRIFT", "number_trace.csv 为空，阶段已到 G3") if stage_at_least(snap, "G3") else ("SKIP", "number_trace.csv 为空")
    pack = {}
    for obj, p in PACKS.items():
        if (ROOT / p).exists():
            pack.update({i["id"]: i for i in load(p)["payload"]})
    for r in rows:
        src, text = r["来源编号"].strip(), r["数字或结论"].strip()
        item = pack.get(src)
        if item is None:
            return "DRIFT", f"{r['论文位置']} 的来源 {src} 不在现行指标包或结论包里"
        if src.startswith("I-"):
            try:
                digits = len(text.split(".")[1]) if "." in text else 0
                if round(float(item["value"]), digits) != round(float(text), digits):
                    return "DRIFT", f"{r['论文位置']}：{text} ≠ {src} 的 {item['value']}"
            except (TypeError, ValueError):
                return "DRIFT", f"{r['论文位置']}：{text} 不是数字"
    return "OK", f"{len(rows)} 行"


def check_report(snap):
    srcs = sorted((ROOT / "report").glob("*.tex")) if (ROOT / "report").exists() else []
    if not srcs:
        return "SKIP", "没有 report/*.tex"
    bare = 0
    for f in srcs:
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("%", 1)[0]
            if re.search(r"\\todo|TODO|\?\?", code):
                return "DRIFT", f"{f.name}:{i} 有 TODO 或 ??"
            m = INTERNAL_ID.search(re.sub(r"\\(?:iv|cv|label|ref|cite)\{[^}]*\}", "", code))
            if m:
                return "DRIFT", f"{f.name}:{i} 出现内部编号 {m.group(0)}"
            prose = re.sub(r"\\[a-zA-Z]+(\[[^]]*\])?\{[^}]*\}|\$[^$]*\$", "", code)
            bare += len(re.findall(r"(?<![\w.])\d+\.\d+(?!\d)", prose))
    if bare:
        return "WARN", f"{len(srcs)} 个文件；正文有 {bare} 个裸写的小数，应改为 \\iv{{}}"
    return "OK", f"{len(srcs)} 个文件"


def main():
    snap = snapshot()
    checks = [("ENV", check_env), ("DATA", check_data), ("CODE", check_code), ("AUTH", check_auth),
              ("RES", check_res), ("TRACE", check_trace), ("REPORT", check_report)]
    counts = {"OK": 0, "WARN": 0, "DRIFT": 0, "SKIP": 0}
    for name, fn in checks:
        status, detail = fn(snap)
        counts[status] += 1
        print(f"[{status}] {name}：{detail}")
    print("汇总：" + "，".join(f"{k} {v}" for k, v in counts.items()) + f"；阶段 {snap.get('STAGE', {}).get('version', '-')}")
    sys.exit(1 if counts["DRIFT"] else 0)


if __name__ == "__main__":
    main()
