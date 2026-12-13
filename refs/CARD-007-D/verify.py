"""Recompute the CARD-007-D paired timing table without CUDA or private inputs."""

import csv
import math
import random
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median

CPU = ("sqlite", "cpp1", "cpp4")
GPU = ("copy", "resident")
TESTS = {
    "Q1": ("full", "start", "middle", "tail", "empty", "edge"),
    "Q2": ("1", "4", "16"),
}
DIGEST = "54b5d8744c461cd7be6ac737a34ccfb2ac21917f392713971bcf38f528620806"


def load():
    data = Path(__file__).with_name("timings.csv").read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected timings.csv digest")
    groups = defaultdict(dict)
    for row in csv.DictReader(data.decode("ascii").splitlines()):
        key = (int(row["rows"]), row["view"], row["query"], row["window_or_batch"])
        n = int(row["trial"])
        times = {name: int(row[name + "_ns"]) for name in CPU + GPU}
        if n in groups[key] or min(times.values()) <= 0:
            raise ValueError((key, n))
        groups[key][n] = times
    expected = {(size, view, q, test) for size in (100_000, 1_000_000)
                for view in ("original", "same") for q in TESTS for test in TESTS[q]}
    if set(groups) != expected or any(set(group) != set(range(1, 31)) for group in groups.values()):
        raise ValueError("Incomplete matrix")
    return groups


def rank(values, probability):
    return sorted(values)[math.ceil(probability * len(values)) - 1]


def paired(cpu, gpu):
    saved = [1 - g / c for c, g in zip(cpu, gpu, strict=True)]
    rng = random.Random(7007)
    bootstrap = [median(rng.choices(saved, k=len(saved))) for _ in range(10_000)]
    mid = median(saved)
    low, high = rank(bootstrap, .025), rank(bootstrap, .975)
    passed = mid >= .20 and low > 0 and rank(gpu, .95) <= rank(cpu, .95)
    return mid, low, high, passed


def results():
    for key, group in sorted(load().items()):
        times = {name: [group[n][name] for n in range(1, 31)] for name in CPU + GPU}
        best = min(CPU, key=lambda name: median(times[name]))
        for mode in GPU:
            cpu, gpu = times[best], times[mode]
            yield key, best, mode, cpu, gpu, paired(cpu, gpu)


if __name__ == "__main__":
    print("rows view query window_or_batch cpu gpu  CPU_P50/P95_us  GPU_P50/P95_us  saved [95% CI]  gate")
    for case, best, mode, cpu, gpu, (mid, low, high, passed) in results():
        print(*case, best, mode,
              *(f"{rank(v, .5)/1000:.3f}/{rank(v, .95)/1000:.3f}" for v in (cpu, gpu)),
              f"{mid:.2%} [{low:.2%}, {high:.2%}]", "PASS" if passed else "FAIL")
