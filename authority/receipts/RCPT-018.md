# RCPT-018（CARD-018）

- 开始 2026-12-16 21:00:46 +0800；回执草稿 2026-12-16 21:02:28 +0800
- 起始 HEAD c373c933c4591191e497030635d28bcff9d7288e
- 卡 sha256 bc5cd495eb1352d36f5c471de2137a3bb30636579743b8efd9517983ca4f5b63
- 提交 ea89675827c5fbf2441e689aa41bcaec2ebc4e09（2026-12-16 21:01:18 +0800）
- 状态为本地交接完成。范围见[登记卡](../cards/CARD-018.md)及[登记簿](../REGISTRY.md)的 DEC-012。旧项目保留 G0，未提升门禁。

## 偏差

本回执由审计与推理 AI 按执行方原件和独立复核结果整理。上方开始时间是办理旧库治理登记的时刻。负责人放行的原话由本地第 2 版卡登记于 2026-12-16 20:46:40 +08:00。执行 AI 2 于 20:50:48 核验卡面，20:54:35 至 20:57:47 留存离线包制作与复测证据，20:58:59 留下自查回执。执行期间旧库的原提交和工作树保持不变。执行方清单为 transfer-manifest.json，治理清单为 manifest.json。

除约定的缺失 B 和改动 C 外，审计方另在临时副本放入同目录的错误 B 计划，确认其优先级不会使校验失效。三个反例都在执行检查项之前退出 2。临时副本已清理。无付费、云机操作、实卡测量、对外提交或推送。

## 新发现

两处故障都来自未入库的路径依赖。原始导出 7/9 通过，独立包包含 60 份字节不变的文件、两份仅替换参数路径的文件以及使用说明和统一入口。两次从空目录完整复测均为 9/9。历史统计的复算只证明交接包可用。原 DSH＋PTC 的效果、MoE 性能与平台排名均不在本卡结论内。

新项目 MoE-Reorder 以独立本地根提交 `1e7c349caec0daa786fe70375827fa5370db460e` 建立权威 v1.0、评测协议和独立登记簿，从未测状态开始。审计方自查无历史项目依赖，干净导出包含 8 个文件，17 个本地链接有效。未配置远端。旧项目治理检查通过 4 项，结果、数字追溯和报告 3 项因缺少正式材料跳过。原 007、010 状态未改，017 本轮没有新提交。

## 证据定位

执行方原件、工作目录与参数摘要存放在本地第 018 卡目录。源版本、交接包与核查项如下，哈希均为 SHA-256。

| 文件 | 摘要 |
| --- | --- |
| CARD-018.md（本地执行版 v2） | `c23903f10af4739d906e13f13db17ab34777e8105892ddb83fe6b96d29ccc88a` |
| RCPT-018.md（执行方原件） | `dcdc2c4f87361f36e88b5c07960a7d31d8e54a3ce2a71d15430327317d8b24d3` |
| infra-offline.zip | `8bfd8483d8931108c86dab076f72d42e3b52321c38a4b00457b1726f7797096b` |
| transfer-manifest.json | `084525acd857d6c604ec13128fbeb65e31e3d5cfb0a2bc02118d8f07db9216f2` |
| checks.txt | `a99509c12dee08b16c9c65f8d3a321dbceab17a1c56175ff1d2a05453a2b6a6e` |
| review/independent-check.json | `02c70893bcbb3138986bdcf9429d12ceb1366e7a1db84121ed525ec6c595855e` |

## 原始输出

### 00_start

~~~~text
卡 CARD-018
开始 2026-12-16 21:00:46 +0800
HEAD c373c933c4591191e497030635d28bcff9d7288e
卡 sha256 bc5cd495eb1352d36f5c471de2137a3bb30636579743b8efd9517983ca4f5b63
manifest sha256 51760c745c95d823e4a1368b42041e7233c2428d7fe1f7d62b66c9ead6dcd0c1
文件 4 个
~~~~

### 01_apply

~~~~text
写入 4 个文件（2026-12-16 21:00:47 +0800）
README.md  2233fd726ca7e803 → 265ace107b8273b98ed94423944ff88b9b65e935dbff1cfb64e370d5cc2db6b8
authority/AUTHORITY.md  a5dd44255f2526e2 → f19033f2d0d95f39a12461b37b7b25a3e2fdd00abf790b3e43e7e5377a3bf211
authority/REGISTRY.md  13990e24fcff4959 → 8c13b6eb1fbf8bc90da7451278ef3c24e263c8bc2e46480f0802d4df5b1bb03f
logs/ai_log.md  376be68e7e19a727 → e08ed3beaa5579bd575d5f0dbb0f95f894f552d2cac929a19d7ade1f005b37b9
~~~~

### 02_check

~~~~text
$ python -B -X utf8 tools/check.py
开始 2026-12-16 21:01:18 +0800  结束 2026-12-16 21:01:33 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD ea89675 是 card-011 的后继
[OK] AUTH：AUTHORITY v3.5；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### 03_archive

~~~~text
$ python -I -B -X utf8 scratch/card-018/review/audit_transfer.py
开始 2026-12-16 21:01:34 +0800  结束 2026-12-16 21:02:15 +0800  退出码 0
--- stdout ---
Original file digests matched: 62 original results: [0, 0, 0, 0, 1, 1, 0, 0, 0]
64 entries, only two known path changes, zip 8bfd8483d8931108c86dab076f72d42e3b52321c38a4b00457b1726f7797096b
intact 0 9/9 historical 1.910%, 11/12. CPU fixture 291 over 36 configs
no-B 2 reject plan-B.json before running any test
changed-C 2 reject plan-C.json before running any test
wrong-local-B 2 reject 010-B-plan.json before running any test
clean-again 0 9/9 historical 1.910%, 11/12. CPU fixture 291 over 36 configs
evidence hash f4b1ff122ff5152eee11b1179df74d3876f29990246dc793506dc3bfcc7c357a
--- stderr ---
~~~~

### 90_commit_all

~~~~text
提交 ea89675827c5fbf2441e689aa41bcaec2ebc4e09（2026-12-16 21:01:18 +0800）
标签 card-018
路径 5 个：
README.md
authority/AUTHORITY.md
authority/REGISTRY.md
authority/cards/CARD-018.md
logs/ai_log.md
~~~~
