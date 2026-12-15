"""Build a portable CPU-verifiable source package directly from a clean Git checkout."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PLAN = "f6571382e8b316d71888515e21989ad6287e4874f8e406b05e46f7bbab91c459"
LOCAL = ("adaptive.py", "driver.py", "score.py", "protocol.py", "010-E-plan.json")
OTHER = ("cuda_5090/candidate.py", "cuda_5090/histogram.cu", "cuda_5090/freeze.json",
         "bench_5090/cub.cu", "bench_5090/bridge.py", "bench_5090/machine.py",
         "bench_5090/summary.py", "bench_5090/run.py", "cuda_5090/experiment.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT)


def make(archive, mode):
    if git("status", "--porcelain=v1", "-uall"):
        raise ValueError("build from a clean checkout, place output outside Git")
    commit = git("rev-parse", "HEAD").decode().strip()
    files = {}
    local = LOCAL if mode == "dev" else LOCAL + ("selection.json",)
    for path in [HERE / k for k in local] + [HERE.parent / k for k in OTHER]:
        key = path.relative_to(ROOT).as_posix()
        data = git("show", commit+":"+key)
        if data != path.read_bytes() or path.is_symlink() or path.name in files:
            raise ValueError(key)
        files[path.name] = data
    if sha(files["010-E-plan.json"]) != PLAN:
        raise ValueError("incorrect plan")
    plan = json.loads(files["010-E-plan.json"])
    for name, sig in plan["frozen"].items():
        if sha(files[Path(name).name]) != sig:
            raise ValueError("frozen dependency changed")
    frozen = json.loads(files["freeze.json"])
    for key in OTHER:
        name = Path(key).name
        if name != "freeze.json" and sha(files[name]) != frozen["sources"][name]:
            raise ValueError(key)
    if mode == "fixed":
        selection = json.loads(files["selection.json"])
        if selection["sources"] != {k:sha(v) for k,v in files.items() if k!="selection.json"}:
            raise ValueError("development source mismatch")
    files["BUILD.json"] = (json.dumps({"mode": mode, "commit": commit, "base": plan["base"],
                                      "plan": PLAN}, indent=2)+"\n").encode()
    files["SHA256SUMS"] = "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode()
    with archive.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as z:
            with tarfile.open(fileobj=z, mode="w", format=tarfile.USTAR_FORMAT) as tar:
                for name, data in sorted(files.items()):
                    item = tarfile.TarInfo("payload/"+name)
                    item.size = len(data)
                    item.mode = 0o644
                    tar.addfile(item, io.BytesIO(data))
    with tarfile.open(archive, "r:gz") as tar:
        if tar.getnames() != ["payload/"+k for k in sorted(files)]:
            raise ValueError("unexpected entries")
        for item in tar:
            if (not item.isfile() or item.linkname or
                    tar.extractfile(item).read() != files[Path(item.name).name]):
                raise ValueError("unsafe or corrupt package")
    print(commit, sha(archive.read_bytes()), archive.name, len(files))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("archive", type=Path)
    cli.add_argument("--mode", choices=["dev","fixed"], default="fixed")
    opt = cli.parse_args()
    make(opt.archive, opt.mode)
