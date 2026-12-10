# 串行告警调查后端

Python 3.11.9 和标准库 SQLite 负责 003-A 开发回放的接警、快照、串行任务、证据回查、报告和交付。产品调查入口固定为 DeepSeek Harness＋PTC。Desktop 内嵌 Node、DSH 和本次选定模型见 [runtime-lock.json](runtime-lock.json)。

## 从任意工作目录复跑

使用 PowerShell。每次复跑选一个新的 scratch 子目录。

~~~powershell
$repo = 'D:/projects/rollouttrace'
$python = "$repo/.venv/Scripts/python.exe"
$corpus = "$repo/scratch/card-003/003-a"
& $python -B "$repo/backend/check_offline.py" --corpus $corpus --out "$repo/scratch/card-005/manual-offline-01"
& $python -B "$repo/backend/check_delivery.py" --corpus $corpus --out "$repo/scratch/card-005/manual-transport-01"
~~~

离线检查会生成一份正常报告和本地交付回执，也会保存缺证、非法引用、预算耗尽、超时和产品运行前置缺失的记录。正常报告的运行来源明确标为 `offline_fixture`。`summary.json` 提供案号与证据入口。离线检查是单次命令，运行完成后退出。

下列命令使用项目授权的 Desktop DSH profile。`$profile` 指向本机 scratch 中的配置文件。

~~~powershell
$work = "$repo/scratch/card-005/manual-product-01"
$profile = "$repo/scratch/card-005/desktop-profile.json"
New-Item -ItemType Directory -Path $work | Out-Null
& $python -B "$repo/backend/cli.py" make-alert --corpus $corpus --case RT3A-01 |
    Set-Content -LiteralPath "$work/alert.json" -Encoding utf8NoBOM
$accepted = & $python -B "$repo/backend/cli.py" enqueue --workspace $work --corpus $corpus --input "$work/alert.json" |
    ConvertFrom-Json
& $python -B "$repo/backend/cli.py" work --workspace $work --id $accepted.investigation_id --dsh-profile $profile
& $python -B "$repo/backend/cli.py" status --workspace $work --id $accepted.investigation_id
~~~

`enqueue` 退出 0 表示受理或重复投递。拒收及同键异内容退出 2。`work` 每次最多处理一案，若调查失败或有效答案已保存但交付待恢复，退出 3 并持久保存原因。用同一工作目录和调查 ID 查询、续交或复用已交付结果。

## 输入与持久化

告警 JSON 必须具备七个字段。

| 字段 | 含义 |
|---|---|
| `source`、`alert_id` | 联合去重身份。原样重投返回既有调查 ID，同键异内容记录为冲突。 |
| `case_id`、`deployment_id`、`artifact_id` | 对应已核验案卷、发布事件和实际运行制品。 |
| `planned_delivery_at`、`received_at` | 回放中原定投递及实际接收 UTC，须与案卷一致。实际接收也是本案的证据冻结时刻。 |

SQLite 先将任务、快照身份和接收记录在同一事务持久化，再返回接收确认。进程持有本地 worker 锁时领取任务。在有效答案落库前中断的尝试单独记录。`validated_final` 状态保留原调查和尝试 ID，下一次 `work` 可继续渲染和交付。报告和回执原子写入并读回核验后登记 `delivered`。已送达任务复用同一报告和回执。

`snapshots/<摘要>/` 是单案视图，只包含调查侧五份文件。首报快照身份由案号和五份文件摘要确定。从 Agent 清单按案读取并核验 SHA-256，重启后再次核验快照。记录按 `observed_start <= event_time <= available_at <= cutoff` 检查，其中 `observed_start` 对应案卷 `observation_start`。越窗记录在构造可见视图时排除，含越窗记录的输入也会在物理目录发布前拒收。

模型返回紧凑 JSON，含 `verdict`、`evidence_ids`、`missing`、`action` 和必要时的短 `reason`。缺证结论须列缺项，归因结论须引用本次返回过的至少一条非背景证据。`rollouttrace-report-v2` 保存原结论和 `display_zh`，中文模板渲染时引用冻结快照的原始事实。建议由值班人处理。历史 v1 报告可直接读取。SQLite 的状态和事件是交付状态的权威记录。

| 本地运行产物 | 位置 |
|---|---|
| 待处理状态、尝试、计时和审计记录 | `investigations.sqlite3`，使用 status 查询 |
| 报告与本地送达回执 | `delivery/<调查 ID>.report.json` 和 `delivery/<调查 ID>.receipt.json` |
| 调查失败回执 | `failures/<调查 ID>.json`，含失败原因、已消费查询和测量记录 |
| DSH 会话与事件 | `runtime/<尝试 ID>/home/sessions/` 和 `runtime/<尝试 ID>/events.ndjson` |

