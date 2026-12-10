"""Generate fixed-rate loopback HTTP traffic and retain native and collector evidence."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
from datetime import timedelta
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
from threading import BoundedSemaphore, Event, Lock, Thread
from time import perf_counter, sleep

from replay import canonical, digest, stamp, utc
from test_service import LISTEN, PATH, artifact_identity

GIB = 1024**3
LIMIT = 256 * 1024**2
INFLIGHT = 8
SCHEDULE = (("smoke", 1, 5), ("warm", 5, 60), ("sustain", 20, 300))
DEVELOPMENT = (("smoke", 1, 2), ("warm", 5, 2), ("sustain", 20, 3))
CASES = (("RTLIVE-006-H", False), ("RTLIVE-006-R", True))
SERVER = Path(__file__).with_name("test_service.py")


class StopRun(RuntimeError):
    pass


class Rows:
    def __init__(self, path):
        self.file = path.open("xb", buffering=0)
        self.lock = Lock()

    def add(self, row):
        value = canonical(row)
        if len(value) > 8192:
            raise StopRun("oversized_capture_record")
        with self.lock:
            self.file.write(value)

    def close(self):
        self.file.close()


def save(path, obj):
    path.write_bytes(canonical(obj))


def read_rows(path):
    with path.open("rb") as handle:
        return [json.loads(line) for line in handle if line.strip()]


class Memory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (key, ctypes.c_uint64) for key in ("total", "available", "page", "page_free", "virtual", "virtual_free", "extended")]


class ProcessMemory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (key, ctypes.c_size_t) for key in ("peak", "working", "peak_paged", "paged", "peak_nonpaged", "nonpaged",
                                         "pagefile", "peak_pagefile")]


def memory_state():
    sample = Memory()
    sample.length = ctypes.sizeof(sample)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(sample)):
        raise OSError("GlobalMemoryStatusEx failed")
    return sample.available, sample.total


def cpu_ticks():
    values = [wintypes.FILETIME() for _ in range(3)]
    if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(x) for x in values)):
        return None
    idle, kernel, user = [(x.dwHighDateTime << 32) | x.dwLowDateTime for x in values]
    return idle, kernel + user


def process_memory(pid):
    psapi = ctypes.WinDLL("psapi")
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD)
    handle = kernel.OpenProcess(0x0410, False, pid)
    if not handle:
        return None
    try:
        counters = ProcessMemory()
        counters.length = ctypes.sizeof(counters)
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.length):
            return {"working_set_bytes": counters.working, "peak_working_set_bytes": counters.peak}
        return None
    finally:
        kernel.CloseHandle(handle)


def capture_bytes(root):
    directory = root.resolve()
    if os.name == "nt":
        directory = Path("\\\\?\\" + str(directory))
    directories = [directory]
    size = 0
    while directories:
        current = directories.pop()
        try:
            entries = os.scandir(current)
        except FileNotFoundError:
            if current == directory:
                raise
            continue
        with entries as scanned:
            for entry in scanned:
                try:
                    metadata = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    # Queue/DSH may atomically publish or remove temporary artifacts during enumeration.
                    continue
                mode = metadata.st_mode
                if stat.S_ISREG(mode):
                    size += metadata.st_size
                elif stat.S_ISDIR(mode) and getattr(metadata, "st_reparse_tag", 0) != getattr(
                        stat, "IO_REPARSE_TAG_MOUNT_POINT", None):
                    directories.append(Path(entry.path))
    return size


class Guard:
    def __init__(self, root, output):
        self.root = root
        self.output = output
        self.should_stop = Event()
        self.done = Event()
        self.lock = Lock()
        self.reason = None
        self.service = None
        self.last_cpu = None

    def stop(self, reason):
        with self.lock:
            if self.reason is None:
                self.reason = reason
                self.should_stop.set()

    def sample(self, lag=0):
        free, total = memory_state()
        volume = shutil.disk_usage(self.root)
        size = capture_bytes(self.root)
        current = cpu_ticks()
        cpu = None
        if current and self.last_cpu:
            idle, elapsed = (after - before for after, before in zip(current, self.last_cpu))
            cpu = 100.0 * (elapsed - idle) / elapsed if elapsed > 0 else None
        self.last_cpu = current
        service = self.service
        sample = {"time_utc": stamp(), "available_bytes": free, "total_bytes": total, "disk_free_bytes": volume.free,
                  "artifacts_bytes": size, "host_cpu_busy_percent": cpu, "sampling_lag_s": round(lag, 6),
                  "driver_pid": os.getpid(), "driver_memory": process_memory(os.getpid()),
                  "service_pid": service.pid if service else None,
                  "service_memory": process_memory(service.pid) if service else None}
        self.output.add(sample)
        if free < GIB or volume.free < GIB:
            self.stop("resource_protection")
        if size >= LIMIT:
            self.stop("artifact_cap")
        if service and service.poll() is not None and service.returncode != 0:
            self.stop("service_exit")
        return sample

    def monitor(self):
        target = perf_counter()
        delayed_checks = 0
        try:
            while not self.done.is_set():
                lag = max(0.0, perf_counter() - target)
                delayed_checks = delayed_checks + 1 if lag > 0.75 else 0
                self.sample(lag)
                if delayed_checks >= 3:
                    self.stop("sustained_scheduler_stall")
                target = max(target + 2, perf_counter())
                if self.done.wait(max(0, target - perf_counter())):
                    break
        except (OSError, StopRun) as error:
            self.stop("resource_monitor_io_" + type(error).__name__)


class Collector:
    def __init__(self, path, out, guard):
        self.path, self.out, self.guard = path, out, guard
        self.done = Event()
        self.offset = 0
        self.thread = Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        try:
            with self.path.open("rb") as handle:
                while True:
                    line = handle.readline()
                    first_read = stamp()
                    if line.endswith(b"\n"):
                        row = json.loads(line)
                        self.out.add({"raw_file": self.path.name, "raw_offset": self.offset, "raw_bytes": len(line),
                                      "raw_sha256": digest(line), "first_read_at": first_read, "event": row})
                        self.offset += len(line)
                        continue
                    handle.seek(self.offset)
                    if self.done.is_set():
                        if line:
                            raise OSError("Incomplete native log record after shutdown")
                        if self.offset == self.path.stat().st_size:
                            return
                        continue
                    self.done.wait(0.02)
        except (OSError, ValueError, StopRun):
            self.guard.stop("collector_io_failure")

    def close(self):
        self.done.set()
        self.thread.join(timeout=5)
        if self.thread.is_alive() or self.offset != self.path.stat().st_size:
            self.guard.stop("collector_incomplete")


def expect_port_closed(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(0.5)
        return client.connect_ex((LISTEN, port)) != 0


def boot(case_root, cfg, logs, guard, role):
    configuration = case_root / f"{role}-deployment.json"
    raw = case_root / f"{role}-server.ndjson"
    save(configuration, cfg)
    with (case_root / f"{role}-stderr.txt").open("xb") as stderr:
        launch = [sys._base_executable, "-B", str(SERVER.resolve()), "--config", str(configuration), "--raw-log", str(raw)]
        proc = subprocess.Popen(launch, cwd=case_root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        result = []
        reader = Thread(target=lambda: result.append(proc.stdout.readline(8192)), daemon=True)
        reader.start()
        reader.join(timeout=8)
        if reader.is_alive() or not result or not result[0]:
            raise StopRun("service_start_failed")
        started = json.loads(result[0])
        checks = {"artifact": started["artifact_id"] == artifact_identity(SERVER.read_bytes(), configuration.read_bytes()),
                  "config": started["deployment"] == cfg, "pid": started["pid"] == proc.pid, "bind": started["bind"] == LISTEN}
        if not all(checks.values()):
            save(case_root / f"{role}-startup-error.json", {"validation": checks, "launched_pid": proc.pid, "start": started})
            raise StopRun("service_deployment_identity_mismatch")
        guard.service = proc
        collector = Collector(raw, logs, guard)
        save(case_root / f"{role}-start.json", started)
        return proc, collector, started
    except BaseException:
        proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
        raise


def shutdown(proc, collector, started, guard, case_root, role):
    try:
        proc.stdin.close()
        code = proc.wait(timeout=6)
        outcome = "exited"
    except (OSError, subprocess.TimeoutExpired):
        proc.kill()
        code = proc.wait(timeout=4)
        outcome = "forced_stop"
    finally:
        guard.service = None
        proc.stdout.close()
        collector.close()
    outcome_record = {"pid": proc.pid, "code": code, "outcome": outcome, "port": started["port"],
                      "port_closed": expect_port_closed(started["port"]), "at": stamp()}
    save(case_root / f"{role}-exit.json", outcome_record)
    if code != 0 or not outcome_record["port_closed"] or outcome != "exited":
        guard.stop("service_cleanup_failed")


def drive_phase(case_id, started, phase, rate, duration, requests, guard):
    begin, utc_start = perf_counter(), utc(stamp())
    states = []
    slots = BoundedSemaphore(INFLIGHT)
    state_lock = Lock()
    inflight = max_inflight = 0

    def record(row):
        with state_lock:
            states.append(row)
        requests.add(row)

    def send(row):
        nonlocal inflight
        client = HTTPConnection(LISTEN, started["port"], timeout=3)
        before = perf_counter()
        row["sent_at"] = stamp()
        try:
            client.request("GET", PATH, headers={"X-Request-ID": row["request_id"]})
            reply = client.getresponse()
            body = reply.read(4096)
            row.update(result="http_response", status=reply.status, artifact_id=reply.getheader("X-RolloutTrace-Artifact"),
                       body=json.loads(body))
        except TimeoutError as error:
            row.update(result="timeout", error=type(error).__name__)
        except (OSError, HTTPException, ValueError) as error:
            row.update(result="connection_or_protocol_failure", error=type(error).__name__)
        finally:
            row.update(finished_at=stamp(), client_ms=round((perf_counter() - before) * 1000, 6))
            client.close()
            with state_lock:
                inflight -= 1
            slots.release()
            try:
                record(row)
            except (OSError, StopRun):
                guard.stop("request_record_io")

    with ThreadPoolExecutor(max_workers=INFLIGHT, thread_name_prefix="loopback") as executor:
        for index in range(rate * duration):
            due = begin + index / rate
            if guard.should_stop.wait(max(0, due - perf_counter())):
                break
            row = {"phase": phase, "slot": index, "request_id": f"{case_id}-{phase}-{index:05d}",
                   "planned_at": (utc_start + timedelta(seconds=index / rate)).isoformat(timespec="microseconds").replace("+00:00", "Z")}
            if perf_counter() - due >= 1 / rate:
                record({**row, "result": "not_sent_driver_late"})
            elif not slots.acquire(blocking=False):
                record({**row, "result": "not_sent_inflight_limit"})
            else:
                with state_lock:
                    inflight += 1
                    max_inflight = max(max_inflight, inflight)
                executor.submit(send, row)
        guard.should_stop.wait(max(0, begin + duration - perf_counter()))
        stopped_at = perf_counter()
        ended_at = stamp()
    outcome = Counter(row["result"] for row in states)
    return {"phase": phase, "planned_rate": rate, "planned_duration_s": duration, "planned": rate * duration,
            "phase_start": utc_start.isoformat(timespec="microseconds").replace("+00:00", "Z"),
            "phase_end": ended_at, "elapsed_schedule_s": round(stopped_at - begin, 6),
            "max_inflight": max_inflight, "driver_outcomes": dict(outcome), "stopped_before_slot": rate * duration - len(states)}


def summarize(case_root, phases):
    collected = read_rows(case_root / "collected.ndjson")
    requests = read_rows(case_root / "requests.ndjson")
    expected = {row["request_id"]: row for row in requests}
    counts = defaultdict(list)
    for row in collected:
        event = row["event"]
        if event["type"] != "request":
            continue
        request = expected.get(event["request_id"])
        if request is None:
            raise StopRun("unmatched_server_request")
        counts[request["phase"]].append(row)
    found = {row["event"]["request_id"]: row for rows in counts.values() for row in rows}
    if len(found) != sum(map(len, counts.values())):
        raise StopRun("duplicate_native_request_id")
    for row in requests:
        if row["result"] == "http_response":
            event = found.get(row["request_id"], {}).get("event", {})
            if (event.get("status"), event.get("artifact_id")) != (row["status"], row["artifact_id"]):
                raise StopRun("response_server_log_mismatch")
    for stage in phases:
        matching = counts[stage["phase"]]
        matched_client = [row for row in requests if row["phase"] == stage["phase"]]
        start = utc(stage["phase_start"])
        seconds = Counter(int((utc(row["event"]["event_time"]) - start).total_seconds()) for row in matching)
        latencies = sorted(r["event"]["handler_ns"] / 1_000_000 for r in matching)
        p95 = latencies[(len(latencies) * 95 + 99) // 100 - 1] if latencies else None
        time_values = [r["event"]["event_time"] for r in matching]
        stage.update(first_server_at=min(time_values, default=None), last_server_at=max(time_values, default=None),
                     server_latency_p95_ms=p95, sent=sum("sent_at" in r for r in matched_client), service_received=len(matching),
                     response_statuses=dict(Counter(str(r["status"]) for r in matched_client if r["result"] == "http_response")),
                     log_statuses=dict(Counter(str(r["event"]["status"]) for r in matching)),
                     server_log_lines=len(matching), raw_request_bytes=sum(r["raw_bytes"] for r in matching),
                     actual_rate=len(matching) / stage["elapsed_schedule_s"] if stage["elapsed_schedule_s"] else 0,
                     per_second_service={str(i): seconds[i] for i in sorted(set(range(stage["planned_duration_s"])) | seconds.keys())})
    return collected, requests


def gate(case_root, phase, expected, guard):
    # Compare each milestone while the service is running and the collector is live.
    # Smoke verifies the five probe identities; warm verifies actual responses and collector agreement.
    newest = perf_counter() + 1.5
    while True:
        try:
            values = [r for r in read_rows(case_root / "requests.ndjson") if r["phase"] == phase["phase"]]
            raw_ids = {r["event"]["request_id"] for r in read_rows(case_root / "collected.ndjson")
                       if r["event"]["type"] == "request"}
        except ValueError:
            values, raw_ids = [], set()
        valid = [r for r in values if r["result"] == "http_response" and r["status"] == expected and
                 r["request_id"] in raw_ids]
        responses = sum(r["result"] == "http_response" for r in values)
        minimum = 1 if phase["phase"] == "warm" else phase["planned"]
        if len(valid) == responses and responses >= minimum or guard.should_stop.is_set():
            break
        if perf_counter() >= newest:
            guard.stop(f"{phase['phase']}_gate_incomplete")
            break
        sleep(0.025)


def capture_case(root, case_id, controlled, schedule):
    case_root = root / case_id
    case_root.mkdir()
    logs = Rows(case_root / "collected.ndjson")
    requests = Rows(case_root / "requests.ndjson")
    resource = Rows(case_root / "resources.ndjson")
    guard = Guard(root.parent, resource)
    phases = []
    monitoring = Thread(target=guard.monitor, daemon=True)
    monitoring.start()
    expected = 503 if controlled else 200
    try:
        for role, stages, config, status in (
            ("baseline", [("baseline", 1, 5 if schedule == SCHEDULE else 2)], "configured", 200),
            ("candidate", schedule, "missing" if controlled else "configured", expected),
        ):
            if guard.should_stop.is_set():
                break
            cfg = {"case_id": case_id, "deployment_id": f"{case_id}-{role}", "version": role, "tax_trust_root": config}
            proc, collector, started = boot(case_root, cfg, logs, guard, role)
            try:
                for name, rate, duration in stages:
                    if guard.should_stop.is_set():
                        break
                    phase = drive_phase(case_id, started, name, rate, duration, requests, guard)
                    phases.append(phase)
                    save(case_root / f"phase-{name}.json", phase)
                    print(f"{case_id} {name}: {phase['driver_outcomes']}", flush=True)
                    if name != "sustain":
                        gate(case_root, phase, status, guard)
            finally:
                shutdown(proc, collector, started, guard, case_root, role)
    except KeyboardInterrupt:
        guard.stop("operator_interrupted")
    except (OSError, ValueError, StopRun, subprocess.SubprocessError) as error:
        guard.stop(f"capture_{type(error).__name__}_{error}")
    finally:
        guard.done.set()
        monitoring.join(timeout=5)
        for sink in (requests, logs, resource):
            sink.close()
        save(case_root / "capture-stop.json", {"reason": guard.reason, "recorded_at": stamp()})
    try:
        _, observations = summarize(case_root, phases)
    except (OSError, KeyError, ValueError, StopRun) as error:
        guard.stop(f"validation_{type(error).__name__}_{error}")
        observations = []
    candidate = next((phase for phase in phases if phase["phase"] == "sustain"), None)
    complete = not guard.reason and candidate and candidate["elapsed_schedule_s"] >= candidate["planned_duration_s"]
    sources = {path.name: {"size": path.stat().st_size, "sha256": digest(path.read_bytes())}
               for path in sorted(case_root.glob("*")) if path.is_file()}
    payload = {"case_id": case_id, "result": "captured" if complete else "partial", "stop_reason": guard.reason,
               "phases": phases, "collected_files": sources, "controlled_case": controlled,
               "aggregate_available_at": stamp()}
    save(case_root / "capture.json", payload)
    if complete:
        responded = [r for r in observations if r["phase"] == "sustain" and r["result"] == "http_response"]
        chosen = next((r for r in responded if r["status"] >= 500), None) if controlled else (responded[0] if responded else None)
        if chosen:
            now = stamp()
            save(case_root / "event.json", {"case_id": case_id, "generated_at": now, "source": "rollouttrace-loopback-test",
                                            "kind": "http_5xx_monitor" if controlled else "deployment_verification",
                                            "basis_request_id": chosen["request_id"], "basis_http_status": chosen["status"],
                                            "candidate_deployment_id": f"{case_id}-candidate"})
        else:
            payload.update(result="partial", stop_reason="monitor_alert_precondition_unmet")
            save(case_root / "capture.json", payload)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--case", choices=[case for case, _ in CASES])
    opts = parser.parse_args()
    root = opts.out.resolve()
    root.mkdir()
    lock = {"programs": {p.name: digest(p.read_bytes()) for p in (Path(__file__), SERVER)},
            "development": opts.development, "schedule": DEVELOPMENT if opts.development else SCHEDULE,
            "listen": LISTEN, "max_inflight": INFLIGHT, "request_timeout_s": 3,
            "window_rule": "Case baseline deployment start through actual event emission; preserve baseline and smoke, plus last 20 s of sustained if full log file exceeds case file limit"}
    save(root / "plan.json", lock)
    sample = []
    for index in range(2):
        if index:
            sleep(1.5)
        available, total = memory_state()
        sample.append({"at": stamp(), "available_bytes": available, "host_total_bytes": total,
                       "disk_free_bytes": shutil.disk_usage(root).free})
    save(root / "prestart-resources.json", sample)
    if any(min(s["available_bytes"], s["disk_free_bytes"]) < 2 * GIB for s in sample):
        print("Protected: insufficient pre-start resources", flush=True)
        return 3
    results = []
    for case, fault in CASES:
        if opts.case and opts.case != case:
            continue
        result = capture_case(root, case, fault, DEVELOPMENT if opts.development else SCHEDULE)
        results.append({"case": case, "state": result["result"], "stop_reason": result["stop_reason"],
                        "sustain": next((phase["service_received"] for phase in result["phases"]
                                         if phase["phase"] == "sustain" and "service_received" in phase), None)})
        save(root / "capture-summary.json", results)
        if result["result"] != "captured":
            print(f"{case} stopped: {result['stop_reason']}", flush=True)
            return 3
    print(results, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
