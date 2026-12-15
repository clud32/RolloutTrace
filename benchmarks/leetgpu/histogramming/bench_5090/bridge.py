"""Build once on the measurement host. No import of a GPU library at module load."""
import ctypes as ct
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locate():
    paths = [shutil.which("nvcc")]
    for key in ("CUDA_HOME", "CUDA_PATH", "CONDA_PREFIX"):
        if os.getenv(key):
            paths.append(Path(os.environ[key]) / "bin/nvcc")
    paths += [Path("/usr/local/cuda/bin/nvcc")]
    paths += sorted(Path("/usr/local").glob("cuda-*/bin/nvcc"), reverse=True)
    return next((Path(p).resolve() for p in paths if p and Path(p).is_file()), None)


def compile_cub(dest, log, remaining):
    nvcc = locate()
    if not nvcc:
        log.update(error="No installed nvcc found")
        return None
    root = nvcc.parent.parent
    dirs = [root / "include", root / "targets/x86_64-linux/include"]
    includes = [str(p) for inc in dirs for p in (inc / "cccl", inc) if p.is_dir()]
    dep = dest / "cub.d"
    lib = dest / "histogram.so"
    command = [str(nvcc), "-std=c++17", "-O3", "-arch=sm_120", "--shared",
               "--cudart=shared", "-Xcompiler=-fPIC", "-MD", "-MF", str(dep)]
    for inc in dict.fromkeys(includes):
        command.extend(["-I", inc])
    for path in (root / "lib64", root / "targets/x86_64-linux/lib"):
        if path.is_dir():
            command.extend(["-Xlinker", "-rpath", "-Xlinker", str(path)])
    command.extend([str(HERE / "cub.cu"), "-o", str(lib)])
    for key, cmd in (("version", [str(nvcc), "--version"]), ("build", command)):
        log[key] = {"command": cmd}
        start = time.perf_counter()
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=remaining())
        log[key].update(seconds=time.perf_counter() - start, code=result.returncode,
                        stdout=result.stdout, stderr=result.stderr)
        if result.returncode:
            log.update(error=key + " failed")
            return None
    # Read actual compiler dependencies. Do not infer the include tree from PATH.
    files = shlex.split(dep.read_text().replace("\\\n", " ").split(":", 1)[1])
    header, = {Path(p).resolve() for p in files if p.endswith("/cub/device/device_histogram.cuh")}
    log.update(header=str(header), header_sha256=digest(header), library_sha256=digest(lib))
    return load_cub(lib, log)


def load_cub(path, log):
    if ct.sizeof(ct.c_void_p) != 8 or ct.sizeof(ct.c_size_t) != 8 or ct.sizeof(ct.c_int32) != 4:
        raise RuntimeError("Expected LP64 CUDA host")
    if digest(path) != log["library_sha256"] or digest(Path(log["header"])) != log["header_sha256"]:
        raise RuntimeError("CUB binary or header changed")
    lib = ct.CDLL(str(path.resolve()))
    for name in ("cub_version", "toolkit_version"):
        f = getattr(lib, name)
        f.argtypes = []
        f.restype = ct.c_int
        if log.setdefault(name, f()) != f() or log[name] <= 0:
            raise RuntimeError("CUB or toolkit version mismatch")
    lib.histogram.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_int32, ct.c_void_p,
                              ct.POINTER(ct.c_size_t), ct.c_void_p]
    lib.histogram.restype = ct.c_int
    return lib


def disjoint(*tensors):
    spans = sorted((t.data_ptr(), t.data_ptr() + t.numel() * t.element_size()) for t in tensors)
    if not spans[0][0] or any(x[1] > y[0] for x, y in zip(spans, spans[1:])):
        raise ValueError("Null or overlapping CUDA buffers")


class CubCall:
    def __init__(self, lib, torch, x, out, stream):
        self.fn = lib.histogram
        self.args = x.data_ptr(), out.data_ptr(), x.numel()
        self.stream = stream.cuda_stream
        if not 0 < x.numel() <= 2**31 - 1 or not self.stream:
            raise ValueError("Invalid size or default stream")
        disjoint(x, out)
        size = ct.c_size_t()
        self.check(self.fn(*self.args, None, ct.byref(size), self.stream))
        self.size = size.value
        self.storage = torch.empty(max(1, self.size), device=x.device, dtype=torch.uint8)
        disjoint(x, out, self.storage)
        self.ptr = self.storage.data_ptr()
        self.allocated = self.storage.numel()

    @staticmethod
    def check(code):
        if code != 0:
            raise RuntimeError(f"CUB CUDA error {code}")

    def __call__(self):
        size = ct.c_size_t(self.allocated)
        self.check(self.fn(*self.args, self.ptr, ct.byref(size), self.stream))
        if size.value > self.allocated:
            raise RuntimeError("CUB requested more memory than queried")
