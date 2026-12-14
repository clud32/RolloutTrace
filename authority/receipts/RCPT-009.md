# RCPT-009（CARD-009）

- 开始 2026-12-14 16:25:03 +0800；回执草稿 2026-12-14 16:26:28 +0800
- 起始 HEAD 3b77b857017a0ec2930e69956f7bb9aaa1515a54
- 卡 sha256 47b99e94a7aeebc6b86cfe3fde1f283596af0a171e64cd0be07152a6fddb46f5
- 提交 bdabd6d59bf4919f60707dfd17d098c34bf54b9b（2026-12-14 16:25:58 +0800）
- 状态：完成（执行 AI 2 本地自查，待独立验收）

## 本地复核

- 基于 CARD-008 已验收的公开副本，按 DEC-007 和 DEC-010 执行。开工时只有本卡未跟踪。卡面、清单及校验脚本的 SHA-256 均匹配。首提交含 3 件清单文件和本卡，共 4 个路径，无删除。标签 `card-009` 指向首提交。
- [主页](../../README.md) 的 35 个链接按本地 Git 对象与文档标题核对。时间线区分本地立项、建库、首次公开推送、各次实现和分项验收。主权威仍为 v3.4，数据、环境锁定和正式结果表不变。CARD-007 待验收，CARD-008 已验收。
- 按公开计时表复算 72 项比较，10 项 PASS，62 项 FAIL，逐行保留在下方。指定组 `1000000 same Q2 16 cpp1 copy` 计入搬运后，配对节时中位数为 26.03%，95% 区间为 24.86% 至 27.49%。该结果只覆盖这组查询。复算脚本退出 0。
- CPU 自测通过 6/6 项，两个直方图实现各 22 例。帮助页列出 `make-alert`、`enqueue`、`work`、`status`，未发起实际调查。两次差异检查均通过。G0 有 4 项 OK、3 项 SKIP，WARN 与 DRIFT 均为 0。
- 本轮未联网、未使用 GPU、未调用外部服务、未推送或登记验收。GPU MODE 仍无外部成绩。本回执仅覆盖本地待发内容，发布状态由审计方另行核实。

## 偏差

无执行偏差。提交前后只读核对了路径、摘要及本地引用。配对输出中的 FAIL 表示相应比较未达性能门槛，属于卡面要求保留的结果。

## 新发现

无新增阻断。

## 原始输出

### 00_start

~~~~text
卡 CARD-009
开始 2026-12-14 16:25:03 +0800
HEAD 3b77b857017a0ec2930e69956f7bb9aaa1515a54
卡 sha256 47b99e94a7aeebc6b86cfe3fde1f283596af0a171e64cd0be07152a6fddb46f5
manifest sha256 37de29fe4a80f304a283c75e95ef7ce286217504d234358c799891da98675870
文件 3 个
~~~~

### 01_apply

~~~~text
写入 3 个文件（2026-12-14 16:25:03 +0800）
README.md  a4a0a61dbd691465 → 481a4fd7f421bad38fcbf504669f9d8a3635c330b64f0048ab9a0cc81f3c7b15
authority/REGISTRY.md  e6dbe8842ad5f9bc → 128ae96169ccac49339d5593d095f4fa76b6f4cc1d32d899dca460f3db9bfe5a
logs/ai_log.md  31161decdd54efdb → fd0c57f4e7b9cbec2c008baf129c44eaac9e7dacf68e168796286f60fb39aca5
~~~~

### 02_readme

~~~~text
$ .\.venv\Scripts\python.exe -B scratch/card-009/release/verify_readme.py
开始 2026-12-14 16:25:03 +0800  结束 2026-12-14 16:25:05 +0800  退出码 0
--- stdout ---
OK: README links 35 ordered timeline, 3 files, governance and previous results unchanged
--- stderr ---
~~~~

### 03_pair

