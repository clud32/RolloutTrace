# RCPT-007（CARD-007）

- 开始 2026-12-09 09:43:13 +0800；回执草稿 2026-12-09 10:09:03 +0800
- 起始 HEAD c46f528edcb72f75c69981295a27ff1cf0549a2f
- 卡 sha256 bdce72604c9a60b7c8b099a3655287e62c2b10767c3abc45771ebb76c7f95f41
- 提交 63665dbd88533979fff978df20ed105e176688ba（2026-12-09 09:43:14 +0800）；提交 d4af59501414d0a2d16363edb62bfbefbee91cbe（2026-12-09 09:58:18 +0800）；提交 fc981140f2e753b162dd6c8d9328be3e55632fc7（2026-12-09 10:08:54 +0800）
- 状态：索引和队列离线通过，正式 HTTP 通过至 H1。H2 阻断于启动内存门槛，真实 DSH 调查等待模型额度确认，主验收待补。

## 偏差

H2 守卫两次测得约 5.377 和 5.347 GiB 可用内存，均低于 6 GiB。同期 D 盘约有 105.886 GiB 可用。守卫退出码为 3，服务未起，完成 0/150,000。另有一次约 23 秒的短诊断，未计入 H2。此项触发 A4 第一类租机评估条件，H2 和 B16 仍缺实测峰值，无可复核的租机规格或费用承诺。[H2 资源门槛](../../scratch/card-007/runs/H2/resources-start.json)

截至本回执，负责人尚未确认本卡模型额度，真实模型冒烟与 A1、A4、B1、B4、B16、M 均为 0 次。真实交付、DSH 重叠、token、计费、P95 和吞吐倍数仍缺实测。[各档实测状态](../../scratch/card-007/report/summary.json)

## 新发现

离线验证早期暴露两处测试问题。终止等待进程时，共享事件失去响应，改为独立释放信号后重跑。随后修正离线探针打开 SQLite URI 时遗漏的 `uri=True`。最终回归通过，早期日志留在现场日志目录。[离线最终汇总](../../scratch/card-007/offline-final/summary.json)

## 授权与逐项结果

- A0。负责人于北京时间 2026-12-09 09:42:01.206 在原生聊天指定 `D:\projects\rollouttrace\scratch\card-007\CARD-007.md` 并发出「执行」。角色 `user`，消息 `msg_01a25876-f6f6-7ca3-9c4f-fc8d63103b89`，原记录第 457 行。CARD-006 已验收。清单 SHA-256 为 `46c986fcb8000b2a353d45914dbc1efa87969359cf82cbbe28a69e80450c90aa`，`v3-card-007` 指向 `63665dbd88533979fff978df20ed105e176688ba`。正式 HTTP 与最终离线复跑使用 `d4af59501414d0a2d16363edb62bfbefbee91cbe`。BGL 和 Snowset SHA-256 均符合正式数据清单；DSH 0.2.2-rc.3、Node 24.21.0 的无模型预检通过。[授权定位](../../scratch/card-007/authorization.json) [数据核验](../../scratch/card-007/data-proof.json) [运行时预检](../../scratch/card-007/preflight/summary.json)
- A1。16 个冻结案的 A、B 视图每案分别有 100,000、1,000,000 个有效日志行；B 的 16 案逻辑量为 10,789,801,500 字节，共享物理索引数据库为 945,328,128 字节。离线观测到 5 个查询中同时 4 个进入实际读函数，退出一项后第 5 个继续；重复任务、过期尝试、晚到及跨案隔离检查通过。3A 离线和交付回归分别通过 15 项和 11 项。[索引大小](../../scratch/card-007/index-storage.json) [离线并发证据](../../scratch/card-007/offline-final/summary.json)
- A2、A3。H0 跑满 1,200/1,200，请求至响应 P95 为 1.074 ms。H1 跑满 30,000/30,000，P95 为 101.678 ms。两档均逐请求关联日志，非预期响应、未发和传输失败均为 0。H0、H1 分别验证 11、297 个预期 503。H2 在启动前阻断，真实模型各档待补。[HTTP 独立复算](../../scratch/card-007/http-audit.json)
- A4。达到第一类租机评估条件。项目盘满足门槛，使用新环境时仍需先检查两次内存样本。租机开通和费用由负责人决定。[H2 启动采样](../../scratch/card-007/runs/H2/resources-start.json)
- A5。实现与取证摘要分别提交。`git diff --check` 通过。A9 退出码 0，G0 为 OK 4、SKIP 3、WARN 0、DRIFT 0。[执行取证](../../refs/CARD-007-execution.md) [证据 SHA-256 清单](../../scratch/card-007/evidence-sha256.txt)

