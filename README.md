# RolloutTrace · 发布回归调查台

RolloutTrace 是一个服务器告警调查后端。它把告警绑定到发布版本和当时可查询的日志，再通过 DeepSeek Harness（DSH）和 PTC 调用受限查询，生成可以回查证据的报告和交付回执。

## 首次公开与开发时间线

**首次公开推送为 2026 年 12 月 10 日（北京时间，UTC+8）。** 项目自 11 月 26 日起在本地开发，GitHub 仓库于 12 月 4 日创建。本次将已有 Git 历史一次性同步到 GitHub，各提交保留原始日期。下表按北京时间整理。

| 日期 | 本地开发里程碑 |
| --- | --- |
| 2026-11-26 | 初始化项目仓库、治理和验收规则。[立项提交](https://github.com/clud32/RolloutTrace/commit/259f761d70f41af09b9285c6c866357fc6b20960) |
| 2026-12-04 | 确定 v3 技术路线和首报评分口径，登记 Loghub BGL、Snowset 和 OpenRCA 对照资料。[技术路线](authority/cards/CARD-000.md) · [首报评分](authority/protocols/G0-EVAL.md) |
| 2026-12-05 | 打通串行告警调查、真实 DSH＋PTC 自动交付，以及测试服务的日志采集和回查。[自动交付](authority/cards/CARD-005.md) · [日志接入](authority/cards/CARD-006.md) |
| 2026-12-09 | 主卡 006 验收。实现百万行日志索引和有界任务队列，补跑本机 H2，并修复评测标签泄漏。[卡 006 回执](authority/receipts/RCPT-006.md) · [容量测试计划](authority/cards/CARD-007.md) |
| 2026-12-10 | 补充结构化模型报告验证和运行采样处理，将现有开发历史首次同步到 GitHub。[报告验证](https://github.com/clud32/RolloutTrace/commit/a3103de) · [采样修正](https://github.com/clud32/RolloutTrace/commit/a90f55b) |

## 当前验证范围

本机受控 HTTP 持续档以 250 请求/秒运行 10 分钟，服务实收 **149,994/150,000**，峰值在途请求 **39**，响应 P95 **151.43 毫秒**。这组数字衡量测试服务和日志采集链路。16 案 DSH 并发及混合负载仍待正式验收，主卡 007 的状态以登记簿为准。H2 数字来自 12 月 9 日的 CARD-007-A 本机复核。[容量测试计划](authority/cards/CARD-007.md) · [登记簿](authority/REGISTRY.md)

仓库包含后端代码、评测协议、数据摘要和任务记录。复跑依赖另行取得的日志数据、案例输入和本机获授权的 DSH 配置。Git 历史中的部分回执引用开发现场的本地证据。

## 仓库入口

- [后端接口与复跑说明](backend/README.md)
- [项目权威和验收规则](authority/AUTHORITY.md)
- [数据清单](data/MANIFEST.sha256)
- [外部评价与提升判定](authority/research/04-外部评价指标与提升判定.md)

使用 Python 3.11 查看后端命令。按数据清单备齐本地文件后，可运行治理检查。

```powershell
python -B backend/cli.py --help
python -B tools/check.py
```