## DSH＋PTC 接口和启用条件

worker 绑定单案快照后从 Desktop `app.asar` 启动 `headless --json --permission-mode read-only --approval-policy never`。独立 DSH home 以冻结快照为工作目录。启动门验证官方 PTC 工具执行器只呈现 `run_code`，三个宿主能力为 `artifact_aggregate`、`find_logs`、`get_evidence`。[Cordis 插件](dsh_bridge.mjs) 实现受限程序解释器，整段语法验证通过才可读取。宿主逐次校验案号、快照、程序 ID、服务、可见窗口、额度和超时。日志内容作为观测数据。

配置 JSON 字段为 `desktop_root` 和 `credentials_path` 两条绝对路径、`provider` 为 `deepseek-official`、`model` 为 `deepseek-flash`、`model_authorized` 为 `true`。`desktop_root` 是含 `DeepSeek Harness.exe` 和 `resources/app.asar` 的安装目录。`credentials_path` 指向经授权的本机 DSH 凭据存储文件，由内置提供器读取。工作区 profile 只保存路径。现场凭据留在原配置位置。

使用 `check_delivery.py --corpus <路径> --out <新目录> --preflight-profile <配置>` 可做无模型启动预检。预检使用空的凭据位置并在发出守卫事件后停止。生产会话结束时插件关闭输入监听。宿主验证并持久化 `final` 后关闭子进程标准输入，用独立的五秒窗口收尾。正常退出后自动交付。收尾超时会保留已验证答案和清理结果，下一次 `work` 使用同一身份续交。未提供配置时返回 `dsh_profile_unavailable`。

## 计量口径

接收、持久化、开始处理、首组候选证据、有效 final、子进程退出、渲染、报告保存和回执写入各有独立运行时点。宿主同一进程的端点用单调时钟，跨进程端点用运行 UTC。DSH 单轮时长由原生 `turn/start` 和 `turn/end` 得出。渲染时长、子进程收尾耗时、final 到回执和端到端时长分列，单位为毫秒。

外层 PTC 程序、子调用、查询尝试、缓存扫描行数及字节分别计量。模型用量来自同一 DSH 会话的原生 `assistant/message`，逐请求保留 `inputTokens`、`cacheReadTokens`、`cacheWriteTokens`、`outputTokens`、`totalTokens`。末次答案用文本哈希定位，另记原始答案 UTF-8 字节、中文展示字节、报告文件字节和渲染模型调用数。缺少的提供方字段用 `null` 和原因表示。Loki 扫描、首组正确证据、费用和内存仍按各自取证来源记录。

本卡验收范围为本机 G0 串行后端。[卡五执行取证](../refs/CARD-005-execution.md) · [卡四历史取证](../refs/CARD-004-execution.md)

## 本机测试服务的实际日志

在 CARD-006 授权范围内使用 [capture_http.py](capture_http.py) 串行捕获测试工况。服务在 `127.0.0.1` 的系统分配端口提供 `/checkout`。启动记录绑定实际执行源码和配置摘要。健康候选制品返回 200，受控回归候选缺少测试税务信任根，返回 503。进程的原始 NDJSON 由独立采集线程读盘，采集记录保存首次读到时间、字节位置和摘要。驱动记录 HTTP 响应、失败或未发原因，按每秒固定到达计划调度。`resources.ndjson` 保存宿主余量、CPU 和测试进程内存，`capture-stop.json` 记录采集保护状态。

~~~powershell
$field = "$repo/scratch/card-006/manual-health-01"
$view = "$repo/scratch/card-006/manual-health-view-01"
& $python -B "$repo/backend/capture_http.py" --out $field --case RTLIVE-006-H
& $python -B "$repo/backend/live_catalog.py" --capture-case "$field/RTLIVE-006-H" --out $view
~~~

对照工况案号是 `RTLIVE-006-R`，使用独立目录在前案后串行运行。`capture.json` 按档位保留计划、收到数、状态码、超时或未发和逐秒速率。`--development` 使用缩短档位，产物明确带开发标志。受控回归的 503 来自服务响应。程序按 8 条在途和每次请求 3 秒超时执行，停止后复查进程和端口。

`live_catalog.py` 验证每个原始日志和采集记录，绑定监测事件、实际源位置和制品。完整日志超过 2,000,000 字节时，调查视图保留基线探针、候选冒烟和持续档末 20 秒，另保留完整可见请求数的可复算聚合。转换记录在外部索引登记排除时段、行和字节。预先约定的发布变更和事后评分材料留在调查挂载目录之外。

