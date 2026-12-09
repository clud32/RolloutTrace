"""Cross-process local leases. Closing a handle or exiting releases its slot."""
from contextlib import contextmanager
import errno
import os
from time import monotonic_ns, sleep

from replay import Rejected

if os.name == "nt":
    import msvcrt

    def change(handle, lock):
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK if lock else msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def change(handle, lock):
        mode = fcntl.LOCK_EX | fcntl.LOCK_NB if lock else fcntl.LOCK_UN
        fcntl.flock(handle.fileno(), mode)


@contextmanager
def slot(directory, names, *, deadline_ns=None, code="worker_busy"):
    directory.mkdir(parents=True, exist_ok=True)
    while True:
        for name in names:
            with (directory / name).open("a+b") as handle:
                try:
                    change(handle, True)
                except OSError as error:
                    if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    continue
                try:
                    yield name
                finally:
                    change(handle, False)
                return
        if deadline_ns is None or monotonic_ns() >= deadline_ns:
            raise Rejected(code, "No local process slot available")
        sleep(min(0.01, max(0, (deadline_ns - monotonic_ns()) / 1e9)))
