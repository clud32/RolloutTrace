# RolloutTrace 评测 05｜云端故障调查、公开榜单与 GPU 加速

2026-12-13 · 审计与推理 AI 编制 · DEC-008 的研究方向与候选方法，G0 未冻结 · 7C 验收时的仓库快照 · 仓库基线 `bd16acc2b99107b23794dd42782d40164e86efa7`

本专题承接[项目权威第 5 节](../../authority/AUTHORITY.md)、[登记簿 DEC-005、DEC-007](../../authority/REGISTRY.md)、[提升判据](../../authority/research/04-外部评价指标与提升判定.md)和[卡 7](../../authority/cards/CARD-007.md)。负责人指定后续实验使用 5090 云实例，要求以权威数据、公开榜单和对口的性能标准决定优化。下文区分实测、外部披露和建议。原卡输入、授权、判据和验收状态保留。本专题不发卡、不改模型额度，不授权占用 GPU、向外部传送数据或提交榜单。下列外部页面及源码均于 2026-12-13 核对。

**现行范围。** 主权威 5.1 仍限定 BGL 与 Snowset。OpenRCA、SREGym、ITBench-AA、ClickBench 属于拟新增的独立评测，执行前分别登记范围、许可、版本与预算。5.3 的旧目标是历史快照，更新值同列，不追溯改分。

## 一、在相同调查质量下，每份有效首报能省多少钱

**研究问题。** 通用模型接入 DSH 的调查流程和受限 PTC 查询后，能否用更低的总成本，在服务器发布故障中达到或超过专业 AI SRE 系统的调查质量？实测先限定在有真值的受控发布和获准的公开题。真实生产迁移需要另外取得授权样本。

1. **主对照。** RolloutTrace 与 HolmesGPT 使用同模型、同一批故障、同一时点可见的数据、同一到达轨迹和上限。预先固定案件、重复次数、时限、可接受的质量差距、误建议上限和最低节省幅度。在同一批独立事故上配对，整批共享队列按批重采样。预先指定的质量和安全条件都满足、节省幅度的 95% 区间下界越过约定值时，才报告节省成立。若条件不满足或区间不足以区分，逐项报差距。
2. **成本分母。** 有效首报必须在时限内有交付回执、结论正确、原始证据可回查，每起事故最多计一份。报告所有投递数、有效数、错误归因和错误回滚建议的分子分母。总成本包括失败、超时、重试、输入输出及缓存计费、云机时、存储和传输，按同币种和同一分摊规则核算。单位成本为总成本除以有效数。有效数为零或关键费用无依据时不能宣称节省。共享机时给出分摊依据及全额计费敏感性。
3. **归因。** 产品只交付 DSH＋PTC 一条路径。固定规则、同一 DSH 的原生工具调用只用于分解收益。逐案记录排队、模型等待、查询、序列化、回执和重试，重叠时段不重复相加。先验证减少模型往返和上下文是否缩短首报，再测数据查询优化。替换模型、引入 GPU、改动缓存时各自单独控制变量。单案接通只证明功能。

以下 scratch 路径为本地审计索引，公开仓库不含原始试件或凭据。

**产品方向为 AI SRE 中的发布故障调查。** 接收告警，关联新旧制品和可见时间窗，识别本次发布造成的回归、同时出现的下游故障或证据缺口，交付能按案回查的首报。以原定投递时点至取得通知回执为产品时延，另记引擎从提问至回答的耗时。自动修复、训练自有大模型、全站日志托管均未纳入本次声明。

