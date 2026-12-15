"""No device imports. Check assignment math, ABI constraints and release limits."""
import json
from pathlib import Path
import sys
from collections import Counter

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate
sys.path.insert(1, str(HERE.parent / "bench_5090"))
import experiment as test


def model(x, shift, cfg):
    # Enumerate lane assignments at reduced grid size, including final short iterations.
    blocks = cfg["blocks_per_sm"]
    t, u = cfg["threads"], cfg["unroll"]
    stride = blocks*t
    v = 4 if cfg["int4"] and not shift else 1
    seen = np.zeros(len(x), np.int32)
    partial = np.zeros((blocks, 256), np.int32)
    for lane in range(stride):
        i = lane
        while i < len(x) // v:
            for j in range(u if i+(u-1)*stride < len(x)//v else 1):
                for k in range(v):
                    pos = i*v+k
                    seen[pos] += 1
                    if 0 <= x[pos] < 256:
                        partial[lane//t, x[pos]] += 1
                i += stride
        if lane < len(x)%v:
            pos = len(x)//v*v + lane
            seen[pos] += 1
            if 0 <= x[pos] < 256:
                partial[lane//t, x[pos]] += 1
    assert np.all(seen == 1)
    return partial.sum(axis=0)


def main():
    if not __debug__:
        raise RuntimeError("run without -O")
    cfgs = candidate.configs()
    assert len(cfgs) == len({tuple(c.values())[1:] for c in cfgs}) == 36
    assert len(candidate.declarations().splitlines()) == len(candidate.KERNELS)
    assert json.loads((HERE.parents[3] / "scratch/card-010/010-C-plan.json").read_text())["tune"]["max_configs"] == 36
    n = 0
    for cfg in cfgs:
        assert candidate.workspace_bytes(cfg, 170) == (0 if cfg["atomic"] else
                                                       cfg["blocks_per_sm"]*170*1024)
        for x, shift, kind in test.edge_inputs(np):
            if len(x) > 100000:
                if cfg["id"] not in (0, 18, 24):
                    continue
            saved = x.copy()
            expected = Counter(int(i) for i in x if 0 <= i < 256)
            assert model(x, shift, cfg).tolist() == [expected[i] for i in range(256)]
            assert np.array_equal(x, saved)
            n += 1
    print("CPU fixture PASS", n, "assignments over 36 configs. No GPU or validation input.")


if __name__ == "__main__":
    main()
