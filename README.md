# RolloutTrace · 发布故障调查后端

服务刚发布，超时开始增加。值班人员要判断，新版本是否引入了故障，还是新旧版本都在等待同一个下游。RolloutTrace 把告警关联到部署制品，比较同一时段的新旧版本与依赖日志，交付带有原始记录引用的调查报告。

**2026 年 12 月 16 日 · 阶段收尾**　发布故障调查保留在本项目，DSH＋PTC 暂停新增开发。单卡 MoE 数据重排在本地以 MoE-Reorder 独立立项。下面的 GPU 数据仍属原直方图实验。详见[交接记录](authority/cards/CARD-018.md)。

**截至 2026 年 12 月 15 日**，测试服务已完成接警、日志回查与自动交付验收。百万行日志调查已验证 **4 案并发**，16 案并发仍缺一组完整证据。下方提供独立的 RTX 5090 实验数据和复算入口。项目处于 G0，正式评测口径待冻结。

[项目权威](authority/AUTHORITY.md) · [验收登记簿](authority/REGISTRY.md) · [后端说明](backend/README.md) · [查询实验](refs/CARD-007-D/README.md) · [5090 实验数据](refs/CARD-011/README.md) · [GPU MODE](benchmarks/gpumode/README.md)

## 一次调查如何完成

1. **固定现场。** [后端](backend/engine.py)接收告警，记录发布版本、调查标识与首报截止时点。同一次告警重复投递时可查回原调查。
2. **查找证据。** 后端显式调用 DeepSeek Harness（DSH）。模型通过程序化工具调用（PTC）组合只读查询。[日志索引](backend/indexed_logs.py)按时间和服务筛选，返回统计、样例和证据位置，限制读取量。
3. **核对并交付。** [报告模块](backend/reporting.py)核对引用，后端记录交付回执。证据不足时列出缺项，晚到记录另做复盘。暂停放量和回滚由人决定。

[首报评分协议](authority/protocols/G0-EVAL.md)以计划调查数为分母。按时送达、判断正确、证据可回查三项同时满足才计入成功。拒收、超时和未交付的调查都保留。

## RTX 5090 实验复现

把一批整数按数值计入 256 个桶。这个实验用来衡量 **GPU 计数和数据传输各占多少时间**。源数据已在显存和需要从主机送入时，优化重点不同。

[逐轮计时](refs/CARD-011/timings.csv) · [实验参数](refs/CARD-011/parameters.json) · [输入摘要](refs/CARD-011/inputs.csv) · [复算说明](refs/CARD-011/README.md) · [实机重测](benchmarks/leetgpu/histogramming/thread_5090/README.md)

在仓库根目录运行下列命令，Python 3.11 标准库即可复算。实机重测另需对应的 CUDA 环境。

```sh
python -I -B refs/CARD-011/verify.py
```

### 输入已在显存

每轮都在同一张 RTX 5090 上执行 [NVIDIA CUB](benchmarks/leetgpu/histogramming/bench_5090/cub.cu) 和候选实现。输入为 32 位整数，包含 100 万到 5 亿个元素的五种规模，每种规模各测均匀、九成零值和全零三种分布。所有桶均与 CPU 参考计数核对。

| 实现 | 同步耗时中位数低于当轮 CUB 的组数 | 逐轮配对用时更短 |
| --- | ---: | ---: |
| [Triton 分块计数](benchmarks/leetgpu/histogramming/submission.py) | 0/15 | 0/225 |
| [CUDA 固定 1360 个线程块](benchmarks/leetgpu/histogramming/cuda_5090/histogram.cu) | 14/15 | 205/225 |
| [CUDA 按输入量调整线程块数](benchmarks/leetgpu/histogramming/adaptive_5090/adaptive.py) | **15/15** | **341/342** |

对齐的 100 万个元素只需启动 123 个线程块。九成零值组比同场 CUB 少用 33.49%，换种子反序复测少用 32.69%。5000 万均匀组少用 6.44%，5 亿组的降幅缩小到 1.33%–1.65%。新版增加了 100 万规模的重复测量，反序复测单列。相同输入的多次测量不能视为独立样本。

### 从普通内存到主机收到结果

[四批处理接口](benchmarks/leetgpu/histogramming/host_5090/host.py)计入锁页暂存、传输、计数和结果回传，等待四批全部完成。先在开发数据上比较 1、4、8、16、24 个 CPU 线程，再用新种子验证。下表双方都采用各自实测最快的 **16 线程、双缓冲**。时间为每批摊销中位数。

