# RCPT-000（CARD-000）

- 开始 2026-12-04 00:42:34 +0800；回执草稿 2026-12-04 00:44:07 +0800
- 起始 HEAD 259f761d70f41af09b9285c6c866357fc6b20960
- 卡 sha256 5b4b93a46515f775584763bec5e946d9bbb9ba24d473e3fb27e83bd3d9c966c6
- 提交 fa5e77f2aa44e0ba22b78e6117dd256d20df7cea（2026-12-04 00:42:55 +0800）
- 状态：完成

## 偏差

卡面步骤及顺序无偏差。执行使用正式仓已有的 `.venv\Scripts\python.exe`。补充只读核验包含解包前逐项校验、两枚标签指向、标签与工作树的文档字节比对，以及仓外专题 03、04 制稿与入库副本的差异比对。

## 新发现

仓外专题 03、04 制稿与入库副本的 SHA-256 不同。逐行对比显示变动限于适配仓内目录的相对链接，两份入库副本均与随卡 manifest 一致。复核应以 `v3-card-000` 中的文件和随卡 manifest 为准。

## 文档入库复核

- 来源为交付目录中的 `RolloutTrace-v3-CARD-000.zip`，SHA-256 为 `6448cc1426b625f59e79a71af33d0e38bb0117aedbda326903e4f56c71269f39`。清单摘要和起始 HEAD 与卡头相符。
- A0 仅列出未跟踪的 CARD-000 卡面。apply 写入九份清单文档，A1 退出码为 0。入库提交包含九份文档和一卡面。两枚标签的指向见 A9-tags，四份专题的 SHA-256 见 A10-hashes。回执提交另外回填登记簿的卡片行。

## G0 检查

A9 阶段为 G0。ENV、DATA、CODE、AUTH 为 OK，RES、TRACE、REPORT 为 SKIP。汇总为 OK 4、WARN 0、DRIFT 0、SKIP 3。

## 外部目标与 DEC-005 复核

| 目标 | 专题 04 记录的 Datadog 比较及基期 | 本项目复评口径 |
|---|---|---|
| 平均调查耗时 | 以 2025 年 12 月上线为基期，由 11 分钟到约 2 分钟，缩短 82% | 平均调查耗时目标为 120 秒以内，自计划投递计至首报回执。与冻结首版另算相对变化，附超时未送达数、P95 和按时正确送达率。 |
| 平均调查成本 | 同一上线基期，由 25 美元到约 4 美元，下降 84% | 平均每案目标为 4 美元以内，以实际启动调查为分母，计入失败、重试、公摊计算及查询成本。与冻结首版另算相对变化。 |
| 调查质量 | 2026 年 10 月版的内部基准质量分较 2026 年 3 月版提高 44% | 在同一冻结盲测集和评分表上同本地首版比较，记录相对增幅和绝对差。DSH PTC 收益按同模型 C 对 B 另报。 |

- 目标数值与主权威第 5.3 节一致，专题 04 补充上线月份、基期数值和复评方法。登记簿 DEC-005 与专题 04 所录原话「他们的内部成绩是我们打通的目标，第一张卡准备启动吧」均与负责人 2026-12-04 00:28:11（+08:00）发出的原消息逐字一致。原会话 ID 为 `01a2165a-1d0f-7861-b63c-fd5e93e38c37`。专题 04 和登记簿 REF-010 都列有 Datadog 一手披露入口。
- 本轮查验的是文档所载目标及比较口径。项目评测样本、预算和判据待 G0 冻结，产品结果待实验。

## 原始输出

### 00_start

~~~~text
卡 CARD-000
开始 2026-12-04 00:42:34 +0800
HEAD 259f761d70f41af09b9285c6c866357fc6b20960
卡 sha256 5b4b93a46515f775584763bec5e946d9bbb9ba24d473e3fb27e83bd3d9c966c6
manifest sha256 8fbc1c3889203477aab5ce498ed0e3132afc7d3bbbc9e190ed829bc2b9e72db2
文件 9 个
~~~~

### 01_apply

