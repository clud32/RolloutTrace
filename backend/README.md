# 串行告警调查后端

CARD-004 将 003-A 的开发回放接入一条本地链路。Python 3.11.9 和标准库 SQLite 负责接警、快照、串行任务、证据回查、报告和交付。产品调查入口固定为 DeepSeek Harness＋PTC。Node 和 DSH 外部版本由 [runtime-lock.json](runtime-lock.json) 锁定。

## 从任意工作目录复跑

使用 PowerShell。每次复跑选一个新的 scratch 子目录。

~~~powershell
$repo = 'D:/projects/rollouttrace'
$python = "$repo/.venv/Scripts/python.exe"
$corpus = "$repo/scratch/card-003/003-a"
$run = "$repo/scratch/card-004/runs/manual-offline-01"
& $python -B "$repo/backend/check_offline.py" --corpus $corpus --out $run
~~~

离线检查会生成一份正常报告和本地交付回执，也会保存缺证、非法引用、预算耗尽、超时和产品运行前置缺失的记录。正常报告的运行来源明确标为 `offline_fixture`。`summary.json` 提供案号与证据入口。离线检查是单次命令，运行完成后退出。

下列命令是产品入口。使用通过本案批准的独立 DSH 配置时，在 work 命令中添加 `--dsh-profile <配置的绝对路径>`。

~~~powershell
$work = "$repo/scratch/card-004/runs/manual-product-01"
New-Item -ItemType Directory -Path $work | Out-Null
& $python -B "$repo/backend/cli.py" make-alert --corpus $corpus --case RT3A-01 |
    Set-Content -LiteralPath "$work/alert.json" -Encoding utf8
$accepted = & $python -B "$repo/backend/cli.py" enqueue --workspace $work --corpus $corpus --input "$work/alert.json" |
    ConvertFrom-Json
& $python -B "$repo/backend/cli.py" work --workspace $work --id $accepted.investigation_id
& $python -B "$repo/backend/cli.py" status --workspace $work --id $accepted.investigation_id
~~~

`enqueue` 退出 0 表示受理或重复投递。拒收及同键异内容退出 2。产品 work 在调查失败时退出 3，同时持久保存原因。每次 work 最多处理一案，完成本案后退出。重启时可用同一工作目录查询任务状态和报告。

## 输入与持久化

告警 JSON 必须具备七个字段。

| 字段 | 含义 |
|---|---|
| `source`、`alert_id` | 联合去重身份。原样重投返回既有调查 ID，同键异内容记录为冲突。 |
| `case_id`、`deployment_id`、`artifact_id` | 对应已核验案卷、发布事件和实际运行制品。 |
| `planned_delivery_at`、`received_at` | 回放中原定投递及实际接收 UTC，须与案卷一致。实际接收也是本案的证据冻结时刻。 |

SQLite 先将任务、快照身份和接收记录在同一事务持久化，再返回接收确认。进程在持有本地 worker 锁时领取任务。处理中中断将记录原尝试，再由后续 worker 重新领取。报告就绪后，恢复执行以同一份报告继续本地交付。报告和回执分别原子写入后，任务才登记为已送达。已送达任务复用同一报告和回执。

`snapshots/<摘要>/` 是单案视图，只包含调查侧五份文件。首报快照身份由案号和五份文件摘要确定。从 Agent 清单按案读取并核验 SHA-256，重启后再次核验快照。记录按 `observed_start <= event_time <= available_at <= cutoff` 检查，其中 `observed_start` 对应案卷 `observation_start`。越窗记录在构造可见视图时排除，含越窗记录的输入也会在物理目录发布前拒收。

输出报告含 `related`、`unrelated` 或 `insufficient_evidence` 的归因、理由、实际读取到的证据 ID、缺项和操作建议。缺证结论要求列出缺项。因果结论要求引用本次返回过的、至少一条来自案卷主信号的证据。操作建议供值班人处理。SQLite 的当前状态和事件是交付状态的权威记录。

| 本地运行产物 | 位置 |
|---|---|
| 待处理状态、尝试、计时和审计记录 | `investigations.sqlite3`，使用 status 查询 |
| 报告与本地送达回执 | `delivery/<调查 ID>.report.json` 和 `delivery/<调查 ID>.receipt.json` |
| 调查失败回执 | `failures/<调查 ID>.json`，含失败原因、已消费查询和测量记录 |

## DSH＋PTC 接口和启用条件

worker 领取任务并绑定单案快照后进入 [DSH 适配器](dsh.py)。[Node 桥](dsh_bridge.mjs) 使用与本机桌面包同版本的 DSH Agent、ToolRuntime 及 PTC 接口。它用 `agents.create` 创建独立会话，调用 `agent.followup`，等待 `whenIdle` 并写入会话记录。Agent 的工具集合只保留 `artifact_aggregate`、`find_logs`、`get_evidence`。DSH 以 `run_code` 呈现这三类端能力。宿主从会话事件收集外层程序 ID，从 PTC 子调用接收结构化读取，并校验同案、同快照、程序 ID、可见窗口、额度、结果上限和超时。日志原文只作观测数据。外层程序代码及认证材料留在专用运行环境。

真实运行需要正文中版本锁定的可启动 DSH SDK 包、项目授权的模型和可信的隔离启动配置。配置 JSON 只接收 `node`、`package_root`、`bootstrap` 三个绝对路径和 `model`、`model_authorized`。其中 `package_root` 应可解析锁中的 SDK 包。授权的 bootstrap 模块提供 `createIsolatedContext({workspace, model})`，返回包含 SDK context、`verifyIsolation({workspace,session,policy})` 和清理能力的对象。它负责项目专用凭据的配置，以及在宿主之外强制执行单案读取与 PTC 网络隔离。桥会核对 DSH 的 read-only 策略、快照路径、工具集合和 PTC 执行器。可写性检查和跨目录读取隔离分别核验。

本机发现桌面 DSH 0.2.2-rc.3 的嵌入包，但 PATH 上的 DSH 命令返回 `MODULE_NOT_FOUND`。桌面模型名为 `deepseek-flash`，本案项目授权模型和独立隔离配置待准备。当前产品 work 可复查地返回 `dsh_profile_unavailable`。配置未满足时，运行记录保留失败状态。

## 计量口径

接收、持久化事务边界、开始处理、首组候选证据、物理报告保存和本地回执写入各有 UTC 日志。父子事件同进程时用单调纳秒计时，跨进程的配对端点使用当前运行 UTC。报告中的历史回放时间只用于可见窗口。时长结果以毫秒输出，查询单次原始耗时为纳秒。

外层 PTC 程序、尝试的子调用和实际启动的查询分别计数。查询扫描统计缓存中实际检查的行数及其源字节，另计快照读取的本地文件字节和返回规范 JSON 的字节。拒收、错误、无完成记录的中断分别登记。Loki 扫描、首组**正确**证据、token、费用和进程内存缺少实测来源时填 `null` 和原因。

本卡验收范围为本机 G0 串行后端。真实通知、真实发布遥测、生产运行与 HolmesGPT 同场实测留待后续。[执行取证](../refs/CARD-004-execution.md)