| 每批输入 | 自研 CUDA | CUB | 配对耗时降低 | 获胜种子 | 获胜轮次 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5000 万个均匀整数 | 6.890 ms | 7.205 ms | **1.91%** | 11/12 | 27/48 |
| 4,747,963 个按 BGL 长度频数合成的整数 | 0.673 ms | 0.678 ms | 1.26% | 8/12 | 27/48 |

同一种子内做四轮取中位数，计算双方耗时的相对差，再对 12 个种子取中位数。因此百分比可能与表中两列耗时直接相除不同。预设门槛为至少 10/12 个种子获胜且配对降幅为正，仅均匀组达到门槛。两组逐轮都有明显波动。 均匀组里，自研实现先执行时赢了 18/24 轮，后执行时只赢 9/24 轮，结果对运行顺序敏感。不能据此保证每次调用都更快。

均匀组的主要收益来自线程数和传输方式。仅将 CUB 从默认 104 线程直接传输调到 16 线程双缓冲，配对耗时就降低了 66.72%。BGL 仅使用去掉标签后的长度频数生成输入，未计入文本解析、检索、网络或模型调用。本次同机测量无法代表故障调查的整体加速或外部榜单排名。

## 开发与验收时间线

日期按北京时间（UTC+8）记录。**11 月 26 日在本地立项，12 月 4 日创建 GitHub 仓库，12 月 10 日首次公开推送。** 首次推送一次性同步此前的 Git 历史，提交保留原始日期。下表区分实现、补测和验收时间。

