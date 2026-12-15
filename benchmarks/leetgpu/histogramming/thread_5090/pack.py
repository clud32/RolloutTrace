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
PLAN = "1ad96b9c81c334ef5e2f238fe70ccd0a1da2c6de58aace12e64f3b2011eb8a90"
LOCAL = ("trial.py", "analysis_cpu.py", "010-G-plan.json")
OTHER = ("cuda_5090/candidate.py", "cuda_5090/histogram.cu", "cuda_5090/freeze.json",
         "bench_5090/cub.cu", "bench_5090/bridge.py", "bench_5090/machine.py",
         "bench_5090/summary.py", "bench_5090/run.py", "cuda_5090/experiment.py",
         "adaptive_5090/adaptive.py", "adaptive_5090/protocol.py", "adaptive_5090/driver.py",
         "adaptive_5090/selection.json", "batch_5090/010-D-bgl-profile.json", "batch_5090/stats.py",
         "host_5090/host.py", "host_5090/measure.py", "host_5090/report.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT)


def make(archive, mode):
    if git("status", "--porcelain=v1", "-uall"):
        raise ValueError("build from a clean checkout, place output outside Git")
    commit = git("rev-parse", "HEAD").decode().strip()
    files = {}
    local = LOCAL if mode=="dev" else LOCAL+("threads.json",)
    for path in [HERE / k for k in local] + [HERE.parent / k for k in OTHER]:
        key = path.relative_to(ROOT).as_posix()
        data = git("show", commit+":"+key)
        if data != path.read_bytes() or path.is_symlink() or path.name in files:
            raise ValueError(key)
        files[path.name] = data
    if sha(files["010-G-plan.json"]) != PLAN:
        raise ValueError("incorrect plan")
    plan = json.loads(files["010-G-plan.json"])
    for name, sig in plan["freeze"].items():
        if sha(files[Path(name).name]) != sig:
            raise ValueError("frozen dependency changed")
    inherited = json.loads(files["selection.json"])["sources"]
    inherited["stats.py"] = "14764d113db3d5e5d65b6f638fe8ed2a0a3543b9e163ed13740d04c6e40f7a8a"
    inherited["report.py"] = "a83e6a995f2d89b949d4f1e2d146b161063f4e90411ca21796b6fb18c7c0feac"
    for key in OTHER:
        name = Path(key).name
        if key not in plan["freeze"] and sha(files[name]) != inherited[name]:
            raise ValueError("changed helper: "+name)
    if mode=="fixed":
        freeze = json.loads(files["threads.json"])
        if freeze["sources"] != {k:sha(v) for k,v in files.items() if k!="threads.json"}:
            raise ValueError("trial source mismatch")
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
    import tempfile
    import sys
    with tempfile.TemporaryDirectory() as path:
        folder = Path(path)/"payload"
        folder.mkdir()
        for name, data in files.items():
            (folder/name).write_bytes(data)
        subprocess.run([sys.executable, "-I", "-B", str(folder/"trial.py"), "verify"],
                       check=True, cwd=path)
    print(commit, sha(archive.read_bytes()), archive.name, len(files))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("archive", type=Path)
    cli.add_argument("--mode",choices=["dev","fixed"],default="fixed")
    args = cli.parse_args()
    make(args.archive,args.mode)
