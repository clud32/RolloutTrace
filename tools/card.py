"""执行卡的机械部分全部由本脚本完成，执行 AI 只负责按卡调用、看退出码、写"偏差"和"新发现"。

卡包（推理 AI 产出，人放进仓库）：
  authority/cards/CARD-NNN.md            卡（人可读：意图、动作、预期、暂停条件）
  scratch/card-NNN/manifest.json         {"card","base","tag","files":{路径: sha256},"outputs":[glob…]}
  scratch/card-NNN/files/<仓库相对路径>    要写入的文件

子命令（每个都检查失败即停，输出写入 scratch/card-NNN/log/）：
  start   NNN                 记录开始时间与 HEAD；HEAD 须等于 manifest.base；卡包不得有多余文件
  apply   NNN                 校验卡包文件 → 复制 → 复核；写入后的 sha256 须等于 manifest
  run     NNN 步骤名 -- 命令    运行命令，原样记录输出与退出码，退出码原样返回
  commit  NNN -m 信息 [--part files|outputs|all]  git status 须正好是卡定路径；先 files（打 tag）再跑实验、再 outputs
  register NNN --obj RV-x --file results/rv/….json [--claim --summary]  跑完实验后把结果登记进快照与第 4 节
  receipt NNN                 生成回执草稿 authority/receipts/RCPT-NNN.md（偏差、新发现留给执行 AI 填）
  receipt NNN --final         回执里无占位符才通过；回填登记簿第 2 节本卡行的开始、结束、提交；单独提交
  accept  NNN                 人在推理 AI 审过回执后运行：登记簿本卡行写验收时间、状态改"已验收"并提交
"""
import argparse
import datetime
import fnmatch
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.common import REGISTRY, ROOT, git, head, sha256_file, status_paths  # noqa: E402

PLACEHOLDER = "（执行 AI 填写）"


def now():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def die(msg):
    print(f"[停止] {msg}")
    sys.exit(1)


def paths(n):
    cid = f"CARD-{int(n):03d}"
    pkg = ROOT / "scratch" / f"card-{int(n):03d}"
    return cid, pkg, pkg / "log", ROOT / "authority" / "cards" / f"{cid}.md", ROOT / "authority" / "receipts" / f"RCPT-{int(n):03d}.md"


def manifest(pkg):
    m = pkg / "manifest.json"
    if not m.exists():
        die(f"{m.relative_to(ROOT)} 不存在")
    return json.loads(m.read_text(encoding="utf-8"))


def log(logdir, name, text):
    logdir.mkdir(parents=True, exist_ok=True)
    (logdir / f"{name}.txt").write_text(text, encoding="utf-8", newline="\n")
    print(text)


def cmd_start(a):
    cid, pkg, logdir, card, _ = paths(a.n)
    man = manifest(pkg)
    if not card.exists():
        die(f"卡 {card.relative_to(ROOT)} 不存在")
    h = head()
    base = git("rev-parse", man["base"]).stdout.strip()
    if h != base:
        die(f"HEAD {h[:12]} ≠ manifest.base {man['base']}（{base[:12]}）")
    listed = set(man["files"])
    actual = {p.relative_to(pkg / "files").as_posix() for p in (pkg / "files").rglob("*") if p.is_file()} if (pkg / "files").exists() else set()
    if actual != listed:
        die(f"卡包文件与 manifest 不一致：多 {sorted(actual - listed)}，少 {sorted(listed - actual)}")
    if git("rev-parse", "--verify", "-q", f"refs/tags/{man['tag']}").returncode == 0:
        die(f"标签 {man['tag']} 已存在")
    log(logdir, "00_start", f"卡 {cid}\n开始 {now()}\nHEAD {h}\n卡 sha256 {sha256_file(card)}\nmanifest sha256 {sha256_file(pkg / 'manifest.json')}\n文件 {len(listed)} 个\n")


def cmd_apply(a):
    cid, pkg, logdir, _, _ = paths(a.n)
    man = manifest(pkg)
    lines = []
    for rel, want in sorted(man["files"].items()):
        src = pkg / "files" / rel
        if sha256_file(src) != want:
            die(f"卡包中 {rel} 的 sha256 与 manifest 不符")
    for rel, want in sorted(man["files"].items()):
        dst = ROOT / rel
        before = sha256_file(dst)[:16] if dst.exists() else "（新文件）"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pkg / "files" / rel, dst)
        after = sha256_file(dst)
        if after != want:
            die(f"写入后 {rel} 的 sha256 不符")
        lines.append(f"{rel}  {before} → {after}")
    log(logdir, "01_apply", f"写入 {len(lines)} 个文件（{now()}）\n" + "\n".join(lines) + "\n")


