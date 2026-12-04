# CARD-005 执行取证

## A0 发卡与基线

负责人于北京时间 2026-12-05 05:53:38.539 发出「开始卡5」。消息角色为 `user`，会话 `01a23cc7-f9e7-7492-982c-abe775ef6b80`，消息 `msg_01a2430c-70eb-7150-b0e5-67e6b9ae3618`，原生会话第 2220 行。[授权留档](../scratch/card-005/authorization.md)

基线 `d93c5abba4f2fb6d1a41df89552dfdd8380fca23` 的 CARD-004 已验收。卡包清单 SHA-256 `f2a03bc4f56a59a09adbc61b443df377e0db086e028a0ac952a2f352e3068654`。标签 `v3-card-005` 指向 `2c16497461bc868f88be90fcc8c88d54035693ca`，提交范围为卡面和登记簿新增本卡行。[A0 摘要](../scratch/card-005/A0-facts.json)

`RT3A-01` 与卡四使用同一 3A 清单、告警 `RT3A-01-A01`、五份可见文件和快照 `caf77e1dd21c460cd53aca4824fe7d84441c07d8cc3e584147a45a08a3240573`。现场运行使用内嵌 Node `24.21.0`、DSH `0.2.2-rc.3`、`deepseek-official/deepseek-flash` 和独立 headless profile。无模型隔离预检验证官方 PTC 执行器仅呈现 `run_code`，受限解释器只开放三项绑定查询。一条正例和十条拒绝用例通过。[隔离预检](../scratch/card-005/preflight/summary.json)

卡四启动驱动在收到 `final` 后继续等待 stdout、stderr EOF，其 stdin 直到 `finally` 才关闭。卡四该 worker 超时且原任务没有交付回执。卡五回归用需要读取到 stdin EOF 才退出的子进程复现这一等待条件。正式驱动分别记录已验证 final、进程退出、报告写入和交付。[卡四回执](../authority/receipts/RCPT-004.md) [传输回归](../scratch/card-005/transport-before/summary.json)

## A1 至 A3 单案结果

`make-alert`、`enqueue`、`work`、`status` 四个正式命令均退出 0。唯一调查为 `investigation-2ab1a87ceb5e4e708e2597f5905c1f32`，尝试为 `attempt-512298b54d2c49eca237917aa462486a`，DSH 会话为 `session-778090f2-a735-4a06-88f7-ae6e96b792a5`。同一任务从接警到 `delivered` 保持同一尝试，子进程退出码为 0。[正式命令记录](../scratch/card-005/log/A3-live-cli.txt) [SQLite 复核与原生会话索引](../scratch/card-005/live-proof.json)

原生会话与宿主日志逐一对应 2 次已完成的 `run_code` 和 3 次成功只读子调用。两次制品聚合和一次服务日志查询均来自绑定快照。缓存扫描 257 行、79,618 字节，返回 4 行、1,684 字节。模型判定与发布有关。证据 `E0010` 和 `E0011` 对照同一端点的 TLS 失败和成功，`E0050` 和 `E0051` 分别记录新制品 29/118、旧制品 1/124 的错误数与请求数。报告保留缺少构建或配置记录的缺项，并给出人工回滚建议。[中文报告](../scratch/card-005/r/worker/delivery/investigation-2ab1a87ceb5e4e708e2597f5905c1f32.report.json) [交付回执](../scratch/card-005/r/worker/delivery/investigation-2ab1a87ceb5e4e708e2597f5905c1f32.receipt.json)

| 量与口径 | CARD-004 同案记录 | CARD-005 单次真跑 |
|---|---:|---:|
| 接收至自动交付，本机运行 UTC 配对 | 无，原 worker 超时 | 7,469.562 ms |
| Worker 至首组候选证据，宿主单调时钟 | 3,266 ms | 3,172 ms |
| DSH 单轮，原生会话事件 | 5,906 ms | 5,278 ms |
| 已验证 final 至送达，宿主单调时钟 | 无，原任务未交付 | 78 ms |
| 关闭输入及等待子进程退出，宿主单调时钟 | 未单独计量，整轮宿主期限 145 s | 16 ms，正常退出 |
| 固定模板渲染，宿主单调时钟 | 无该模板 | 0 ms 刻度差，约 15.625 ms 时钟分辨率 |
| 原始最终答案 UTF-8 字节 | 2,014 | 154 |
| 中文展示及完整报告文件字节 | 无该模板 | 1,005 / 2,462 |
| 每轮观察到的模型请求 | 3 | 3 |
| 非缓存输入 / 缓存读取 / 缓存写入 token | 3,195 / 5,888 / 0 | 1,735 / 5,888 / 0 |
| 本轮输出 token / 末次请求输出 token | 1,315 / 542 | 1,101 / 410 |
| 提供器总 token | 10,398 | 8,724 |
| 渲染新增模型调用 | 无该模板 | 0 |

渲染的 0 ms 表示两次读钟落在同一刻度。输出 token 使用 DSH 提供器计量，最终答案字节数由原生文本实际编码。卡四历史单案与卡五数值用于解释流程和本次用量，优化幅度仍需同口径复测。[逐请求计量及复算证据](../scratch/card-005/live-proof.json)

## A4 文件与证据身份

- 报告 SHA-256 `87453c83cb83c5dd6a3f6ab15cd1b595a86b8bd5f277241ffc3d10ee1770663f`，与回执记录一致。交付回执 SHA-256 `cedc2a29e72b58ee23290ae709e219c04ced637d6bd4dc524c4eff3d96cd77f7`。
- 原生会话 SHA-256 `bb40eb93b81665764a4d6e2f0addbbb2eb9a2ba67a920669311a1fe89896795d`，原生路径见现场索引。宿主事件 SHA-256 `42377308dfe4e4c0afa5e50bbe9cc4b19f00f9688ebf0979fcda7296b239712f`。最终文本 SHA-256 `864b08aff11582dcbef279b5a8169defc5644e1b27d66eddd89f68ee063ad368`。[宿主事件](../scratch/card-005/r/worker/runtime/attempt-512298b54d2c49eca237917aa462486a/events.ndjson) [现场索引](../scratch/card-005/live-proof.json)
- 真跑前登记了 13 个 backend 文件的原始字节 SHA-256。后端部分生成文件带 Windows CRLF 行尾及 EOF 空行；原样保留此次实跑文件，差异检查通过单条命令容许这两种行尾形式。[源码摘要](../scratch/card-005/live-source-sha256.json)
- 现有 15 项离线行为、11 项传输回归、三种中文归因展示、未知类别回退及 CLI 重复投递均已验证。离线用例使用测试替身。[离线摘要](../scratch/card-005/offline-before/summary.json) [传输摘要](../scratch/card-005/transport-before/summary.json)
