"""Keep configuration 29 and its CUDA ABI. Only the last launch argument changes."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE if (HERE/"candidate.py").exists() else HERE.parent/"cuda_5090"))
import candidate

CONFIG = candidate.configs()[29]


def grid(n, address, sms, k):
    """k=None is the original grid. Empty inputs clear the output without launching count_blocks."""
    if not (type(n) is int and 0 <= n <= 500_000_000 and type(sms) is int and 1 <= sms <= 8191
            and type(address) is int and address >= 0 and address % 4 == 0
            and (k is None or (type(k) is int and k in (1, 2, 4)))):
        raise ValueError("invalid size, pointer alignment, SM count or k")
    width = 1 if address % 16 else 4
    tile = 512 * width * (k or 1)
    blocks = 8 * sms if k is None else min(8 * sms, max(1, (n + tile - 1) // tile))
    # Vector tail belongs to block zero, even when a partial vector crosses a tile boundary.
    readers = max(n // width, n % width)
    launched = blocks if n else 0
    idle = max(0, launched - (readers + 511) // 512)
    return dict(width=width, k=k, argument=blocks, launched=launched, idle=idle)


def bind(lib, x, output, workspace, stream, k):
    """Prebind with the original tensor checks. The returned callable is candidate.Bound."""
    call = candidate.Bound(lib, x, output, workspace, stream, CONFIG)
    args = call.args
    if args[-2] != 9 or args[-1] % 8:
        raise ValueError("unexpected launch ABI")
    requested = grid(args[2], args[0], args[-1] // 8, k)
    call.args = (*args[:-1], requested["argument"])
    return call


def frozen(lib, x, output, workspace, stream):
    selection = json.loads((HERE/"selection.json").read_bytes())
    if selection["k"] not in (1,2,4):
        raise ValueError("missing frozen k")
    return bind(lib, x, output, workspace, stream, selection["k"])