def cmd_run(a):
    cid, pkg, logdir, _, _ = paths(a.n)
    if not a.cmd:
        die("run 后须写 -- 命令")
    cmd = a.cmd[1:] if a.cmd[0] == "--" else a.cmd
    t0 = now()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log(logdir, a.step, f"$ {' '.join(cmd)}\n开始 {t0}  结束 {now()}  退出码 {r.returncode}\n--- stdout ---\n{r.stdout}--- stderr ---\n{r.stderr}")
    sys.exit(r.returncode)


def cmd_commit(a):
    """--part files：卡 + manifest.files，打标签（先提交代码，再跑实验，结果才是 dirty=false）；
    --part outputs：只提交匹配 outputs 的新产物；--part all（默认）：两者一起，打标签。"""
    cid, pkg, logdir, card, _ = paths(a.n)
    man = manifest(pkg)
    files = {card.relative_to(ROOT).as_posix(), *man["files"]}
    changed = status_paths()
    outputs = {p for p in changed if any(fnmatch.fnmatch(p, g) for g in man.get("outputs", []))}
    if a.part == "outputs" and "authority/REGISTRY.md" in changed:
        outputs.add("authority/REGISTRY.md")  # 由 register 写入的结果登记
    allowed = (files if a.part != "outputs" else set()) | (outputs if a.part != "files" else set())
    waiting = outputs if a.part == "files" else set()
    extra = changed - allowed - waiting
    if extra:
        die(f"git status 有卡外路径：{sorted(extra)}")
    if a.part != "outputs":
        missing = {p for p in files if p not in changed and git("ls-files", "--error-unmatch", p).returncode != 0}
        if missing:
            die(f"应提交的路径没有出现：{sorted(missing)}")
    todo = sorted(allowed & changed)
    if not todo:
        die("没有可提交的改动")
    git("add", "--", *todo, check=True)
    git("commit", "-m", a.m, check=True)
    tagged = a.part != "outputs" and git("rev-parse", "--verify", "-q", f"refs/tags/{man['tag']}").returncode != 0
    if tagged:
        git("tag", man["tag"], check=True)
    k = len(list(logdir.glob("9*_commit*.txt")))
    log(logdir, f"9{k}_commit_{a.part}", f"提交 {head()}（{now()}）\n标签 {man['tag'] if tagged else '（不打）'}\n路径 {len(todo)} 个：\n" + "\n".join(todo) + "\n")


def logs_text(logdir):
    parts = []
    for f in sorted(logdir.glob("*.txt")):
        body = f.read_text(encoding="utf-8").splitlines()
        if len(body) > 200:
            body = body[:100] + [f"…（省略 {len(body) - 200} 行，完整见 {f.relative_to(ROOT).as_posix()}）…"] + body[-100:]
        parts.append(f"### {f.stem}\n\n~~~~text\n" + "\n".join(body) + "\n~~~~\n")
    return "\n".join(parts)


