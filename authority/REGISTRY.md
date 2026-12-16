# 权威体系 v3｜RolloutTrace 登记簿

本文件登记版本、决策、卡、结果与开放问题。本份随 v3 第 0 号卡应用。历史基线见第 7 节；执行、回执与验收在第 2 节回填。第 1 节保留 V2 快照字段，身份值由脚本生成。治理模板来源为本机 `权威体系v2.zip`，归档 SHA-256 为 `6af26f7073308193baec25915461b0ce74dcb91c691adcb72ed71487e8f3228b`。

## 1. 快照

| 对象 | 现行版本 | 身份值 | 状态 |
|---|---|---|---|
| AUTH | v3.5 | f19033f2d0d95f39a12461b37b7b25a3e2fdd00abf790b3e43e7e5377a3bf211 | 现行，故障调查阶段收尾，MoE 独立立项 |
| STAGE | G0 | - | 阶段收尾，原评测口径未冻结，不提升门禁 |
| LOCK | LOCK-BOOTSTRAP-v0.1 | e73b7cb4bc9c1b227968e317ed2cd96009ecb46108366fc05faea46648c75962 | 治理脚本用基线，Python 3.11.9，产品环境待 G1 |
| DATA | DATA-CARD-003-v1 | 6c1812779bc06012d171c5231e25f217c67dc77c1293c7c990963757dcf82be7 | 本机已核验 BGL 与 Snowset |
| CODE_TAG | card-011 | - | 实验数据、复算工具与主页版本 |
| LAST_CARD | CARD-018 | - | 交接与阶段收尾见第 2 节，原程序基线仍为 card-011 |

结果对象登记 `RV-<名字>`、`IV` 和 `CV`。RV 身份值使用 payload_sha256。

## 2. 卡

| 卡 | 历史标记 | 意图 | 开始 | 结束 | 提交 | 验收 | 状态 |
|---|---|---|---|---|---|---|---|
| CARD-000 | D | v3 首卡：确认技术路线、证据边界与选型交付口径 | 2026-12-04 00:42 | 2026-12-04 00:44 | fa5e77f2aa44 | 2026-12-04 01:07 | 已验收 |
| CARD-001 | - | 定下首报评分办法，复核手算样例与待冻结条件 | 2026-12-04 01:15 | 2026-12-04 01:16 | de3da860993f | 2026-12-04 01:21 | 已验收 |
| CARD-003 | - | 登记 BGL、Snowset，核对 OpenRCA 1.0 榜单 | 2026-12-04 02:02 | 2026-12-04 03:17 | bc4acca2aecf | 2026-12-04 03:22 | 已验收 |
| CARD-004 | - | 跑通告警到调查报告的串行后端，补核 003-A 发卡证据 | 2026-12-05 05:00 | 2026-12-05 05:15 | 6b0b8c7b2742 | 2026-12-05 05:47 | 已验收 |
| CARD-005 | - | 跑通真实 DSH＋PTC 自动交付，精简输出并保留计量 | 2026-12-05 05:55 | 2026-12-05 06:08 | 2c16497461bc | 2026-12-05 06:37 | 已验收 |
| CARD-006 | - | 接入一台测试服务器的真实运行日志 | 2026-12-05 06:53 | 2026-12-05 07:12 | 0fb20f7aa05c | 2026-12-09 09:06 | 已验收 |
| CARD-007 | - | 验证百万行日志查询和多案并发承载 | 2026-12-09 09:43 | 2026-12-09 10:10 | 63665dbd8853 | - | 待验收 |
| CARD-008 | - | GPU MODE 首轮外部评分的选题、离线候选与验证 | 2026-12-14 16:09 | 2026-12-14 16:12 | 985fbee7e665 | 2026-12-14 16:13 | 已验收 |
| CARD-009 | - | 核对开发时间线、主页证据和公开范围 | 2026-12-14 16:25 | 2026-12-14 16:27 | bdabd6d59bf4 | 2026-12-14 16:27 | 已验收 |
| CARD-010 | - | 直方图同机对照与 B200 首次外部评分取证 | 2026-12-14 23:21 | - | d14546e24fe3 | - | 实机分项通过，平台待续 |
| CARD-011 | - | 整理 RTX 5090 实验参数、公开计时与主页复算入口 | 2026-12-15 19:19 | 2026-12-15 19:20 | 26caaad069fa | 2026-12-15 19:21 | 已验收 |
| CARD-018 | - | 阶段收尾，交接 GPU 离线复现资料，MoE 独立立项 | 2026-12-16 21:00 | 2026-12-16 21:03 | ea89675827c5 | 2026-12-16 21:03 | 已验收 |

