# RolloutTrace · 发布回归调查台

RolloutTrace 是以求职作品为交付目标的服务器告警调查项目。部署成功后若服务出现异常，平台将在受控环境接收告警，核对实际运行版本，调查日志与遥测并发回带证据的结论。

现行阶段与文档版本见登记簿。`card-000` 是文档和治理基线。部署链路、正式数据和评测成绩待后续卡交付。

- [项目权威](authority/AUTHORITY.md) 记录范围、分工、声明、证据与验收规则。
- [登记簿](authority/REGISTRY.md) 记录当前状态、决策、卡、开放问题与候选信源。
- [卡模板](authority/templates/CARD.md)、[推理 AI 说明](authority/prompts/推理AI.md)、[执行 AI 说明](authority/prompts/执行AI.md) 沿用本地《权威体系 v2》的治理流程，v3 的角色约束以项目权威为准。

在本机仓库根使用初始化环境运行治理检查。

```powershell
.\.venv\Scripts\python.exe tools/check.py
```

治理脚本使用 Python 标准库及 Git。引导环境与空数据清单用于校验初始提交，正式数据与产品依赖在 G1 登记。

[v3 第 0 号卡与技术路线](authority/cards/CARD-000.md)为本轮选型入口。原 card-000 属于 v2 历史，v3 首卡的 Git 标签为 v3-card-000。

[调查后端与 DSH 选型](authority/research/03-托管后端接警、查日志与DSH调用选型.md) · [外部成绩和自测协议](authority/research/04-外部评价指标与提升判定.md)。Datadog 公开的调查时间、成本和质量改善是追赶目标，达成情况以正式实测为据。
