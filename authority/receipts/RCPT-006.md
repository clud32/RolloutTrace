# RCPT-006（CARD-006）

- 开始 2026-12-05 06:53:49 +0800；回执草稿 2026-12-05 07:11:24 +0800
- 起始 HEAD fc896126ea9360ce2554e63a36523dacce6d37c3
- 卡 sha256 5f270d9ec06544abc10ac14353b4885efc56c4222cb653f700437b21956a636f
- 提交 0fb20f7aa05c3c9da7ec6b26cfd549d71a2ab79e（2026-12-05 06:53:50 +0800）；提交 8846afd16f0b73c4db2f24d2cd5456b0f9a484a4（2026-12-05 07:10:51 +0800）
- 状态：阻断于 A1 正式健康案持续档。现场证据已保全，接入实现和离线回归已完成，主验收待补证。

## 偏差

负责人以「/D:/projects/rollouttrace/authority/cards/CARD-006.md做这个」发卡。执行中在健康持续档期间启动了无模型 DSH 预检，预检生成的 Windows 超长会话路径使目录计量触发 I/O 错误，监控提前停止新请求。进程收尾后，汇总又因把原生 `handler_ns` 当作 `latency_ms` 读取而退出 1。现场计数从已保存的请求清单、原生服务日志及采集位置复算。两处均已修复，旧版驱动和执行输出留档。按卡停止发出新的正式请求，补跑等待负责人审阅。[首次现场输出](../../scratch/card-006/log/A1-live-health.txt) [部分现场取证](../../scratch/card-006/health-partial-proof.json)

## 新发现

原目录扫描故障可在相同会话子目录复现 `FileNotFoundError / WinError 3`。Windows 扩展路径计量可以读取同一目录，新增测试覆盖超过 MAX_PATH 的会话路径。收尾现在先写入独立停止记录，再汇总相应日志。已经启动的基线和候选测试进程均退出 0，端口均已关闭。

## 授权与逐步结果

负责人于北京时间 **2026-12-05 06:52:13.646 +08:00** 发出上述指令。原生消息角色 `user`，会话 `01a23cc7-f9e7-7492-982c-abe775ef6b80`，消息 `msg_01a24342-13ce-7751-9eae-211e5c11d3ed`，原始记录第 2480 行。[授权留档](../../scratch/card-006/authorization.md)

| 阶段 | 实查结果 |
|---|---|
| A0 | CARD-005 已验收，基线 `fc896126ea9360ce2554e63a36523dacce6d37c3`。清单 SHA-256 `51054e4c01fbd8d109c78951a440997ba81ec9267dd2de5ca4f8d77da64dffca`，`v3-card-006` 指向 `0fb20f7aa05c3c9da7ec6b26cfd549d71a2ab79e`，只含卡面和登记簿本卡载荷。开工两次资源采样和正式健康案启动前采样均符合 2 GiB 条件。Desktop DSH 0.2.2-rc.3、内嵌 Node 24.21.0、`deepseek-official/deepseek-flash`，无模型启动预检通过。 |
| A1 健康 | `RTLIVE-006-H` 基线 5/5、冒烟 5/5、预热 300/300。持续档实际 239.115 秒，服务收到 4,782/6,000 个请求，均返回 200，另有 1,218 个计划槽未发。按实际观测窗口约 19.999 请求/秒。持续档 4,782 条原生日志、1,796,422 字节。PID 40424 与 13696 收尾退出 0。该档低于每案 5 分钟及 5,700 个请求的验收门槛。 |
| A1 回归 | 正式回归负载未启动。缩档开发验证的健康、回归各收到 60 个持续档请求，分别为实际服务返回的 200 和 503；缩档现场单独登记。 |
| A2 | 正式 `make-alert`、`enqueue` 支持经宿主批准的非 3A 目录、清单摘要及来源，保留原 3A 默认入口。用缩档实际回归日志验证快照转换、原始证据位置、哈希和边界。未知清单、来源／根不一致、篡改、额外文件、晚到与跨案检查通过。两案正式 DSH＋PTC 调查和自动回执待补。 |
| A3 与 A9 | 实现提交 `8846afd16f0b73c4db2f24d2cd5456b0f9a484a4`。提交后 15 项离线行为、11 项传输回归、新清单审批和超长路径计量通过。实际测试服务源码的 SHA-256 与提交相符。G0 退出 0，ENV、DATA、CODE、AUTH 为 OK，RES、TRACE、REPORT 为 SKIP，WARN、DRIFT 均为 0。 |

