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


# Only the pinned DSH client issues the request. Reserve separately for each
# transport attempt, without refunds or relying on response usage or cache hits.
TRANSPORT = r"""
import { openSync, writeSync, fsyncSync, closeSync } from "node:fs";
const remoteFetch = globalThis.fetch;
const probe = process.env.RT_GUARD_ONLY === "1";
const limit = Number(process.env.RT_PRODUCT_MICROCNY);
if (!probe && !(Number.isSafeInteger(limit) && limit > 0 && limit <= 20000000))
  throw new Error("Product reservation missing");
const file = openSync(new URL("./reservations.ndjson", import.meta.url), "wx", 0o600);
let held = 0;
let request = 0;
async function metered(url, opts) {
  if (probe) throw new Error("Network disabled during guard");
  if (String(url) === "https://api.deepseek.com/models" && opts?.method === "GET"
      && opts.redirect === "error") return remoteFetch(url, opts);
  if (String(url) !== "https://api.deepseek.com/anthropic/v1/messages" ||
      opts?.method !== "POST" || opts.redirect !== "error" || typeof opts.body !== "string")
    throw new Error("Unexpected DSH destination");
  const body = JSON.parse(opts.body);
  if (body.model !== "deepseek-flash" || body.stream !== true ||
      !Number.isSafeInteger(body.max_tokens) || body.max_tokens < 1 || body.max_tokens > 256000)
    throw new Error("Unexpected DSH billing scope");
  // Full 1,048,576 input at CNY 1/M plus 256,000 output at CNY 4/M.
  // Double the entire bound and do not release any part during this session.
  const cost = 2 * (1048576 + 4 * 256000);
  const allowed = held + cost <= limit;
  if (allowed) held += cost;
  const event = {utc:new Date().toISOString(),request:++request,allowed,held_microcny:held,
                 limit_microcny:limit,max_tokens:body.max_tokens,model:body.model};
  const bytes = Buffer.from(JSON.stringify(event) + "\n");
  if (writeSync(file, bytes) !== bytes.length) throw new Error("Meter write failed");
  fsyncSync(file);
  if (!allowed) throw new Error("Product budget exhausted");
  return remoteFetch(url, opts);
}
Object.defineProperty(globalThis, "fetch", { value:metered, configurable:false, writable:false });
process.once("exit", () => closeSync(file));
"""


def meter(profile, env, root):
    if env.get("RT_GUARD_ONLY") != "1":
        amount = os.environ.get("RT_PRODUCT_MICROCNY", "")
        require(amount.isdecimal() and len(amount) <= 8 and 4145152 <= int(amount) <= 20000000,
                "dsh_model_unavailable", "Reserve the product share before launch")
        env["RT_PRODUCT_MICROCNY"] = amount
    path = root / "meter.mjs"
    with path.open("x", encoding="utf-8", newline="\n") as dest:
        dest.write(TRANSPORT)
    profile["meter"] = path.resolve().as_uri()
