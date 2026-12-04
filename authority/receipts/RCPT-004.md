# RCPT-004（CARD-004）

- 开始 2026-12-05 05:00:08 +0800；回执草稿 2026-12-05 05:15:10 +0800
- 起始 HEAD 3ee1025523863b7cc88412cbbff4f5a5d37a046f
- 卡 sha256 eddbe909c8cf07fd1c54e012de06fa9fc45948b3d19936dee5aece68c0eddb3e
- 提交 6b0b8c7b27422cb2afaf68127b2259136ef16cfe（2026-12-05 05:00:11 +0800）；提交 5d2823662fca653f9c4de48836bd1765d85fe5f9（2026-12-05 05:14:38 +0800）
- 原执行状态：完成（后端离线交付，真实 DSH＋PTC 待联调）
- 补录状态：`RT3A-01` 真实 DSH＋PTC 已完成，报告和交付回执经恢复流程落盘，CARD-004 待验收。

## 偏差

卡包文件已由制卡方预置。开工前逐字节核对 ZIP、正式卡面和 scratch 载荷后复用。负责人以「执行卡四，做完写回执」直接宣告本卡。正式取证生成的辅助调用首次漏传 Python 子命令，该次未生成文件，按同一步补齐参数后退出 0，最后复核文件范围和 SHA-256。

## 新发现

本机桌面 DSH 的 ASAR 内可核对 0.2.2-rc.3 的 Agent、Tools、Headless、PTC Executor 和 Node PTC Runtime。PATH 上的 DSH 命令是一个指到缺失入口的 shim。可启动入口、授权模型和实际可隔离的本卡运行环境目前待补。DSH 的 read-only 写入策略与单案读取边界分别检查。

治理检查使用已登记的 CODE_TAG `v3-card-001`。卡四治理标签与产品代码提交分别复查，DATA 和阶段按现有登记。

## A0 两张卡的发卡证据

| 卡 | 负责人原话 | 北京时间 | 类型与定位 |
|---|---|---|---|
| CARD-004 | 「执行卡四，做完写回执」 | 2026-12-05 04:55:27.247 +08:00 | 原生用户消息 `msg_01a242d7-2b0e-7d03-8938-9843470dc106`，原会话 JSONL 第 1461 行。正式 start 为 05:00:08。 |
| CARD-003-A | 「/D:/projects/rollouttrace/scratch/card-003/CARD-003-A.md执行」 | 2026-12-05 04:23:23.962 +08:00 | 原生用户消息 `msg_01a242b9-d23a-7251-a8e2-6db9ecc3c5d8`，原会话 JSONL 第 1319 行，早于 3A 开工的 04:25:27。**原始宣告已核实。** |

原会话 ID 为 `01a23cc7-f9e7-7492-982c-abe775ef6b80`。3A 回执与 A0 原日志辅助定位，原始用户消息作为宣告证据。核查范围及原始记录位置留在 `scratch/card-004/A0-declaration-check.md`。003-A 已有的开发数据验收记录照实引用。Python 3.11.9、Node 24.19.0、DSH 0.2.2-rc.3 内置包和 CLI 失败实查见 `scratch/card-004/A0-environment.json`。复算了 3A 三份制卡文档、40 个可见文件和 Agent 清单。

## A1 至 A4 实际结果

| 步骤 | 已交付及证据 |
|---|---|
| A1 串行链路 | 本地入口先持久化后确认接收，恢复后可查同一任务、报告和回执。快照绑定到五份签名校验过的可见文件。相同告警去重，同键异内容有冲突记录。 |
| A2 调查接口 | 产品路径固定 DSH＋PTC。首案的产品运行明确返回 `dsh_profile_unavailable`，未产生 DSH 会话及实际 PTC 调用。Node 桥执行了语法检查。恢复真实联调需可启动的锁定 DSH SDK、项目授权模型及有实际单案读隔离的配置。 |
| A3 离线回归 | 正常调查、缺证或晚到、可见边界、重复投递、重启与交付恢复、跨案、越窗、哈希失配、错误引用、预算耗尽、超时及缺产品前置均纳入离线检查。提交前后各执行 15 项检查，退出码均为 0。 |
| A4 和 A9 | 产品代码提交 `5d2823662fca653f9c4de48836bd1765d85fe5f9`，标签 `v3-card-004` 指向 `6b0b8c7b27422cb2afaf68127b2259136ef16cfe`。产品提交仅含 10 份 backend 文件和执行取证报告。A9 阶段为 G0，ENV、DATA、CODE、AUTH 为 OK，RES、TRACE、REPORT 为 SKIP。WARN 和 DRIFT 均为 0。 |

