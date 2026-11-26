"""推理 AI 用：把 scratch/card-NNN/files/ 下的文件登记进 manifest.json（算 sha256），免得手抄校验值。

    python tools/pack.py 12 --base <提交或标签> [--outputs "results/rv/*.json" ...]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.common import ROOT, sha256_file  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("n")
    p.add_argument("--base", required=True)
    p.add_argument("--outputs", nargs="*", default=[])
    p.add_argument("--root", default=str(ROOT), help="卡包所在的仓库根（推理 AI 的沙箱里可以是任意目录）")
    a = p.parse_args()
    n = f"{int(a.n):03d}"
    pkg = Path(a.root) / "scratch" / f"card-{n}"
    files = {f.relative_to(pkg / "files").as_posix(): sha256_file(f)
             for f in sorted((pkg / "files").rglob("*")) if f.is_file()}
    man = {"card": f"CARD-{n}", "base": a.base, "tag": f"card-{n}", "files": files, "outputs": a.outputs}
    (pkg / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(man, ensure_ascii=False, indent=1))
    print(f"manifest sha256 {sha256_file(pkg / 'manifest.json')}")


if __name__ == "__main__":
    main()