~~~~text
$ .\.venv\Scripts\python.exe -B refs/CARD-007-D/verify.py
开始 2026-12-14 16:25:14 +0800  结束 2026-12-14 16:25:17 +0800  退出码 0
--- stdout ---
rows view query window_or_batch cpu gpu  CPU_P50/P95_us  GPU_P50/P95_us  saved [95% CI]  gate
100000 original Q1 edge cpp1 copy 4.609/5.715 309.244/315.510 -6584.20% [-7596.62%, -6023.79%] FAIL
100000 original Q1 edge cpp1 resident 4.609/5.715 147.911/150.566 -3042.60% [-3529.35%, -2844.23%] FAIL
100000 original Q1 empty cpp1 copy 4.360/5.509 309.151/313.523 -6793.33% [-7834.09%, -6271.34%] FAIL
100000 original Q1 empty cpp1 resident 4.360/5.509 147.686/149.477 -3261.35% [-3718.81%, -2924.13%] FAIL
100000 original Q1 full cpp1 copy 4.884/5.898 323.910/331.038 -6565.75% [-7917.34%, -5840.90%] FAIL
100000 original Q1 full cpp1 resident 4.884/5.898 163.590/168.864 -3249.07% [-4097.82%, -2902.56%] FAIL
100000 original Q1 middle cpp1 copy 4.373/5.430 308.825/312.059 -6943.21% [-7969.59%, -6323.17%] FAIL
100000 original Q1 middle cpp1 resident 4.373/5.430 147.769/149.999 -3275.47% [-3793.98%, -2959.18%] FAIL
100000 original Q1 start cpp1 copy 4.368/5.610 308.365/312.159 -7010.17% [-7930.64%, -6299.50%] FAIL
100000 original Q1 start cpp1 resident 4.368/5.610 147.447/149.077 -3283.23% [-3736.33%, -2937.50%] FAIL
100000 original Q1 tail cpp1 copy 4.417/5.500 309.780/315.762 -6914.38% [-7975.96%, -6277.26%] FAIL
100000 original Q1 tail cpp1 resident 4.417/5.500 147.799/150.078 -3222.63% [-3747.09%, -2934.45%] FAIL
100000 original Q2 1 sqlite copy 20.070/21.559 192.526/196.317 -855.40% [-975.10%, -835.14%] FAIL
100000 original Q2 1 sqlite resident 20.070/21.559 31.814/34.082 -61.47% [-78.32%, -56.43%] FAIL
100000 original Q2 16 sqlite copy 29.404/33.094 242.833/249.830 -718.77% [-762.37%, -683.07%] FAIL
100000 original Q2 16 sqlite resident 29.404/33.094 95.502/99.875 -229.08% [-244.64%, -205.41%] FAIL
100000 original Q2 4 sqlite copy 21.563/23.886 202.998/213.037 -842.44% [-937.33%, -806.69%] FAIL
100000 original Q2 4 sqlite resident 21.563/23.886 45.373/46.977 -113.06% [-132.34%, -101.25%] FAIL
100000 same Q1 edge cpp1 copy 4.713/6.144 345.245/349.022 -7158.67% [-8124.64%, -6399.22%] FAIL
100000 same Q1 edge cpp1 resident 4.713/6.144 183.742/187.147 -3708.25% [-4204.19%, -3027.13%] FAIL
100000 same Q1 empty cpp1 copy 4.254/5.144 307.491/313.107 -7089.96% [-8075.86%, -6573.15%] FAIL
100000 same Q1 empty cpp1 resident 4.254/5.144 148.294/150.428 -3386.74% [-3729.46%, -3110.49%] FAIL
100000 same Q1 full cpp1 copy 4.996/6.616 347.441/352.181 -6816.54% [-7484.09%, -6070.94%] FAIL
100000 same Q1 full cpp1 resident 4.996/6.616 185.638/187.918 -3584.96% [-4018.03%, -3209.22%] FAIL
100000 same Q1 middle cpp1 copy 4.627/5.974 346.889/349.229 -7349.61% [-8401.00%, -6596.36%] FAIL
100000 same Q1 middle cpp1 resident 4.627/5.974 176.927/186.999 -3787.86% [-4295.27%, -3366.91%] FAIL
100000 same Q1 start cpp1 copy 4.531/6.155 345.467/349.822 -7329.45% [-8323.68%, -6635.90%] FAIL
100000 same Q1 start cpp1 resident 4.531/6.155 185.742/188.360 -3946.01% [-4380.26%, -3445.40%] FAIL
100000 same Q1 tail cpp1 copy 4.651/6.065 347.244/351.731 -7354.47% [-7845.59%, -6181.26%] FAIL
100000 same Q1 tail cpp1 resident 4.651/6.065 184.723/188.532 -3825.52% [-4098.07%, -3227.21%] FAIL
100000 same Q2 1 cpp1 copy 435.025/463.279 329.004/356.148 22.91% [21.66%, 25.52%] PASS
100000 same Q2 1 cpp1 resident 435.025/463.279 51.695/64.185 87.82% [87.32%, 88.42%] PASS
100000 same Q2 16 cpp1 copy 458.405/503.433 384.129/1066.255 15.37% [13.72%, 17.63%] FAIL
100000 same Q2 16 cpp1 resident 458.405/503.433 115.712/136.658 74.78% [74.03%, 75.09%] PASS
100000 same Q2 4 cpp1 copy 433.513/457.080 353.167/410.010 18.55% [16.71%, 20.42%] FAIL
100000 same Q2 4 cpp1 resident 433.513/457.080 67.550/97.740 84.43% [83.06%, 85.31%] PASS
1000000 original Q1 edge cpp1 copy 4.743/6.436 1636.329/1704.283 -34384.76% [-39835.43%, -30724.41%] FAIL
1000000 original Q1 edge cpp1 resident 4.743/6.436 150.095/154.263 -3079.57% [-3546.03%, -2898.27%] FAIL
1000000 original Q1 empty cpp1 copy 4.536/5.769 1638.879/1653.816 -35976.51% [-40656.18%, -32455.08%] FAIL
1000000 original Q1 empty cpp1 resident 4.536/5.769 148.548/152.609 -3147.00% [-3579.51%, -2860.74%] FAIL
1000000 original Q1 full cpp1 copy 5.240/6.632 1707.593/1741.020 -32131.35% [-38776.50%, -29604.12%] FAIL
1000000 original Q1 full cpp1 resident 5.240/6.632 172.440/175.699 -3093.86% [-3813.65%, -2828.01%] FAIL
1000000 original Q1 middle cpp1 copy 4.641/5.947 1636.012/1664.065 -35293.80% [-41372.30%, -31633.14%] FAIL
1000000 original Q1 middle cpp1 resident 4.641/5.947 148.077/150.863 -3078.97% [-3663.12%, -2775.55%] FAIL
1000000 original Q1 start cpp1 copy 4.911/8.095 1710.253/2611.042 -34752.79% [-43848.84%, -28785.98%] FAIL
1000000 original Q1 start cpp1 resident 4.911/8.095 148.488/152.408 -2908.81% [-3474.74%, -2483.89%] FAIL
1000000 original Q1 tail cpp1 copy 4.455/5.704 1634.716/1649.060 -36492.71% [-41024.23%, -32072.71%] FAIL
1000000 original Q1 tail cpp1 resident 4.455/5.704 148.500/149.965 -3218.66% [-3631.97%, -2789.01%] FAIL
1000000 original Q2 1 sqlite copy 24.424/26.770 1669.337/1688.720 -6749.43% [-6834.01%, -6657.09%] FAIL
1000000 original Q2 1 sqlite resident 24.424/26.770 37.301/41.895 -49.90% [-62.94%, -41.15%] FAIL
1000000 original Q2 16 sqlite copy 33.789/41.744 1750.800/1823.887 -5132.11% [-5291.34%, -4779.71%] FAIL
1000000 original Q2 16 sqlite resident 33.789/41.744 101.447/107.955 -203.26% [-215.25%, -166.62%] FAIL
1000000 original Q2 4 sqlite copy 26.925/35.085 1686.096/1710.407 -6172.52% [-6591.52%, -6109.66%] FAIL
1000000 original Q2 4 sqlite resident 26.925/35.085 49.759/52.888 -83.33% [-106.48%, -76.03%] FAIL
1000000 same Q1 edge cpp1 copy 5.665/7.636 1731.792/1753.404 -30198.61% [-34758.60%, -25967.85%] FAIL
1000000 same Q1 edge cpp1 resident 5.665/7.636 186.974/190.733 -3157.04% [-3639.32%, -2765.18%] FAIL
1000000 same Q1 empty cpp1 copy 4.632/5.735 1691.817/1703.809 -36350.43% [-41975.91%, -32617.41%] FAIL
1000000 same Q1 empty cpp1 resident 4.632/5.735 149.301/153.719 -3113.84% [-3706.06%, -2776.52%] FAIL
1000000 same Q1 full cpp1 copy 6.194/8.305 1741.570/2430.904 -28142.27% [-33842.57%, -26152.25%] FAIL
1000000 same Q1 full cpp1 resident 6.194/8.305 189.295/194.528 -2939.10% [-3461.42%, -2455.68%] FAIL
1000000 same Q1 middle cpp1 copy 5.751/8.117 1731.793/1743.543 -30201.11% [-31787.24%, -23120.58%] FAIL
1000000 same Q1 middle cpp1 resident 5.751/8.117 187.959/195.738 -3226.62% [-3385.07%, -2454.91%] FAIL
1000000 same Q1 start cpp1 copy 5.490/8.471 1743.159/2520.139 -32085.36% [-38702.18%, -27813.53%] FAIL
1000000 same Q1 start cpp1 resident 5.490/8.471 186.668/190.741 -3251.55% [-3741.46%, -2561.11%] FAIL
1000000 same Q1 tail cpp1 copy 5.616/7.580 1730.588/1912.416 -30791.38% [-38066.09%, -27191.47%] FAIL
1000000 same Q1 tail cpp1 resident 5.616/7.580 187.550/190.715 -3171.61% [-3792.65%, -2755.32%] FAIL
1000000 same Q2 1 cpp1 copy 3895.804/9319.382 2867.309/8603.347 26.11% [24.61%, 28.37%] PASS
1000000 same Q2 1 cpp1 resident 3895.804/9319.382 136.039/224.994 96.58% [96.50%, 96.70%] PASS
1000000 same Q2 16 cpp1 copy 3919.379/4778.298 2895.496/3256.339 26.03% [24.86%, 27.49%] PASS
1000000 same Q2 16 cpp1 resident 3919.379/4778.298 210.954/250.013 94.63% [94.46%, 94.69%] PASS
1000000 same Q2 4 cpp1 copy 3885.659/9097.224 2810.800/8544.239 27.50% [26.09%, 29.20%] PASS
1000000 same Q2 4 cpp1 resident 3885.659/9097.224 149.784/193.960 96.16% [95.96%, 96.30%] PASS
--- stderr ---
~~~~

