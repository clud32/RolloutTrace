"""Explicit Linux-only binding for the pre-installed CARD-007-C runtime."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from replay import Rejected, require

SPEC = json.loads(Path(__file__).with_name("runtime-linux-lock.json").read_bytes())
ROOT = Path(SPEC["runtime_root"])


def check(condition):
    require(condition, "dsh_runtime_unavailable", "Unverified Linux DSH runtime")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def mapping_digest(items):
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


def verify_tree(folder):
    files, links = {}, {}
    check(folder.is_dir() and folder.resolve() == folder)
    for entry in folder.rglob("*"):
        rel = entry.relative_to(folder).as_posix()
        if entry.is_symlink():
            target = entry.resolve(strict=True)
            check(target.is_relative_to(folder) and target.is_dir())
            links[rel] = target.relative_to(folder).as_posix()
        elif not entry.is_dir():
            check(entry.is_file())
            files[rel] = digest(entry)
    check(len(files) == SPEC["file_count"] and mapping_digest(files) == SPEC["tree_sha256"])
    check(len(links) == SPEC["links_count"] and mapping_digest(links) == SPEC["links_sha256"])


def configuration(value, lock):
    require(value == {"runtime": "linux-7c", "provider": lock["provider"], "model": lock["model"],
                      "model_authorized": True} and value.get("model_authorized") is True,
            "dsh_model_unavailable", "Expected the approved Linux headless model")
    check(sys.platform == "linux" and sys.version.split()[0] == lock["python"])
    check(Path(sys.executable) == ROOT.parent / "venv/bin/python")
    check(ROOT.resolve(strict=True) == ROOT)
    node, folder = ROOT / "node/bin/node", ROOT / "dsh"
    check(node.resolve(strict=True) == node and digest(node) == SPEC["node_sha256"])
    verify_tree(folder)
    for package in lock["dsh_packages"]:
        meta = json.loads((folder / "node_modules" / package / "package.json").read_bytes())
        check(meta["name"] == package and meta["version"] == lock["dsh_version"])
    cli = folder / SPEC["cli"]
    check(cli.resolve(strict=True) == cli)
    return {"exe": node, "cli": cli, "linux": True}


def probe(profile, directory, env, lock):
    check("DEEPSEEK_API_KEY" not in env and not (directory / ".env").exists())
    script = """const r = require('node:module').createRequire(process.env.RT_EMBEDDED_CLI);
    console.log(JSON.stringify([process.versions.node,r.resolve('acorn'),r.resolve('@deepseek-ai/dsh-ptc-runtime')]))"""
    try:
        res = subprocess.run([str(profile["exe"]), "-e", script], env=env, cwd=directory, timeout=8,
                             stdin=subprocess.DEVNULL, capture_output=True, check=True, start_new_session=True)
        actual = json.loads(res.stdout)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise Rejected("dsh_runtime_unavailable", "Linux module probe failed") from exc
    check(actual == [lock["node_version"], str(ROOT / "dsh" / SPEC["acorn"]), str(ROOT / "dsh" / SPEC["ptc"])])
    return actual


def read_key():
    """Consume a single, inherited host pipe only after all uncredentialed checks."""
    error = "A dedicated one-shot credential pipe is required"
    value = os.environ.pop("RT_PRODUCT_KEY_FD", "")
    require(value.isdecimal() and len(value) <= 6 and int(value) >= 3, "dsh_model_unavailable", error)
    fd = int(value)
    try:
        import select
        with os.fdopen(fd, "rb", buffering=0) as pipe:
            require(stat.S_ISFIFO(os.fstat(fd).st_mode) and select.select([pipe], [], [], 1)[0],
                    "dsh_model_unavailable", error)
            raw = pipe.read(513)
    except (OSError, ValueError):
        raise Rejected("dsh_model_unavailable", error) from None
    require(re.fullmatch(rb"[!-~]{16,512}", raw or b""), "dsh_model_unavailable", error)
    return raw.decode("ascii")
