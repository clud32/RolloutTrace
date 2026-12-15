# LeetGPU Histogramming. AI-assisted adaptation of RolloutTrace's block histogram.
import torch
import triton
import triton.language as tl


@triton.jit
def _count(x, rows, n, bins, BLOCK: tl.constexpr, WIDTH: tl.constexpr):
    row = tl.program_id(0)
    i = row * BLOCK + tl.arange(0, BLOCK)
    values = tl.load(x + i, mask=i < n, other=-1)
    # Redirect invalid lanes (including tail padding), then undo their zero votes.
    invalid = (values < 0) | (values >= bins)
    votes = tl.histogram(tl.where(invalid, 0, values), WIDTH)
    extra = tl.sum(invalid.to(tl.int32), axis=0)
    col = tl.arange(0, WIDTH)
    counts = votes - tl.where(col == 0, extra, 0)
    tl.store(rows + row * bins + col, counts, mask=col < bins)


@triton.jit
def _merge(rows, output, blocks, bins, HEIGHT: tl.constexpr, COLS: tl.constexpr):
    col = tl.program_id(0) * COLS + tl.arange(0, COLS)
    total = tl.zeros((COLS,), dtype=tl.int32)
    for start in range(0, blocks, HEIGHT):
        row = start + tl.arange(0, HEIGHT)
        offsets = row[:, None] * bins + col[None, :]
        valid = (row[:, None] < blocks) & (col[None, :] < bins)
        tile = tl.load(rows + offsets, mask=valid, other=0)
        total += tl.sum(tile, axis=0)
    tl.store(output + col, total, mask=col < bins)


def solve(input: torch.Tensor, histogram: torch.Tensor, N: int, num_bins: int):
    block = 4096
    blocks = triton.cdiv(N, block)
    width = max(256, triton.next_power_of_2(num_bins))
    with torch.cuda.device(input.device):
        # A bin cannot exceed N (at most 100 million), so int32 is exact.
        rows = histogram if blocks == 1 else torch.empty(
            (blocks, num_bins), dtype=torch.int32, device=input.device
        )
        _count[(blocks,)](input, rows, N, num_bins, BLOCK=block, WIDTH=width, num_warps=4)
        if blocks > 1:
            _merge[(triton.cdiv(num_bins, 16),)](
                rows, histogram, blocks, num_bins, HEIGHT=128, COLS=16, num_warps=4
            )
