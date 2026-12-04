# RCPT-005（CARD-005）

- 开始 2026-12-05 05:55:23 +0800；回执草稿 2026-12-05 06:07:40 +0800
- 起始 HEAD d93c5abba4f2fb6d1a41df89552dfdd8380fca23
- 卡 sha256 2588716fe34dc7c66113ca3d1541688d3303dbeb937ec1d8cd5803573191ee91
- 提交 2c16497461bc868f88be90fcc8c88d54035693ca（2026-12-05 05:55:24 +0800）；提交 fab4fb4c83aacf47152c66c581e0ff400a57da39（2026-12-05 06:07:01 +0800）
- 状态：完成单案真实 DSH＋PTC 自动交付，CARD-005 待验收。

## 偏差

负责人以「开始卡5」明确发卡。默认 `git diff --check` 对实跑源文件的 CRLF 行尾和 EOF 空行退出 2。为保全真跑源码的字节身份，复查仅在本次 Git 命令容许这两种行尾，退出 0。13 份 backend 文件的工作副本、真跑前摘要与实现提交中的原始 Git blob 全部一致。原失败输出和复查都附在本回执。

## 新发现

卡四先收到有效 `final`，随后因等管道 EOF 而超时。卡五用离线传输替身复现了保持 stdin 打开时的等待，并在实跑中验证了插件停订阅、宿主关闭 stdin、子进程正常退出和自动写回执依序发生。现场渲染计时使用宿主单调钟，得到 0 ms 刻度差，分辨率约 15.625 ms。

## 授权与阶段结果

负责人在北京时间 **2026-12-05 05:53:38.539 +08:00** 发出「开始卡5」。原消息角色 `user`，会话 `01a23cc7-f9e7-7492-982c-abe775ef6b80`，消息 `msg_01a2430c-70eb-7150-b0e5-67e6b9ae3618`，原生会话第 2220 行。授权覆盖卡五所列 `RT3A-01` 和已核查的 Desktop DSH 模型配置。[授权留档](../../scratch/card-005/authorization.md)

| 步骤 | 核验结果 |
|---|---|
| A0 | 基线 `d93c5abba4f2fb6d1a41df89552dfdd8380fca23`，CARD-004 已验收。卡包清单 SHA-256 `f2a03bc4f56a59a09adbc61b443df377e0db086e028a0ac952a2f352e3068654`。标签 `v3-card-005` 指向 `2c16497461bc868f88be90fcc8c88d54035693ca`，该提交仅含卡面和登记簿载荷。3A 清单 `3bb2f38e569be668bb9c345ce0588f5577e08bc604a843d326241e0296ef501b`，告警 `RT3A-01-A01`，五份可见文件与卡四同案快照一致。 |
| A1 | `make-alert → enqueue → work → status` 全部退出 0，一个调查 `investigation-2ab1a87ceb5e4e708e2597f5905c1f32` 与一个尝试 `attempt-512298b54d2c49eca237917aa462486a` 自动交付。有效 final、正常进程退出、报告保存及回执写入均可分别定位。 |
| A2 | 模型输出一份 154 字节的紧凑 JSON。中文模板引用 `RT3A-01-E0050`、`RT3A-01-E0010`、`RT3A-01-E0011`、`RT3A-01-E0051`，呈现发布相关、缺少制品构建或配置变更记录，以及人工回滚建议。新增渲染模型调用为 0，展示 1,005 字节，完整 JSON 报告 2,462 字节。 |
| A3 | Desktop 内嵌 Node `24.21.0`、DSH `0.2.2-rc.3`，会话 `session-778090f2-a735-4a06-88f7-ae6e96b792a5` 使用 `deepseek-official/deepseek-flash`。2 次 `run_code`、3 次成功查询已逐项核对原生会话、宿主查询和 SQLite。原生 3 条用量记录合计 8,724 token，含非缓存输入 1,735、缓存读取 5,888、缓存写入 0、输出 1,101。末次请求输出 410 token。 |
| A4 与 A9 | 实现 `fab4fb4c83aacf47152c66c581e0ff400a57da39`。提交后 15 项离线行为、11 项传输回归、三种中文归因、未知分类回退和 CLI 去重通过。G0 检查退出 0，ENV、DATA、CODE、AUTH 为 OK，RES、TRACE、REPORT 为 SKIP，WARN 和 DRIFT 均为 0。 |

端到端 7,469.562 ms，DSH 原生单轮 5,278 ms，已验证 final 到回执写入 78 ms，进程正常收尾 16 ms。卡四历史同案为 5,906 ms 的 DSH 单轮、1,315 个本轮输出 token、542 个末次输出 token，原 worker 145 秒超时且没有自动交付。单案记录用于验证链路和本次用量。[计量口径与执行取证](../../refs/CARD-005-execution.md)