原生日志含部署起停共 5,096 行、1,913,437 字节，已核对逐行位置和摘要。155 次资源采样的最低可用内存为 1,591,431,168 字节，未观测到低于 1 GiB。型号、CPU、进程峰值和逐档位置见执行取证。正式告警到回执耗时、实际 PTC 查询及 token 均没有现场值。[取证与计量](../../refs/CARD-006-execution.md)

## 原始输出

### 00_start

~~~~text
卡 CARD-006
开始 2026-12-05 06:53:49 +0800
HEAD fc896126ea9360ce2554e63a36523dacce6d37c3
卡 sha256 5f270d9ec06544abc10ac14353b4885efc56c4222cb653f700437b21956a636f
manifest sha256 51054e4c01fbd8d109c78951a440997ba81ec9267dd2de5ca4f8d77da64dffca
文件 1 个
~~~~

### 01_apply

~~~~text
写入 1 个文件（2026-12-05 06:53:50 +0800）
authority/REGISTRY.md  f9c0fe4f1265c2d4 → d0f07c3be21422c4de3b8e3ffdcb9501487f5754dc439e971744884ba29f8f2b
~~~~

### 90_commit_files

~~~~text
提交 0fb20f7aa05c3c9da7ec6b26cfd549d71a2ab79e（2026-12-05 06:53:50 +0800）
标签 v3-card-006
路径 2 个：
authority/REGISTRY.md
authority/cards/CARD-006.md
~~~~

### 91_commit_outputs

~~~~text
提交 8846afd16f0b73c4db2f24d2cd5456b0f9a484a4（2026-12-05 07:10:51 +0800）
标签 （不打）
路径 9 个：
backend/README.md
backend/capture_http.py
backend/check_live_catalog.py
backend/cli.py
backend/dsh.py
backend/live_catalog.py
backend/replay.py
backend/test_service.py
refs/CARD-006-execution.md
~~~~

### A0-diff

~~~~text
$ git diff --check
开始 2026-12-05 06:53:50 +0800  结束 2026-12-05 06:53:50 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A0-dsh-preflight

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_delivery.py --corpus scratch/card-003/003-a --out scratch/card-006/dsh-preflight --preflight-profile scratch/card-006/desktop-profile.json
开始 2026-12-05 07:05:09 +0800  结束 2026-12-05 07:05:13 +0800  退出码 0
--- stdout ---
Capability interpreter: 1 positive, 10 reject before read
Guard proved before model invocation. Evidence: D:\projects\rollouttrace\scratch\card-006\dsh-preflight\summary.json
--- stderr ---
~~~~

### A0-resources

~~~~text
$ C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe -NoProfile -File scratch/card-006/measure-start.ps1
开始 2026-12-05 06:53:50 +0800  结束 2026-12-05 06:53:55 +0800  退出码 0
--- stdout ---
{
  "tool": "Get-CimInstance Win32_OperatingSystem/Win32_Processor; Get-PSDrive D",
  "os": "Microsoft Windows 11 家庭版 中文版",
  "build": "26200",
  "cpu": "12th Gen Intel(R) Core(TM) i7-12800HX",
  "cores": 16,
  "threads": 24,
  "host_total_bytes": 16898166784,
  "python": "Python 3.11.9",
  "allowed_by_samples": true,
  "samples": [
    {
      "time_utc": "2026-12-04T22:53:52.5872185Z",
      "free_bytes": 3311214592,
      "disk_free_bytes": 178623467520
    },
    {
      "time_utc": "2026-12-04T22:53:54.9373544Z",
      "free_bytes": 3308920832,
      "disk_free_bytes": 178623467520
    }
  ]
}
--- stderr ---
~~~~

