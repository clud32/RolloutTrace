# CARD-008｜准备 GPU MODE 首次个人外部评分

| 字段 | 内容 |
|---|---|
| 依据 | 负责人 2026-12-14 授权代发，原话见 DEC-009 和本机 PREP-008.md。沿用 DEC-007 分工。 |
| base | `5797303d7efa727e6661e251ea9b5c24ff47cd86` |
| manifest sha256 | `e0836461727cbf7396f94da066aa6dcb3f204b2ce09e1fc7810013465c450a56` |

## 1. 为什么做

先用同题同卡的公开结果衡量 GPU 数据处理能力。目标是 histogram_v3 的 B200 组，前缀和与排序顺延。008 只交付本地准备，外部打分等负责人回来另行开始。不得据此变更 007 的状态或宣称已有名次。

## 2. 改什么

- 允许清单内 11 项，包含主权威、登记簿、专题 06、AI 日志、benchmarks/gpumode 下 7 件。另含本卡、回执及本卡治理日志。首提交路径应为 12 个。按本地卡流程，仅新建 card-008 标签。
- scratch/card-008 中 upstream 为锁定题面，draft 是执行 AI 2 自查候选，preflight 是开发和自查证据，review 为制卡方核对资料。查阅题库 `5b8c7e99bf1fb04d20f23cd30e6da324330c33df`。未经授权不得更换题面、修改清单或候选。仅从本机读取。
- 禁止接入主机、启用 GPU、登录、安装、下载、上传、发平台测试或正式榜单、对外推送、调用收费服务。不得动其他任务和进程。不提交私有数据、编译产物、凭据、依赖包、上游副本及原始目录。

## 3. 怎么做

执行 AI 2 在仓库根使用 PowerShell，每条命令单独检查退出码。开工前只读核对 HEAD、标签和工作树，只允许未跟踪的本卡。核对工具 verify_008.py 的 SHA-256 为 `9da8d395daf3a9bd556e1dc57e390b6a67fb3017af4298a17be10f081c93045d`，preflight/verify_package.py 为 `053761dabd331bf965a6e15dd5c5384147fb932e765833e9007172956ce0a6f0`。回执中写明主会话受权代发，制备、自查与正式步骤分别记录。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$py='.\.venv\Scripts\python.exe'
& $py -B tools/card.py start 008
& $py -B tools/card.py run 008 02_source -- $py -I -X utf8 -B scratch/card-008/preflight/verify_package.py
& $py -B tools/card.py apply 008
& $py -B tools/card.py run 008 03_package -- $py -I -X utf8 -B scratch/card-008/review/verify_008.py
& $py -B tools/card.py run 008 04_cpu -- $py -I -X utf8 -B benchmarks/gpumode/test_offline.py
& $py -B tools/card.py run 008 05_diff -- git diff --check
& $py -B tools/card.py commit 008 --part all -m "CARD-008: prepare GPU MODE histogram evaluation and offline checks"
& $py -B tools/card.py run 008 06_commit -- git diff --check HEAD~ HEAD
& $py -B tools/card.py run 008 07_g0 -- $py -B tools/check.py
& $py -B tools/card.py receipt 008
~~~

核对首提交路径、标签、临时目录之外的状态。填写 authority/receipts/RCPT-008.md 状态、偏差与新发现，保留首次离线自测在制备阶段的异常及修复依据。说明编译记录来自审计方，按清单核验，无 GPU 执行。完成后单独运行下列命令。

~~~powershell
& $py -B tools/card.py receipt 008 --final
~~~

只读核对 HEAD、状态和两次提交路径，给出回执和哈希。执行方不得 accept。不要启动下一轮。

## 4. 怎样验收

| 检查 | 预期结果 |
|---|---|
| 基线与原件 | 旧 HEAD 及清单哈希匹配，上游原件 20/20、候选 7/7、公开样例参数 7+6 按顺序一致，另有 5 个边界组及 6 种错误环境拒跑 |
| 权威 | v3.4、DEC-009、专题 06、8 题顺序和 3 个起点齐备，STAGE、LOCK、DATA、007 主卡和正式结果表保持原值 |
| CPU | 6 个测试通过，两条直方图路径各 22 组，用独立计数逐桶核对。覆盖脏缓冲复用、尾块、集中输入、同总数错桶及越界形态拒绝。不能将替身写为设备运行 |
| 编译 | 审计记录绑定相同 submission.py。Triton 局部计数函数的两种输出类型对应 2 种目标，共 4 份离线编译记录。未测 PyTorch 联调、设备输出或速度 |
| 发布边界 | 此次无云端、登录、平台测试、公开提交或计费，未新增 RV 或名次。无自动提交入口 |
| 仓库 | 所有治理步骤退出 0。首提交 12 路径，回执提交 2 路径，未删除文件，G0 4 OK、3 SKIP、0 WARN、0 DRIFT。工作树干净，card-008 指向首提交，远端不变 |

## 5. 不符时怎样交接

未开始就发现身份差异时保留现场，交制卡方核对。开卡后遇到不符立即停在原步骤，保留非零输出，生成可用的阻断回执和定位信息，不强行 final、重制清单、变更基线或自动重跑。通过后由审计 AI 另行核验并登记 008。负责人回来前等待，不按时间自动开机或打榜。
