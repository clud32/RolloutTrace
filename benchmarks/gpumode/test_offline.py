"""Pure standard-library tests for the actual entry points, with serial CPU doubles.

These intentionally model only the operations used here. No PyTorch/Triton import,
JIT, device scheduling or performance claim. Run directly with python -I -B.
"""
import ast
from contextlib import nullcontext
import hashlib
import inspect
import itertools
import json
from pathlib import Path
import random
import runpy
import struct
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


class Tensor:
    def __init__(self, values, dtype, shape=None):
        self.values = list(values)
        self.dtype = dtype
        self.shape = (len(self.values),) if shape is None else shape
        self.ndim = len(self.shape)
        self.device = "cuda:1"
        self.is_cuda = True

    def numel(self):
        return len(self.values)

    def data_ptr(self):
        return id(self)

    def is_contiguous(self):
        return True

    def cpu(self):
        return self

    def zero_(self):
        self.values[:] = [0] * len(self.values)
        return self

    def long(self):
        return Tensor(self.values, "int64")

    def scatter_add_(self, dim, indices, votes):
        if dim != 0 or indices.dtype != votes.dtype or votes.dtype != self.dtype:
            raise TypeError("bad scatter")
        for index, vote in zip(indices.values, votes.values, strict=True):
            self.values[index] += vote

    def cumsum(self, dim, dtype):
        if dim != 0 or dtype != "float64":
            raise TypeError("bad scan")
        return itertools.accumulate(self.values)

    def copy_(self, values):
        self.values[:] = [struct.unpack("f", struct.pack("f", x))[0] for x in values]

    def argsort(self):
        return sorted(range(len(self.values)), key=self.values.__getitem__)

    def __add__(self, offset):
        return Pointer(self.values, offset)


def select(x, dim, order, out):
    if dim != 0:
        raise ValueError("bad axis")
    out.values[:] = [x.values[j] for j in order]


def reduce_bins(partial, dim, dtype, out):
    if dim != 0 or dtype != "int64" or partial.shape[1] != 256:
        raise TypeError("bad reduction")
    out.values[:] = [sum(partial.values[i::256]) for i in range(256)]


torch = NS(Tensor=Tensor, cuda=NS(device=nullcontext), int32="int32", int64="int64",
           uint8="uint8", float32="float32", float64="float64",
           ones_like=lambda x: Tensor([1] * len(x.values), x.dtype),
           empty=lambda shape, device, dtype: Tensor([None] * (shape[0] * shape[1]), dtype, shape),
           sum=reduce_bins, index_select=select, equal=lambda x, y: x.values == y.values)


class Scalar(int):
    def to(self, dtype):
        return self


class Lanes(list):
    def __radd__(self, n):
        return Lanes(n + i for i in self)

    def __lt__(self, n):
        return [i < n for i in self]

    def __eq__(self, n):
        return [i == n for i in self]

    def __sub__(self, other):
        return [a - b for a, b in zip(self, other, strict=True)]

    def to(self, dtype):
        return self


class Pointer:
    def __init__(self, values, offsets):
        self.values, self.offsets = values, offsets

    def __add__(self, bins):
        return Pointer(self.values, self.offsets + bins)


def store(ptr, counts):
    for index, count in zip(ptr.offsets, counts, strict=True):
        ptr.values[index] = count


def histogram(values, n):
    votes = Lanes([0] * n)
    for value in values:
        votes[value] += 1
    return votes


tl = NS(constexpr=int, int64="int64", int32="int32", arange=lambda a, b: Lanes(range(a, b)),
        histogram=histogram, maximum=lambda a, b: Scalar(max(a, b)), store=store,
        load=lambda p, mask, other: Lanes(p.values[i] if active else other
                                         for i, active in zip(p.offsets, mask, strict=True)),
        where=lambda mask, a, b: [a if active else b for active in mask])


class SerialGrid:
    def __init__(self, func):
        self.func = func

    def __getitem__(self, grid):
        def launch(*args, num_warps, **kwargs):
            for i in range(grid[0]):
                tl.program_id = lambda axis: Scalar(i)
                self.func(*args, **kwargs)
        return launch