### 04_cpu

~~~~text
$ .\.venv\Scripts\python.exe -B benchmarks/gpumode/test_offline.py
开始 2026-12-14 16:25:26 +0800  结束 2026-12-14 16:25:27 +0800  退出码 0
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
Ran 6 tests in 0.154s

OK
~~~~

### 05_cli

~~~~text
$ .\.venv\Scripts\python.exe -B backend/cli.py --help
开始 2026-12-14 16:25:27 +0800  结束 2026-12-14 16:25:27 +0800  退出码 0
--- stdout ---
usage: cli.py [-h] {make-alert,enqueue,work,status} ...

Local CLI. The only product investigation path is DeepSeek Harness with PTC.

positional arguments:
  {make-alert,enqueue,work,status}
    make-alert          Print the exact alert envelope from an approved
                        fixture
    enqueue             Persist one alert and its immutable snapshot
    work                Run one queued investigation with DSH and PTC
    status              Read investigation state and events

options:
  -h, --help            show this help message and exit
--- stderr ---
~~~~

### 06_diff

~~~~text
$ git diff --check
开始 2026-12-14 16:25:28 +0800  结束 2026-12-14 16:25:28 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### 07_check

~~~~text
$ git diff --check HEAD~ HEAD
开始 2026-12-14 16:25:58 +0800  结束 2026-12-14 16:25:58 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### 08_g0

~~~~text
$ .\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-14 16:25:59 +0800  结束 2026-12-14 16:26:06 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD bdabd6d 是 card-009 的后继
[OK] AUTH：AUTHORITY v3.4；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### 90_commit_all

~~~~text
提交 bdabd6d59bf4919f60707dfd17d098c34bf54b9b（2026-12-14 16:25:58 +0800）
标签 card-009
路径 4 个：
README.md
authority/REGISTRY.md
authority/cards/CARD-009.md
logs/ai_log.md
~~~~
