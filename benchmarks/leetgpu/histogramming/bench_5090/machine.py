"""Linux-only resource observations. Invoke only inside a released measurement."""
import csv
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time

from summary import require

MIB = 1 << 20


def read(path):
    p = Path(path)
    return p.read_text().strip() if p.is_file() else None


def host():
    info = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in ("MemTotal", "MemAvailable"):
            info[key] = int(value.split()[0]) * 1024
    for field in ("memory.max", "memory.current", "cpu.max", "cpu.stat",
                  "memory/memory.limit_in_bytes", "memory/memory.usage_in_bytes",
                  "cpu/cpu.cfs_quota_us", "cpu/cpu.cfs_period_us"):
        info[field] = read("/sys/fs/cgroup/" + field)
    free = info["MemAvailable"]
    for limit, used in (("memory.max", "memory.current"),
                        ("memory/memory.limit_in_bytes", "memory/memory.usage_in_bytes")):
        if info[limit] and info[limit].isdigit() and info[used]:
            free = min(free, int(info[limit]) - int(info[used]))
    info.update(host_available=free, disk_free=shutil.disk_usage(".").free)
    return info


def smi(kind, fields):
    args = ["nvidia-smi", "--query-" + kind + "=" + fields, "--format=csv,noheader,nounits"]
    text = subprocess.check_output(args, text=True, timeout=8)
    return [dict(zip(fields.split(","), row, strict=True))
            for row in csv.reader(text.splitlines(), skipinitialspace=True) if row]


def observe():
    rows = smi("gpu", "index,uuid,name,driver_version,memory.total,memory.free,"
               "utilization.gpu,utilization.memory,power.draw,clocks.current.sm")
    require(len(rows) == 1, "need a single visible device")
    gpu = rows[0]
    gpu["device_hash"] = hashlib.sha256(gpu.pop("uuid").encode()).hexdigest()
    jobs = smi("compute-apps", "pid,used_memory")
    return dict(time_ns=time.time_ns(), gpu=gpu, compute=jobs, host=host(),
                exclusive="unknown")


def check(state, p, n, device_hash=None):
    gpu = state["gpu"]
    require(gpu["name"] == p["gpu"] and gpu["device_hash"] == (device_hash or gpu["device_hash"]),
            "GPU changed")
    own = {str(os.getpid())}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("NSpid:"):
            own.update(line.split()[1:])
    require(all(job["pid"] in own for job in state["compute"]), "other or unknown compute task")
    # Conservative headroom for two int32 inputs, temporary tensors and framework contexts.
    require(int(gpu["memory.free"]) * MIB >= 12 * n + 1024 * MIB, "GPU memory margin")
    require(state["host"]["host_available"] >= 4 * n + 256 * MIB, "host memory margin")
    require(state["host"]["disk_free"] >= 128 * MIB, "disk margin")


def memory(torch):
    free, total = torch.cuda.mem_get_info()
    allocated = torch.cuda.memory_allocated()
    reserved = torch.cuda.memory_reserved()
    return dict(free_bytes=free, total_bytes=total, allocated_bytes=allocated,
                reserved_bytes=reserved, peak_bytes=torch.cuda.max_memory_allocated(),
                peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                outside_allocator_estimate=total - free - reserved)