triton = NS(jit=SerialGrid, cdiv=lambda n, block: (n + block - 1) // block, language=tl)
with patch.dict(sys.modules, {"torch": torch, "triton": triton, "triton.language": tl}):
    kernels = {stem: runpy.run_path(str(HERE / (stem + ".py")))["custom_kernel"]
               for stem in ("submission", "baseline", "prefixsum_v3", "sort_v3")}
check = runpy.run_path(str(HERE / "check_cuda.py"))


class Offline(unittest.TestCase):
    def test_interface(self):
        for stem, fn in kernels.items():
            self.assertEqual(str(inspect.signature(fn)), "(data)")
            path = HERE / (stem + ".py")
            syntax = ast.parse(path.read_bytes())
            for node in ast.walk(syntax):
                self.assertNotIsInstance(node, ast.ImportFrom)
                if isinstance(node, ast.Import):
                    for entry in node.names:
                        self.assertIn(entry.name, {"torch", "triton", "triton.language"})
                if isinstance(node, ast.Attribute):
                    self.assertNotIn(node.attr, {"synchronize", "Stream", "set_stream", "default_stream"})

    def test_public_plan(self):
        plan = [check["TESTS"], check["BENCHMARKS"]]
        self.assertEqual(list(map(len, plan)), [7, 6])
        # JSON encoding of ordered (size,seed,contention) tuples from the pinned specification.
        self.assertEqual(hashlib.sha256(json.dumps(plan).encode()).hexdigest(),
                         "ed09ed35def3593ef40dab29ee866e748e0cbddb2ecb157acd3ef8d934958415")

    def test_histograms(self):
        rng = random.Random(809)
        cases = [b"", b"\x00", b"\xff", bytes(range(256)) * 16, bytes(8193),
                 b"\xff" * 12287, bytes([7] * 9999 + [0, 2, 254, 255])]
        cases.extend(rng.randbytes(n) for n in (15, 16, 17, 4095, 4096, 4097, 8192, 8193))
        for n, seed, pct in check["TESTS"]:
            r = random.Random(seed)
            hot = r.randrange(256)
            cases.append(bytes(hot if r.randrange(100) < pct else r.randrange(256) for _ in range(n)))
        for name in ("submission", "baseline"):
            buf = Tensor([-97] * 256, "int64")
            for i, raw in enumerate(cases):
                with self.subTest(name=name, case=i):
                    x = Tensor(raw, "uint8")
                    # Independent byte frequencies. Neither kernel sees this reference.
                    expected = [raw.count(j) for j in range(256)]
                    self.assertIs(kernels[name]((x, buf)), buf)
                    self.assertEqual(buf.values, expected)
                    self.assertEqual(bytes(x.values), raw)
        print("histogram: 2 paths x", len(cases), "CPU cases, dirty/reused buffers")

    def test_starters(self):
        for name, expected in (("prefixsum_v3", [3, 2, 1, 1, 8, 1]),
                               ("sort_v3", [-7, -1, -1, 0, 3, 7])):
            original = [3.0, -1.0, -1.0, 0.0, 7.0, -7.0]
            x, out = Tensor(original, "float32"), Tensor([99] * 6, "float32")
            self.assertIs(kernels[name]((x, out)), out)
            self.assertEqual(out.values, expected)
            self.assertEqual(x.values, original)

    def test_contract_rejections(self):
        for name, fn in kernels.items():
            hist = name in ("submission", "baseline")
            x = Tensor([1], "uint8" if hist else "float32")
            buf = Tensor([0] * (256 if hist else 1), "int64" if hist else "float32")
            for obj, attr, bad in ((x, "dtype", "int32"), (buf, "dtype", "float64"),
                                   (x, "is_cuda", False), (buf, "device", "cuda:0"),
                                   (buf, "shape", (2, 128)), (x, "ndim", 2)):
                with self.subTest(name=name, attr=attr), patch.object(obj, attr, bad):
                    with self.assertRaises(ValueError):
                        fn((x, buf))

    def test_checker_detects_corruption(self):
        src, private = Tensor([0, 0, 1], "uint8"), Tensor([0, 0, 1], "uint8")
        correct = [2, 1] + [0] * 254
        expected = Tensor(correct, "int64")
        out = Tensor(correct, "int64")

        def validate(result):
            check["verify"](torch, src, private, expected, result, out, out.data_ptr())

        validate(out)
        with self.assertRaises(ValueError):
            validate(expected)  # a different buffer with correct numbers
        for obj, attr, bad in ((out, "values", [1, 2] + [0] * 254),  # preserves total
                               (out, "values", [-71] * 256), (out, "shape", (1, 256)),
                               (out, "dtype", "float32"), (private, "values", [0, 1, 0])):
            with patch.object(obj, attr, bad), self.assertRaises(ValueError):
                validate(out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
