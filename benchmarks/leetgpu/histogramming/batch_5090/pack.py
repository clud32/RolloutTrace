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
PLAN = "16e527905297497683bfa7e9905539da5132a9dfb681fdf828e5572609fca075"
LOCAL = ("batch.py", "stats.py", "010-D-plan.json", "010-D-bgl-profile.json")
OTHER = ("cuda_5090/candidate.py", "cuda_5090/histogram.cu", "cuda_5090/freeze.json",
         "bench_5090/cub.cu", "bench_5090/bridge.py", "bench_5090/machine.py", "bench_5090/summary.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT)


def make(archive):
    if git("status", "--porcelain=v1", "-uall"):
        raise ValueError("build from a clean checkout, place output outside Git")
    commit = git("rev-parse", "HEAD").decode().strip()
    files = {}
    for path in [HERE / k for k in LOCAL] + [HERE.parent / k for k in OTHER]:
        key = path.relative_to(ROOT).as_posix()
        data = git("show", commit+":"+key)
        if data != path.read_bytes() or path.is_symlink() or path.name in files:
            raise ValueError(key)
        files[path.name] = data
    if sha(files["010-D-plan.json"]) != PLAN:
        raise ValueError("incorrect plan")
    plan = json.loads(files["010-D-plan.json"])
    for name, sig in plan["frozen"].items():
        if sha(files[Path(name).name]) != sig:
            raise ValueError("frozen dependency changed")
    if sha(files["010-D-bgl-profile.json"]) != plan["profile_sha256"]:
        raise ValueError("incorrect profile")
    files["BUILD.json"] = (json.dumps({"commit": commit, "base": plan["base"],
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
    make(cli.parse_args().archive)
