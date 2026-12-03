# RolloutTrace 选型 03｜托管后端怎样接警、查日志和调用 DSH

2026-12-01 · G0 技术选型文档 · 依据 [v3 第 0 号卡](../cards/CARD-000.md)

**建议的首版组合：Alertmanager 通用 webhook 接警，PostgreSQL 保存投递和调查任务，Loki 作为第一种客户日志源。调查 worker 取得任务、租约、证据快照和预算后，显式启动一次 DSH Agent 调查。** DSH 提出或组合查询，客户侧只读查询适配器负责执行；托管后端核验结果并送达。已有 Grafana Alerting 或 ClickHouse 的客户保留接入路径。本轮选择的是优先验证顺序，具体部署版本、容量与提速幅度待冻结和实测。

## 1. 一起告警如何走到一份报告

| 顺序 | 谁来处理 | 成功的标志 |
|---|---|---|
| ① 登记发布 | CI/CD 将部署状态、环境、服务、提交或制品标识送至部署入口。用已授权的运行状态核对旧版与新版实际运行的镜像身份。部署与告警可以先后颠倒。 | 有可追溯的部署记录。找不到实际制品时标记缺失，时间接近只能作为调查线索。[GitHub 部署状态事件](https://docs.github.com/en/webhooks/webhook-events-and-payloads#deployment_status) · [Kubernetes 容器状态](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/) |
| ② 接警并确认 | 客户将 webhook 指向托管入口。按预先绑定的来源鉴权，校验负载格式；同一事务记录投递、逐个合并告警成员、创建或更新调查任务。提交后才回 2xx。 | 请求方可以快速结束。一条已确认的告警，在后端能找到对应任务或既有任务。 |
| ③ 领取任务并封存证据 | worker 领取带期限的租约，记录本次尝试，绑定客户、服务、允许的源、调查窗口、首报快照和共享查询名额。网络查询和模型调用放在领取事务结束之后。 | 有调查 ID、尝试 ID 和可复开的快照；崩溃接管靠租约，过期 worker 不能覆盖新结果。 |
| ④ **显式调用 DSH** | worker 把问题、运行版本、快照引用和只读工具交给 DSH Agent。模型按返回证据决定补查哪一支。每个工具都经过宿主的授权、预算和快照检查。 | 同一调查可以追到 DSH 会话、工具调用、查询回执和证据 ID。超时或缺证可以结束为“证据不足”。 |
| ⑤ 核验并送达 | worker 校验证据 ID、租户、版本、观察时点及截断状态，将首报和待通知记录一并提交。发送进程用同一报告 ID 重试；回执不明、接收方不能去重时标为“送达待核实”。 | 值班人能打开证据，决定暂停放量、联系下游或继续取证。后来的新证据通过复盘补充，保留首报。 |

## 2. 接警选型：首接 Alertmanager，兼容 Grafana 原有渠道

| 候选 | 官方行为和源码 | 我们的判断 |
|---|---|---|
| **Prometheus Alertmanager 通用 webhook** | 官方配置可限制每次发送的告警数。v0.35.1 的默认负载含告警数组、groupKey、truncatedAlerts，通知器把 HTTP 响应交给 Retrier。默认重试判定覆盖 5xx；通用 webhook 初始化的 Retrier 未额外配置 429。[配置](https://prometheus.io/docs/alerting/latest/configuration/#webhook_config) · [发送及截断源码](https://github.com/prometheus/alertmanager/blob/cc2a702d3833dcdb115465827b2820cdef8a0a38/notify/webhook/webhook.go#L80) · [重试判定](https://github.com/prometheus/alertmanager/blob/cc2a702d3833dcdb115465827b2820cdef8a0a38/notify/util.go#L273) | 作为受控环境首选，固定默认负载并显式配置恢复通知。通过 TLS 与为该客户配置的认证凭据识别来源。队列满且新事件未入库时返回 503；对已提交的重复投递仍可成功确认。 |
| **Grafana Alerting webhook contact point** | 默认负载同样包含告警组和成员；支持配置 HMAC-SHA256，配置时间戳头时将时间戳与原始请求体一起签名。发送端也有截断与自定义负载逻辑。[官方配置](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/integrations/webhook-notifier/) · [发送源码](https://github.com/grafana/alerting/blob/742fb7f49c95aa7680c417fb96c459cb7598b75c/receivers/webhook/v1/webhook.go#L64) · [签名源码](https://github.com/grafana/alerting/blob/742fb7f49c95aa7680c417fb96c459cb7598b75c/http/hmac.go#L78) | 已有 Grafana 告警的客户可沿用 contact point。入口先对原始字节验签，再解码，按约定验证签名时效。两种来源归一到同一接收契约；自定义负载需显式映射字段。签名时间仅用于验证交付。 |

**去重按两层处理。** 投递层记录本次接收及其负载摘要，事故层按客户、来源、告警指纹、开始时间区分一次告警的生命周期。groupKey 仅表示这一组；同组先投递 A，再投递 A+B，必须保留 B。A 恢复后再触发，要产生新一轮记录。更新处理使用成员状态及时间，防止迟来的旧通知重新打开已关闭的一轮。truncatedAlerts 大于零时标记组成员不完整，不能把缺席成员当作已恢复。GitHub 部署 webhook 有自身的签名与投递 ID，失败投递也需单独对账，复用 Alertmanager 的重试假设会漏事件。[Alertmanager 通知字段](https://prometheus.io/docs/alerting/latest/notifications/) · [GitHub 签名](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) · [GitHub 失败投递](https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries)

**队列先用 PostgreSQL。** 首版在同库提交去重记录、任务和通知发件箱，减少需要对账的独立系统。多个 worker 可用行锁加 SKIP LOCKED 领取任务。PostgreSQL 明确该行为适合多个消费者竞争队列；租约期限、超期接管、提交时校验租约版本和幂等送达是应用层责任。仅当接警或领取事务的争用实测影响服务目标，再单独比较消息代理。[PostgreSQL 行锁文档](https://www.postgresql.org/docs/17/sql-select.html#SQL-FOR-UPDATE-SHARE) · [执行器跳过已锁行的源码](https://github.com/postgres/postgres/blob/d7ec59a63d745ba74fba0e280bbf85dc6d1caa3e/src/backend/executor/nodeLockRows.c#L193)

## 3. 怎么查日志：Loki 先接，ClickHouse 作结构化候选

**客户网络怎么连。** 首个受控环境建议将托管侧查询适配器放在能经私网访问客户日志网关的位置。告警由客户向托管入口推送；日志由适配器带客户专用只读身份向网关拉取，两条路径独立授权。客户只允许出站连接时，再比较在客户侧放轻量查询代理的成本。Loki 的多租户请求由受信代理注入绑定的租户标识，模型输入和来路告警里的标签都不能决定查哪个客户。[Loki 官方认证部署说明](https://grafana.com/docs/loki/latest/operations/authentication/)

| 候选 | 经核对的查询机制 | 适用条件与代价 |
|---|---|---|
| **Loki HTTP API / LogQL** | query_range 接受查询和时间窗，日志查询可指定方向及返回条数，响应提供查询统计。v3.7.11 的处理器校验返回条数限制后才交给查询引擎。Loki 建议使用低基数索引标签，并由前置认证代理处理身份。[接口](https://grafana.com/docs/loki/latest/reference/loki-http-api/) · [查询处理器](https://github.com/grafana/loki/blob/56f8c86a518e652c21f4d13db10e193b729115d8/pkg/querier/http.go#L83) · [标签建议](https://grafana.com/docs/loki/latest/get-started/labels/bp-labels/) · [认证边界](https://grafana.com/docs/loki/latest/operations/authentication/) | 首选已有 Loki 的客户。以环境、服务等稳定标签缩小范围，版本与请求标识按客户字段映射过滤。返回 20 行不能据此推算只扫描了 20 行。分别登记返回数量、扫描量与是否截断。 |
| **ClickHouse HTTP / 参数化 SQL** | HTTP 接口支持带类型的查询参数和 query_id；服务端代码把参数写入查询上下文。MergeTree 的排序键影响数据裁剪，查询复杂度有可配置限制。[HTTP 接口](https://clickhouse.com/docs/interfaces/http) · [参数绑定源码](https://github.com/ClickHouse/ClickHouse/blob/e79bae9937a86b86885d0f5a101a69d179365cd0/src/Server/HTTPHandler.cpp#L799) · [MergeTree](https://clickhouse.com/docs/engines/table-engines/mergetree-family/mergetree) · [查询限制](https://clickhouse.com/docs/operations/settings/query-complexity) | 客户已有结构化表，或频繁按版本、地区和错误类型聚合时优先考虑。首版复用同一组只读查询模板；选择新建专用库则另算采集、建表、留存、补数与运维成本。 |

**一次具体查询。** Loki 适配器向 `GET /loki/api/v1/query_range` 发送受控的 LogQL 模板及起止时间。统计查询在源侧按版本聚合，只有补取原始样例时才指定日志行数上限。ClickHouse 适配器通过 HTTP POST 提交只读的参数化查询，绑定客户、环境、服务和窗口，记录 query_id。两种结果都映射为窗口、分组数值、覆盖范围、截断或超时状态和证据引用。[Loki 接口及统计](https://grafana.com/docs/loki/latest/reference/loki-http-api/) · [ClickHouse HTTP 接口](https://clickhouse.com/docs/interfaces/http)

**查询顺序。** 先按实际运行版本分组，取新旧版本的请求数、超时数和比例。分母使用同一窗口内有明确定义的请求完成记录或授权请求指标；只有错误日志时，报告错误条数并标记分母缺失。若仅新版本出错，查版本专属的错误签名及原始样例；若两版共同出错，查共同下游的延迟和异常开始时间。存在双故障时，两条证据各自举证。

**冻结首报的具体做法。** Loki 的窗口上界约束日志时间。ClickHouse 查询事件时间列也面临同一问题：今天才入库的旧日志，明天重跑昨天窗口时可能出现。首版建议对关心的调查窗口提前保存有限集合：版本计数、下游分组、候选错误样例和来源记录位置。按抓取批次写入可用时间、范围和摘要，只把截止时已完整持久化的批次列入不可变清单；缺失的源或分组在清单中明确标记。DSH 从这份清单选分支；要查的证据未封存，就记录缺项，后续在线补查产生新的复盘快照。未来如客户已有可审计的入库序号，可比较按序号读历史视图的方案。建设与维护快照的扫描量、存储和时间，同样计入方案成本。[Loki 时间窗语义](https://grafana.com/docs/loki/latest/reference/loki-http-api/#query-logs-within-a-range-of-time) · [OpenTelemetry 事件时间与观察时间](https://opentelemetry.io/docs/specs/otel/logs/data-model/)

## 4. DSH 在哪一行职责边界上被调用

**调用者是调查 worker。调用点在领取任务、绑定证据快照与预算之后，在保存报告之前。** 后端向 DSH 交付调查 ID、尝试 ID、快照 ID、服务和制品对照、观察截止、工具白名单、剩余预算和截止期限；返回候选原因、证据 ID、未核实项、工具轨迹及结束状态。这是 RolloutTrace 拟定义的后端契约。下列上游真实入口提供实现参照。

| 候选 | 上游做到哪一步 | 选型建议 |
|---|---|---|
| **由独立 worker 驱动 DSH Agent 会话** | 本机现有包为 0.1.6-alpha.2。同版本官方 headless 驱动先用 agents.create 建立 Agent，记录本次起始序号，然后 agent.followup 提交任务、whenIdle 等待，最后 sessions.flush 并读取该次执行的结束原因。工具层可按 native 或 ptc 模式暴露同一组能力。[驱动源码](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/bundle/headless/src/index.ts#L346) · [同版本工具层文档](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/core/tools/README.md) | 首选架构。给每次调查尝试独立会话，绑定来源与快照。worker 需自己装配模型、会话和工具插件，处理取消、租约失效、输出校验及清理。上述调用来自官方驱动内部，锁定版本后再核对接口兼容性。 |
| **每案启动 headless CLI** | 上游提供单任务命令，支持 JSON 事件输出和退出状态；默认新建会话，续用既有会话有身份与上下文要求。[同版本 headless 文档](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/bundle/headless/README.md) · [结果收集源码](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/bundle/headless/src/index.ts#L360) | 适合作为单案参考路径，便于核对驱动输入输出。每案启动、进程清理、工具装配和跨进程全局配额都要计量；首轮不据此声称支持托管并发。 |
| **后端直接调用 PTC 运行时** | 工具层真正执行程序的位置是 runtime.run(runtime.resolve(...))，参数包含程序和宿主绑定。Node 提供者的 resolve、run 负责校验并执行给定程序。[工具到运行时的桥接](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/core/tools/src/ptc.ts#L690) · [运行时源码](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/ptc-runtime/ptc-runtime-node/src/index.ts#L108) | 用于执行已知查询计划的局部对照。直接交给运行时一个固定程序，只能验证程序执行；要判断模型能否根据证据规划下一步，必须覆盖上面完整的 Agent 会话。 |

**两个并发边界。** DSH 的每程序并行子调用上限只约束当前程序。宿主适配器另行执行跨调查、跨 worker 的全局额度及单案查询预算，三个对照组使用同一入口。工具只接受受控的读取操作，例如比较版本、查询下游、回查证据引用；租户、凭据、快照和可访问源由宿主绑定。查询超时或限流时，按同一预算有限重试，并记录未读范围。快照不充分时允许弃权。模型或运行时中断，记录实际退出状态；若降级为固定查询，结果注明路径。正式比较单列准备快照、排队、模型往返、查询和送达的时间。[同版本工具层并行配置](https://github.com/deepseek-ai/deepseek-harness/blob/ddefc45fbc7f8e46dd73185e68295696d1297887/packages/core/tools/README.md#configure-the-presentation-mode)

## 5. 下轮验证哪三件事，才值得定型

| 优先验证 | 比较条件 | 可据此作出的决定 |
|---|---|---|
| 重复、恢复和部分告警 | 同组先 A 后 A+B、重复投递、恢复后重发、截断、提交后丢回包。逐条核对接收回执、成员状态和任务数。 | 能正确重建生命周期，再确定接警默认适配器和重试约定。 |
| 查询完整性与成本 | 在同一版本分布、时间窗及日志背景下比较首次取证时间、实际扫描量、快照大小和缺证比例。加入晚到的旧日志，用原首报 ID 复开。 | Loki 足以完成发布归因就保留 Loki；结构化多维查询的差距和维护成本均可量化时，再评估 ClickHouse。 |
| DSH 的净收益 | 固定后端、模型原生工具、DSH PTC 三路用相同资源。纳入并发双故障、查询限流、晚到证据和同队列简单调查。比较首组有效证据 P95、按时正确率、误归因、简单调查额外等待及每起正确调查的成本。 | 按案型和负载决定启用 PTC 的范围。减少 token、缩短个案耗时、提升平台吞吐分别下结论。 |

本轮以 Alertmanager v0.35.1、Loki v3.7.11、Grafana Alerting 与 ClickHouse 的所链固定提交，以及本机 DSH 对应发布提交为源码核查锚点。上述版本用于复查机制；部署锁定、样本、时限和容差属于后续决策。