### A0-status

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-05 06:53:49 +0800  结束 2026-12-05 06:53:49 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-006.md
--- stderr ---
~~~~

### A1-capture-development

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/capture_http.py --out scratch/card-006/capture-dev --development
开始 2026-12-05 06:56:30 +0800  结束 2026-12-05 06:56:32 +0800  退出码 3
--- stdout ---
RTLIVE-006-H stopped: capture_StopRun_service_deployment_identity_mismatch
--- stderr ---
~~~~

### A1-dev-capture-final

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/capture_http.py --out scratch/card-006/capture-dev6 --development
开始 2026-12-05 06:59:01 +0800  结束 2026-12-05 06:59:24 +0800  退出码 0
--- stdout ---
RTLIVE-006-H baseline: {'http_response': 2}
RTLIVE-006-H smoke: {'http_response': 2}
RTLIVE-006-H warm: {'http_response': 10}
RTLIVE-006-H sustain: {'http_response': 60}
RTLIVE-006-R baseline: {'http_response': 2}
RTLIVE-006-R smoke: {'http_response': 2}
RTLIVE-006-R warm: {'http_response': 10}
RTLIVE-006-R sustain: {'http_response': 60}
[{'case': 'RTLIVE-006-H', 'state': 'captured', 'stop_reason': None, 'sustain': 60}, {'case': 'RTLIVE-006-R', 'state': 'captured', 'stop_reason': None, 'sustain': 60}]
--- stderr ---
~~~~

### A1-dev-capture-ok

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/capture_http.py --out scratch/card-006/capture-dev5 --development
开始 2026-12-05 06:57:51 +0800  结束 2026-12-05 06:58:04 +0800  退出码 1
--- stdout ---
RTLIVE-006-H baseline: {'http_response': 2}
RTLIVE-006-H smoke: {'http_response': 2}
RTLIVE-006-H warm: {'http_response': 10}
RTLIVE-006-H sustain: {'http_response': 60}
--- stderr ---
Traceback (most recent call last):
  File "D:\projects\rollouttrace\scratch\card-006\dev\capture_http.py", line 492, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\capture_http.py", line 479, in main
    result = capture_case(root, case, fault, DEVELOPMENT if opts.development else SCHEDULE)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\capture_http.py", line 428, in capture_case
    _, observations = summarize(case_root, phases)
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\capture_http.py", line 333, in summarize
    counts = defaultdict(list)
             ^^^^^^^^^^^
NameError: name 'defaultdict' is not defined
~~~~

### A1-dev-capture-rerun

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/capture_http.py --out scratch/card-006/capture-dev4 --development
开始 2026-12-05 06:57:34 +0800  结束 2026-12-05 06:57:38 +0800  退出码 3
--- stdout ---
RTLIVE-006-H baseline: {'http_response': 2}
RTLIVE-006-H stopped: collector_io_failure
--- stderr ---
~~~~

### A1-dev-capture

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/capture_http.py --out scratch/card-006/capture-dev2 --development
开始 2026-12-05 06:57:05 +0800  结束 2026-12-05 06:57:07 +0800  退出码 3
--- stdout ---
RTLIVE-006-H stopped: capture_StopRun_service_deployment_identity_mismatch
--- stderr ---
~~~~

### A1-health-summary-recovery

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/recover-health-summary.py
开始 2026-12-05 07:06:26 +0800  结束 2026-12-05 07:06:26 +0800  退出码 1
--- stdout ---
--- stderr ---
Traceback (most recent call last):
  File "D:\projects\rollouttrace\scratch\card-006\recover-health-summary.py", line 76, in <module>
    main()
  File "D:\projects\rollouttrace\scratch\card-006\recover-health-summary.py", line 35, in main
    assert len(planned) == rate * duration and [row["slot"] for row in planned] == list(range(rate * duration))
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
~~~~

