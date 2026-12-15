# RCPT-011（CARD-011）

- 开始 2026-12-15 19:19:53 +0800；回执草稿 2026-12-15 19:20:32 +0800
- 起始 HEAD 70a42937393ae0a8f47469cff584f38177420b9e
- 卡 sha256 44c4a57fba5ca78ccd0fb3c1e3eb55555f0b4da824863f3d4e5223d054f4420a
- 提交 26caaad069faf50ba3bbdf0fa7a925d2544eb9fb（2026-12-15 19:20:02 +0800）
- 资料与发布前自检完成。发布后按远端实际提交另行留证。本卡未运行 GPU，未向榜单投递。

## 偏差

执行 AI 2 负责提取、来源核对和复算工具自查。审计 AI 对公开计时与原始记录另行逐条核对，补入两份历史实验计划，制作主页、治理文件与纯数据包，对自己参与制备的部分作自查。数据提取与试验先于治理工具启动，本回执起止时间对应正式应用、提交和验证。

早期离线自检在源码中读取本机历史计划。主页已补入从公开参数恢复两份文件的步骤。预检时曾将 Python 隔离参数用于后端帮助命令，导致同目录模块无法导入，已按主页原命令在干净快照中复测通过。

## 新发现

逐条核对了 12,628 条实验计时、284 个输入条件及小规模的 396 条记录。B 扩展包中与主组相同的副本仅计一次。公开版校验按文件哈希和测量条件复算统计，未收录原始输出、服务器日志或云运行目录。

同样使用 16 线程双缓冲时，均匀组的自研实现在 11/12 个种子上耗时较低，但逐轮仅 27/48。先执行时胜 18/24，后执行时胜 9/24。BGL 频数合成组仅 8/12 个种子获胜。计时条件、反例与统计口径见[实验说明](../../refs/CARD-011/README.md)。这些观察不构成产品正式成绩或平台排名。

本机另存的数据包只含 3 份 CSV 和 3 份 JSON，SHA-256 为 `d3ea18d7c1490d8ca1a6407a6c2999696f6c55063a939baa7a7632357cce5840`。在独立目录配合公开版 verify.py 可离线复算。对四份主数据分别删行、改值的 8 项负例均被拒绝。两个额外计划按主页中的独立摘要校验。

## 原始输出

### 00_start

~~~~text
卡 CARD-011
开始 2026-12-15 19:19:53 +0800
HEAD 70a42937393ae0a8f47469cff584f38177420b9e
卡 sha256 44c4a57fba5ca78ccd0fb3c1e3eb55555f0b4da824863f3d4e5223d054f4420a
manifest sha256 cc69033e061bc4aa1ec6b9e74090af8b077ee89565993b7e1355052d6131e37c
文件 11 个
~~~~

### 01_apply

~~~~text
写入 11 个文件（2026-12-15 19:19:54 +0800）
README.md  481a4fd7f421bad3 → 2233fd726ca7e803d03e4397728e80c06484c76cf25c8622581596f227095df6
authority/REGISTRY.md  0edeae7e3db41351 → 429c2788b44b5e7d59123cec1712a56a80a925b033f2b27d93c695d5921863d3
logs/ai_log.md  fd0c57f4e7b9cbec → 376be68e7e19a7277262f8817c17e5a6978cdadfcbc333b261bee063cce09cfe
refs/CARD-011/README.md  （新文件） → ff984ccad417a697784e27acae2051e07194df55e975b58a2101361d44d2d90a
refs/CARD-011/inputs.csv  （新文件） → df2616ef5edea6d83b10cdafbfc3034aa13a753fe60aa8c7da9e8fe1f0c6162c
refs/CARD-011/parameters.json  （新文件） → d18e96d004a8287545f2baa195ecc79aa64023d383620e34e23007cc8b944ae6
refs/CARD-011/plan-B.json  （新文件） → c14e11bbc246bbbeebe37c425b49b0b4172b811b6aa134eeeca7925fac5ebd1a
refs/CARD-011/plan-C.json  （新文件） → d618c9a61d2d3dd9f94d0ed3e01b08d136d8b69dabe0c480ebe2db27a008f415
refs/CARD-011/small.csv  （新文件） → 69d25733b7cb4735a01ebfb07c27834c676c0534632944e0ceb617243745ab79
refs/CARD-011/timings.csv  （新文件） → 81886c906aa8720d496987eb18183a5a2cbb3602978fdee11444aa172ae9cfbf
refs/CARD-011/verify.py  （新文件） → 7c4606cb853ab1cb25a8723a6660906f967dce44543c4e5335a84978fb59d8a1
~~~~

