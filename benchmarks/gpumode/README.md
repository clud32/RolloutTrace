# GPU MODE · PMPP v3 离线候选

首题 `histogram_v3`，目标 B200。每份候选都独立提供 `custom_kernel((x, out))`，使用输入所在设备的当前流，调用者提供两个独立的连续一维 CUDA 张量。函数立即计算并返回原输出缓冲区。提交候选只需对应单文件，目录内没有提交工具。

| 文件 | 输入与输出 | 做法 |
| --- | --- | --- |
| `submission.py` | uint8[N] → int64[256] | 每块 4096 字节做一次 Triton 直方图，分块独占写入，再以 int64 按列求和。 |
| `baseline.py` | 同上 | 每次先清空，用 int64 索引和单位增量做全局 scatter_add。 |
| `prefixsum_v3.py` | float32[N] → float32[N] | 含当前位置的前缀和，float64 累加，写回时舍入。 |
| `sort_v3.py` | float32[N] → float32[N] | 按升序索引取原值，重复项逐个保留。 |

候选减少热点桶上的全局原子争用。每块每桶最多 4096，局部 int32 足够，索引与跨块总数用 int64。尾块无效位置读作零并从零桶扣除，单块覆盖全部 256 桶，空输入显式清零。多块暂存占 `ceil(N/4096) × 1024` 字节，公开最大组为 2.5 MiB。临时分配和第二次归约有代价，速度待实测。

## 标准库自测

Python 3.11，从仓库根运行。制包前将下列路径的 `benchmarks/` 换成 `scratch/card-008/draft/benchmarks/`。

```powershell
& .venv/Scripts/python.exe -I -B benchmarks/gpumode/test_offline.py
```

检查四份入口、公开用例表摘要、错误输入和错误结果。串行替身执行候选的 Python 控制流和分块计算，独立用字节频数逐桶核对，涵盖全零、全 255、各种尾长和脏缓冲区。替身只模拟本目录用到的操作，不能验证 Triton 编译、真实张量语义、流时序或性能。

## 5090 待测

仅在另行授权的本地 Linux 环境中运行。需 Python 3.11、可用的 NVIDIA 驱动、支持 RTX 5090 的 CUDA 版 PyTorch 和配套 Triton（含 `tl.histogram`）。不自动安装。将本目录置于当前路径后执行。

```sh
python -I -B check_cuda.py --run-5090 --device 0 --warmup 3 --repeats 10
```

脚本要求设备名为 NVIDIA GeForce RTX 5090、计算能力 12.0。输出 JSON 行，核对设备、版本和代码摘要。按公开 7 个测试、6 个基准和 5 个补充边界顺序跑，首轮使用公开种子，之后每轮加 13。两份实现轮换先后，各拿独立输入副本和独立复用的输出。在非默认流逐次检查原输入、输出身份、设备、形状、类型和 CPU 计算的每一桶，异常即停，只有最后一行状态为 passed 才算全部完成。

每组首次调用记录同步墙钟毫秒，`process_first` 标识各实现进程内第一次调用，可能包含 JIT，已有编译缓存不会清除。后续先预热再记录 CUDA 事件微秒、各自中位数与基准除以候选的比值。生成、复制与校验均在计时外。这里没有官方私有种子、清 L2 过程或自适应采样，5090 本地结果不能代替 B200 榜单成绩。另两题只检查入口和合成样例，真实精度与性能待测。

## 依据

AI 辅助独立编写。题目接口、校验要求和公开参数取自 GPU Mode 及贡献者的 [reference-kernels / PMPP v3](https://github.com/gpu-mode/reference-kernels/tree/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/problems/pmpp_v3)，[June 9 Researcher Reciprocity License v1.0](https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/LICENSE)。测试脚本按题面参数独立构造样本。未引入上游实现，无登录、联网、远程执行或上传步骤。