现场操作者复核已生成的清单摘要、目录和来源，形成 `host-approval.json`，字段为 `root`（绝对目录）、`manifest_sha256`、`source`（本卡为 `rollouttrace-loopback-test`）。正式入口在 `make-alert`、`enqueue` 使用 `--corpus <批准目录> --catalog-approval <批准文件>`。无批准文件时沿用历史 3A 清单。`work` 继续使用相同的 DSH＋PTC profile、冻结证据校验和自动交付，告警不能选择目录或清单。运行边界离线回归用 `check_live_catalog.py --capture-case <缩档原始目录> --out <新目录>`。

## 容量测试

`check_capacity.py prepare` 流式读取已核验的 BGL ZIP，并记录标准化大小、原始成员字节偏移和记录摘要。每案的小快照引用已批准索引。背景物理只保存一次，A、B 的查询分别裁剪档位和服务，案件事实单独隔离。SQLite 按索引读范围，PTC 计量来自实际检查的候选项。磁盘采样属于项目盘观测。

`capacity-blind-v2` 在公开快照提供同窗的新旧制品 HTTP、连接阶段、依赖与排队观测。题目为受控演练。评分与新旧证据引用对照写入计划根的 `scoring/`，位于 A/B 批准根和 worker staging 外。分别核对 BGL、索引、案文件和评分文件的摘要。容量运行器在动用模型启动预算或创建模型进程前核对修订、索引、评分摘要与快照；早期索引可继续用于历史检查和纯 HTTP。离线替身由测试宿主传入预备答案，证据仍须通过正式 Broker 返回。离线输出标记为 `fixture_only`。

同一工作目录的 `queue-limits.json` 在建立队列前固定 worker 数。按任务标识持有本地操作系统锁，SQLite 事务提交领单和尝试；操作系统释放失效进程的锁后，新的尝试才能接管。提交报告和回执时核对尝试标识。全局四个查询锁由工作目录共享，单次执行期限在获得名额后开始。结构化终态保留原 CLI 的 `status` 接口。

~~~powershell
$seven = 'scratch/card-007/007-a/local-replay'
New-Item -ItemType Directory -Path $seven | Out-Null
& $py -B backend/check_capacity.py prepare --bgl data/raw/card-003/BGL.zip --out "$seven/blind-inputs"
& $py -B backend/check_capacity.py offline --plan "$seven/blind-inputs/plan.json" --out "$seven/offline"
& $py -B backend/check_capacity.py run --plan "$seven/blind-inputs/plan.json" --stage H0 --out "$seven/runs/H0"
& $py -B backend/check_capacity.py report --plan "$seven/blind-inputs/plan.json" --runs "$seven/runs" --out "$seven/report"
~~~

正式每档使用一个新输出目录。H0、H1、H2 和混合档的业务压力只连本轮创建的 127.0.0.1 端口。到达计划、超时、未发、受控 HTTP 503、服务器请求日志和资源采样分别保留。响应 P95 使用全计划分母，未完成项按 3 秒计入。混合档 HTTP 保护和调查阶段共用停止状态。

调查档沿用正式 worker。累计上限 `--authorized-starts`、批准的 `--dsh-profile` 和共用 `--budget-ledger` 为必填。所有续跑继续使用同一个 `investigation-starts.sqlite3`，输出目录位于账本目录之下，冻结输入与账本单独保存。余额须覆盖全档才进入起跑检查，逐波原子预留，未确认启动的预留按占用记录。B4/B16 加 `--b1-summary <通过的 B1 investigation-summary.json>`，用于核对同代码、同输入和同 profile 的吞吐倍数。

负责人追加累计额度后，可用 `--budget-extension <授权记录>` 登记获批档位、新上限、同一账本和冻结计划。`--authorized-starts` 填新累计上限，历史启动仍计入额度。当 B1 之后仅变更授权入口时，授权记录应绑定 B1 结果和运行身份摘要，并与封存的 `b1-runner.py` 放在同一目录。运行器核对历史源码摘要、实际执行逻辑和运行依赖，再沿用 B1 基线。

每个调查批次复用一个持久队列。实际投递、宿主和原生 turn、工具查询、报告与回执、用量和启动记录按案保留。普通未交付留在计划分母，缺有效交付的 P95 样本取无限。完整性、重叠和资源保护单独判定。`backend/check_capacity_runner.py --plan <冻结计划> --out <新证据目录>` 覆盖这些规则和共用账本，离线检查不启动模型。

索引案的提示要求分别比较同一时窗的新旧制品和各依赖，区分活跃故障与发布归因。宿主仅修正规定的 JSON 外壳，按同服务、同依赖、同操作补齐工具已返回的配对记录。记录模型原选引用与宿主追加项，保留模型给出的归因和建议，继续核对案号、快照、引用上限及回执摘要。`backend/check_capacity_answer.py --plan <冻结计划> --out <新证据目录>` 可离线验证。