~~~~text
写入 9 个文件（2026-12-04 00:42:43 +0800）
README.md  1f0d34debf870fae → c14505fb57dedae490a47f57dd51d92f44a24d8c7698b0a1865c18f05328048d
authority/AUTHORITY.md  bb98d59389ebfade → 12782f992719a5b2424a4bb336695681d9af3b77fc7e51262e8f07b78d605246
authority/REGISTRY.md  e0407d94f9ade251 → d675cea8deef972d1e5f132cdcaca4e2d7152526f1ebff3bef965a3e233ff23f
authority/prompts/推理AI.md  e8a321f13ee60dd8 → b177b2affef6f0513c5dc937ed51ac009eb5b0d67347fc51de566f269bbf7672
authority/research/01-托管发布排查的收益边界与研究前沿.md  （新文件） → 5467a07153230e392160f11f340d491981658c5416865b12284d44ae05e5c2c8
authority/research/02-事件分级、时间口径与并发调查审计.md  （新文件） → 422d5e267deec9443a792d5778d10ff7d858cbb624b056a21c6ff37049bd9dbe
authority/research/03-托管后端接警、查日志与DSH调用选型.md  （新文件） → 617a25357cbe6544d49b859869e8202695003986edd90324783f75833697585d
authority/research/04-外部评价指标与提升判定.md  （新文件） → 255f210830cbe21b0b3c28d251bb846718f21af9f67cdc141ede44a552e497d8
logs/ai_log.md  03743761da9d5b37 → f0dfd7cd98cbdd2ca9b8976fca1ec3e2d5111661eb469672ef5f0d21cdd6b292
~~~~

### 90_commit_all

~~~~text
提交 fa5e77f2aa44e0ba22b78e6117dd256d20df7cea（2026-12-04 00:42:55 +0800）
标签 v3-card-000
路径 10 个：
README.md
authority/AUTHORITY.md
authority/REGISTRY.md
authority/cards/CARD-000.md
authority/prompts/推理AI.md
authority/research/01-托管发布排查的收益边界与研究前沿.md
authority/research/02-事件分级、时间口径与并发调查审计.md
authority/research/03-托管后端接警、查日志与DSH调用选型.md
authority/research/04-外部评价指标与提升判定.md
logs/ai_log.md
~~~~

### A0

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-04 00:42:39 +0800  结束 2026-12-04 00:42:39 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-000.md
--- stderr ---
~~~~

### A1

~~~~text
$ git diff --check
开始 2026-12-04 00:42:47 +0800  结束 2026-12-04 00:42:47 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A10-hashes

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -
开始 2026-12-04 00:43:46 +0800  结束 2026-12-04 00:43:47 +0800  退出码 0
--- stdout ---
5467a07153230e392160f11f340d491981658c5416865b12284d44ae05e5c2c8  authority/research/01-托管发布排查的收益边界与研究前沿.md
422d5e267deec9443a792d5778d10ff7d858cbb624b056a21c6ff37049bd9dbe  authority/research/02-事件分级、时间口径与并发调查审计.md
617a25357cbe6544d49b859869e8202695003986edd90324783f75833697585d  authority/research/03-托管后端接警、查日志与DSH调用选型.md
255f210830cbe21b0b3c28d251bb846718f21af9f67cdc141ede44a552e497d8  authority/research/04-外部评价指标与提升判定.md
9 manifest files match the working tree and v3-card-000.
--- stderr ---
~~~~

### A9-tags

~~~~text
$ git show-ref --tags
开始 2026-12-04 00:43:23 +0800  结束 2026-12-04 00:43:23 +0800  退出码 0
--- stdout ---
259f761d70f41af09b9285c6c866357fc6b20960 refs/tags/card-000
fa5e77f2aa44e0ba22b78e6117dd256d20df7cea refs/tags/v3-card-000
--- stderr ---
~~~~

### A9

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe tools/check.py
开始 2026-12-04 00:43:01 +0800  结束 2026-12-04 00:43:02 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-BOOTSTRAP-v0.1，0 个文件
[OK] CODE：干净，HEAD fa5e77f 是 v3-card-000 的后继
[OK] AUTH：AUTHORITY v3.1；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~
