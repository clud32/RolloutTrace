# 四批 256 桶计数对照

输入为连续的一维 `int32`，值域 0 至 255。每批得到独立的 256 个覆盖写入的 `int32` 计数。用同一块 RTX 5090 比较固定的 [CUDA 配置 29](../cuda_5090/freeze.json) 和 [CUB DeviceHistogram](../bench_5090/cub.cu)，两边都预绑定。无需历史运行目录、外部数据、账户或服务。

## 仅用 CPU 自检和制包

从干净的 Git 检出根目录运行以下 Bash 命令。需要 Git、64 位 Python 3.10 或以上、NumPy。使用同一个解释器，保留仓库原始字节，生成文件放在仓库外。下面的自测用 NumPy 模拟流和缓冲并故意损坏记录，不会编译或启用 GPU。

```bash
set -eu
src=benchmarks/leetgpu/histogramming/batch_5090
work=$(mktemp -d)
python -I -B "$src/test_batch.py"
python -I -B "$src/pack.py" "$work/batch.tar.gz"
cd "$work"
sha256sum batch.tar.gz
tar -xzf batch.tar.gz
(cd payload && sha256sum -c SHA256SUMS)
python -I -B payload/batch.py verify
```

打包器从当前提交读取 11 份跟踪文件，逐件核对工作树、[计划](010-D-plan.json)和冻结摘要，添加 BUILD.json 与 SHA256SUMS。切换机器时只需复制该压缩包，先对照制包端给出的包摘要。默认省略子命令也只执行 verify。不要将输出或字节码写入 payload。

## 显式实机测试

测量要求 Linux x86-64、单张可见 RTX 5090、兼容驱动、nvidia-smi、支持 C++17 的宿主编译器、CUDA 13.0（nvcc 13.0.88、CUB 300001，实际编译的 device_histogram.cuh 须与计划摘要一致）、CUDA 版 PyTorch 2.12.1+cu130 和 NumPy 2.2.6。优先同栈复现，检查 nvcc 在 PATH 中。使用可执行的私有目录，至少预留 512 MiB 磁盘、约 3 GiB 可用主存、5 GiB 空闲显存和约 1 GiB 可锁页内存，另为操作系统和缓存留余量。主组请求锁页 800,004,096 字节，分配器可能向上取整。实机启动前做三次负载检查，间隔至少 5 秒。出现未知计算进程、资源不足、编译或正确性错误即停止，保留失败目录。

仅在有明确使用授权时单独执行以下命令。将 `UNTIL` 设为本轮授权截止的 Unix 秒，至少预留 120 秒回传。计划中的截止只属于原试验。可额外传 `--device-hash` 锁定 GPU UUID 的 SHA-256（不含换行）。每个分布使用新目录，先做 uniform 并核对结果，再手动改为 bgl_profile 执行一次。不要并行或在同目录重试。

```bash
: "${UNTIL:?set the authorized deadline}"
dist=uniform
run=$(mktemp -d)
cd "$run"
tar -xzf "$work/batch.tar.gz"
python -I -B payload/batch.py verify
budget=$((UNTIL - $(date +%s) - 140))
test "$budget" -gt 60
timeout --kill-after=15s "${budget}s" python -I -B -u payload/batch.py "$dist" --until "$UNTIL" >measure.out 2>measure.err
python -I -B payload/stats.py results "$dist" >summary.json
```

保留完整 results、标准输出、错误输出和退出码。在解包目录可用 CPU 复核，以下命令包含全部输入的逐批重建与 SHA-256 校验。普通复算省略 `--inputs`，仍会检查编译摘要、配置、设备、时序、流完成记录、交错探针、输出和分母。复核无须加载结果中的共享库。

```bash
python -I -B payload/stats.py results "$dist" --inputs >regenerated.json
```

## 接口与计时

[batch.py](batch.py) 中的 `Batch(torch, (candidate_lib, cub_lib), config, host, streams)` 接受固定页 CPU 张量列表和两条独立非默认流。非空行长度上限为 5 亿，调用者负责资源预算。填入每组输入后调用 `prepare()` 建立参考与驻留副本，随后通过 `window(mode, method)` 调用 `candidate` 或 `cub`。返回实际桶、流标识和时间，空集合返回空列表。当前批组完成前保持对象、流和输入存活，修改任一输入后须重新准备。该接口为研究计时保留额外校验副本和检查步骤。

| 模式 | 四批同步墙钟范围 |
|---|---|
| resident | 数据已驻留，单流连续调用四次，流尾等待一次。另报 CUDA 事件。结果读回在计时外。 |
| single | 固定页内存开始，单流逐批异步传入、计算、写回四个独立主机行，流尾同步。 |
| double | 相同起止点，两个输入缓冲在两条流上交替复用。两流完成后停表。 |

单、双流的 `copy` 对照只传入原数组并回传前 256 个值，校验摘要，另记耗时。预填脏输出、参考计算、生成输入、固定页准备、编译、分配、绑定、结果比对都在计时外。计算所需清零在计时内。首次探针、各组首调和两轮预热单列。每组有三轮正式配对，轮转模式并交换先后。每次取同步整窗微秒数除以四，再取种子内中位数和 12 个种子间中位数。每档 216 个正式窗口，864 份输出。仅对同模式计算逐种子的 1 − 候选时间 / CUB 时间，至少 10 个种子胜且配对降低中位数为正才报告稳定优势。吞吐按每批元素数除以每批时间换算。单双流差异单独在各实现内比较。

主组每批 5000 万均匀整数。偏斜组每批用[匿名频数表](010-D-bgl-profile.json)重复桶编号并独立打乱。该表来自 [BGL](https://zenodo.org/records/8196385) 的 4,747,963 行，去首列标签、分隔空白和换行后按字节数分桶，255 以上归入 255。只保留频数，未保留时序。背景见 [Oliner 与 Stearley 2007](https://ieeexplore.ieee.org/document/4273008/)、[Loghub](https://arxiv.org/abs/2008.06448) 和 [CUDA 异步传输说明](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#asynchronous-and-overlapping-transfers-with-computation)。结果仅描述本地批量计数，未测日志解析、查询、网络或模型。
