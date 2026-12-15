"""CPU fixtures only. No device imports, network calls or production records."""
from collections import Counter
from copy import deepcopy
import ctypes as ct
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge
import run
import summary as s


class Tensor:
    is_cuda = True  # fixture for the measurement protocol only
    device = "fixture"
    ndim = 1
    dtype = np.int32

    def __init__(self, x):
        self.x = x

    def __getitem__(self, sl):
        return Tensor(self.x[sl])

    def to(self, device):
        return Tensor(self.x.copy())

    def cpu(self):
        return self

    def copy_(self, x):
        self.x[:] = x

    def fill_(self, n):
        self.x.fill(n)

    def numpy(self):
        return self.x

    def tolist(self):
        return self.x.tolist()

    def is_contiguous(self):
        return self.x.flags.c_contiguous

    def data_ptr(self):
        return self.x.ctypes.data

    def numel(self):
        return self.x.size

    def element_size(self):
        return self.x.itemsize


class Event:
    def __init__(self, enable_timing):
        assert enable_timing

    def record(self, stream):
        assert stream.cuda_stream == 123

    def elapsed_time(self, other):
        return 0.125


class Test(unittest.TestCase):
    def test_input(self):
        for dist in ("uniform", "all_zero", "hot90"):
            arr = s.generate(10000, dist, 1015)
            self.assertTrue(np.array_equal(arr, s.generate(10000, dist, 1015)))
            if dist != "uniform":
                self.assertEqual(np.count_nonzero(arr), 1000 if dist == "hot90" else 0)
            counts = Counter(arr.tolist())
            self.assertEqual(s.reference(arr)[1], [counts[i] for i in range(256)])
            self.assertEqual(s.reference(arr)[0] == s.reference(s.generate(10000, dist, 1016))[0],
                             dist == "all_zero")
        self.assertEqual(s.generate(256, "edge", 1015).tolist(), list(range(256)))
        self.assertEqual(s.generate(1, "edge", 1015).tolist(), [255])
        self.assertEqual(s.generate(4097, "edge", 1015)[-1], 0)
        self.assertEqual(s.reference(s.generate(4096 * 128 + 1, "edge", 1015))[1][0], 2049)

    def test_cpu_protocol(self):
        stream = SimpleNamespace(cuda_stream=123, synchronize=lambda: None)
        cuda = SimpleNamespace(Event=Event, current_stream=lambda: stream, mem_get_info=lambda: (9, 10),
                               memory_allocated=lambda: 1, memory_reserved=lambda: 1,
                               max_memory_allocated=lambda: 1, max_memory_reserved=lambda: 1)
        torch = SimpleNamespace(cuda=cuda, int32=np.int32, uint8=np.uint8, from_numpy=Tensor,
                                empty=lambda n, dtype, device: Tensor(np.empty(n, dtype=dtype)),
                                bincount=lambda x, minlength: np.bincount(x.x, minlength=minlength),
                                equal=lambda a, b: np.array_equal(a.x, b.x))
        outputs = []

        def solve(x, out, n, bins):
            self.assertTrue(np.all(out.x == -7))
            self.assertEqual((len(x.x), bins), (n, 256))
            outputs.append(out.data_ptr())
            out.x.fill(0)
            np.add.at(out.x, x.x, 1)

        class FakeCUB:
            def histogram(inner, x, out, n, ptr, size, handle):
                self.assertEqual(handle, 123)
                if ptr is None:
                    ct.cast(size, ct.POINTER(ct.c_size_t))[0] = 256
                else:
                    # Pointers reference the fixture's own contiguous int32 arrays.
                    src = np.ctypeslib.as_array((ct.c_int32 * n).from_address(x))
                    dst = np.ctypeslib.as_array((ct.c_int32 * 256).from_address(out))
                    self.assertTrue(np.all(dst == -7))
                    dst[:] = np.bincount(src, minlength=256)
                return 0

        p = s.plan()
        for idx, case in enumerate(s.cases(p, -1) + [(5000, "hot90", 1017)]):
            rows = []
            outputs.clear()
            runtime = torch, solve, FakeCUB(), stream, p, p["variants"], lambda: 100
            run.measure_seed(lambda kind, **kw: rows.append(kw), runtime,
                             -1 if case[1] == "edge" else 0, idx, case, [])
            self.assertEqual(len(rows), 7 if case[1] == "edge" else 25)
            self.assertEqual(len(set(outputs)), 1)
            for row in rows[1:]:
                self.assertEqual(row["bins"], rows[0]["reference"])
                self.assertEqual(row["event_us"], 125)
        with self.assertRaises(RuntimeError):
            bridge.CubCall.check(1)
        t = Tensor(np.arange(256, dtype=np.int32))
        with self.assertRaises(ValueError):
            bridge.disjoint(t, t[1:])

    @classmethod
    def setUpClass(cls):
        cls.p = s.plan()
        cls.p["order"][0]["N"] = 5000
        cls.env = dict(kind="fixture", gpu=cls.p["gpu"], cc=[12, 0], candidate=s.CANDIDATE,
                       plan=s.PLAN_HASH, device_hash="d" * 64, payload_hash="b" * 64,
                       commit="fixture", run_id="fixture", cuda="fixture", torch="fixture",
                       numpy=np.__version__, triton="fixture", driver="fixture",
                       cub=dict(header_sha256="a" * 64, library_sha256="c" * 64,
                                toolkit_version=13000, cub_version=300000))
        cls.rows = cls.fixture(cls.env, cls.p["variants"])

    @classmethod
    def fixture(cls, env, names, group=0):
        def record(kind, **kw):
            return dict(type=kind, group=group, env=dict(env), error=None, **kw)
        data = [record("start", resources=dict(free_bytes=1))]
        for i, (n, dist, seed) in enumerate(s.cases(cls.p, group)):
            sha, bins = s.reference(s.generate(n, dist, seed))
            base = dict(n=n, distribution=dist, seed=seed, sha256=sha, stream=123)
            data.append(record("setup", **base, reference=bins, workspace_bytes=512,
                               allocated_bytes=512))
            for phase, rnd, pos, name in s.schedule(cls.p, i, names):
                us = {"triton": 1000, "cub": 800, "torch": 1600}[name] if phase == "measured" else 9999
                data.append(record("call", **base, phase=phase, round=rnd, position=pos, variant=name,
                                   prefill=-7, bins=bins.copy(), total=n, input_equal=True,
                                   wall_us=us, event_ms=0.75, event_us=750))
        data.append(record("end", resources=dict(free_bytes=1, peak_bytes=1)))
        return data

    def test_rotation_and_score(self):
        p, env = self.p, self.env
        answer = s.validate(self.rows, 0, env, p, fixture=True)
        self.assertEqual(answer["measurements"], 45)
        steady = [r for r in self.rows if r.get("phase") == "measured"]
        for j in range(15):
            names = p["variants"]
            k = j % 3
            self.assertEqual([x["variant"] for x in steady[3*j:3*j+3]], names[k:] + names[:k])
        score = s.aggregate(steady, p, 50_000_000, "uniform", p["variants"])
        self.assertEqual(score["cub_over_triton"], 0.8)
        self.assertEqual(score["improvement"], -0.25)
        self.assertEqual(score["variants"]["triton"]["input_GB_s"], 200)
        self.assertEqual(score["variants"]["triton"]["event_us"]["median"], 750)
        changed = deepcopy(steady)
        for row in changed:
            if row["seed"] == 1016 and row["variant"] == "cub":
                row["wall_us"] = 1500
        self.assertTrue(s.aggregate(changed, p, 50_000_000, "uniform", p["variants"])["mixed_direction"])
        self.assertEqual(len(p["order"]), 15)
        self.assertEqual(len(p["order"]) * len(steady), 675)

    def test_all_groups(self):
        original = self.p
        try:
            type(self).p = deepcopy(original)
            answers = []
            for i, spec in enumerate(self.p["order"]):
                spec["N"] = 1000 + 10 * i
                rows = self.fixture(self.env, self.p["variants"], i)
                answer = s.validate(rows, i, self.env, self.p, fixture=True)
                expected = 1 if spec["distribution"] == "all_zero" else 3
                self.assertEqual(answer["independent_inputs"], expected)
                answers.append(answer)
            self.assertEqual(sum(x["measurements"] for x in answers), 675)
        finally:
            type(self).p = original

    def test_partial(self):
        env = dict(self.env, cub=None, cub_error="fixture missing toolkit")
        data = self.fixture(env, ["triton", "torch"])
        with self.assertRaises(ValueError):
            s.validate(data, 0, env, self.p, fixture=True)
        partial = s.validate(data, 0, env, self.p, partial=True, fixture=True)
        self.assertNotIn("cub_over_triton", partial)
        self.assertEqual(partial["measurements"], 30)
        with self.assertRaises(ValueError):
            s.validate(data, 1, env, self.p, partial=True, fixture=True)

    def test_rejections(self):
        with self.assertRaises(ValueError):
            s.validate(self.rows, 0, self.env, self.p)
        cases = {
            "missing": lambda a: a.pop(13),
            "duplicate": lambda a: a.insert(12, a[12]),
            "replaced": lambda a: a.__setitem__(13, a[12]),
            "wrong bin same sum": lambda a: a[12]["bins"].__setitem__(
                slice(0, 2), [a[12]["bins"][0] + 1, a[12]["bins"][1] - 1]),
            "input changed": lambda a: a[12].update(input_equal=False),
            "zero": lambda a: a[12].update(wall_us=0),
            "negative": lambda a: a[12].update(event_ms=-1, event_us=-1000),
            "nonfinite": lambda a: a[12].update(event_us=float("inf")),
            "nan": lambda a: a[12].update(wall_us=float("nan")),
            "ms conversion": lambda a: a[12].update(event_us=0.75),
            "missing cub": lambda a: a.__setitem__(slice(None), [x for x in a if x.get("variant") != "cub"]),
            "bad digest": lambda a: a[12].update(sha256="0"*64),
            "source": lambda a: a[12]["env"].update(candidate="0"*64),
            "cross device": lambda a: a[12]["env"].update(device_hash="1"*64),
            "cross version": lambda a: a[12]["env"].update(torch="other"),
            "bad stream": lambda a: a[12].update(stream=0),
            "wrong order": lambda a: a[12].update(position=90),
            "missing warmup": lambda a: a.pop(6),
            "bad seed": lambda a: a[12].update(seed=1018),
            "extra end": lambda a: a.append(a[-1]),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name):
                rows = deepcopy(self.rows)
                mutate(rows)
                with self.assertRaises(ValueError):
                    s.validate(rows, 0, self.env, self.p, fixture=True)
        print("CPU fixtures rejected:", ", ".join(cases))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    print("Synthetic CPU fixtures only. No CUDA measurement.")
    unittest.main(verbosity=2)