新卡在历史标记栏填横线，沿用八列以便回执工具回填。001 的[评分协议](protocols/G0-EVAL.md) SHA-256 为 849e3d63cf46108cf987b55995d0dc0a208732e60306e27eb27bbb5e12c11411。

**CARD-007 补充验收，2026-12-13。** 7C 勘察与 Linux 后端配置通过，DSH 仅通过无任务检查。执行基线 `bd16acc2b99107b23794dd42782d40164e86efa7`，本地验收见 `scratch/card-007/007-c/20261213-230416/ACCEPT-007-C.md`，SHA-256 为 `634afa4068534bb494b6527b126ebfa427566e0710d7c432ea693105737777c1`。该时段共享负载未知，未执行真实模型和 PTC 调查。主卡维持待验收，B16 未通过，M 未测。原账本 210/226。

**补充记录，2026-12-14。** 007-G 的本机合成审计和隔离试验通过独立复核，提交 5797303d7efa。复核记录位于 `scratch/card-007/AUDIT-007-G-独立复核.md`，SHA-256 为 `84225657b6879215e43b1e02cba31e3ee2bfd9ffd434f2c2ce8bd22a057bb21b`。不含真实模型、容器或 RCA100 测试，007 仍待验收。

**018 交接范围。** 012 至 017 保留本地卡面和记录，不补造公开验收。017 的本轮 Run 与 Submit 均未发出。007 仍待验收，010 的平台结果仍待续。已完成的个人历史试验不转成新项目成绩。

**CARD-008 公开副本。** DEC-009 只摘录项目相关原话。008 的三个本地提交按原顺序保留，公开副本仅调整本登记簿中的决定摘录、版本标签与提交引用。执行回执保留当时的提交号和哈希，公开副本可按下表定位。两版程序、测试、主权威和执行回执逐字节一致。

