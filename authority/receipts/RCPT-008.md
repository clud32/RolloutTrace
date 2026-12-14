# RCPT-008（CARD-008）

- 开始 2026-12-14 16:09:27 +0800；回执草稿 2026-12-14 16:10:50 +0800
- 起始 HEAD 5797303d7efa727e6661e251ea9b5c24ff47cd86
- 卡 sha256 28a67e911d879f7e529055b30002935eed82375e13c9cff73bcc40f768db491f
- 提交 017e9e3bab452bc3a4cf7e84d523435ca8561b64（2026-12-14 16:10:26 +0800）
- 状态：完成（执行 AI 2 自查，待审计 AI 独立验收）

## 授权与执行范围

负责人授权主会话的审计 AI 代发，主会话于 2026-12-14 宣告「开始 CARD-008」。原话见 [DEC-009](../REGISTRY.md) 和本机 `scratch/card-008/PREP-008.md`。按 DEC-007 分工，本次只完成本地准备，未代为验收。下列时点均为北京时间。

## 制备与自查

- **制备。** 15:54:13 开始。依据 GPU Mode 题库 `5b8c7e99bf1fb04d20f23cd30e6da324330c33df` 准备直方图候选与基准、前缀和及排序起点、标准库测试、设备检查脚本和说明。原件 20/20、候选 7/7，详见本机 `scratch/card-008/preflight/PREP-RECEIPT.md`。
- **首次失败与修复。** 15:59:21 首次离线自测退出 1。串行 Tensor 替身缺少 `numel()`，候选的 22 个样例在读取输入长度时抛出 AttributeError，未进入分块计算。原始输出和修复前测试源码分别为同目录的 `01-offline.json`、`01-test_offline.py.txt`。补齐替身后，15:59:29 的 `02-offline.json` 和 16:02:02 的 `05-offline-final.json` 均为 6/6 通过。首轮与封包版的 `submission.py` 摘要相同。
- **封包前核对。** `06-package-final.json` 记录公开测试 7 组、计时 6 组按顺序匹配，另有 5 组边界参数和 6 个模拟拒跑场景。仅核对参数及保护逻辑，未在设备运行这些组。

## 正式执行

1. 开工时仅本卡未跟踪，原标签中无 `card-008`。卡面、清单和两份核验脚本的 SHA-256 均与卡面或代发指令匹配。按卡先执行 `02_source`，再执行 `apply`。下方原始输出由治理工具按文件名排序。
2. 清单 11 件全部写入。主权威 v3.4、DEC-009、[专题 06](../research/06-GPU-MODE个人评测与训练数据处理.md) 和 8 题顺序已核对。首三题依次为 histogram_v3、prefixsum_v3、sort_v3。STAGE、LOCK、DATA、CARD-007 主行和正式结果表保持原值。007-G 仅登记合成试验复核，007 仍待验收。
3. 正式目录的 CPU 自测 6/6 通过。两条直方图路径各 22 例，使用独立字节计数逐桶核对，覆盖集中输入、尾块、旧缓冲复用及输入不变。检查器能拒绝总数相同但分桶错误的结果及不合约的形状、设备或类型。测试使用串行替身。
4. 审计方提供的 `scratch/card-008/review/compile/compiled.json` 摘要为 `2afac49a617a91093f8888295d5eb670fb997d78184a65940901e1afda99fbb2`，与核验脚本锁定值一致。记录绑定本卡 `submission.py`，SHA-256 为 `9c6d10d3f2c6537758f6204cacfa45614fc927eae3c3090e19d284be78e13cb6`。Triton 3.8.0 对局部计数函数 `_partials` 的 sm_100a、sm_120a 和 int32、int64 两种输出组合各一份。本轮只核对记录和产物，GPU 执行 0 次。PyTorch 联调、设备输出、流时序及性能均未测。
5. 两次差异检查均退出 0。首提交 12 条路径，无删除，标签 `card-008` 指向首提交。G0 的 ENV、DATA、CODE、AUTH 通过，RES、TRACE、REPORT 跳过，WARN 与 DRIFT 均为 0。未联网、登录、接云、安装、计费、推送或发送平台测试及排名提交。未新增 RV、外部分数或名次。

## 偏差

正式步骤无偏差。补充只读核对了首提交 12 个 Git 对象的文件摘要、原标签及本地远端跟踪引用，并对照编译记录逐一复算 4 份缓存产物的字节数及 SHA-256，均匹配。制备期的替身错误与修复已单列。

## 新发现

无新增阻断。当前可复核范围止于 CPU 替身和局部内核的离线编译。后续实机和公开评测须另行授权。

## 原始输出

### 00_start

~~~~text
卡 CARD-008
开始 2026-12-14 16:09:27 +0800
HEAD 5797303d7efa727e6661e251ea9b5c24ff47cd86
卡 sha256 28a67e911d879f7e529055b30002935eed82375e13c9cff73bcc40f768db491f
manifest sha256 e0836461727cbf7396f94da066aa6dcb3f204b2ce09e1fc7810013465c450a56
文件 11 个
~~~~

### 01_apply