def set_card_row(cid, **cols):
    """登记簿第 2 节本卡那一行：列为 卡|类型|意图|开始|结束|提交|验收|状态。"""
    text = REGISTRY.read_text(encoding="utf-8")
    idx = {"start": 3, "end": 4, "commit": 5, "accept": 6, "status": 7}
    out, hit = [], False
    for line in text.splitlines():
        if line.startswith(f"| {cid} |"):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            for k, v in cols.items():
                c[idx[k]] = v
            line, hit = "| " + " | ".join(c) + " |", True
        out.append(line)
    if not hit:
        die(f"登记簿第 2 节没有 {cid} 这一行（应由推理 AI 在卡包里预先写好）")
    REGISTRY.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def cmd_receipt(a):
    cid, pkg, logdir, card, rcpt = paths(a.n)
    if not a.final:
        start = (logdir / "00_start.txt").read_text(encoding="utf-8").splitlines()
        commits = [f.read_text(encoding="utf-8").splitlines()[0] for f in sorted(logdir.glob("9*_commit*.txt"))]
        commit_log = "；".join(commits) if commits else "（未提交）"
        rcpt.parent.mkdir(parents=True, exist_ok=True)
        rcpt.write_text(f"""# RCPT-{int(a.n):03d}（{cid}）

- {start[1]}；回执草稿 {now()}
- 起始 {start[2]}
- {start[3]}
- {commit_log}
- 状态：{PLACEHOLDER}（完成 / 阻断于某步）

## 偏差

{PLACEHOLDER}（与卡不同的做法、卡外的只读检查；没有就写"无"）

## 新发现

{PLACEHOLDER}（卡没要求但你注意到的问题、风险、可疑之处，每条一段；没有就写"无"）

## 原始输出

{logs_text(logdir)}""", encoding="utf-8", newline="\n")
        print(f"已生成 {rcpt.relative_to(ROOT)}，请填写偏差与新发现后运行 receipt {a.n} --final")
        return
    text = rcpt.read_text(encoding="utf-8")
    if PLACEHOLDER in text:
        die("回执里还有占位符")
    start = (logdir / "00_start.txt").read_text(encoding="utf-8").splitlines()[1].split(" ", 1)[1]
    commit = git("rev-list", "-n", "1", manifest(pkg)["tag"]).stdout.strip()
    set_card_row(cid, start=start[:16], end=now()[:16], commit=commit[:12], status="待验收")
    git("add", "--", rcpt.relative_to(ROOT).as_posix(), "authority/REGISTRY.md", check=True)
    git("commit", "-m", f"{cid}: receipt", check=True)
    print(f"回执已提交 {head()}；请把回执交给推理 AI 审，通过后由人运行 accept {a.n}")


def cmd_accept(a):
    cid, *_ = paths(a.n)
    set_card_row(cid, accept=now()[:16], status="已验收")
    git("add", "--", "authority/REGISTRY.md", check=True)
    git("commit", "-m", f"{cid}: accepted", check=True)
    print(f"{cid} 已验收；推送：git push origin HEAD --tags")


def cmd_register(a):
    """跑完实验后登记结果：快照第 1 节写 对象/版本/payload_sha256，第 4 节追加一行。值全部取自结果文件。"""
    cid, *_ = paths(a.n)
    meta = json.loads((ROOT / a.file).read_text(encoding="utf-8"))["_meta"]
    if meta.get("dirty") is not False:
        die(f"{a.file} 的 dirty 不是 false，不能登记")
    text = REGISTRY.read_text(encoding="utf-8").splitlines()
    row = f"| {a.obj} | {meta['version']} | {meta['payload_sha256']} | 现行 |"
    for i, line in enumerate(text):
        if line.startswith(f"| {a.obj} |"):
            text[i] = row
            break
    else:
        j = max(i for i, l in enumerate(text) if l.startswith("| ") and i < next(k for k, l2 in enumerate(text) if l2.startswith("## 2.")))
        text.insert(j + 1, row)
    k = next(i for i, l in enumerate(text) if l.startswith("## 5."))
    while text[k - 1].strip() == "":
        k -= 1
    cfg = (meta.get("config_sha256") or "-")[:16]
    text.insert(k, f"| {meta['version']} | {a.claim} | {cfg} | {meta.get('seed', '-')} | {meta.get('data_version', '-')} | "
                   f"{meta['commit'][:12]} | {meta['payload_sha256']} | {a.summary} | 现行 |")
    REGISTRY.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    print(f"已登记 {a.obj} = {meta['version']}（{meta['payload_sha256'][:16]}…）")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="c", required=True)
    for name in ("start", "apply", "accept"):
        sub.add_parser(name).add_argument("n")
    r = sub.add_parser("run"); r.add_argument("n"); r.add_argument("step"); r.add_argument("cmd", nargs=argparse.REMAINDER)
    c = sub.add_parser("commit"); c.add_argument("n"); c.add_argument("-m", required=True)
    c.add_argument("--part", choices=["files", "outputs", "all"], default="all")
    g = sub.add_parser("register"); g.add_argument("n"); g.add_argument("--obj", required=True)
    g.add_argument("--file", required=True); g.add_argument("--claim", default="-"); g.add_argument("--summary", default="-")
    e = sub.add_parser("receipt"); e.add_argument("n"); e.add_argument("--final", action="store_true")
    a = p.parse_args()
    {"start": cmd_start, "apply": cmd_apply, "run": cmd_run, "commit": cmd_commit,
     "receipt": cmd_receipt, "accept": cmd_accept, "register": cmd_register}[a.c](a)


if __name__ == "__main__":
    main()