### A1-live-health

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/capture_http.py --out scratch/card-006/h --case RTLIVE-006-H
开始 2026-12-05 07:00:01 +0800  结束 2026-12-05 07:05:13 +0800  退出码 1
--- stdout ---
RTLIVE-006-H baseline: {'http_response': 5}
RTLIVE-006-H smoke: {'http_response': 5}
RTLIVE-006-H warm: {'http_response': 300}
RTLIVE-006-H sustain: {'http_response': 4782}
--- stderr ---
Traceback (most recent call last):
  File "D:\projects\rollouttrace\backend\capture_http.py", line 500, in <module>
    if __name__ == "__main__":
                         ^^^^^^
  File "D:\projects\rollouttrace\backend\capture_http.py", line 487, in main
    continue
         ^^^^
  File "D:\projects\rollouttrace\backend\capture_http.py", line 432, in capture_case
    try:

  File "D:\projects\rollouttrace\backend\capture_http.py", line 355, in summarize
    latencies = sorted(r["event"]["handler_ns"] / 1_000_000 for r in matching)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capture_http.py", line 355, in <genexpr>
    latencies = sorted(r["event"]["handler_ns"] / 1_000_000 for r in matching)
                       ~~~~~~~~~~^^^^^^^^^^^^^^
KeyError: 'latency_ms'
~~~~

### A1-partial-proof

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/audit-partial.py
开始 2026-12-05 07:08:41 +0800  结束 2026-12-05 07:08:41 +0800  退出码 0
--- stdout ---
{"case": "RTLIVE-006-H", "state": "partial", "sustained": 4782, "elapsed": 239.11501, "unissued": 1218, "all_statuses": {"200": 4782}, "raw_bytes": 1796422, "failure_reproduction": {"type": "FileNotFoundError", "winerror": 3, "filename": "D:\\projects\\rollouttrace\\scratch\\card-006\\dsh-preflight\\runtime\\home\\sessions\\--D-projects-rollouttrace-scratch-card-006-dsh-preflight-snapshots-caf77e1dd21c460cd53aca4824fe7d84441c07d8cc3e584147a45a08a3240573--\\session-c09e3b5f-1d4d-4701-ace1-38d0fab6eb63"}, "corrected_size_scan_bytes": 8518727}
--- stderr ---
~~~~

### A2-catalog-isolation

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_live_catalog.py --capture-case scratch/card-006/capture-dev6/RTLIVE-006-R --out scratch/card-006/catalog-offline-final
开始 2026-12-05 07:09:23 +0800  结束 2026-12-05 07:09:24 +0800  退出码 0
--- stdout ---
Approved non-3A CLI input; wrong root, unapproved manifest/source, unsafe paths, tampering, extra files, cross-case and late evidence rejected.
Capture size accounting validates nested Windows session paths beyond MAX_PATH.
--- stderr ---
~~~~

### A2-catalog-offline

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_live_catalog.py --capture-case scratch/card-006/capture-dev6/RTLIVE-006-R --out scratch/card-006/catalog-offline-before
开始 2026-12-05 07:03:53 +0800  结束 2026-12-05 07:03:54 +0800  退出码 0
--- stdout ---
Approved non-3A CLI input; wrong root, unapproved manifest/source, unsafe paths, tampering, extra files, cross-case and late evidence rejected.
--- stderr ---
~~~~

### A2-dev-snapshot-final

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/live_catalog.py --capture-case scratch/card-006/capture-dev6/RTLIVE-006-R --out scratch/card-006/snapshot-dev3 --development
开始 2026-12-05 07:02:45 +0800  结束 2026-12-05 07:02:46 +0800  退出码 0
--- stdout ---
{"case_id": "RTLIVE-006-R", "manifest_sha256": "bef6c00046dd30d75739c04c5b6f0c604f0c27c01c38420b5af2f0656e111b67", "snapshot_id": "e29a847c5fc6f6ef113a179699e33f3e9c1f3706f50422684d9cefaef42c798e", "files": {"case.json": 517, "deploy.json": 508, "alert.json": 473, "logs.ndjson": 33312, "metrics.ndjson": 830}, "exclusions": []}
--- stderr ---
~~~~