| 2026 年 | 进展及验收依据 |
| --- | --- |
| 11 月 26 日 | [建立仓库与初版治理规则](https://github.com/clud32/RolloutTrace/commit/259f761d70f41af09b9285c6c866357fc6b20960)，分开记录方案、执行回执和验收结论。 |
| 12 月 1 日 | 确定 v3 项目基线与数据范围。早期卡片归档和卡号调整见[登记簿的决策记录](authority/REGISTRY.md#3-决策)。 |
| 12 月 4 日 | 验收[技术路线](authority/cards/CARD-000.md)、[首报评分办法](authority/cards/CARD-001.md)与[数据登记](refs/CARD-003-data-and-openrca.md)。BGL 提供背景日志，Snowset 提供查询负载资料。 |
| 12 月 5 日 | 验收[串行调查](authority/receipts/RCPT-004.md)和[真实 DSH＋PTC 自动交付](authority/receipts/RCPT-005.md)。测试服务日志接入首次运行中断，保留[现场回执](authority/receipts/RCPT-006.md)。 |
| 12 月 9 日 | 日志接入补测后[完成验收](https://github.com/clud32/RolloutTrace/commit/c46f528)。启动[容量测试](authority/cards/CARD-007.md)，补测业务 HTTP 高负载，修复评测标签进入调查输入的问题。 |
| 12 月 10 日 | 补充[模型报告校验](https://github.com/clud32/RolloutTrace/commit/a3103de)与[并发采样修正](https://github.com/clud32/RolloutTrace/commit/a90f55b)，[首次公开开发历史](https://github.com/clud32/RolloutTrace/commit/083aa95)。 |
| 12 月 10 至 11 日 | 百万行调查的 B4 档通过，B16 第二批未能证明 16 个会话重叠，混合负载 M 未启动。[调查口径与限制](authority/research/05-云端故障调查评测与GPU加速.md) |
| 12 月 13 日 | 验收云端 Linux 环境与后端配置。DSH 当时仅做无任务检查。[登记记录](authority/REGISTRY.md#2-卡) |
| 12 月 14 日 | 发布 [CPU 与 RTX 5090 查询配对数据](refs/CARD-007-D/README.md)。完成[模型输入审计与跨轮隔离](benchmarks/grafana/INTERNAL.md)的本地合成测试。Grafana 内部试次未取得可发布评分。 |
| 12 月 14 日 | [GPU MODE 首轮准备](authority/receipts/RCPT-008.md)通过验收。v3.4 将个人内核评测与发布调查分别记分，[专题 06](authority/research/06-GPU-MODE个人评测与训练数据处理.md)记录题目顺序和评分条件。 |
| 12 月 14 日 | [GPU MODE 题型的本地小样本](refs/CARD-011/small.csv)在 5090 跑完 18 组，保留首次调用和 360 个稳定计时。该题输入为字节、输出为 64 位整数，与上表的 32 位整数实验分开。 |
| 12 月 15 日 | [LeetGPU Histogramming](https://leetgpu.com/challenges/histogramming) 的 T4 / Triton 首次正式提交通过正确性检查，未取得可核实的个人耗时与名次。完成 CUDA 计数、批处理与主机线程实验。 |
| 12 月 15 日 | [CARD-011](authority/cards/CARD-011.md) 汇集已封存的测量与参数，统一发布此前保留在本地的提交，原始提交时间保持不变。 |

## 调查后端的实测结果与限制

| 测量对象 | 负载 | 观察结果 |
| --- | --- | --- |
| 业务 HTTP | 本机目标 250 请求/秒，持续 600 秒 | 服务收到 149,994 / 150,000 个计划请求，峰值在途 39，响应 P95 为 151.43 毫秒。该速率只描述业务请求。 |
| 告警调查 B4 | 每批 4 案，共 8 批 | 31/32 按时正确送达。8 批均能核实 4 个调查会话同时运行，底层日志查询峰值并发为 1。 |
| 告警调查 B16 | 每批 16 案，共 2 批 | 31/32 按时正确送达。第二批有 1 案超时，只取得 15 个完整会话区间，故整档未通过。 |
| GPU 查询 | 构造的同服务百万行数据，每批 16 个统计窗口，30 轮配对 | 计入每批数据搬运，RTX 5090 相对最快 CPU 对照的配对节时中位数为 **26.03%**。有序点查和原始分区统计由 CPU 更快完成。 |

B4 和 B16 各使用 16 个受控案例，每案重复两次。每次可查询 999,990 条跨服务背景日志和 10 条可见业务记录。索引可以提前排除大量背景记录。两档同为 31/32，只有 B4 满足逐批并发要求。**CARD-007 仍待验收。**

上表 GPU 实验只计查询阶段，未调用模型，无法推算单案成本。另行评测的 GPU MODE 候选由 AI 辅助编写，目标为 [PMPP v3 直方图](https://www.gpumode.com/competitions) B200 组。此次发布只包含已复核的实机测量，平台计时和名次以官方回执为准。

## 用公开材料复核

在仓库根目录使用 Python 3.11 和标准库运行以下命令。无需 GPU、模型密钥或原始服务器日志。

```sh
python -B refs/CARD-007-D/verify.py
python -B benchmarks/gpumode/test_offline.py
python -B backend/cli.py --help
```

- 第一条从[公开计时表](refs/CARD-007-D/timings.csv)复算 72 项比较。查找 `1000000 same Q2 16 cpp1 copy`，应看到节时中位数 26.03%，95% 区间为 24.86% 至 27.49%。
- 第二条运行 6 项离线测试，含两份直方图实现各 22 个 CPU 用例。第三条列出接警、执行与状态查询命令。
- 完整调查另需[数据清单](data/MANIFEST.sha256)所列资料、案例快照和获授权的 DSH 配置。部分历史回执引用本地 `scratch/`，公开仓库不含这些现场原件。

<details>
<summary>复现早期 B、C 两组 CPU 自检</summary>

[plan-B.json](refs/CARD-011/plan-B.json) 与 [plan-C.json](refs/CARD-011/plan-C.json) 是当时测量包内的原始参数，单独使用历史文件名恢复。它们只供早期 B、C 的 CPU 自检和审计使用。逐轮数据、输入摘要与参数可直接用主复算命令检查，无需执行这里的准备步骤。

在新检出的仓库根目录使用 Bash 执行下列命令。需要 NumPy。可重复运行，遇到同名但内容不同的本地文件会停止，不会覆盖。历史计划的截止时间保留原值，不构成新的运行授权。最新实机重测见[实验说明](refs/CARD-011/README.md)的 E、G 部分。

```sh
set -eu
python -I -B - <<'PY'
import hashlib
from pathlib import Path
dest = Path("scratch/card-010")
dest.mkdir(parents=True, exist_ok=True)
for series, digest in [
    ("B", "c14e11bbc246bbbeebe37c425b49b0b4172b811b6aa134eeeca7925fac5ebd1a"),
    ("C", "d618c9a61d2d3dd9f94d0ed3e01b08d136d8b69dabe0c480ebe2db27a008f415"),
]:
    data = Path(f"refs/CARD-011/plan-{series}.json").read_bytes()
    path = dest / f"010-{series}-plan.json"
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected plan digest")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("Conflicting local plan")
    else:
        with path.open("xb") as f:
            f.write(data)
PY
python -I -B benchmarks/leetgpu/histogramming/bench_5090/test_offline.py
python -I -B benchmarks/leetgpu/histogramming/cuda_5090/test_offline.py
```

</details>

## 如何查阅治理记录

[主权威](authority/AUTHORITY.md)定义范围和验收规则。[登记簿](authority/REGISTRY.md)记录决定和当前状态。[任务卡](authority/cards/)列出预期，[回执](authority/receipts/)保存执行时的实际结果。早期回执保留当时的阻断记录，后续补测和验收以登记簿为准。对外比较依据见[评价指标与提升判定](authority/research/04-外部评价指标与提升判定.md)。