## 原始输出

### 00_start

~~~~text
卡 CARD-007
开始 2026-12-09 09:43:13 +0800
HEAD c46f528edcb72f75c69981295a27ff1cf0549a2f
卡 sha256 bdce72604c9a60b7c8b099a3655287e62c2b10767c3abc45771ebb76c7f95f41
manifest sha256 46c986fcb8000b2a353d45914dbc1efa87969359cf82cbbe28a69e80450c90aa
文件 1 个
~~~~

### 01_apply

~~~~text
写入 1 个文件（2026-12-09 09:43:13 +0800）
authority/REGISTRY.md  1894e5080b03a029 → 22c55c80d50329d5a64f22a4e2c4f06cfdcc24a904a047a68d4dafc51c0c7b59
~~~~

### 90_commit_files

~~~~text
提交 63665dbd88533979fff978df20ed105e176688ba（2026-12-09 09:43:14 +0800）
标签 v3-card-007
路径 2 个：
authority/REGISTRY.md
authority/cards/CARD-007.md
~~~~

### 91_commit_outputs

~~~~text
提交 d4af59501414d0a2d16363edb62bfbefbee91cbe（2026-12-09 09:58:18 +0800）
标签 （不打）
路径 11 个：
backend/README.md
backend/capacity_http.py
backend/capacity_input.py
backend/capacity_offline.py
backend/check_capacity.py
backend/engine.py
backend/indexed_logs.py
backend/queries.py
backend/replay.py
backend/slots.py
backend/store.py
~~~~

### 92_commit_outputs

~~~~text
提交 fc981140f2e753b162dd6c8d9328be3e55632fc7（2026-12-09 10:08:54 +0800）
标签 （不打）
路径 1 个：
refs/CARD-007-execution.md
~~~~

### A0-data

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-007/verify_data.py
开始 2026-12-09 09:44:07 +0800  结束 2026-12-09 09:44:18 +0800  退出码 0
--- stdout ---
data/raw/card-003/BGL.zip 57489019 d67fd82a711aea0157a9b83175892c6ee60e384a2ddf5bc51f39118453816da8
data/raw/card-003/snowset-main.csv.gz 7574674365 b98fa6eea864c647fac3f88ad82f50b36174aa006f03c3fb9763c3df1b1d4e66
--- stderr ---
~~~~

### A0-diff

~~~~text
$ git diff --check
开始 2026-12-09 09:43:13 +0800  结束 2026-12-09 09:43:13 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A0-runtime-preflight

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_delivery.py --corpus scratch/card-003/003-a --out scratch/card-007/preflight --preflight-profile scratch/card-006/006-a/t2/desktop-profile.json
开始 2026-12-09 09:51:20 +0800  结束 2026-12-09 09:51:21 +0800  退出码 0
--- stdout ---
Capability interpreter: 1 positive, 10 reject before read
Guard proved before model invocation. Evidence: D:\projects\rollouttrace\scratch\card-007\preflight\summary.json
--- stderr ---
~~~~

### A0-status

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-09 09:43:13 +0800  结束 2026-12-09 09:43:13 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-007.md
--- stderr ---
~~~~

### A1-diff

~~~~text
$ git diff --check
开始 2026-12-09 09:58:17 +0800  结束 2026-12-09 09:58:17 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A1-http-diagnostic

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-007/check_http_dev.py
开始 2026-12-09 09:53:17 +0800  结束 2026-12-09 09:53:41 +0800  退出码 0
--- stdout ---
{"stage": "H2", "diagnostic": true, "passed": true, "planned": 5750, "elapsed_s": 23.15007659999992, "issue_rate": 250, "nominal_duration_s": 23, "max_inflight": 37, "steady_inflight_p50": 32, "latency_p95_s": 0.14119430000027933, "received": 5747, "correlated": 5747, "outcomes": {"http": 5747, "scheduler_missed": 3}, "server_status": {"200": 5691, "503": 56}, "duplicate_server_ids": 0, "unplanned_due_protection": 0, "guard": null, "service": {"pid": 30264, "port": 52459, "utc": "2026-12-09T01:53:18.061129Z"}, "service_exit_code": 0}
--- stderr ---
~~~~

