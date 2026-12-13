# RolloutTrace 本地单题测量

本适配只接受 007-E 的锁定计划。原 agent 和双供应商账本保留拒绝行为。禁止用它替代公开提交或产品入口。

- 以锁定上游的 Linux Python 3.14、Harbor 0.24.0、uv 0.13.5 执行。无密测试用 python -B -I <适配目录>/test_internal.py 和 test_offline.py。另由 Node 24.21.0 执行 test_bridge.mjs。所有真实位置只由本轮专用监管端分发。
- trial 以 Harbor 实际 UUID 和 Docker 项目名绑定单次位置，先全局串行加锁再独占写入。setup 核验原镜像、时钟、挂载、无设备请求和依赖归档。代理只收到说明和场景时间，测试与判据由 Harbor 在代理退出后上传。空白 setup 仅验证守卫、两个 MCP 读操作和确定性评分夹具。夹具使用模拟答复，绝不算作真实裁判。
- 无密探测与实跑采用相同工作路径、工具模式和依赖，单独创建空白会话。key_writer 只在核对唯一读取进程、文件和权限后经 FIFO 注入，模型入口只允许固定官方请求。meter 在发送前向 Linux 监管端逐笔申请。单次保守预留为 1048576 × 2 + 8192 × 8 微元。失败锁住余款，成功用完整的会话计量核销并保留高峰上界。关闭 DSH 自动重试，历史未结算占用 8290304 微元。
- grade_bridge 在原版检查与事实完成后只替换语义评估调用。输入取原始系统指令和 build_request 结果。Astra 仅接收当前盲评材料，走本机已有 ChatGPT CLI，保留结构化评语和必要元数据。临时目录无项目，禁止工具和恢复。缺失、重复、无依据的引用和不可识别事件均拒绝。三个位置可判之前不输出整题通过结论。
- 不在其他主机或不同路径重新领号。复核时只读对账 binding、control、ledger、trajectory、truth、grading_details 和 result。留意 agent 与 verifier 的独立计时及 Docker 未证明的磁盘硬上限。
