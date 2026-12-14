# CARD-009｜按治理时间线更新 GitHub 主页并核实本次发布

| 字段 | 内容 |
|---|---|
| 依据 | DEC-007、DEC-010。负责人要求更新主页并授权组织推送。 |
| base | `3b77b857017a0ec2930e69956f7bb9aaa1515a54` |
| manifest sha256 | `37de29fe4a80f304a283c75e95ef7ce286217504d234358c799891da98675870` |

## 1. 为什么做

让读者从项目主页核对开发日期、首次推送、分项验收和实际测量。明确区分公开数据复算、现场运行与尚未进行的外部评测。保留此前失败与未测项。

## 2. 改什么

允许编辑 README.md、authority/REGISTRY.md 和 logs/ai_log.md。工具另行提交本卡和回执。以公开 008 验收副本为基线。公开副本仅调整登记簿的项目摘录及相应版本引用，原件保留在本地，不发布。主权威仍为 v3.4，007 待验收。禁止改程序、基准、预算和评分，禁止引入外部凭据、本机数据、上游原件、私有资料以及模型或平台请求。

## 3. 怎么做

执行 AI 2 按宣告在已准备好的公开分支工作。先核对 HEAD、card-009 尚不存在、唯一工作树改动为未跟踪的本卡。清单核验脚本的 SHA-256 为 449436242e20284e8bf796f634b545da50a047e7c3d452b3b265a92a56e873a0。以下步骤在仓库根逐条执行，每一步均检查退出码。无需安装、联网或使用 GPU。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$py='.\.venv\Scripts\python.exe'
& $py -B tools/card.py start 009
& $py -B tools/card.py apply 009
& $py -B tools/card.py run 009 02_readme -- $py -B scratch/card-009/release/verify_readme.py
& $py -B tools/card.py run 009 03_pair -- $py -B refs/CARD-007-D/verify.py
& $py -B tools/card.py run 009 04_cpu -- $py -B benchmarks/gpumode/test_offline.py
& $py -B tools/card.py run 009 05_cli -- $py -B backend/cli.py --help
& $py -B tools/card.py run 009 06_diff -- git diff --check
& $py -B tools/card.py commit 009 --part all -m "CARD-009: document release investigation evidence and public timeline"
& $py -B tools/card.py run 009 07_check -- git diff --check HEAD~ HEAD
& $py -B tools/card.py run 009 08_g0 -- $py -B tools/check.py
& $py -B tools/card.py receipt 009
~~~

在 authority/receipts/RCPT-009.md 如实填写状态、偏差与新发现。首轮仅验收本地待发内容，推送状态由远端核验，不在回执里提前宣称发布。不要写入凭据、个人行程、绝对路径、内部账号、会话标识或未公开的用户原话。回执保存原始输出，保持失败对照。

~~~powershell
& $py -B tools/card.py receipt 009 --final
~~~

报告提交号和文件状态。执行方停在回执，不自行 accept 或推送。

## 4. 怎样验收

1. 3 个清单文件、35 个链接、各历史日期与验收分项能回到登记簿和证据。原有正式结果、数据、锁定环境及 007 和 008 状态无变化。第一提交 4 个路径，回执提交 2 个路径。无删除。
2. 配对复算 72 行数据，1000000 same Q2 16 cpp1 copy 行显示 26.03%，区间 24.86% 至 27.49%。保留其他组 FAIL，脚本自身退出 0。CPU 自测 6/6，两个实现各 22 例。CLI 可列出 make-alert、enqueue、work 和 status。
3. G0 为 4 OK、3 SKIP、0 WARN、0 DRIFT。审计 AI 复核后用 accept 009 登记，验收提交仅改登记簿。核验公开范围全部历史版本，不得包含任何本地专用副本。
4. 负责人授权审计 AI 组织本次发布。只向原 GitHub 仓库主分支做快进更新，另送公开标签 v3-card-008、card-009。禁止强推、全分支或全标签推送。发布前核对远端基线 f6bfcb209b2e6b8acda49ce4d20fc4cbf939d822，发布后复核远端主分支、标签和主页内容。发布确认另存于本地。

## 5. 不符时怎样交接

执行方出现身份差异或异常退出即停，保留证据和阻断位置，交审计方复核。远端并行变更时停止发布并核查差异。网络异常先核实远端实际状态，避免重复更新。若存在额外权限需求，保留已完成部分。
