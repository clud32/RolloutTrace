# 固定 CUDA 计数内核的网格选择

[开发集冻结记录](selection.json)选择每线程目标 4 个向量。保持 [CUDA 配置 29](../cuda_5090/freeze.json)、编译选项及 CUB 对照不变。网格只依赖长度 N、指针对齐和流多处理器（SM）个数。地址按 16 字节对齐时宽度为 4，否则为 1。块数取上限 8 × SM 与向上取整的 N / (512 × 宽度 × 4) 中较小者，至少传 1。空输入只清零。向量尾部由第一个块读取。对齐的 100 万输入在 170 SM 上使用 123 块，5000 万及以上与原版同为 1360 块。

## 仅 CPU 自检

从完整干净的 Git 检出根目录执行。需要 Git、64 位 Python 3.10 以上和 NumPy。以下命令不访问 GPU，不需要历史运行文件或下载数据。包内来源为当前 Git 的 010-E、010-C 和 010-B 跟踪文件。测试用小规模数组及边界输入，最大约 1114 万个整数。

```bash
set -eu
src=benchmarks/leetgpu/histogramming/adaptive_5090
work=$(mktemp -d)
python -I -B "$src/test_grid.py"
python -I -B "$src/pack.py" "$work/fixed.tar.gz" --mode fixed
python -I -B "$src/pack.py" "$work/dev.tar.gz" --mode dev
cd "$work"
sha256sum fixed.tar.gz dev.tar.gz
tar -xzf fixed.tar.gz
(cd payload && sha256sum -c SHA256SUMS)
python -I -B payload/driver.py verify
```

固定包校验开发源码身份和冻结参数，开发包不含 selection.json。开发使用 4 个非整齐规模、3 档分布和 3 个开发种子，每个条件每种实现 8 次正式计时。按各条件的配对墙钟中位数比取几何平均，较小者优先，同分取较小 k。正式验证使用已冻结值。重新做开发实验时保留独立结果，不覆盖既有冻结记录。

## 实机复现

使用 Linux x86-64 单张可见 170 SM RTX 5090、nvidia-smi、CUDA 13.0.88 的 nvcc 和配套 cuobjdump、C++17、CUB 300001、PyTorch 2.12.1+cu130、NumPy 2.2.6。实验核对 C 原始 CUDA 指令摘要和 CUB 头文件。更换编译栈可能导致校验失败。使用新建可执行私有目录，预留至少 10 GiB 空闲显存、8 GiB 可用主存和 512 MiB 磁盘。500,000,000 项单输入约 2 GB，显卡上另有校验副本。大规模重建只在有足够内存的 CPU 主机执行。

显式授权后再执行下面的单阶段命令，使用绝对路径 work。UNTIL 为新任务授权截止的 Unix 秒。GPU_HASH 为选定 GPU 的 UUID 去换行后计算的 SHA-256。每次只执行一个阶段，先核验结果并保存整个目录，另起新目录接续。阶段序列为 dev、first、repeat、main、extend。dev 只用开发包。first 和 repeat 分别为 100 万三分布的正序及反序独立进程。main 仅测 5000 万均匀，extend 补其余 11 组。错误时保留目录并停止。

```bash
: "${UNTIL:?authorized deadline required}" "${GPU_HASH:?choose one device}"
phase=first
mode=fixed
if [ "$phase" = dev ]; then mode=dev; fi
cd "$(mktemp -d)"
tar -xzf "$work/$mode.tar.gz"
python -I -B payload/driver.py verify
budget=$((UNTIL - $(date +%s) - 140))
test "$budget" -gt 60
timeout --kill-after=15s "${budget}s" python -I -B -u payload/driver.py "$phase" --until "$UNTIL" --device-hash "$GPU_HASH" >measure.out 2>measure.err
python -I -B payload/score.py results "$phase" >summary.json
```

独立复算在原运行目录使用最后一条 CPU 命令。加 `--inputs` 重新生成每份数组并校验摘要、桶计数。保留 results 全部内容和进程退出码。核对 cuobjdump 记录见 instructions.json。边界测试覆盖零长度、尾部、未对齐、越界、全零、热点、网格临界点和重复脏输出。CPU 合成测试与设备原件分开。

## 调用与口径

从固定包加载编译好的 candidate.so 后，按下例预绑定。x 为连续一维 CUDA int32，长度 0 到 5 亿，out 为独立 256 元素 CUDA int32，均在同一设备。传入非默认流。范围外的值不计数。结果覆盖写入。调用者须保证数据就绪且在同步前保持所有缓冲和流有效。

```python
import adaptive
import candidate
import torch

lib = candidate.load("results/candidate.so")
work = torch.empty(0, dtype=torch.uint8, device=x.device)
call = adaptive.frozen(lib, x, out, work, stream)
call()
stream.synchronize()
```

示例需使 payload 在模块搜索路径中，并由调用方提供 x、out、stream。计时统一复用原始 run.clock，每次计时前在同流预填 −7 并同步。正式同步墙钟含调用、清零、计数、合并、事件尾标记和流同步。事件时间另列，排除预绑定、准备、输入传输及计时后读回校验。以同条件同轮次配对，单列种子中位数和全部样本中位数。全零重复不增加独立输入数。网格未变时新旧差异只能估计测量波动。该对照限显卡驻留单次调用。