核对实跑 SQLite 中仅有一项任务和一项尝试，报告 SHA-256 `87453c83cb83c5dd6a3f6ab15cd1b595a86b8bd5f277241ffc3d10ee1770663f` 与回执一致。原生会话、逐请求计量、事件锚点及逐查询校验可从现场摘要追查。[报告](../../scratch/card-005/r/worker/delivery/investigation-2ab1a87ceb5e4e708e2597f5905c1f32.report.json) [交付回执](../../scratch/card-005/r/worker/delivery/investigation-2ab1a87ceb5e4e708e2597f5905c1f32.receipt.json) [现场摘要](../../scratch/card-005/live-proof.json) [源码对照](../../scratch/card-005/commit-proof.json)

## 原始输出

### 00_start

~~~~text
卡 CARD-005
开始 2026-12-05 05:55:23 +0800
HEAD d93c5abba4f2fb6d1a41df89552dfdd8380fca23
卡 sha256 2588716fe34dc7c66113ca3d1541688d3303dbeb937ec1d8cd5803573191ee91
manifest sha256 f2a03bc4f56a59a09adbc61b443df377e0db086e028a0ac952a2f352e3068654
文件 1 个
~~~~

### 01_apply

~~~~text
写入 1 个文件（2026-12-05 05:55:23 +0800）
authority/REGISTRY.md  a90a1d0c91c5866f → 986633256c8bc2f3dfd32eb8f22d17b27782a079d41016bae0e790ad815dc014
~~~~

### 90_commit_files

~~~~text
提交 2c16497461bc868f88be90fcc8c88d54035693ca（2026-12-05 05:55:24 +0800）
标签 v3-card-005
路径 2 个：
authority/REGISTRY.md
authority/cards/CARD-005.md
~~~~

### 91_commit_outputs

~~~~text
提交 fab4fb4c83aacf47152c66c581e0ff400a57da39（2026-12-05 06:07:01 +0800）
标签 （不打）
路径 11 个：
backend/README.md
backend/check_delivery.py
backend/check_ptc.mjs
backend/cli.py
backend/dsh.py
backend/dsh_bridge.mjs
backend/engine.py
backend/reporting.py
backend/runtime-lock.json
backend/store.py
refs/CARD-005-execution.md
~~~~

### A0-diff

~~~~text
$ git diff --check
开始 2026-12-05 05:55:24 +0800  结束 2026-12-05 05:55:24 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A0-isolation-preflight

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-005/run-local-check.ps1 preflight preflight
开始 2026-12-05 06:03:16 +0800  结束 2026-12-05 06:03:19 +0800  退出码 0
--- stdout ---
Capability interpreter: 1 positive, 10 reject before read
Guard proved before model invocation. Evidence: D:\projects\rollouttrace\scratch\card-005\preflight\summary.json
--- stderr ---
~~~~

### A0-status

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-05 05:55:23 +0800  结束 2026-12-05 05:55:23 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-005.md
--- stderr ---
~~~~

### A3-live-audit

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-005/audit-live.py
开始 2026-12-05 06:05:57 +0800  结束 2026-12-05 06:05:57 +0800  退出码 0
--- stdout ---
{"investigation": "investigation-2ab1a87ceb5e4e708e2597f5905c1f32", "attempt": "attempt-512298b54d2c49eca237917aa462486a", "dsh_session": "session-778090f2-a735-4a06-88f7-ae6e96b792a5", "report_sha256": "87453c83cb83c5dd6a3f6ab15cd1b595a86b8bd5f277241ffc3d10ee1770663f", "native_session_sha256": "bb40eb93b81665764a4d6e2f0addbbb2eb9a2ba67a920669311a1fe89896795d", "returned_ids": ["RT3A-01-E0010", "RT3A-01-E0011", "RT3A-01-E0050", "RT3A-01-E0051"], "timings": {"receive_to_persist": {"value_ms": 47.0, "source": "same_process_monotonic"}, "persist_to_worker": {"value_ms": 162.84799999999998, "source": "paired_runtime_utc"}, "worker_to_first_candidate": {"value_ms": 3172.0, "source": "same_process_monotonic"}, "receive_to_receipt": {"value_ms": 7469.562, "source": "paired_runtime_utc"}, "final_to_receipt": {"value_ms": 78.0, "source": "same_process_monotonic"}}, "dsh_turn": {"ended_unix_ms": 1796421835654, "reason": "completed", "source": "dsh_native_turn_events", "started_unix_ms": 1796421830376, "wall_ms": 5278}, "cleanup": {"duration_ms": 16.0, "exit_code": 0, "outcome": "exited", "stdin_closed": true, "stdout_reader_closed": true}, "rendering": {"display_bytes": 1005, "duration_ms": 0.0, "model_calls": 0}, "report_bytes": 2462, "final_bytes": 154, "card004": {"native_turn_ms": 5906, "final_bytes": 2014, "usage_totals": {"cacheReadTokens": 5888, "cacheWriteTokens": 0, "inputTokens": 3195, "outputTokens": 1315, "totalTokens": 10398}, "final_output_tokens": 542, "native_session_sha256": "f3f69b1215b8877585b107b439c6449c36f7a4ae3a088ec879d14fcdd63d4d3b", "worker_error": "dsh_deadline_exceeded", "original_receipt": null}}
Verified one SQLite task, one attempt, one native session, three PTC queries and a physical report/receipt pair.
--- stderr ---
~~~~