提交后样本 `investigation-3dcf857bc488442d823c9b66f54460dd` 明确标注 `offline_fixture`。在原始事件中复算外层程序 1 次、子调用 3 次、本地查询 3 次，缓存扫描 4 行、返回 3 行。worker 到首组候选证据采用同进程单调计时，原始两端事件和复算结果均在运行摘要。首组正确证据、模型 token、费用、Loki 扫描和内存尚无适用测量。查询失败和已消耗的调用留在对应失败回执。

[后端说明](../../backend/README.md) · [正式取证报告](../../refs/CARD-004-execution.md)。两次离线摘要为 `scratch/card-004/runs/formal-before-commit/summary.json` 和 `scratch/card-004/runs/formal-after-commit/summary.json`，含报告、回执、计量和本地原始数据库。真实同场实测、真实发布环境及并发评价为后续阶段。

## 负责人追加授权与单案实跑补录

负责人原话「那就用 Desktop 内嵌 headless 加 Cordis 插件，拿 3A 的一案做真实 DSH＋PTC 联调，跑完补卡四回执。登记我的授权」。原生 `user` 消息于北京时间 2026-12-05 05:25:06.521 发出。会话 `01a23cc7-f9e7-7492-982c-abe775ef6b80`，消息 `msg_01a242f2-5158-7212-bf68-868705ce9302`，原会话 JSONL 第 1842 行。本次选择 003-A 的 `RT3A-01`，仅提交该案已验收的合成调查输入及绑定查询返回。授权副本及原文件定位见 [authorization.md](../../scratch/card-004/live/authorization.md)。

| 核验项 | 实际结果 |
|---|---|
| 运行时与模型 | Desktop 的 `app.asar` 内嵌 `@deepseek-ai/dsh` `0.2.2-rc.3`。使用 `headless --json --permission-mode read-only --approval-policy never` 和独立 profile，经内置 `deepseek-official` 适配器调用 `deepseek-flash`。会话 `session-a15ccde9-7fb7-4731-bf76-948f0bbf6296`。原生会话在北京时间 05:36:12.585 至 05:36:18.491 完成一轮。 |
| 单案身份与隔离 | 3A 调查清单 SHA-256 `3bb2f38e569be668bb9c345ce0588f5577e08bc604a843d326241e0296ef501b`；五份可见文件复验并绑定快照 `caf77e1dd21c460cd53aca4824fe7d84441c07d8cc3e584147a45a08a3240573`。Cordis 启用官方 PTC 工具执行器，由受限语法解释器提供 `ptcRuntime`，执行前校验整段程序。模型仅看到 `run_code`，只可组合 `artifact_aggregate`、`find_logs`、`get_evidence`；宿主逐次校验案号、快照、时间和预算。预检包含一条正例和十条执行前拒绝用例。 |
| 真实 PTC 调用 | 原生会话中 2 次 `run_code` 均完成，5 次 PTC 子调用均与原 worker 查询一一对应。第一批查制品聚合和服务日志，第二批回查 3 条证据。5 次本地查询全部成功，0 次拒绝、失败及重试。原 worker 到首组候选证据为 3,266 ms，缓存扫描 258 行、80,017 字节，返回 6 行、2,463 字节。 |
| 调查结论 | 模型判定 `related`。引用 `RT3A-01-E0050` 的新制品异常聚合、`RT3A-01-E0010` 的新制品 TLS 失败与 `RT3A-01-E0011` 的旧制品同端点成功记录。新制品信任包缺 `tax-root-4`。模型给出回滚建议，联调只交付报告。 |
| 进程退出与交付 | 首次启动前发现快照元数据序列化错误，原任务恢复领取后启动唯一一次实际案件会话。DSH 原生 `turn/end` 与 headless `final` 均为 `completed`，原 worker 等待子进程退出达到 145 秒上限，记录 `dsh_deadline_exceeded`。原调查 `investigation-bed1622178624603b7a9b4a93f6c6850`，真实尝试 `attempt-a807c88ce5fe4a8b83514cb508564399`。恢复流程保持原失败回执，从已刷盘的 DSH 会话按 SHA-256 匹配最终答案，用同一冻结快照复核五份原返回值，再由原后端校验和写盘。恢复过程发出 0 次模型请求。恢复调查 `investigation-0a8cfa4e51e842aeb9c5b730bf99761c`，北京时间 05:39:53.259 进入 `delivered`。 |
| 计量与范围 | 5,906 ms 为 DSH 单轮墙钟时间，报告交付经过恢复。DSH 原生会话三条模型使用记录合计 10,398 token，其中非缓存输入 3,195、缓存读取 5,888、输出 1,315。费用与内存未测，此案未做 3A 事后评分、对手测量或生产实测。Desktop 联调适配和恢复脚本留在 scratch，本次实证范围是单案，常规产品入口仍由正式配置提供。 |
| 治理检查 | 补录前 `tools/check.py` 退出 0，阶段 G0。ENV、DATA、CODE、AUTH 为 OK，RES、TRACE、REPORT 为 SKIP，WARN 与 DRIFT 均为 0。负责人保留最终验收登记。 |