### 02_measurements

~~~~text
$ python -I -B refs/CARD-011/verify.py
开始 2026-12-15 19:20:00 +0800  结束 2026-12-15 19:20:01 +0800  退出码 0
--- stdout ---
CARD-011  |  offline RTX 5090 measurements
B-G: {'first': 824, 'warmup': 3208, 'measured': 7672, 'cold': 780, 'copy': 144}
Measured: B-first=45 B-extend=630 C-dev=925 C-first=45 C-repeat=45 C-extend=630 D-uniform=216 D-bgl_profile=216 E-dev=1152 E-first=486 E-repeat=486 E-main=45 E-extend=495 F-uniform=432 F-bgl_profile=432 G-dev=240 G-fixed=1152
Chosen C config, E k, G threads: 29 4 16

Single batch vs CUB         groups    seeds    rounds
B-initial/wall_us            0/15     0/45     0/225
B-initial/event_us           0/15     0/45     0/225
C-initial/wall_us           14/15    41/45   205/225
C-initial/event_us          14/15    41/45   202/225
C-repeat/wall_us              1/1      3/3     15/15
C-repeat/event_us             1/1      3/3     15/15
E-initial/wall_us           15/15    54/54   341/342
E-initial/event_us          15/15    54/54   340/342
E-repeat/wall_us              3/3    18/18   162/162
E-repeat/event_us             3/3    18/18   162/162

G | 16 threads | pipeline | adaptive vs CUB | us per batch
uniform      6890.162 vs 7204.845  paired 1.910%  seeds 11/12 [6, 5]  rounds 27/48  earlier [18, 24] later [9, 24]
  combined changes vs 104/direct/cub, 16/pipeline/adaptive: 68.235%
  combined changes vs 104/direct/cub, 16/pipeline/cub: 66.721%
bgl_profile  672.614 vs 678.443  paired 1.264%  seeds 8/12 [4, 4]  rounds 27/48  earlier [11, 24] later [16, 24]
  combined changes vs 104/direct/cub, 16/pipeline/adaptive: 75.819%
  combined changes vs 104/direct/cub, 16/pipeline/cub: 75.651%

Separate uint8 study | submission vs baseline | CUDA events
tests: 0/70
benchmarks: 60/60
edge: 39/50
OK
--- stderr ---
~~~~

### 03_diff

~~~~text
$ git diff --check
开始 2026-12-15 19:20:01 +0800  结束 2026-12-15 19:20:01 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### 04_g0

~~~~text
$ .\.venv\Scripts\python.exe -B tools/check.py
开始 2026-12-15 19:20:02 +0800  结束 2026-12-15 19:20:12 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD 26caaad 是 card-011 的后继
[OK] AUTH：AUTHORITY v3.4；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### 05_snapshot

~~~~text
$ python -B -I scratch/card-011/check_snapshot.py
开始 2026-12-15 19:20:20 +0800  结束 2026-12-15 19:20:32 +0800  退出码 0
--- stdout ---
PASS refs/CARD-011/verify.py
PASS refs/CARD-007-D/verify.py
PASS benchmarks/gpumode/test_offline.py
PASS backend/cli.py
links README.md 53
links README.md 5
links REGISTRY.md 38
CPU bench_5090/test_offline.py PASS
CPU cuda_5090/test_offline.py PASS
CPU adaptive_5090/test_grid.py PASS
CPU thread_5090/test_threads.py PASS
detached study verified
--- stderr ---
~~~~

### 90_commit_all

~~~~text
提交 26caaad069faf50ba3bbdf0fa7a925d2544eb9fb（2026-12-15 19:20:02 +0800）
标签 card-011
路径 12 个：
README.md
authority/REGISTRY.md
authority/cards/CARD-011.md
logs/ai_log.md
refs/CARD-011/README.md
refs/CARD-011/inputs.csv
refs/CARD-011/parameters.json
refs/CARD-011/plan-B.json
refs/CARD-011/plan-C.json
refs/CARD-011/small.csv
refs/CARD-011/timings.csv
refs/CARD-011/verify.py
~~~~