| 对象 | 对标内容 | 能够成立的结论 |
|---|---|---|
| [Datadog Bits Investigation](https://docs.datadoghq.com/bits_ai/bits_investigation/) | 告警触发、提出假设、查询多源遥测、验证根因、交付证据。限制在发布前后版本与下游的关联。 | 产品能力与成本参考。2026-12-10 更新的[官方披露](https://www.datadoghq.com/blog/bits-investigations-cost-speed-accuracy/)为平均约 2 分钟、每次调查约 2.50 美元。相对早期版本分别降时 82%、降成本 90%，内部质量分相对 3 月提高 44%。保留原引用约 4 美元的历史日期。不得把内部质量变化当作正确率或单项 PTC 收益。 |
| [HolmesGPT 发布验证](https://holmesgpt.dev/latest/operator/deployment-verification/) | 同场产品对手。部署前后镜像、同一可见时间窗、同一只读后端、工具语义与返回额度，允许各自使用本身的调查循环。 | 只有两方在相同案件和负载的成对实跑才判胜负。若模型、工具权限或入口必须不同，单列系统级对照和差异。 |
| [Datadog 评测系统](https://www.datadoghq.com/blog/engineering/bits-ai-eval-platform/) | 真实历史告警、根因、事发时的遥测查询快照、无关组件与相似异常，按难度和类型分层，并周期性全量回归。 | 可复用其评测方法。没有取得其内部 AlertEval 题库、Bits 线上机器清单、逐请求到达序列或并发压测脚本，不能复原客户现场。 |
| [Radar 的 50 案](https://radarhq.io/benchmark/ai-sre-tools)及[逐案结果](https://radarhq.io/data/ai-sre-benchmark.json) | 三节点 Amazon EKS，运行应用并注入故障。HolmesGPT 0.41.0 用 Bedrock 上的 Claude Sonnet 5，38/50，均值 176 秒，中位 116 秒，平均 0.37 美元。 | 厂商一次一题的诊断对照。聚合含答错项，时间从提问至回答。不能与本地回执 P95 或每份正确报告成本直接相除。 |

## 二、公开成绩分开报告

### 外部故障诊断

1. **离线根因与证据链优先用 OpenRCA。** [1.0 论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf)覆盖三个企业系统、335 起故障、超过 68 GB 日志、指标、链路。[微软仓库](https://github.com/microsoft/OpenRCA)给 RCA-agent 建议至少 32 GB 内存、80 GB 存储和 `python -m main.evaluate` 评分入口。先用 Market 一个环境验证字段和时间，再按完整赛题给分。历史 3/70 只属于归档预测。当前本机有评测取证、评分器和部分预测，没有已登记的完整遥测。[现有取证](../../refs/CARD-003-data-and-openrca.md)
2. **高难度用 OpenRCA 2.0 验证故障传播。** [论文版本](https://arxiv.org/abs/2606.27154)为 500 案，[ops-lite 数据卡](https://huggingface.co/datasets/anon-ops/ops-lite)现列 455 案、176 起多故障，其中 OpenTelemetry Demo 32 案、16 起多故障，适合先做接入检查。仅向调查方暴露规定的十份遥测 Parquet，隔离 env、injection、label、causal_graph 文件和带标签的汇总字段。先确认数据维护者、许可、提交号、案件 ID 清单、评分代码与[榜单](https://microsoft.github.io/OpenRCA/)对应，再引用同版的根因准确率、F1、传播路径与边 F1。500 与 455、1.0 与 2.0 的分母分别保留。子集只作接入或研究。榜方要求方法、格式合规的预测和实测结果，收录由维护者决定。
3. **在线优先用 SREGym。** [Datadog 官方](https://www.datadoghq.com/blog/ai/introducing-scout-sre-specialized-model-bits-ai/)说明为 Bits Investigation 提供能力的 Scout 也接受了 SREGym 测试。先评诊断率、平均诊断时间、模型用量和调查成本。[SREGym-Lite-1004](https://www.sregym.com/leaderboard)为 17 题，榜单总排名按同一次诊断与缓解都成功计算。只读系统只能对照诊断列。当前榜列 Codex + GPT-6 Astra（medium）诊断 100%、TTD 92.0 秒、端到端 90.2%，与我们拟接的 PTC 配置不同。小题组已出现多项满分，后续按完整题组检验泛化。
4. [SREGym-Lite 安装和机器说明](https://github.com/SREGym/SREGym/blob/main/docs/SREGym-Lite.md)列出整台宿主最低 8 vCPU、16 GB 内存、100 GB 盘，建议 16 vCPU、32 GB、200 GB。KIND 在单机上创建一个控制节点、三个工作节点。需 Docker、KIND、kubectl、Helm、uv 和独立 Python 3.12+。5090 实例是租用容器，尚未核实嵌套容器和集群能力。不得动共享宿主内核。若受限，另用获准的普通 CPU 集群承载靶场，调查服务仍可放云端。不可把 KIND 记为多台物理服务器。
5. [官方执行与提交规范](https://github.com/SREGym/SREGym#submit-results-to-the-leaderboard)要求提交轨迹，建议每故障至少三次，使用高能力裁判。固定 cohort、提交、模型、裁判、镜像、环境和超时，在 `full` 环境以 `--suite sregym-lite --stages diagnosis` 做诊断开发。17 题三轮为每个参评系统 51 次试验，实际模型调用另计。精简的 `svelte` 环境、改题、只读子阶段均不可冒充正式总榜结果。提交前另核对接收范围和数据披露授权。

### 早期榜单的出处

2026-11-26 留存的 [ITBench-AA 数据说明](https://huggingface.co/datasets/ArtificialAnalysis/ITBench-AA)直接链接到 [Artificial Analysis 的 ITBench-AA SRE 榜](https://artificialanalysis.ai/evaluations/itbench-aa-sre)。它考察从 Kubernetes 离线告警、事件、链路与拓扑中找出导致故障的实体。59 案中公开 40 案，公开部分的得分只能单列。调查端须隔离包含答案和故障注入说明的元数据。本次核实了数据说明和指向，未核实榜页实时名次。12 月 4 日卡 3 点名的则是 OpenRCA 1.0，榜页、评分器与归档预测的来源见[卡 3 取证](../../refs/CARD-003-data-and-openrca.md)。两者均未登记为本项目正式输入。

### Datadog 最接近的公开实验

[Scout 1.0 技术报告第 2–3 页](https://web-assets.dd-static.net/42588/1792156398-datadog-scout-post_training_a_model_for_sre_investigations-v3.pdf#page=3)把两种评分分开。内部 AlertEval 将真实告警、归档遥测与人工说明配对，DeepJudge 给因果解释打 0–100 分，可得部分分。公开对比用 **SREGym 90 个故障、无额外噪声、Stratus 框架**，Datadog 自跑行每题尝试一次。图 2 中 GPT-6.1 Sol xhigh 为 **82/90**，Scout 1.0 medium 为 **71/90**、high 为 **79/90**、xhigh 为 **80/90**。分子同时要求诊断正确且缓解成功。以上是模型在指定框架里的成绩，不等于 Bits 产品线上正确率。我们的发布归因首报、Radar 50 题、SREGym-Lite 17 题都不能直接与它相减。

[第 7 页](https://web-assets.dd-static.net/42588/1792156398-datadog-scout-post_training_a_model_for_sre_investigations-v3.pdf#page=7)描述训练模拟使用本地查询服务，复用只读归档，按案隔离状态和查询结果。空结果、参数、限额和报错都保留。[附录 A，第 18–21 页](https://web-assets.dd-static.net/42588/1792156398-datadog-scout-post_training_a_model_for_sre_investigations-v3.pdf#page=19)描述训练平台用 CPU 节点运行模拟、调查调度和监控，用 GPU 节点运行模型推理和训练，分别记录生成、工具、裁判、队列和数据年龄，用缓升并发减少同步争用。这里是训练与评估平台设计。没有据此推断线上 Bits 用何种卡、CPU 核数、显存或生产 QPS。技术报告 v3 的 SHA-256 为 `39e8ab532a192d51d070cd0298532d538849c4704b9d50fb5d67c05c91edd265`。

### 对手的公开测试能说明什么

[HolmesGPT 的 Makefile](https://github.com/HolmesGPT/holmesgpt/blob/master/Makefile)以 6 个 pytest 工作者跑[问答评测](https://github.com/HolmesGPT/holmesgpt/blob/master/tests/llm/test_ask_holmes.py)。这些工作者可并行跑独立样例，不能据此认定服务能在同一队列承载 6 案。未在所查资料中核到同服务百万行、相同调度和模型预算下的 B16 成绩。保留 Radar 的基准版本作为历史复现候选，正式同场冻结双方版本及配置，公开每种工具的时间、候选行、返回字节、尝试次数和失败。若无法实现同一模型，保留差异，禁止解释成框架自身的优势。

### 数据处理和 GPU 另行测量

| 基准 | 公开环境或源码 | 使用方式 |
|---|---|---|
| [ClickBench](https://github.com/ClickHouse/ClickBench) 与[公开查询成绩](https://benchmark.clickhouse.com/) | 脱敏的生产访问记录、43 条模拟分析查询。参考机型 AWS c6a.4xlarge、500 GB gp2。主轮按查询测冷、热执行。[驱动源码](https://github.com/ClickHouse/ClickBench/blob/main/lib/benchmark-common.sh#L72-L101)另有支持共享调度的引擎可用的并发轮，默认 10 连接、600 秒，单进程独立实例有跳过条件。 | 在 5090 上先做可重放的数据面比较，记录 RAM、CPU 配额和缓存条件。选取查询只算局部实验。全套等价 SQL、结果校验、机器披露和维护者接收是公开对表的前提。不要为清缓存干扰 H3。 |
| [MLCommons MLPerf Inference](https://mlcommons.org/benchmarks/inference-datacenter/) 与[规则](https://github.com/mlcommons/inference_policies/blob/master/inference_rules.adoc) | Server 场景按泊松过程投递，标准时长 600 秒，按各任务质量与尾延迟条件衡量可维持速率。MLCommons 组织，NVIDIA 为参与者之一。 | 借鉴开放到达与尾延迟约束。现用远程模型，整套告警调查服务不能自行换题后提交推理成绩。[MLPerf Agents 工作组](https://mlcommons.org/working-groups/benchmarks/mlperf-agent/)关心每次已验证任务的耗时、成本、能耗，尚未确认可提交本项目的 SRE 赛题。 |
| [NVIDIA AIPerf](https://docs.nvidia.com/aiperf/dev/architecture-internals/architecture-of-ai-perf) 与 [GPU MODE](https://github.com/gpu-mode/reference-kernels) | 前者可按速率、并发、到达分布或轨迹测试推理服务。后者包含 NVIDIA Blackwell 指定算子竞赛。 | 将来采用自托管推理时再用 AIPerf。在固定算子赛题上单独打分才适用 GPU MODE。均不能为告警归因正确率背书。现有历史材料不能确定此前提及的 NVIDIA 榜名。 |

**打榜前核实**主办方、版本、数据许可、实际题号、提交与评分器、裁判、工具权限、观察窗口、时间端点、尝试次数及预算。不能确认版本对应时只报告本地成绩。实测差距按相同口径逐项列百分点、秒、成本和单位时间成功数，缺同场结果写“未测”。不要把厂商成本、API 费、云机时和对客价格混为一项。

## 三、5090 云实例和运行框架

### 两个观察窗口

| 北京时间 | 观测 | 可以使用的判断 |
|---|---|---|
| 12 月 13 日 19:30 | 首次勘察（`scratch/card-007/survey-007-C.json`）为 Xeon Gold 6459C、16 核时间配额、硬内存上限 90 GiB、数据盘余 36.925 GiB、显存余 446 MiB，GPU 100%。 | 负责人补充原话“刚才的时候这台实例在跑视频生成h3”。登记为外部视频生成任务 H3 曾与该实例共用资源。精确起止、是否与后段重叠未知。H3 在这里是视频任务名称，不能当作 HTTP 新档位。 |
| 12 月 13 日 23:07–23:21 | 7C 回执（`scratch/card-007/RCPT-007-C.md`）及采样（`scratch/card-007/007-c/20261213-230416/resources.jsonl`）为 Ubuntu 22.04.5、Xeon Platinum 8470Q、25 核时间配额、90 GiB 硬上限、200 GiB 数据盘，收尾距硬上限 88.98 GiB，数据盘余 136.26 GiB。RTX 5090，驱动 580.105.08，显存已用 0、空闲 32110 MiB，利用率仍为 100%。 | 两次 CPU、盘、驱动不同，分开编号。容器中未见 GPU 任务不代表独占。7C 验收记录（`scratch/card-007/007-c/20261213-230416/ACCEPT-007-C.md`）复算 99 项摘要，通过后端配置和无任务检查。同机作业是否重叠仍未知。 |

GPU 实验前核对经脱敏的设备标识、调度平台分配记录、CPU 配额、磁盘、驱动和库版本。按秒记录目标设备利用率、显存、功耗及本项目进程可见性，先测空载再复采。区分“确认独占、确认与 H3 共享、占用未知”。未能确认可用窗口或数据矛盾时先做 CPU 与离线工作，禁止停掉 H3、占用其显存或把同机相互干扰归因于程序。只有独占数据进入正式加速比。共享干扰实验须另外授权和明确 H3 自身的服务下限。

### DSH 优先，Codex 作兼容性备选

- 本次重登检查（`scratch/card-007/007-c/20261213-230416/smoke/relogin.json`）验证 Linux 端 CLI、DSH 版本、headless 帮助和 PTC 导入。Python 3.11.9，Node 24.21.0，DSH 0.2.2-rc.3。回环服务一次 200。没有模型鉴权、有效 PTC 调查、百万行查询或 GPU 实验。平台访问、CLI 能运行、产品能调查分别登记。
- 上游[同版 CLI 清单](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.3/apps/cli/package.json)要求 Node ≥24.9.0，[headless 协议](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.3/packages/bundle/headless/README.md)提供单任务 JSON 事件流。[同版 PTC 执行器](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.3/packages/core/tool-executor-ptc/README.md)根调用串行，允许安全子调用受限并行。本仓[解释器](../../backend/dsh_bridge.mjs)逐条 await，受限子集禁止循环与任意脚本。单次程序能打包多个读请求，不能据此宣称数据库并行。
- 先把[启动适配](../../backend/dsh.py#L355)中对 Desktop EXE 和 ASAR 的依赖与平台无关的调查协议分离。Linux 仍要强制单案快照、只读工具白名单、原生 turn 起止、凭据隔离、超时与进程回收。补 [Windows 资源采样](../../backend/capacity_http.py#L57)、[CPU 和内存](../../backend/capture_http.py#L75)、[进程树及封存验证](../../backend/check_capacity.py)。云端只能生成独立映射清单，复验内容、路径绑定和可见范围，不改原始 Windows 封印。先无模型验证，再另行授权真实冒烟。
- [Codex CLI](https://developers.openai.com/codex/cli/) 可在 Linux 运行。[非交互模式](https://developers.openai.com/codex/noninteractive/)有 JSON 事件和最终 JSON Schema，[MCP](https://developers.openai.com/codex/mcp/)可接同一只读网关。所查[特性表](https://github.com/openai/codex/blob/main/codex-rs/features/src/lib.rs)将 `code_mode` 列为开发中、默认关闭，[工具实现](https://github.com/openai/codex/blob/main/codex-rs/tools/src/tool_executor.rs)支持向嵌套程序暴露工具。须验证具体客户端、模型和权限。要求明确的编程式调用协议时，可独立评估 [OpenAI Responses API 的 PTC](https://developers.openai.com/api/docs/guides/tools-programmatic-tool-calling)。涉及不同模型、远端运行环境、数据出境范围和计价时单列系统比较，不据此归因 PTC 或沿用 DSH 成绩。网络或实例权限问题先单独查明。

## 四、实际瓶颈和优化顺序

### 现有证据

复算对象为 7B 的 B4、B16 现场（`scratch/card-007/007-b/20261210-234956-b4-b16-m/RCPT-007-B4-B16-M.md`），来源是该目录的 `runs/<档位>/q1、q2/investigations.sqlite3` 的 journal，按 task_id、attempt 和 seq 还原。用同 clock_id 的 monotonic_ns 计算分段，按计划分母评交付。以下数字用于开发环境诊断，不是行业成绩。

| 发现 | 对优化的含义 |
|---|---|
| B4 与 B16 都是 16 个受控案例各跑两遍。每案 999,990 条跨服务 BGL 背景及 10 条可见受控业务记录。[构造源码](../../backend/capacity_input.py)和[查询实现](../../backend/indexed_logs.py)按服务及时间过滤。 | “可查询百万行”成立。查询可按服务名排除大量背景，尚不能证明同服务内复杂混杂日志的检索质量。 |
| B4 32 次调查有 129 次 PTC 程序、232 次子调用。170 次进入查询，62 次被拒，其中返回条数超过范围 27、预算用完 16、参数不合法 15、服务越界 4。按案与 program_id 归组，49 次程序完成至少两次 outcome=ok 的查询。 | 优先消除可预先识别的无效调用。核对有效请求数、拒绝数、模型回合数，单独记录节省或转移的开销。 |
| B4 的 find_logs 计数共 504 行，平均每案 15.75 行，全部工具共 668 行。查询并发峰值 1。170 个 query_finished 中 152 个 duration_ns 为 0，累计记录 280 毫秒。 | 测量分辨率不足。候选条数不代表物理 I/O，不得把 0 当成零耗时，不能用两个 P95 相除推算 GPU 收益。 |
| B4 的 31 份按时正确报告，从最后一次成功查询至回执，中位 10.234 秒，P95 37.766 秒。B16 超时案 `RTCAP-32C7E706` 第 8 次成功查询至失败为 73.609 秒，其后还有 3 次预算拒绝。 | 该段包括模型、工具拒绝、等待、验证和收尾，需逐项配对。它没有证明某一项占满 73.609 秒。先测调查收尾阶段，保留真实失败。 |

**复核方式。** 每批只读打开数据库，按调查 ID 连接同批回执。按 attempt、call_id 连接 query_started 和 query_finished，累加 rows_read 和 duration_ns，按工具拆分。以 ptc_program_started 和 ptc_subcall 的 program_id 绑定每案调用。成功案仅在分段分析中筛选，按同一时钟取最后一个成功 query_finished 到 receipt_written 的差值。P95 用最近秩。失败案到 attempt_failed 单报。结果与 B4 审计明细（`scratch/card-007/007-b/20261210-234956-b4-b16-m/B4-audit.json`）及 B16 门槛分解（`scratch/card-007/007-b/20261210-234956-b4-b16-m/B16-threshold-proof.json`）交叉核对。

### 第一项优化建议

1. **先补计时。** 固定事件时间、首报可见时点和截止逻辑。增加同进程高分辨率耗时旁路，记录时钟分辨率和空探针开销，校验小于 1 毫秒的非空操作能被观测。跨进程只按 ID 及校准后的 UTC 关联。区分队列、DSH 初始化、首个模型响应、各次工具申请与执行、最后一次读取后等待、报告校验和交付。重叠部分只计一次，未配对的等待单列。
2. **再优化 PTC 收尾。** 在工具清单和返回中明示本次剩余查询数、允许的 limit 和返回大小。额度耗尽后不再启动新查询，给出一次受总截止约束的结构化收尾机会。已有证据不够时按原协议返回缺项。拒绝、超时和错误报告不删，不默默截断，不扩大额度，不以评分真值或答案引导模型。先回放超限及异常轨迹，再比较同案实跑。主产品保持 DSH＋PTC，原生工具只用于 CLAIM-03 的内部配对实验。
3. **最后验证数据处理。** 对小范围索引点查继续使用 CPU。在另建的只读数据处理实验中，先试批量字符串过滤、时间桶聚合、按 trace_id 关联和去重。将当前 SQLite 索引以及同列式输入的 CPU 向量化实现与 GPU 对照。优先验证现成 [RAPIDS cuDF](https://developer.nvidia.com/topics/ai/data-science/cuda-x-data-science-libraries/cudf)，只有剖析定位到可独立复用的热点后再考虑自写 CUDA 内核。[5090 的计算能力为 12.0](https://developer.nvidia.com/cuda/gpus)，安装前核查[支持矩阵](https://docs.nvidia.com/datascience/platform-support/index.html)。计算能力编号不能代替已安装的 CUDA 工具包版本。该机 GPU 无法直接缩短远程 DeepSeek API 的模型计算。

### 何时把 GPU 接入产品

以下是建议实验设计，具体改善门槛仍须在测前按 G0 登记。遵循 [NVIDIA CUDA 性能评估指南](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html)，先测可加速部分在关键路径中的比例。

| 项目 | 做法和通过条件 |
|---|---|
| 真实负载与难度 | BGL 用于原始背景，Snowset 仅借同仓查询到达及重叠节奏。另以自有测试服务或获准的公开微服务遥测建立同服务混杂窗口。保持多版本、相同错误码、相似下游报错、健康请求、双故障与迟到记录。分别测试十万、百万、一千万行，行数和字节实计。缺量就缩小档位或标明合成来源，不能复制同一批当独立故障。 |
| 查询与批处理边界 | 原卡单次查询至多 5 万候选行、32 MiB，执行 300 ms，返回 20 条、64 KiB，每案 8 次、全局 4 查询槽。新批量扫描实验限离线预处理或独立分析，按 1、8、32 MiB 分块测拐点，补测超显存流式处理。不得越过原卡预算提前读答案。 |
| 负载与公平性 | 先做零模型固定查询回放，按冷、热、设备常驻分列。保持输入字节、过滤语义、排序和时钟一致，比较 CPU 与 GPU，同机交替运行。调查阶段重放 1、4、16 案并发，另测开放到达。业务 HTTP 请求率、调查到达率、模型请求率和实际查询并发分别计算。现有 H2 250 请求/秒不能换算成 250 案/秒。 |
| 时间与资源 | 端到端计入数据读取、解析、主机至设备传输、计算、同步、结果回传、序列化。另记纯算子时间、峰值显存、主机内存、每秒有效字节、超时、回退、排队和每份正确报告成本。磁盘缓存和设备常驻需列明初始化及摊销次数。 |
| 盈亏边界 | 串行近似下，可加速比例为 f，算子提速 s 倍，额外开销占原总时长 h，预计总加速为 `1 / (1 − f + f/s + h)`。若目标为总耗时下降 10%，需 `f × (1 − 1/s) − h ≥ 0.10`。例如算子快 5 倍、额外开销 2%，至少需占原时长 15%。这是示例，真实并发队列需按整批实测。 |
| 产品准入 | 先逐案核对证据 ID、时间窗、聚合值、排序和缺项完全一致，检查无跨案泄漏。再按独立事故或共享队列整批配对重采样，报告 95% 区间。仅当预先约定的端到端节时、每分钟正确交付数或成本目标中指定的主指标达标，且正确送达、误建议、简单案等待与成本守住容差，才采用 GPU。否则只报告算子成绩，保留 CPU 方案。 |

## 五、下一次决策要看的结果

每个实验保存数据/评分器哈希、实际提交、运行时、环境身份、查询协议、负载种子、原始逐案输出和失败清单。报告分别列出公开榜版本及差距、HolmesGPT 成对差值、PTC 成对差值、CPU/GPU 盈亏边界。缺少匹配对照的项目保持“尚不能判断”。独立盲测按故障来源拆分，防止重复模板夸大样本量。对外公开前复核许可、凭据和客户信息。

当前主卡最高完整通过调查档仍为 B4，B16 第二波并发证据不足，M 未启动。共享账本截至 7C 回执为 210/226，B16 单档尚缺 16 次，若随后运行 M 则合计尚缺 32 次。外部榜单、裁判和额外复测另计，不动用旧授权。后续由负责人宣告，执行 AI 实施，Codex 复核。