### A1-http-final

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-007/check_http_final.py
开始 2026-12-09 09:58:14 +0800  结束 2026-12-09 09:58:17 +0800  退出码 0
--- stdout ---
{"stage": "H0", "diagnostic": true, "passed": true, "planned": 60, "elapsed_s": 3.0008147999997163, "issue_rate": 20, "nominal_duration_s": 3, "max_inflight": 1, "steady_inflight_p50": null, "latency_p95_s": 0.0011398999995435588, "received": 60, "correlated": 60, "outcomes": {"http": 60}, "server_status": {"200": 60}, "duplicate_server_ids": 0, "started_utc": "2026-12-09T01:58:14.707880Z", "ended_utc": "2026-12-09T01:58:17.711224Z", "downstream_wait_config_s": 0, "downstream_wait_p50_s": 1.100000190490391e-06, "downstream_wait_p95_s": 2.599999788799323e-06, "unplanned_due_protection": 0, "guard": null, "service": {"pid": 2500, "port": 65210, "utc": "2026-12-09T01:58:14.500976Z"}, "service_exit_code": 0}
--- stderr ---
~~~~

### A1-legacy-transport

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_delivery.py --corpus scratch/card-003/003-a --out scratch/card-007/legacy-transport
开始 2026-12-09 09:52:59 +0800  结束 2026-12-09 09:53:04 +0800  退出码 0
--- stdout ---
Delivery regressions: 11 transport cases, 3 Chinese verdicts, unknown display and CLI deduplication
Evidence: D:\projects\rollouttrace\scratch\card-007\legacy-transport\summary.json
--- stderr ---
~~~~

### A1-legacy

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_offline.py --corpus scratch/card-003/003-a --out scratch/card-007/legacy-offline
开始 2026-12-09 09:52:59 +0800  结束 2026-12-09 09:53:01 +0800  退出码 0
--- stdout ---
Offline checks: 15 behaviors; fixture delivered investigation-a44a9f896e804e968e41f114e31c7c45
Positive counts: {"outer_programs": 1, "ptc_subcalls": 3, "queries_failed": 0, "queries_succeeded": 3, "queries_without_finish": 0, "query_attempts": 3, "query_retries": 0, "rejected_before_query": 0}
Product path: dsh_profile_unavailable | no DSH session or live program ran
Evidence: D:\projects\rollouttrace\scratch\card-007\legacy-offline\summary.json
--- stderr ---
~~~~

### A1-offline-final

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py offline --plan scratch/card-007/inputs/plan.json --out scratch/card-007/offline-final
开始 2026-12-09 09:56:00 +0800  结束 2026-12-09 09:56:02 +0800  退出码 0
--- stdout ---
Indexed scope/empty window, five workers/four reads, crash recovery, stale rejection and single delivery passed.
--- stderr ---
~~~~