~~~~text
写入 11 个文件（2026-12-14 16:09:41 +0800）
authority/AUTHORITY.md  56f0412008e76619 → a5dd44255f2526e242e42044e1df1c3758f1dd3f8ee27cd11f0a0a76618c0073
authority/REGISTRY.md  c24e92fe883a654c → f3b7389ce997eeb209484898f436c28dd99bd3dabb01c9ec445dfb2ca55196b4
authority/research/06-GPU-MODE个人评测与训练数据处理.md  （新文件） → b55375f2c8f99371455013dc8c51a35b99be9557b8b156d7b7677c03b070f65b
benchmarks/gpumode/README.md  （新文件） → 2c00b2e772eef5f06cb8ef6a098b43a206ae13997807691f4d124e54e3b4c839
benchmarks/gpumode/baseline.py  （新文件） → 94aca1adec0690b28570097c3595344e89dfec0d7779053510679d96ff2065c1
benchmarks/gpumode/check_cuda.py  （新文件） → 316afdf0a3be1d7c7e53808cc223f6c3a35f9f8269d60df4c7159a34413e08d5
benchmarks/gpumode/prefixsum_v3.py  （新文件） → abb710f5116883825a6b85033cd613617665123ca2348ac32af0e0da96ad85f6
benchmarks/gpumode/sort_v3.py  （新文件） → 095f0a9540d52e9c0695f4cfb454d2c5ae492b152bd2243b0713eeda16bfdfe4
benchmarks/gpumode/submission.py  （新文件） → 9c6d10d3f2c6537758f6204cacfa45614fc927eae3c3090e19d284be78e13cb6
benchmarks/gpumode/test_offline.py  （新文件） → e5d8ac4ba611edf48ae2b82a176aa871378f0378a7c9fc7c7f34f803528ee8c8
logs/ai_log.md  0b4fa09110b29c70 → 31161decdd54efdb43bbda6553273fe86e7e3f997bb6bc32986cbc84722e2ed5
~~~~

### 02_source

~~~~text
$ .\.venv\Scripts\python.exe -I -X utf8 -B scratch/card-008/preflight/verify_package.py
开始 2026-12-14 16:09:28 +0800  结束 2026-12-14 16:09:28 +0800  退出码 0
--- stdout ---
5797303d7efa727e6661e251ea9b5c24ff47cd86 ## main...origin/main [ahead 7]
?? authority/cards/CARD-008.md verified 20 5b8c7e99bf1fb04d20f23cd30e6da324330c33df
inventory, LF, syntax, imports OK
all 13 ordered triples match pinned task.yml, 5 extra cases ((0, 21, 0), (1, 22, 100), (4095, 23, 100), (4096, 24, 10), (4097, 25, 90))
6 simulated guard rejections OK; no actual GPU probes
checksums OK 3fcbd0cf96123612ba4fd9b6ca97ac5a62b5b52007a885ce4dbf3620d388ec47
--- stderr ---
~~~~

### 03_package

~~~~text
$ .\.venv\Scripts\python.exe -I -X utf8 -B scratch/card-008/review/verify_008.py
开始 2026-12-14 16:09:42 +0800  结束 2026-12-14 16:09:42 +0800  退出码 0
--- stdout ---
OK: 11 manifest files, 7 candidates, v3.4 DEC-009, 8 tasks, 4 compile records, CLI, parent unchanged, 0 GPU runs or scores in package
--- stderr ---
~~~~

### 04_cpu

~~~~text
$ .\.venv\Scripts\python.exe -I -X utf8 -B benchmarks/gpumode/test_offline.py
开始 2026-12-14 16:09:43 +0800  结束 2026-12-14 16:09:43 +0800  退出码 0
--- stdout ---
histogram: 2 paths x 22 CPU cases, dirty/reused buffers
--- stderr ---
test_checker_detects_corruption (__main__.Offline.test_checker_detects_corruption) ... ok
test_contract_rejections (__main__.Offline.test_contract_rejections) ... ok
test_histograms (__main__.Offline.test_histograms) ... ok
test_interface (__main__.Offline.test_interface) ... ok
test_public_plan (__main__.Offline.test_public_plan) ... ok
test_starters (__main__.Offline.test_starters) ... ok

----------------------------------------------------------------------
Ran 6 tests in 0.206s

OK
~~~~

### 05_diff

~~~~text
$ git diff --check
开始 2026-12-14 16:09:44 +0800  结束 2026-12-14 16:09:44 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### 06_commit

~~~~text
$ git diff --check HEAD~ HEAD
开始 2026-12-14 16:10:27 +0800  结束 2026-12-14 16:10:27 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### 07_g0

~~~~text
$ .\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-14 16:10:27 +0800  结束 2026-12-14 16:10:35 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD 017e9e3 是 card-008 的后继
[OK] AUTH：AUTHORITY v3.4；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### 90_commit_all

~~~~text
提交 017e9e3bab452bc3a4cf7e84d523435ca8561b64（2026-12-14 16:10:26 +0800）
标签 card-008
路径 12 个：
authority/AUTHORITY.md
authority/REGISTRY.md
authority/cards/CARD-008.md
authority/research/06-GPU-MODE个人评测与训练数据处理.md
benchmarks/gpumode/README.md
benchmarks/gpumode/baseline.py
benchmarks/gpumode/check_cuda.py
benchmarks/gpumode/prefixsum_v3.py
benchmarks/gpumode/sort_v3.py
benchmarks/gpumode/submission.py
benchmarks/gpumode/test_offline.py
logs/ai_log.md
~~~~
