"""Build an offline transfer candidate. This never connects or starts CUDA."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

REPO = Path(__file__).resolve().parents[2]
CARD = REPO / "scratch/card-007"
SOURCE = CARD / "007-d-pre/20261214-005721"
CLOUD = "/root/autodl-tmp/rollouttrace/007-d"


def require(value):
    if not value:
        raise ValueError("GPU replay identity or isolation mismatch")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_root(path, expected, active):
    require(path == expected and path.resolve(strict=True) == expected)
    require(not active and not (path / "run.lock").exists())
    for p in path.rglob("*"):
        require(not p.is_symlink() and p.resolve(strict=True).is_relative_to(path))


def adapt(source, run):
    require(re.fullmatch(r"\d{8}-\d{6}", run))
    prefix = source.index("assert base.is_relative_to")
    suffix = source.index("fcntl.flock", prefix)
    imports = source.index("sys.path.insert")
    frozen = f"{CLOUD}/{run}/gpu"
    block = f"""
def require(value):
 if not value:raise RuntimeError('untrusted GPU replay root or competing job')
def conflicts():
 for p in P('/proc').glob('[0-9]*'):
  if p.name==str(os.getpid()):continue
  try:
   for name in ('cwd','exe'):
    target=(p/name).resolve(strict=True)
    if target.is_relative_to(P('/root/autodl-tmp/rollouttrace')):return True
  except (FileNotFoundError,ProcessLookupError):continue
 return False
expected=P({frozen!r})
require(__debug__ and sys.argv[1:]==['paired3'] and P(__file__).absolute()==expected/'src/replay.py')
for item in (base,*base.parents):
 require(not item.is_symlink() and item.stat().st_uid==0 and not (item.stat().st_mode & 0o022))
"""
    import inspect
    block += inspect.getsource(check_root)
    block += "\ncheck_root(base,expected,conflicts())\nlock=(base/'run.lock').open('x')\n"
    out = source[:imports] + block + source[imports:prefix] + source[suffix:]
    first = out.index("assert not (base.parent.parent/'007-d')")
    last = out.index("assert cfg['allocation']", first)
    out = out[:first] + "require(not conflicts())\n" + out[last:]
    compile(out, "replay.py", "exec")
    return out


def prepare(run):
    require(re.fullmatch(r"\d{8}-\d{6}", run))
    workspace = CARD / "007-d" / run / "gpu"
    require(workspace.is_dir() and workspace.resolve() == workspace)
    dest = workspace / "candidate"
    lock = json.loads((CARD / "manifest-007-D-v3.json").read_bytes())["gpu_replay"]
    names = json.loads((SOURCE / "files.json").read_bytes())
    require(names == lock["allowlisted_source_inputs"] and len(names) == 11)
    require(lock["allowed_modified_source"] == ["src/replay.py"])
    require(all((SOURCE / n).resolve().is_relative_to(SOURCE) and digest(SOURCE / n) == h
                for n, h in names.items()))
    dest.mkdir(mode=0o700)
    for n in names:
        p = dest / n
        p.parent.mkdir(exist_ok=True)
        if n == "src/replay.py":
            p.write_bytes(adapt((SOURCE / n).read_text(encoding="utf-8"), run).encode())
        else:
            shutil.copyfile(SOURCE / n, p)
    updated = {n: digest(dest / n) for n in names}
    require([n for n in names if names[n] != updated[n]] == ["src/replay.py"])
    (dest / "files.json").write_bytes(json.dumps(updated, sort_keys=True, indent=2).encode())
    print("11 inputs verified, only src/replay.py adapted", digest(dest / "files.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    prepare(parser.parse_args().run)
