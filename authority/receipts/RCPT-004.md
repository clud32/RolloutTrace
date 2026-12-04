# RCPT-004（CARD-004）

- 开始 2026-12-05 05:00:08 +0800；回执草稿 2026-12-05 05:15:10 +0800
- 起始 HEAD 3ee1025523863b7cc88412cbbff4f5a5d37a046f
- 卡 sha256 eddbe909c8cf07fd1c54e012de06fa9fc45948b3d19936dee5aece68c0eddb3e
- 提交 6b0b8c7b27422cb2afaf68127b2259136ef16cfe（2026-12-05 05:00:11 +0800）；提交 5d2823662fca653f9c4de48836bd1765d85fe5f9（2026-12-05 05:14:38 +0800）
- 状态：完成（后端离线交付，真实 DSH＋PTC 待联调）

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