### A2-dev-snapshot-rerun

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/live_catalog.py --capture-case scratch/card-006/capture-dev6/RTLIVE-006-R --out scratch/card-006/snapshot-dev2 --development
开始 2026-12-05 07:02:13 +0800  结束 2026-12-05 07:02:13 +0800  退出码 1
--- stdout ---
--- stderr ---
Traceback (most recent call last):
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 264, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 255, in main
    outcome = build(args.capture_case.resolve(), args.out.resolve(), accept_development=args.development)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 184, in build
    latencies = sorted(r["event"]["latency_ms"] for r in visible)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 184, in <genexpr>
    latencies = sorted(r["event"]["latency_ms"] for r in visible)
                       ~~~~~~~~~~^^^^^^^^^^^^^^
KeyError: 'latency_ms'
~~~~

### A2-dev-snapshot

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-006/dev/live_catalog.py --capture-case scratch/card-006/capture-dev6/RTLIVE-006-R --out scratch/card-006/snapshot-dev --development
开始 2026-12-05 07:01:57 +0800  结束 2026-12-05 07:01:58 +0800  退出码 1
--- stdout ---
--- stderr ---
Traceback (most recent call last):
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 264, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 255, in main
    outcome = build(args.capture_case.resolve(), args.out.resolve(), accept_development=args.development)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 125, in build
    summary, trigger, deployments, starts, phases, source_map = verify_capture(case_dir, accept_development)
                                                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\scratch\card-006\dev\live_catalog.py", line 91, in verify_capture
    driver["body"]["message"] == fact["message"] and fact["response_sent"],
                                                     ~~~~^^^^^^^^^^^^^^^^^
KeyError: 'response_sent'
~~~~

### A2-legacy-offline

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-006/legacy-before
开始 2026-12-05 07:09:23 +0800  结束 2026-12-05 07:09:26 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-f9ac1d68eee244fcbd238e21925e0477
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-006\legacy-before\summary.json
--- stderr ---
~~~~

### A2-transport-offline

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_delivery.py --corpus scratch/card-003/003-a --out scratch/card-006/transport-before
开始 2026-12-05 07:09:23 +0800  结束 2026-12-05 07:09:29 +0800  退出码 0
--- stdout ---
Delivery regressions: 11 transport cases, 3 Chinese verdicts, unknown display and CLI deduplication
Evidence: D:\projects\rollouttrace\scratch\card-006\transport-before\summary.json
--- stderr ---
~~~~

### A3-diff

~~~~text
$ git diff --check
开始 2026-12-05 07:10:51 +0800  结束 2026-12-05 07:10:51 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A9-catalog

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_live_catalog.py --capture-case scratch/card-006/capture-dev6/RTLIVE-006-R --out scratch/card-006/catalog-after
开始 2026-12-05 07:11:00 +0800  结束 2026-12-05 07:11:01 +0800  退出码 0
--- stdout ---
Approved non-3A CLI input; wrong root, unapproved manifest/source, unsafe paths, tampering, extra files, cross-case and late evidence rejected.
Capture size accounting validates nested Windows session paths beyond MAX_PATH.
--- stderr ---
~~~~

### A9-check

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-05 07:11:00 +0800  结束 2026-12-05 07:11:10 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD 8846afd 是 v3-card-001 的后继
[OK] AUTH：AUTHORITY v3.2；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### A9-legacy

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-006/legacy-after
开始 2026-12-05 07:11:00 +0800  结束 2026-12-05 07:11:04 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-b2f9719d6cb54aa4a633b515b01112ae
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-006\legacy-after\summary.json
--- stderr ---
~~~~

### A9-transport

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_delivery.py --corpus scratch/card-003/003-a --out scratch/card-006/transport-after
开始 2026-12-05 07:11:00 +0800  结束 2026-12-05 07:11:08 +0800  退出码 0
--- stdout ---
Delivery regressions: 11 transport cases, 3 Chinese verdicts, unknown display and CLI deduplication
Evidence: D:\projects\rollouttrace\scratch\card-006\transport-after\summary.json
--- stderr ---
~~~~