### A3-live-cli

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-005/run-live.ps1
开始 2026-12-05 06:03:47 +0800  结束 2026-12-05 06:03:55 +0800  退出码 0
--- stdout ---
make-alert exit 0
enqueue exit 0
investigation_id investigation-2ab1a87ceb5e4e708e2597f5905c1f32; snapshot caf77e1dd21c460cd53aca4824fe7d84441c07d8cc3e584147a45a08a3240573
work exit 0
status exit 0
state delivered; attempt attempt-512298b54d2c49eca237917aa462486a; error 
report D:\projects\rollouttrace\scratch\card-005\r\worker\delivery\investigation-2ab1a87ceb5e4e708e2597f5905c1f32.report.json; receipt D:\projects\rollouttrace\scratch\card-005\r\worker\delivery\investigation-2ab1a87ceb5e4e708e2597f5905c1f32.receipt.json
--- stderr ---
~~~~

### A3-offline-before

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-005/run-local-check.ps1 check_offline offline-before
开始 2026-12-05 06:03:16 +0800  结束 2026-12-05 06:03:19 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-b24bb605da8d4a2895ffa59c056c2e9d
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-005\offline-before\summary.json
--- stderr ---
~~~~

### A3-transport-before

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-005/run-local-check.ps1 check_delivery transport-before
开始 2026-12-05 06:03:16 +0800  结束 2026-12-05 06:03:22 +0800  退出码 0
--- stdout ---
Delivery regressions: 11 transport cases, 3 Chinese verdicts, unknown display and CLI deduplication
Evidence: D:\projects\rollouttrace\scratch\card-005\transport-before\summary.json
--- stderr ---
~~~~

### A3-transport-dev

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_delivery.py --corpus scratch/card-003/003-a --out scratch/card-005/transport-dev
开始 2026-12-05 06:01:26 +0800  结束 2026-12-05 06:01:32 +0800  退出码 0
--- stdout ---
Delivery regressions: 11 transport cases, 3 Chinese verdicts, unknown display and CLI deduplication
Evidence: D:\projects\rollouttrace\scratch\card-005\transport-dev\summary.json
--- stderr ---
~~~~

### A4-diff-default

~~~~text
$ git diff --check
开始 2026-12-05 06:07:00 +0800  结束 2026-12-05 06:07:00 +0800  退出码 2
--- stdout ---
backend/dsh.py:385: trailing whitespace.
+            return answer, {**runtime, "cleanup": cleanup["outcome"], "resumed_final": False}
backend/dsh_bridge.mjs:226: trailing whitespace.
+}
backend/dsh_bridge.mjs:227: trailing whitespace.
+
backend/dsh_bridge.mjs:227: new blank line at EOF.
--- stderr ---
~~~~

### A4-diff

~~~~text
$ git -c core.whitespace=cr-at-eol,-blank-at-eof diff --check
开始 2026-12-05 06:07:01 +0800  结束 2026-12-05 06:07:01 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A4-source-hashes

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-005/audit-commit.py
开始 2026-12-05 06:07:26 +0800  结束 2026-12-05 06:07:26 +0800  退出码 0
--- stdout ---
13 raw hashes match live source and Git blobs at fab4fb4c83aacf47152c66c581e0ff400a57da39; tag 2c16497461bc868f88be90fcc8c88d54035693ca; 15 evidence links resolve.
--- stderr ---
~~~~

### A9-check

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-05 06:07:26 +0800  结束 2026-12-05 06:07:35 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD fab4fb4 是 v3-card-001 的后继
[OK] AUTH：AUTHORITY v3.2；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### A9-offline-rerun

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-005/run-local-check.ps1 check_offline offline-after
开始 2026-12-05 06:07:26 +0800  结束 2026-12-05 06:07:29 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-6c7834ecd5b54a879c725470a18c9e0f
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-005\offline-after\summary.json
--- stderr ---
~~~~

### A9-transport-rerun

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-005/run-local-check.ps1 check_delivery transport-after
开始 2026-12-05 06:07:26 +0800  结束 2026-12-05 06:07:33 +0800  退出码 0
--- stdout ---
Delivery regressions: 11 transport cases, 3 Chinese verdicts, unknown display and CLI deduplication
Evidence: D:\projects\rollouttrace\scratch\card-005\transport-after\summary.json
--- stderr ---
~~~~
