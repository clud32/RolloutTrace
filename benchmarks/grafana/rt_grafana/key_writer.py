"""Docker exec -i helper. A single already-open FIFO, only the verified Node reader."""
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

ROOT = Path("/app/rt")


def verify(fd, pid):
    s = os.fstat(fd)
    if not (stat.S_ISFIFO(s.st_mode) and s.st_uid == os.geteuid()
            and stat.S_IMODE(s.st_mode) == 0o600 and os.path.samestat(s, (ROOT/"once").lstat())):
        raise ValueError("private channel required")
    node = Path("/proc")/str(pid)
    if (node/"exe").resolve() != ROOT/"node" or (node/"cwd").resolve() != ROOT/"work":
        raise ValueError("not pinned node")
    argv = (node/"cmdline").read_bytes().split(b"\0")
    if argv[1:5] != [b"--import", b"/app/rt/meter.mjs",
                     b"/app/rt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js", b"headless"]:
        raise ValueError("wrong entry")
    readers = []
    for f in Path("/proc").glob("[0-9]*/fd/*"):
        if f.parts[2] == str(os.getpid()):
            continue
        try:
            if os.path.samestat(s, f.stat()):
                readers.append(int(f.parts[2]))
        except (ProcessLookupError, FileNotFoundError):
            continue
    if readers != [pid]:
        raise ValueError("reader mismatch")


def main():
    pid = int(sys.argv[1])
    for _ in range(100):
        try:
            fd = os.open(ROOT/"once", os.O_WRONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            break
        except OSError:
            time.sleep(.05)
    else:
        raise ValueError("reader timed out")
    try:
        time.sleep(.1)
        verify(fd, pid)
        print(json.dumps(dict(reader=pid, verified=True, inode=os.fstat(fd).st_ino)), flush=True)
        data = sys.stdin.buffer.read(128)
        if not re.fullmatch(rb"sk-[A-Za-z0-9_-]{24,120}", data):
            raise ValueError("invalid channel")
        verify(fd, pid)
        (ROOT/"once").unlink()
        if os.write(fd, data) != len(data):
            raise ValueError("short delivery")
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