| 008 阶段 | 本地取证提交 | 公开副本 |
| --- | --- | --- |
| 代码与专题 | `017e9e3bab45` | [985fbee7e665](https://github.com/clud32/RolloutTrace/commit/985fbee7e665a19016426f440c456c2892581a52)，标签 `v3-card-008` |
| 执行回执 | `eb2a76df875a` | [d99032848710](https://github.com/clud32/RolloutTrace/commit/d99032848710caeb2e8f4c01d388ba3563a01d41) |
| 验收登记 | `e7ce94d5adab` | [3b77b857017a](https://github.com/clud32/RolloutTrace/commit/3b77b857017a0ec2930e69956f7bb9aaa1515a54) |

**GPU 实验，2026-12-15。** [小样本](../refs/CARD-011/small.csv)在 RTX 5090 的 18 组对照已复核。LeetGPU 首次提交通过正确性检查，个人计时与名次未核实。[32 位整数实验](../refs/CARD-011/README.md)记录独立的显卡计数、内存传输与线程配置。两种输入协议分别计量。CARD-011 仅验收资料、复算及发布准备，不生成产品 RV，也不替代 GPU MODE 的正式评分。

## 3. 决策

| 编号 | 决定 | 时间 | 人的原话 | 原因 | 放弃的方案 | 卡 | 状态 |
|---|---|---|---|---|---|---|---|
| DEC-001 | 初始化立项并应用本地权威体系 V2，Codex 担任推理和审计 AI。项目名采用 RolloutTrace。 | 2026-11-26 16:00 +08:00 | 你看我本地已有的权威体系v2，你现在引用，完成初始化，现在你是审计和推理ai，完成初始化，立项，构造第一份权威，给他一个名字吧 | 建立独立仓库与首份权威，为后续按卡执行提供基线。 | - | 初始化 | 立项已授权，名称由 AI 按委托确定，G0 未冻结 |
| DEC-002 | 采用 Loghub BGL 与 Snowset 作为两个公开数据源，形成首份研究专题，供随后技术选型。 | 2026-12-01（会话日期） | 最后一轮边际效益边界和研究前沿，我们马上进技术选型，数据集就刚才那两个，做第一份权威 | 公开日志和查询负载各有来源，自测流水线提供发布归因真值。 | 第 6 节其他历史候选留作背景。 | 旧序列 CARD-001 制备，CARD-002 收录，均已归档 | 数据范围已决定，预算和 G0 验收待确认 |
| DEC-003 | 以 v2 为依据构造 v3 文档基线；Codex 担任审计与推理 AI。 | 2026-12-01（会话日期） | 参考权威体系v2，构造权威v3作为基线，你现在是审计&推理ai | 为选型、交接和随后审计建立同一套规则。 | - | 旧序列 CARD-002（已归档） | 文档基线已授权，入库由 v3 CARD-000 承接 |
| DEC-004 | 归档 v2 和旧序列卡，以 v3 重新制备 CARD-000。 | 2026-12-01（会话日期） | 旧版v2和它产生的卡归档，重做卡0，你现在清楚我们的技术路线吗 | 统一后续选型入口，保留旧卡与原始基线可复核。 | - | CARD-000 | 归档已办理，新卡已制备，验收待登记 |
| DEC-005 | 将 Datadog Bits Investigation 披露的耗时、成本与内部质量改善作为 RolloutTrace 的产品追赶目标，准备 v3 首卡。 | 2026-12-04（会话日期） | 他们的内部成绩是我们打通的目标，第一张卡准备启动吧 | 给首版和后续优化定一个可以检查的外部目标。 | 同模型 C 对 B 独立核算 PTC 收益。 | CARD-000 | 目标已确定，实测与验收待办理 |
| DEC-006 | 按任务连续编号，采用 MIND 的依据、动作、预期及回执写法。 | 2026-12-04（会话日期） | 不用再给卡分类了，你可以参考mind的权威设计去做卡 | 便于按实际任务执行与复核。 | - | CARD-001 | 制卡方式已确定，正式盲测参数待确认 |
| DEC-007 | Codex 负责制卡和验收，执行 AI 按卡执行并提交回执。 | 2026-12-04（会话日期） | 首先，验收和做卡你来做，执行交给执行ai，我说明白了吗 | 明确每张卡的交付与验收责任。 | - | CARD-001 | 分工已生效，000 验收登记见提交 edc1b6eb23fe |
| DEC-008 | 将通用模型借助 DSH＋PTC 与数据后端达到专业调查质量所需的成本列为研究问题。先做 5090 云实例单案接通，再准备公开评测。 | 2026-12-13（会话日期） | 那就把这个研究方向写进权威，先验收卡7C，然后咱们拆下一张卡，在5090上把DSH和PTC跑通，准备打榜 | 分别验证诊断、成本与加速收益。 | - | CARD-007 后续 | 研究方向已登记，未冻结评分、发卡、新增额度、授权 GPU 计算或对外提交。 |
| DEC-009 | 将 GPU MODE 个人公开练习榜纳入独立数据处理专项。由审计 AI 与执行 AI 2 协调制卡和代发。 | 2026-12-14（会话日期） | 摘录「可以写进权威了，我们先拿到第一轮外部评分」及「把不需要云5090的步骤做完」。完整原话存于本地。 | 先获得可比的外部测量，保留同卡同题原始证据。 | 暂缓云端与公开提交。 | CARD-008 | 授权仅限离线制备。实机运行、平台登录和对外提交另行确认。 |
| DEC-010 | 按权威时间线更新 GitHub 首页，核定版本范围后组织推送。 | 2026-12-14（会话日期） | 治理文档，顺着权威顺时间线，更新gitub主页readme。后续授权「那你写卡组织推送吧」 | 让公开代码、回执和可复算数据可以相互核查。 | 不发布本机原件、凭据和无关个人信息。 | CARD-009 | 仅授权本次仓库更新。卡片验收与远端核对分列，未授权平台运行。 |
| DEC-011 | 为本次实验资料发布独立编号，更新主页并一次推送。 | 2026-12-15（会话日期） | 只要实验数据和参数，支持复刻。另要求「你开新卡号呀，不要再用10的系列卡了」。 | 可离线复核全部比较，区分历史记录、正式投稿和产品结论。 | 排除原始日志、运行包、账户信息及设备标识。 | CARD-011 | 主程序保持原状，公开现有复现实验源码和精简记录。打榜另开新卡。 |
| DEC-012 | 从 RolloutTrace 分出 MoE-Reorder，暂停 DSH＋PTC 新增工作。 | 2026-12-16（会话日期），登记 2026-12-16 20:46:40 +08:00 | 摘录「我放行解耦，分开立项，dsh+ptc此处阶段性收尾」「moe的成果新建权威」「我建议不再增加复杂度，但是外界评价是我们的镜子」 | 将故障调查与算力优化的证据分开。 | 不把旧成绩移作新成绩，不扩做业务平台。 | CARD-018 | 本地生效。新项目单独记 DEC-001，原授权不外延。 |

## 4. 结果

| 版本 | 声明 | 配置 sha256 | 种子 | DATA | 提交 | payload_sha256 | 摘要 | 状态 |
|---|---|---|---|---|---|---|---|---|

## 5. 问题

S1 阻断可信交付或可能丢失证据。S2 影响结论或审计。S3 流程缺陷。S4 措辞或外观。

| 编号 | 发现 | 等级 | 现象 | 发现于 | 处理卡 | 解决 | 状态 |
|---|---|---|---|---|---|---|---|
| ISSUE-001 | 缺少与项目匹配的发布归因样本 | S1 | 现有资料未确认同时具备 CI/CD 事件、实际运行制品、告警遥测和归因真值。需要在受控环境生成并记录正控与负控。 | 立项调研 | - | - | 开放 |
| ISSUE-002 | G0 对照及评分口径待冻结 | S2 | 样本划分、预算、正式分母与门槛待确认。 | 初始化 | - | - | 开放 |
| ISSUE-003 | 产品环境、正式数据与执行 AI 待登记 | S2 | 当前 LOCK 与 DATA 只用于基线检查，执行 AI 未指定。 | 初始化 | - | - | 开放 |

## 6. 候选信源

下表为立项调研索引，查阅日期 2026-11-26。数据发布页和引用已记录，正式证据原件、数据身份和再分发条件在后续卡核验登记。

| 编号 | 来源 | 用途与边界 |
|---|---|---|
| REF-001 | [DeepSeek Harness v0.2.3-alpha.2 PTC 文档](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.3-alpha.2/packages/core/tool-executor-ptc/README.md) | 研究原生与 PTC 的工具执行和中间结果边界。 |
| REF-002 | [OpenTelemetry Demo 故障场景](https://opentelemetry.io/docs/demo/feature-flags/) · [遥测说明](https://opentelemetry.io/docs/demo/telemetry-features/) | 生成同一次发布的真值、版本及遥测。单独切换 feature flag 时登记为配置变更。 |
| REF-003 | [ITBench-AA](https://huggingface.co/datasets/ArtificialAnalysis/ITBench-AA) · [Scenario-102 文件清单](https://huggingface.co/api/datasets/ArtificialAnalysis/ITBench-AA/tree/76df38a82288f75ba9e41dc8c515033332497473/sre/Scenario-102) | 实验环境 Kubernetes 告警与遥测的离线调查候选。 |
| REF-004 | [RCAEval](https://github.com/phamquiluan/RCAEval) · [Parquet 发布页](https://huggingface.co/datasets/phamquiluan/RCAEval) | 带根因标签的盲评候选，先考察 RE2-OB 与 RE3-OB。 |
| REF-005 | [Loghub](https://github.com/logpai/loghub) · [Zenodo](https://zenodo.org/records/8196385) | Apache 解析、BGL 大日志压测。使用前核对许可和脱敏状态。 |
| REF-006 | [OpenRCA 官方仓库](https://github.com/microsoft/OpenRCA) · [ICLR 论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf) | 企业级异构遥测复验及程序化查询的研究对照。 |
| REF-007 | [JetBrains CI Builds Repair](https://huggingface.co/datasets/JetBrains-Research/lca-ci-builds-repair) | CI 日志接入候选。 |
| REF-008 | [Argo Rollouts AI 插件](https://github.com/argoproj-labs/rollouts-plugin-metric-ai/) · [HolmesGPT 发布验证](https://holmesgpt.dev/latest/operator/deployment-verification/) · [AWS 调查重跑](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-replaying-investigations.html) | 竞品对照。区分现有发布验证、在线历史调查重跑和本项目计划验证的冻结数据重跑。 |
| REF-009 | [GitHub Webhook](https://docs.github.com/en/webhooks/webhook-events-and-payloads#deployment_status) · [Alertmanager Webhook](https://prometheus.io/docs/alerting/latest/configuration/#webhook_config) · [OTel 日志数据模型](https://opentelemetry.io/docs/specs/otel/logs/data-model/) | 事件接入、告警投递与遥测字段的一手规范。 |
| REF-010 | [Datadog Bits Investigation 原文](https://www.datadoghq.com/blog/bits-investigations-cost-speed-accuracy/)，发布于 2026-11-02，核对于 2026-12-04 | 截至 10 月平均约 2 分钟、约 4 美元；质量相对 3 月内部基准提高 44%。完整基期与复评方法见专题 04。 |
| REF-011 | [Datadog 12 月 10 日更新](https://www.datadoghq.com/blog/bits-investigations-cost-speed-accuracy/) · [Scout 技术报告 v3 图 2](https://web-assets.dd-static.net/42588/1792156398-datadog-scout-post_training_a_model_for_sre_investigations-v3.pdf#page=3) · [SREGym 官方榜](https://www.sregym.com/leaderboard)，核对于 2026-12-13 | 约 2 分钟、每次调查约 2.50 美元为厂商自述。90 题报告与 Lite 17 题分别登记，诊断与缓解分列。 |
| REF-012 | [GPU MODE 公榜](https://www.gpumode.com/competitions) · [PMPP v3 定版配置](https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/problems/pmpp_v3.yaml) · [提交工具](https://github.com/gpu-mode/popcorn-cli/releases/tag/v1.3.34)，核对于 2026-12-14 | 公开练习题、设备组、首笔排名的证据与边界见专题 06。 |

## 7. 基线来源与当前授权

| 项目 | 本次核对时的记录 |
|---|---|
| 建立 v3 时的工作阶段 | G0，文档与技术选型。负责人原话“你怎么就进代码实现了，现在先做文档呀”。监控工作限于分级、挂载位置、统计口径和验收设计。 |
| 本次范围 | 第 018 卡只办理本地交接，DEC-012 取代 DEC-008 与 DEC-009 中继续新增工作的安排。历史授权、成绩与未决项原样保存。原权威 v3.4 见 c373c933c459，原摘要 a5dd44255f2526e242e42044e1df1c3758f1dd3f8ee27cd11f0a0a76618c0073。 |
| 分工 | 负责人决定方向与取舍。Codex 制卡并验收，执行 AI 按卡操作、提交回执。 |
| 限定数据 | 已选 BGL 与 Snowset，现行 DATA 见第 1 节。早期候选库保留在第 6 节作为调研履历。 |
| 尚待冻结 | 正式样本、可接受的误归因和额外等待、资源与成本预算、最小有用改善。分级和并发档位见专题 02，尚未成为验收阈值。 |
| 既有试件 | 先前的本机监控试件属于探索性材料，未登记为正式数据、技术选型决定、RV 或验收依据。 |
| 仓库来处 | 归档时正式库为 259f761d70f41af09b9285c6c866357fc6b20960，旧标签 card-000。v2 母本、完整 Git bundle、旧序列 CARD-001、v3 过渡 CARD-002 和重编前工作登记簿已归档。v3 当前卡为 CARD-000，入库标签 v3-card-000。 |
| 生效范围 | v3 从本轮起作为文档讨论与审计依据。主库应用、回执审计、Codex 验收分别由其实际记录证明。 |

| 来源 | 版本或位置 | SHA-256 |
|---|---|---|
| 治理母本 | 权威体系v2.zip | 6af26f7073308193baec25915461b0ce74dcb91c691adcb72ed71487e8f3228b |
| 正式库原项目权威 | card-000，authority/AUTHORITY.md | bb98d59389ebfade6467511291e5278248aefaa16da702411c4e2d175cd96248 |
| 正式库原登记簿 | card-000，authority/REGISTRY.md | e0407d94f9ade2515a00454cf5790a2edfbce1610b33805efa821f55e9d84a25 |
| 旧基线 Git bundle | RolloutTrace-v2-card-000.bundle | 350cd75ba826741901e956016fbc2ffa7d14a20ce50c76440d97edd1e5a281db |
| 旧序列过渡卡包 | RolloutTrace-权威体系v3-CARD-002.zip | 4dc348bf7c4cc4a1890e593d4b111739c72b47dc0d105def80128e9301f8edc2 |
| 历史文档卡包 | RolloutTrace-CARD-001.zip | ebc83819055aed1f40306afe5e03e5d05e8b64165c0940978ab5ff8bde06dbeb |
| [专题 01](research/01-托管发布排查的收益边界与研究前沿.md) | 2026-12-01 原文 | 5467a07153230e392160f11f340d491981658c5416865b12284d44ae05e5c2c8 |
| [专题 02](research/02-事件分级、时间口径与并发调查审计.md) | 2026-12-01 原文 | 422d5e267deec9443a792d5778d10ff7d858cbb624b056a21c6ff37049bd9dbe |
| [专题 03](research/03-托管后端接警、查日志与DSH调用选型.md) | 2026-12-04 首卡收录，仓库内相对链接 | 617a25357cbe6544d49b859869e8202695003986edd90324783f75833697585d |
| [专题 04](research/04-外部评价指标与提升判定.md) | 2026-12-04 首卡收录，仓库内相对链接 | 255f210830cbe21b0b3c28d251bb846718f21af9f67cdc141ede44a552e497d8 |
| [专题 05](research/05-云端故障调查评测与GPU加速.md) | 2026-12-13 收录，DEC-008，历史 v3.2 见 bd16acc2b991 | 55f42958d48ba70c582545318631197e6d85b6facd025e073ed25d850b599c4d |
| [专题 06](research/06-GPU-MODE个人评测与训练数据处理.md) | 2026-12-14 收录，DEC-009，旧版 v3.3 见 5797303d7efa | b55375f2c8f99371455013dc8c51a35b99be9557b8b156d7b7677c03b070f65b |

当前任务状态见第 2 节，首卡记录见 [CARD-000](cards/CARD-000.md)。负责人宣告、执行、回执及验收属于各自独立的状态。项目工作区归档位置为「RolloutTrace-G0／归档／2026-12-01-重建卡0」。