初次组装预检未触发预定防护，因超时退出。该次参数为预检占位文本。复验禁用默认 Node PTC、将 headless 启动依赖绑定到受限运行时，并在模型请求前主动终止，确认仅呈现 `run_code`。运行脚本、隔离配置、测试和恢复程序保存在 [本机取证目录](../../scratch/card-004/live/)。

| 证据 | 位置与 SHA-256 |
|---|---|
| 无模型预检 | [preflight.json](../../scratch/card-004/live/check-02/preflight.json) · `80a28bc424c033ac429a66dc0ff7a84670a97c95f2128dbc6f4e6109a38060a1` |
| Headless 事件与宿主查询 | [headless-evidence.ndjson](../../scratch/card-004/live/live-rt3a-01/headless-evidence.ndjson) · `eba8e53a1cff8d8f446e26c3cab01c852ccd84d82ca2e08933d5d6a2519c1b7c` |
| DSH 原生会话及恢复校验 | [recovery-proof.json](../../scratch/card-004/live/live-rt3a-01/recovery-proof.json) 含 `session.v4.jsonl.zstd` 绝对位置；原生会话 SHA-256 `f3f69b1215b8877585b107b439c6449c36f7a4ae3a088ec879d14fcdd63d4d3b`，最终答案文本 SHA-256 `02044764d925c7bbbbec2a4bfebdc2b57cd695c3b97dfd8b8cc3f94d7f01af78`。 |
| 原 worker 状态与失败回执 | [status.json](../../scratch/card-004/live/live-rt3a-01/status.json) · [原失败回执](../../scratch/card-004/live/live-rt3a-01/replay/failures/investigation-bed1622178624603b7a9b4a93f6c6850.json) |
| 恢复后的交付 | [调查报告](../../scratch/card-004/live/live-rt3a-01/recovered/delivery/investigation-0a8cfa4e51e842aeb9c5b730bf99761c.report.json) · [交付回执](../../scratch/card-004/live/live-rt3a-01/recovered/delivery/investigation-0a8cfa4e51e842aeb9c5b730bf99761c.receipt.json) · [恢复状态](../../scratch/card-004/live/live-rt3a-01/recovered-status.json)。报告 SHA-256 `e2368eac391045a4526e032ab5cc73bcec4035041e6d8b0a630d54580057952b`，与交付回执相符。 |

## 原始输出

### 00_start

~~~~text
卡 CARD-004
开始 2026-12-05 05:00:08 +0800
HEAD 3ee1025523863b7cc88412cbbff4f5a5d37a046f
卡 sha256 eddbe909c8cf07fd1c54e012de06fa9fc45948b3d19936dee5aece68c0eddb3e
manifest sha256 c248666bdbd7e5156e0430255026a169dc896d789b44818b00f42b920f832cab
文件 1 个
~~~~

### 01_apply

~~~~text
写入 1 个文件（2026-12-05 05:00:09 +0800）
authority/REGISTRY.md  e82feadf935216ee → 21fb29f0eca611f45122e03276cd3551b9f013131ebe245e50b4ace5071e3f1f
~~~~

### 90_commit_files

~~~~text
提交 6b0b8c7b27422cb2afaf68127b2259136ef16cfe（2026-12-05 05:00:11 +0800）
标签 v3-card-004
路径 2 个：
authority/REGISTRY.md
authority/cards/CARD-004.md
~~~~

### 91_commit_outputs

~~~~text
提交 5d2823662fca653f9c4de48836bd1765d85fe5f9（2026-12-05 05:14:38 +0800）
标签 （不打）
路径 11 个：
backend/README.md
backend/check_offline.py
backend/cli.py
backend/dsh.py
backend/dsh_bridge.mjs
backend/engine.py
backend/queries.py
backend/replay.py
backend/runtime-lock.json
backend/store.py
refs/CARD-004-execution.md
~~~~

### A0-diff

~~~~text
$ git diff --check
开始 2026-12-05 05:00:10 +0800  结束 2026-12-05 05:00:10 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A0-status

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-05 05:00:09 +0800  结束 2026-12-05 05:00:09 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-004.md
--- stderr ---
~~~~

### A2-bridge-syntax

~~~~text
$ node.exe --check backend/dsh_bridge.mjs
开始 2026-12-05 05:12:50 +0800  结束 2026-12-05 05:12:50 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A3-dev-check

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-004/dev/backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-004/runs/dev-first
开始 2026-12-05 05:10:20 +0800  结束 2026-12-05 05:10:22 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-2904bd7f8b55420686f5436b1da2732e
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-004\runs\dev-first\summary.json
--- stderr ---
~~~~

