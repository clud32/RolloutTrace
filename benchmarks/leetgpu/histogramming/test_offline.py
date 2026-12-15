"""Standard-library checks. Run the real solve wrapper with simulated kernels."""
import ast
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from random import Random
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import patch

SOURCE = Path(__file__).with_name("submission.py")
SHAPES = [(5, 3), (16, 5), (32, 4), (1000, 10), (10000, 128)]
EXTRA = [
    (1, 1, "all_zero"), (4095, 3, "all_zero"), (4096, 256, "all_last"),
    (4097, 257, "cycle"), (8193, 1023, "alternate_zero_last"),
    (10003, 1024, "seeded_mixed"), (65537, 256, "seeded_mixed"),
]
SEED = 1015
PREFILL = -7


def check_interface():
    tree = ast.parse(SOURCE.read_bytes())
    imports = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
               for alias in node.names]
    assert imports == ["torch", "triton", "triton.language"]
    assert all(isinstance(node, (ast.Import, ast.FunctionDef)) for node in tree.body)
    funcs = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
    assert set(funcs) == {"solve", "_count", "_merge"}
    args = funcs["solve"].args
    assert ast.unparse(args) == (
        "input: torch.Tensor, histogram: torch.Tensor, N: int, num_bins: int"
    )
    for name in ("_count", "_merge"):
        assert [ast.unparse(d) for d in funcs[name].decorator_list] == ["triton.jit"]
    assert not any(isinstance(n, (ast.ImportFrom, ast.Global, ast.Nonlocal)) for n in ast.walk(tree))


class Buffer(list):
    device = "simulated"


def local_counts(grid, x, dest, n, bins, *, BLOCK, WIDTH, num_warps):
    assert BLOCK == 4096 and grid == ((n + 4095) // 4096,)
    assert bins <= WIDTH <= 1024 and WIDTH & (WIDTH - 1) == 0
    assert len(dest) == grid[0] * bins
    for row in range(grid[0]):
        counts = [0] * WIDTH
        discarded = 0
        for i in range(row * BLOCK, (row + 1) * BLOCK):
            value = x[i] if i < n else -1
            if not 0 <= value < bins:
                discarded += 1
                value = 0
            counts[value] += 1
        counts[0] -= discarded
        dest[row * bins:(row + 1) * bins] = counts[:bins]


def merge(grid, rows, output, blocks, bins, *, HEIGHT, COLS, num_warps):
    assert len(rows) == blocks * bins and blocks > 1
    assert grid == ((bins + COLS - 1) // COLS,)
    for group in range(grid[0]):
        for col in range(group * COLS, min((group + 1) * COLS, bins)):
            total = 0
            for start in range(0, blocks, HEIGHT):
                stop = min(start + HEIGHT, blocks)
                total += sum(rows[r * bins + col] for r in range(start, stop))
            output[col] = total


class Grid:
    def __init__(self, kernel):
        self.model = {"_count": local_counts, "_merge": merge}[kernel.__name__]

    def __getitem__(self, grid):
        return lambda *args, **kwargs: self.model(grid, *args, **kwargs)


def allocate(shape, dtype, device):
    assert dtype == "int32" and device == Buffer.device
    return Buffer([None] * (shape[0] * shape[1]))


def load_wrapper():
    torch = SimpleNamespace(Tensor=Buffer, cuda=SimpleNamespace(device=nullcontext),
                            int32="int32", empty=allocate)
    tl = SimpleNamespace(constexpr=int)
    triton = SimpleNamespace(jit=Grid, language=tl, cdiv=lambda n, k: (n + k - 1) // k,
                             next_power_of_2=lambda n: 1 << (n - 1).bit_length())
    modules = {"torch": torch, "triton": triton, "triton.language": tl}
    with patch.dict(sys.modules, modules):
        return runpy.run_path(str(SOURCE))["solve"]


def values(n, bins, pattern):
    if pattern == "all_zero":
        return [0] * n
    if pattern == "all_last":
        return [bins - 1] * n
    if pattern == "cycle":
        return [i % bins for i in range(n)]
    if pattern == "alternate_zero_last":
        return [bins - 1 if i % 2 else 0 for i in range(n)]
    assert pattern == "seeded_mixed"
    rng = Random(SEED)
    return [rng.randrange(bins) for _ in range(n)]


def check(solve, data, bins, out):
    x = Buffer(data)
    ref = Counter(v for v in data if 0 <= v < bins)
    assert solve(x, out, len(x), bins) is None
    assert x == data and len(out) == bins
    assert all(v == ref[j] for j, v in enumerate(out))
    assert sum(out) == sum(ref.values())
    return sum(out)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    check_interface()
    solve = load_wrapper()
    cases = [(n, b, "seeded_mixed") for n, b in SHAPES] + EXTRA
    for n, bins, pattern in cases:
        out = Buffer([PREFILL] * bins)
        assert check(solve, values(n, bins, pattern), bins, out) == n
        # Reuse the same output after a non-empty call. All bins must now be zero.
        assert check(solve, [-1, bins, 2**31 - 1, -(2**31)] * 1025, bins, out) == 0
        print("OK", n, bins, pattern, "and reuse")
    for bins in (1, 3, 17, 257, 1023, 1024):
        mixed = [0, -1, bins - 1, bins, 2**31 - 1, -(2**31)] * 683
        assert check(solve, mixed, bins, Buffer([PREFILL] * bins)) == 1366
    n = 128 * 4096 + 1
    assert check(solve, [16] * n, 17, Buffer([PREFILL] * 17)) == n
    print("PASS: AST + wrapper | 5 shapes + 7 edges | 12 dirty reuses | 6 mixed OOB | 129 blocks")
    print("CPU simulation only. No GPU, network or platform timing.")


if __name__ == "__main__":
    main()
