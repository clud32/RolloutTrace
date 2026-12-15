# 从普通 CPU 数组到 256 桶结果

[host.Histogram](host.py) 使用冻结的 E 自适应网格、原 C 配置 29 或 NVIDIA CUB。同一对象预绑定两条非默认流、两个设备输入槽、两个锁页输入槽和独立的 CPU 输出行。所有实现接受普通连续 CPU `int32`。每个元素取值 0 到 255，输出每行 256 个 `int32` 计数。默认使用双槽和自适应网格。实机测量直接调用这个接口。

## CPU 自检与制包

从干净 Git 检出根目录执行。需要 Git、64 位 Python 3.10 以上和 NumPy。自测模拟异步延迟，检查未完成传输时的槽位覆盖、顺序、奇数批、尾批、空集合以及异常记录。打包器逐项对照 Git 和计划、核对封存依赖和压缩包，自动在临时目录自检，无需历史结果，不会启动显卡。

```bash
set -eu
src=benchmarks/leetgpu/histogramming/host_5090
work=$(mktemp -d)
python -I -B "$src/test_host.py" && python -I -B "$src/pack.py" "$work/host.tar.gz"
sha256sum "$work/host.tar.gz"
```

## 在指定设备上测量

使用 Linux x86-64、单张可见 170 SM RTX 5090、匹配驱动、nvidia-smi、C++17 宿主编译器、CUDA 13.0.88（含 nvcc、cuobjdump、CUB 300001）、NumPy 2.2.6 和 PyTorch 2.12.1+cu130。核对实际头文件和编译出的 GPU 指令。建议至少 5 GiB 空闲显存、4 GiB 可用主存、约 512 MiB 可用锁页和 512 MiB 可执行磁盘空间。主组普通输入 800 MB，两个暂存槽共请求 400 MB，另有 4096 字节锁页结果，分配器取整和缓存另计。每次测试前三次检查设备负载和余量，出现未知计算进程或其他错误时停测并保留现场。

仅在有明确授权时显式执行。work 指向压缩包所处绝对目录，跨机复制后先与制包端核对包摘要。UNTIL 是授权的 Unix 截止秒，保留至少 150 秒回传，GPU_HASH 为选定设备 UUID 去换行的 SHA-256。每个分布只在新的私有目录运行，先 uniform，核对结果后再选 bgl_profile，串行执行。保留 results、进程退出码和两个输出文件。

```bash
: "${UNTIL:?authorized deadline required}" "${GPU_HASH:?choose the device}"
dist=uniform
cd "$(mktemp -d)"
tar -xzf "$work/host.tar.gz"
(cd payload && sha256sum -c SHA256SUMS)
python -I -B payload/measure.py verify
budget=$((UNTIL - $(date +%s) - 170))
test "$budget" -gt 60
timeout --kill-after=15s "${budget}s" python -I -B -u payload/measure.py "$dist" --until "$UNTIL" --device-hash "$GPU_HASH" >measure.out 2>measure.err
python -I -B payload/report.py results "$dist" >summary.json
```

复算只需最后一条命令，另加 `--inputs` 可在 CPU 重建全部数组并检查摘要与参考。两组采用 [计划](010-F-plan.json) 的新种子。每种子连续生成四个独立数组。偏斜组仅使用 [BGL 长度汇总](../batch_5090/010-D-bgl-profile.json)，按原频数重复桶编号再逐批打乱。[BGL 来源](https://zenodo.org/records/8196385)。无原始记录、标签或时序，未测日志解析、查询和网络。

## 调用例子

在已核验的运行目录内，将以下代码保存于 payload 外，用 `python -B` 运行。此段须显式使用 GPU，复用刚编译的本机库。固定大小的批次可反复传入新张量。输入数和长度在创建对象时指定，非空行长度上限为 5 亿，按实际资源选择。空集合返回空列表。

```python
from pathlib import Path
import json
import sys
import torch
sys.path.insert(0, str(Path("payload").resolve()))
from host import Histogram
import bridge
import candidate

log = json.loads(Path("results/compile.json").read_bytes())
libs = (candidate.load("results/candidate.so"),
        bridge.load_cub(Path("results/histogram.so"), log))
xs = [torch.full((4097,), j, dtype=torch.int32) for j in range(4)]
hist = Histogram(libs, [x.numel() for x in xs])
rows = hist(xs, mode="pipeline", method="adaptive")
owned = torch.stack(rows)
assert [int(owned[j,j]) for j in range(4)] == [4097]*4
print(hist.timing)
```

单调用方持有对象，输入保持不变直到调用返回。主机模式返回已经同步的锁页行，行间互不覆盖，借用至下次调用。长期保存时显式复制，如例中的 stack。参数错误抛出异常。运行阶段失败时等待已发出的操作并标记对象不可复用，不使用部分结果。驻留对照需构造时指定 `resident=True`，另调 `hist.preload(xs)`，源数组变化后必须重新预载，驻留返回设备行。

| 模式 | 表内操作 |
|---|---|
| resident | 四份输入已在设备上，单流连续计数后同步，另列事件计时。 |
| direct | 从普通主存直接发起 H2D、计数、回传四个独立结果，一条流尾部同步。库可内部暂存。 |
| staged | 每次先把普通数组复制到同一个锁页槽，再 H2D、计数、回传。覆写前仅等上一次 H2D 事件。 |
| pipeline | 两套槽位和流交替使用，锁页复制和槽位等待全计入，等两条流完成才停表。 |

主机模式从第一批处理前到四行写回并同步结束。所有方法预绑定，必要清零计入，构造、输入校验、预填脏数据、首调和预热分开。单次四批墙钟除以四表示摊销时间。每方法、每模式、每种子三轮中位数再汇总十二个种子。按相同模式或相同方法配对，至少 10/12 胜且降低中位数为正判为本轮稳定较快，低于 1% 标作微小。相同网格只作噪声对照。无时间线时只比较同步墙钟。参见 [CUDA 异步传输与流](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#asynchronous-and-overlapping-transfers-with-computation)。