### A1-offline-rerun

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py offline --plan scratch/card-007/inputs/plan.json --out scratch/card-007/offline-rerun
开始 2026-12-09 09:55:12 +0800  结束 2026-12-09 09:55:14 +0800  退出码 1
--- stdout ---
--- stderr ---
Process SpawnProcess-4:
Process SpawnProcess-3:
Process SpawnProcess-5:
Process SpawnProcess-1:
Traceback (most recent call last):
Traceback (most recent call last):
Traceback (most recent call last):
Traceback (most recent call last):
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 314, in _bootstrap
    self.run()
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 108, in run
    self._target(*self._args, **self._kwargs)
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 314, in _bootstrap
    self.run()
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 314, in _bootstrap
    self.run()
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 59, in child
    result=work(s,FixtureAdapter(reports,release),identifier,tool_timeout_ms=8_000,total_timeout_ms=20_000)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 108, in run
    self._target(*self._args, **self._kwargs)
  File "D:\projects\rollouttrace\backend\engine.py", line 218, in work
    answer, runtime = adapter.investigate(view, view_dir, broker)
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 46, in investigate
    answer=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id=program,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 59, in child
    result=work(s,FixtureAdapter(reports,release),identifier,tool_timeout_ms=8_000,total_timeout_ms=20_000)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 314, in _bootstrap
    self.run()
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 108, in run
    self._target(*self._args, **self._kwargs)
  File "D:\projects\rollouttrace\backend\engine.py", line 218, in work
    answer, runtime = adapter.investigate(view, view_dir, broker)
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 80, in call
    return self.execute(call_id, tool, args, bounds, token, waiting)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\multiprocessing\process.py", line 108, in run
    self._target(*self._args, **self._kwargs)
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 46, in investigate
    answer=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id=program,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 59, in child
    result=work(s,FixtureAdapter(reports,release),identifier,tool_timeout_ms=8_000,total_timeout_ms=20_000)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 80, in call
    return self.execute(call_id, tool, args, bounds, token, waiting)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 106, in execute
    result = self.read(tool, args, bounds, count, deadline)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\engine.py", line 218, in work
    answer, runtime = adapter.investigate(view, view_dir, broker)
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 59, in child
    result=work(s,FixtureAdapter(reports,release),identifier,tool_timeout_ms=8_000,total_timeout_ms=20_000)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 42, in blocked
    return actual(*args)
           ^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 46, in investigate
    answer=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id=program,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 129, in read
    row = self.view.index.get(args["evidence_id"], count, deadline)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 80, in call
    return self.execute(call_id, tool, args, bounds, token, waiting)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 97, in get
    with self.connect(deadline) as db:
  File "D:\projects\rollouttrace\backend\queries.py", line 106, in execute
    result = self.read(tool, args, bounds, count, deadline)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\contextlib.py", line 137, in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\engine.py", line 218, in work
    answer, runtime = adapter.investigate(view, view_dir, broker)
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 49, in connect
    db = sqlite3.connect(self.path.as_uri()+"?mode=ro&immutable=1")
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 106, in execute
    result = self.read(tool, args, bounds, count, deadline)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 42, in blocked
    return actual(*args)
           ^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 46, in investigate
    answer=broker.call(case_id=view.case_id,snapshot_id=view.identity,program_id=program,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 129, in read
    row = self.view.index.get(args["evidence_id"], count, deadline)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 80, in call
    return self.execute(call_id, tool, args, bounds, token, waiting)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 97, in get
    with self.connect(deadline) as db:
sqlite3.OperationalError: unable to open database file
  File "D:\projects\rollouttrace\backend\queries.py", line 106, in execute
    result = self.read(tool, args, bounds, count, deadline)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 42, in blocked
    return actual(*args)
           ^^^^^^^^^^^^^
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\contextlib.py", line 137, in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 129, in read
    row = self.view.index.get(args["evidence_id"], count, deadline)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 97, in get
    with self.connect(deadline) as db:
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 42, in blocked
    return actual(*args)
           ^^^^^^^^^^^^^
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\contextlib.py", line 137, in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 49, in connect
    db = sqlite3.connect(self.path.as_uri()+"?mode=ro&immutable=1")
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 49, in connect
    db = sqlite3.connect(self.path.as_uri()+"?mode=ro&immutable=1")
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\queries.py", line 129, in read
    row = self.view.index.get(args["evidence_id"], count, deadline)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 97, in get
    with self.connect(deadline) as db:
sqlite3.OperationalError: unable to open database file
  File "C:\Users\32758\AppData\Local\Programs\Python\Python311\Lib\contextlib.py", line 137, in __enter__
    return next(self.gen)
           ^^^^^^^^^^^^^^
sqlite3.OperationalError: unable to open database file
  File "D:\projects\rollouttrace\backend\indexed_logs.py", line 49, in connect
    db = sqlite3.connect(self.path.as_uri()+"?mode=ro&immutable=1")
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
sqlite3.OperationalError: unable to open database file
Traceback (most recent call last):
  File "D:\projects\rollouttrace\backend\check_capacity.py", line 292, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "D:\projects\rollouttrace\backend\check_capacity.py", line 258, in main
    offline(plan_path,args.out)
  File "D:\projects\rollouttrace\backend\capacity_offline.py", line 138, in offline
    assert not p.is_alive() and (i==victim or p.exitcode==0)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
~~~~

### A1-offline

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py offline --plan scratch/card-007/inputs/plan.json --out scratch/card-007/offline
开始 2026-12-09 09:52:59 +0800  结束 2026-12-09 09:54:33 +0800  退出码 4294967295
--- stdout ---
--- stderr ---
~~~~

### A1-prepare

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py prepare --bgl data/raw/card-003/BGL.zip --out scratch/card-007/inputs
开始 2026-12-09 09:52:59 +0800  结束 2026-12-09 09:53:00 +0800  退出码 0
--- stdout ---
{"catalogs": {"A": {"manifest_sha256": "b4c3c1959a54558a0fbc59127dfa74633d64a09170f250b4dd84a367a44adcd8", "normalized_bytes_per_case": {"RTCAP-01": 66475776, "RTCAP-02": 66475776, "RTCAP-03": 66475776, "RTCAP-04": 66475776, "RTCAP-05": 66475803, "RTCAP-06": 66475803, "RTCAP-07": 66475803, "RTCAP-08": 66475803, "RTCAP-09": 66475828, "RTCAP-10": 66475828, "RTCAP-11": 66475828, "RTCAP-12": 66475828, "RTCAP-13": 66475792, "RTCAP-14": 66475792, "RTCAP-15": 66475792, "RTCAP-16": 66475792}, "records_per_case": 100000}, "B": {"manifest_sha256": "baa4b78e6209a8c4fd83abe06d415453725a1c48cdb4a159a6c068e0fc11fa74", "normalized_bytes_per_case": {"RTCAP-01": 674362570, "RTCAP-02": 674362570, "RTCAP-03": 674362570, "RTCAP-04": 674362570, "RTCAP-05": 674362597, "RTCAP-06": 674362597, "RTCAP-07": 674362597, "RTCAP-08": 674362597, "RTCAP-09": 674362622, "RTCAP-10": 674362622, "RTCAP-11": 674362622, "RTCAP-12": 674362622, "RTCAP-13": 674362586, "RTCAP-14": 674362586, "RTCAP-15": 674362586, "RTCAP-16": 674362586}, "records_per_case": 1000000}}, "index": {"bytes": 945328128, "mtime_ns": 1796780904522204500, "path": "D:\\projects\\rollouttrace\\scratch\\card-007\\inputs\\index.sqlite3", "seal": "09d690e6f5f14fdcb8cccc86d2bf6d9262c90610084c1dad98715edfe32eca24", "sha256": "3b98478db8d7db61fde63bac92ce6245647b10d44b26e5cda1e8b6315e8245f9"}, "query_plan": ["SEARCH events USING INDEX event_range (scope=? AND band=? AND service=? AND event>? AND event<?)"]}
--- stderr ---
~~~~

### A1-telemetry-offline

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-007/verify_telemetry.py
开始 2026-12-09 09:57:07 +0800  结束 2026-12-09 09:57:07 +0800  退出码 1
--- stdout ---
--- stderr ---
Traceback (most recent call last):
  File "D:\projects\rollouttrace\scratch\card-007\verify_telemetry.py", line 9, in <module>
    pages={name:size for name,size in db.execute('select name,sum(pgsize) from dbstat group by name')}
                                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
sqlite3.OperationalError: no such table: dbstat
~~~~

### A1-telemetry-rerun

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-007/verify_telemetry.py
开始 2026-12-09 09:57:31 +0800  结束 2026-12-09 09:57:35 +0800  退出码 0
--- stdout ---
{'sqlite_autoindex_events_2': 85090304, 'event_range': 38821888}
{"stage": "H0", "diagnostic": true, "passed": true, "planned": 60, "elapsed_s": 2.9928547999998045, "issue_rate": 20, "nominal_duration_s": 3, "max_inflight": 1, "steady_inflight_p50": null, "latency_p95_s": 0.0008629000003566034, "received": 56, "correlated": 56, "outcomes": {"scheduler_missed": 4, "http": 56}, "server_status": {"200": 56}, "duplicate_server_ids": 0, "unplanned_due_protection": 0, "guard": null, "service": {"pid": 16032, "port": 55571, "utc": "2026-12-09T01:57:32.330389Z"}, "service_exit_code": 0}
--- stderr ---
~~~~

### A2-H0

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py run --plan scratch/card-007/inputs/plan.json --stage H0 --out scratch/card-007/runs/H0
开始 2026-12-09 09:58:18 +0800  结束 2026-12-09 09:59:49 +0800  退出码 0
--- stdout ---
{"stage": "H0", "diagnostic": false, "passed": true, "planned": 1200, "elapsed_s": 60.00095429999965, "issue_rate": 20, "nominal_duration_s": 60, "max_inflight": 1, "steady_inflight_p50": 0, "latency_p95_s": 0.001073500000529748, "received": 1200, "correlated": 1200, "outcomes": {"http": 1200}, "server_status": {"200": 1189, "503": 11}, "duplicate_server_ids": 0, "started_utc": "2026-12-09T01:58:49.686805Z", "ended_utc": "2026-12-09T01:59:49.687642Z", "downstream_wait_config_s": 0, "downstream_wait_p50_s": 1.2999998943996616e-06, "downstream_wait_p95_s": 3.3000005714711733e-06, "unplanned_due_protection": 0, "guard": null, "service": {"pid": 4156, "port": 52616, "utc": "2026-12-09T01:58:49.484158Z"}, "service_exit_code": 0}
--- stderr ---
~~~~

### A2-H1

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py run --plan scratch/card-007/inputs/plan.json --stage H1 --out scratch/card-007/runs/H1
开始 2026-12-09 10:00:31 +0800  结束 2026-12-09 10:06:03 +0800  退出码 0
--- stdout ---
{"stage": "H1", "diagnostic": false, "passed": true, "planned": 30000, "elapsed_s": 300.0923739, "issue_rate": 100, "nominal_duration_s": 300, "max_inflight": 12, "steady_inflight_p50": 10, "latency_p95_s": 0.10167790000014065, "received": 30000, "correlated": 30000, "outcomes": {"http": 30000}, "server_status": {"200": 29703, "503": 297}, "duplicate_server_ids": 0, "started_utc": "2026-12-09T02:01:02.940927Z", "ended_utc": "2026-12-09T02:06:03.034472Z", "downstream_wait_config_s": 0.1, "downstream_wait_p50_s": 0.10058849999950326, "downstream_wait_p95_s": 0.10107449999941309, "unplanned_due_protection": 0, "guard": null, "service": {"pid": 25072, "port": 49682, "utc": "2026-12-09T02:01:02.706106Z"}, "service_exit_code": 0}
--- stderr ---
~~~~

### A2-H2

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py run --plan scratch/card-007/inputs/plan.json --stage H2 --out scratch/card-007/runs/H2
开始 2026-12-09 10:06:12 +0800  结束 2026-12-09 10:06:43 +0800  退出码 3
--- stdout ---
--- stderr ---
~~~~

### A2-report

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B backend/check_capacity.py report --plan scratch/card-007/inputs/plan.json --runs scratch/card-007/runs --out scratch/card-007/report
开始 2026-12-09 10:07:05 +0800  结束 2026-12-09 10:07:06 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A3-http-recompute

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-007/verify_http_results.py
开始 2026-12-09 10:07:05 +0800  结束 2026-12-09 10:07:05 +0800  退出码 0
--- stdout ---
[{"stage": "H0", "state": "passed", "planned": 1200, "received": 1200, "startup_gib": [5.61, 5.611]}, {"stage": "H1", "state": "passed", "planned": 30000, "received": 30000, "startup_gib": [5.562, 5.671]}, {"stage": "H2", "state": "prestart_blocked", "planned": 150000, "received": 0, "startup_gib": [5.377, 5.347]}]
--- stderr ---
~~~~

### A5-diff

~~~~text
$ git diff --check
开始 2026-12-09 10:08:54 +0800  结束 2026-12-09 10:08:54 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A9-check

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-09 10:08:55 +0800  结束 2026-12-09 10:09:03 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD fc98114 是 v3-card-001 的后继
[OK] AUTH：AUTHORITY v3.2；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~
