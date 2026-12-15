# CARD-010-B 同机直方图测量

只使用 010-A 的原始 submission.py。未获本轮实机授权时只做离线自测和包校验。源目录在仓库根运行以下命令，使用带 NumPy 的 Python 3.10 或更新版本。

```text
python -I -B benchmarks/leetgpu/histogramming/bench_5090/test_offline.py
```

## 实机入口

核对外层包 SHA-256，在获准空目录解出 payload/。保持这个目录只含包内文件，结果写到同级 results/。从该空目录执行。无参数仅核对完整文件集合、构建身份、冻结文件和计划，不导入 GPU 库。若 python 不在 PATH，可将 python 替换为现有环境解释器绝对路径。

```bash
python -I -B payload/run.py
```

仅在负责人确认实例、费用或时长上限、目录与设备空闲后，由执行方设置 STOP_EPOCH 为本轮最迟允许时刻的 Unix 整数秒。若按费用限额，须先有可验证费率以换算时限。以下为主组单命令。默认提前 90 秒停止发起工作，保留回传时间。单个在途 CUDA 调用和主机生成无法强制中断，外层仍需监控预算并留足余量。

```bash
python -I -B payload/run.py first --until "${STOP_EPOCH:?missing authorized deadline}"
```

实机需 Linux、单张 RTX 5090、nvidia-smi、NumPy、PyTorch CUDA、Triton。CUB 需现有 nvcc、支持 sm_120 的 Toolkit、CUDA 与 CCCL 头文件、兼容主机编译器。优先 PATH，其次现有 CUDA 安装目录，可在子进程内指定 PATH。启动前独立核对资源和任务，入口还会采三次样，每次间隔五秒。发现其他或无法识别的计算进程即停。容器 PID 映射可能导致无法辨认本人进程，须保留证据。整卡利用率单列，不能证明独占。显存余量预估为 12N 字节加 1 GiB，主存为 4N 字节加 256 MiB，磁盘保留 128 MiB。外部用量估计为显存总量减空闲量再减框架保留量，含上下文等开销，不能据此认定其他任务。

主组先做非默认流边界与两次脏输出复用，再做均匀 5000 万组。退出 0 后立即取回原始文件。缺 CUB 工具或编译失败时仅取两项，退出 2，保留 build.json，不得扩展。其他错误停止并保存现场。不对同一输出目录重试。只在主组完成回传、仍有预算及授权时，从相同目录追加以下命令，会核查原主组和库身份，从第 2 组开始。已启动的扩展不重复启动。

```bash
python -I -B payload/run.py extend --until "${STOP_EPOCH:?missing authorized deadline}"
```

## 复算

将已核验的 payload/ 与取回的 results/ 放在同一父目录。独立汇总器仅依赖 NumPy 和标准库，主组使用 first，缺 CUB 使用 partial，完整 15 组使用 full。

```bash
python -I -B payload/summary.py results --scope first
```

每个 JSONL 的开头和结尾留存系统读数。每个种子单列输入生成、CPU 分块计数、传输校验和 CUB 工作区准备。原始调用包含首调、预热、正式样本，输出逐桶记录。首个设备调用在 edges 中，包含可能的首次 JIT；各组 first 仅表示该输入的首次调用。每轮预填输出、同步、记录起始事件、开启单调墙钟、调用、记录结束事件、同步、停止墙钟。墙钟含 Python 包装、结束事件入队与同步。两事件均预先初始化，事件时间从毫秒乘 1000 得微秒。两种计时都排除额外拷贝与校验。Triton 原分配和 PyTorch 的 bincount 到 int32 输出复制均在调用中，CUB 在外部查询并复用工作区。

即时组汇总用当次 CPU 参考值。独立复算重新生成每个输入及参考，核对实际摘要、固定轮次、次序、时间、所有桶和环境。每组每实现只取全部 15 条正式测量，报告两种计时的总体中位数、最小值、最大值和各种子中位数。GB/s 仅指输入字节数除以时间。全零三次为同一输入。原始文件先按独立传输清单复核，重算不能代替来源核对。此试验不产生外部排行榜成绩。