### A3-dev-recheck

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-004/dev/backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-004/runs/dev-verified
开始 2026-12-05 05:11:36 +0800  结束 2026-12-05 05:11:39 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-5a1ca27ff5ce47e98038876cbef1e9af
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-004\runs\dev-verified\summary.json
--- stderr ---
~~~~

### A3-offline

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-004/runs/formal-before-commit
开始 2026-12-05 05:12:50 +0800  结束 2026-12-05 05:12:52 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-41541695635a44b4835fd91024dccc45
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-004\runs\formal-before-commit\summary.json
--- stderr ---
~~~~

### A4-diff

~~~~text
$ git diff --check
开始 2026-12-05 05:14:38 +0800  结束 2026-12-05 05:14:38 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A4-evidence

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-05 05:14:07 +0800  结束 2026-12-05 05:14:07 +0800  退出码 0
--- stdout ---
refs/CARD-004-execution.md b9137ef4e0d08e43270af70271963ecfef07bf55902639eda84f109fa5a02076
--- stderr ---
~~~~

### A4-promote

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-05 05:12:40 +0800  结束 2026-12-05 05:12:40 +0800  退出码 0
--- stdout ---
e2748667e7e97a75070c8742ae2cc94380982de14b9e18a93cd0309163b88347 backend/README.md
03e67d5d284e7cd0181845dda5e991eac9c5fe135f55d28b147424c60899b1c0 backend/check_offline.py
fc0c75a7b99bedd58a3d5bacdecc23d13d6c58c7ec702456ac866556b2a03702 backend/cli.py
656a783c16d1af59b230d189b2a5b86d37b99a61ce1d6eed51b69e0c4fb66265 backend/dsh.py
a0d908066ad904b9d6c4cde092af64c5ddb1783cdecc3d47ceef320c65140e63 backend/dsh_bridge.mjs
3eec5911df949a3d397b3dcb14bea2585b1789f71223909253c9ac64aefcaf2b backend/engine.py
5df84ca746e2b0342d95e7c7703ca8c8bf05ce6d60e8be7593797f07ecfa9d0b backend/queries.py
3a164624b92f0d522193fe77ee42d1f9a4a1fd7bf22ce23078465f25e01d2613 backend/replay.py
0303a7d125872a0ea47adb7215bdc4a6b64a861598491a90dc6fe83f115cc03e backend/runtime-lock.json
b0db430ffe59c3da17862fe6bb5d2608e5b17ee2e09ee8755eff07c8b685b51f backend/store.py
--- stderr ---
~~~~

### A4-scope

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-05 05:14:29 +0800  结束 2026-12-05 05:14:29 +0800  退出码 0
--- stdout ---
5df84ca746e2b0342d95e7c7703ca8c8bf05ce6d60e8be7593797f07ecfa9d0b backend/queries.py
e2748667e7e97a75070c8742ae2cc94380982de14b9e18a93cd0309163b88347 backend/README.md
3eec5911df949a3d397b3dcb14bea2585b1789f71223909253c9ac64aefcaf2b backend/engine.py
a0d908066ad904b9d6c4cde092af64c5ddb1783cdecc3d47ceef320c65140e63 backend/dsh_bridge.mjs
656a783c16d1af59b230d189b2a5b86d37b99a61ce1d6eed51b69e0c4fb66265 backend/dsh.py
0303a7d125872a0ea47adb7215bdc4a6b64a861598491a90dc6fe83f115cc03e backend/runtime-lock.json
03e67d5d284e7cd0181845dda5e991eac9c5fe135f55d28b147424c60899b1c0 backend/check_offline.py
3a164624b92f0d522193fe77ee42d1f9a4a1fd7bf22ce23078465f25e01d2613 backend/replay.py
b0db430ffe59c3da17862fe6bb5d2608e5b17ee2e09ee8755eff07c8b685b51f backend/store.py
b9137ef4e0d08e43270af70271963ecfef07bf55902639eda84f109fa5a02076 refs/CARD-004-execution.md
fc0c75a7b99bedd58a3d5bacdecc23d13d6c58c7ec702456ac866556b2a03702 backend/cli.py
Tracked changes before outputs: none; exact output scope: 11
--- stderr ---
~~~~

### A9-check

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-05 05:14:49 +0800  结束 2026-12-05 05:14:58 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD 5d28236 是 v3-card-001 的后继
[OK] AUTH：AUTHORITY v3.2；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### A9-offline-rerun

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-004/runs/formal-after-commit
开始 2026-12-05 05:14:49 +0800  结束 2026-12-05 05:14:52 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-3dcf857bc488442d823c9b66f54460dd
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-004\runs\formal-after-commit\summary.json
--- stderr ---
~~~~
