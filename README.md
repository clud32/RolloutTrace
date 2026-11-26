# RolloutTrace · 发布回归调查台

RolloutTrace 是以求职作品为交付目标的服务器告警调查项目。部署成功后若服务出现异常，平台将在受控环境接收告警，核对实际运行版本，调查日志与遥测并发回带证据的结论。

当前处于 G0 立项阶段。`card-000` 是文档和治理基线。部署链路、正式数据和评测成绩待后续卡交付。

- [首份项目权威](authority/AUTHORITY.md) 记录范围、分工、声明、证据与验收规则。
- [登记簿](authority/REGISTRY.md) 记录当前状态、决策、卡、开放问题与候选信源。
- [卡模板](authority/templates/CARD.md)、[推理 AI 说明](authority/prompts/推理AI.md)、[执行 AI 说明](authority/prompts/执行AI.md) 来自本地《权威体系 v2》。

在本机仓库根使用初始化环境运行治理检查。

```powershell
.\.venv\Scripts\python.exe tools/check.py
```

治理脚本使用 Python 标准库及 Git。引导环境与空数据清单用于校验初始提交，正式数据与产品依赖在 G1 登记。
