# RolloutTrace · 发布故障调查后端

服务刚发布，超时开始增加。值班人员要判断，新版本是否引入了故障，还是新旧版本都在等待同一个下游。RolloutTrace 把告警关联到部署制品，比较同一时段的新旧版本与依赖日志，交付带有原始记录引用的调查报告。

**截至 2026 年 12 月 14 日**，测试服务的接警、日志回查与自动交付已完成验收。百万行日志调查已验证 **4 案并发**，16 案并发仍缺一组完整证据。GPU MODE 已完成离线准备，尚无外部成绩。项目处于 G0，正式评测口径待冻结。

[项目权威](authority/AUTHORITY.md) · [验收登记簿](authority/REGISTRY.md) · [后端说明](backend/README.md) · [查询实验](refs/CARD-007-D/README.md) · [GPU MODE](benchmarks/gpumode/README.md)

## 一次调查如何完成

1. **固定现场。** [后端](backend/engine.py)接收告警，记录发布版本、调查标识与首报截止时点。同一次告警重复投递时可查回原调查。
2. **查找证据。** 后端显式调用 DeepSeek Harness（DSH）。模型通过程序化工具调用（PTC）组合只读查询。[日志索引](backend/indexed_logs.py)按时间和服务筛选，返回统计、样例和证据位置，限制读取量。
3. **核对并交付。** [报告模块](backend/reporting.py)核对引用，后端记录交付回执。证据不足时列出缺项，晚到记录另做复盘。暂停放量和回滚由人决定。

[首报评分协议](authority/protocols/G0-EVAL.md)以计划调查数为分母。按时送达、判断正确、证据可回查三项同时满足才计入成功。拒收、超时和未交付的调查都保留。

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

## 实测结果与限制

| 测量对象 | 负载 | 观察结果 |
| --- | --- | --- |
| 业务 HTTP | 本机目标 250 请求/秒，持续 600 秒 | 服务收到 149,994 / 150,000 个计划请求，峰值在途 39，响应 P95 为 151.43 毫秒。该速率只描述业务请求。 |
| 告警调查 B4 | 每批 4 案，共 8 批 | 31/32 按时正确送达。8 批均能核实 4 个调查会话同时运行，底层日志查询峰值并发为 1。 |
| 告警调查 B16 | 每批 16 案，共 2 批 | 31/32 按时正确送达。第二批有 1 案超时，只取得 15 个完整会话区间，故整档未通过。 |
| GPU 查询 | 构造的同服务百万行数据，每批 16 个统计窗口，30 轮配对 | 计入每批数据搬运，RTX 5090 相对最快 CPU 对照的配对节时中位数为 **26.03%**。有序点查和原始分区统计由 CPU 更快完成。 |

B4 和 B16 各使用 16 个受控案例，每案重复两次。每次可查询 999,990 条跨服务背景日志和 10 条可见业务记录。索引可以提前排除大量背景记录。两档同为 31/32，只有 B4 满足逐批并发要求。**CARD-007 仍待验收。**

GPU 实验只计查询阶段，未调用模型。此次结果无法说明整起调查快了多少，也无法推算单案成本。GPU MODE 的首题是 B200 组 `histogram_v3`，后续依次为前缀和、排序。候选由 AI 辅助编写，当前只完成 CPU 替身检查和局部内核离线编译。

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

## 如何查阅治理记录

[主权威](authority/AUTHORITY.md)定义范围和验收规则。[登记簿](authority/REGISTRY.md)记录决定和当前状态。[任务卡](authority/cards/)列出预期，[回执](authority/receipts/)保存执行时的实际结果。早期回执保留当时的阻断记录，后续补测和验收以登记簿为准。对外比较依据见[评价指标与提升判定](authority/research/04-外部评价指标与提升判定.md)。
