# REGISTRY — RolloutTrace 登记簿

本文件登记版本、决策、卡、结果与开放问题。第 1 节保留 V2 快照字段，身份值由脚本生成。治理模板来源为本机 `权威体系v2.zip`，归档 SHA-256 为 `6af26f7073308193baec25915461b0ce74dcb91c691adcb72ed71487e8f3228b`。

## 1. 快照

| 对象 | 现行版本 | 身份值 | 状态 |
|---|---|---|---|
| AUTH | v1.0 | bb98d59389ebfade6467511291e5278248aefaa16da702411c4e2d175cd96248 | 现行，立项版 |
| STAGE | G0 | - | 已立项，评测口径待负责人确认 |
| LOCK | LOCK-BOOTSTRAP-v0.1 | e73b7cb4bc9c1b227968e317ed2cd96009ecb46108366fc05faea46648c75962 | 治理脚本用基线，Python 3.11.9，产品环境待 G1 |
| DATA | DATA-BOOTSTRAP-v0.1 | afdb879eaf1f6d6c8551176dc99baedbe041d8f0f5b4018c69052e76dcb2b7d5 | 空清单，正式数据待 G1 |
| CODE_TAG | card-000 | - | 文档与治理工具初始化基线 |
| LAST_CARD | - | - | 未开卡 |

结果对象登记 `RV-<名字>`、`IV` 和 `CV`。RV 身份值使用 payload_sha256。

## 2. 卡

| 卡 | 类型 | 意图 | 开始 | 结束 | 提交 | 验收 | 状态 |
|---|---|---|---|---|---|---|---|

## 3. 决策

| 编号 | 决定 | 时间 | 人的原话 | 原因 | 放弃的方案 | 卡 | 状态 |
|---|---|---|---|---|---|---|---|
| DEC-001 | 初始化立项并应用本地权威体系 V2，Codex 担任推理和审计 AI。项目名采用 RolloutTrace。 | 2026-11-26 16:00 +08:00 | 你看我本地已有的权威体系v2，你现在引用，完成初始化，现在你是审计和推理ai，完成初始化，立项，构造第一份权威，给他一个名字吧 | 建立独立仓库与首份权威，为后续按卡执行提供基线。 | - | 初始化 | 立项已授权，名称由 AI 按委托确定，G0 未冻结 |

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
