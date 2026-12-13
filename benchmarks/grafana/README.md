# Grafana 1.1 本地适配器

适用上游提交 `b66d8cfbbe309d2e03e9a301baea056d9718b71b`，使用 Python 3.14、uv 0.13.5、Harbor 0.24.0。容器内单独核验 Node 24.21.0 与 DSH 0.2.2-rc.3 的依赖树。模型请求固定 `deepseek/deepseek-flash`、`default`。禁止在共享 Docker 守护进程执行上游预检或作业。

## 离线复核

在独立上游副本根运行下列命令。先检查来源摘要并清空继承的模型、发布变量，关闭自动加载 .env，分离 HOME 和缓存。同步会重建任务目录。

```sh
uv sync --locked --python 3.14
uv run --frozen python -m scripts.sync_tasks --list-ids
uv run --frozen python -m scripts.sync_tasks
LITELLM_LOCAL_MODEL_COST_MAP=True .venv/bin/python -I -B "$ADAPTER/test_offline.py"
```

`ADAPTER` 为本目录绝对路径。Windows 使用 .venv/Scripts/python.exe。另将 RT_EMBEDDED_CLI 指向已核验的 DSH CLI 文件，RT_TOOL_SCHEMAS 指向只列 list_datasources 和 query_prometheus 的合成模式文件，执行 `node "$ADAPTER/test_bridge.mjs"`。此项仅使用解释器，无须凭据。

## 运行边界

上游主机仅将本目录加入受控导入路径，代理入口为 `rt_grafana.agent:RolloutTraceAgent`。上游三批参数按固定计划，预演只计算尝试数。禁止更换默认示例代理、修改题面或裁判、给任务挂设备。容器端仅上传核验的运行时和四个模块。场景时钟由作业提供。进程在一次性目录执行，模型仅能通过 run_code 调用当次 tools/list 与允许集的交集。默认无写权限。单次写入还须有宿主独立审核的精确请求、题面摘要、当前项目、组织、目标及读取前状态摘要。读回不符按失败处理。

宿主须先独立核实金额硬限、两家专用额度、镜像和权限。RT_BENCH_GATE 指向本卡唯一的宿主登记根（权限 0700），不得每次新建。ledger.initialize 独占写入一次授权，金额统一用同一币种的百万分之一，已用和未结算含独立产品案。ledger.transaction 的每一笔预留均覆盖整次代理和裁判的最大重试成本，未结算、重启或重复一律阻断。宿主按 trial UUID 独立生成 bindings 条目，包含题目、作业、序号、环境证明、场景时间和两项预留。不得将登记根上传。裁判密钥只交官方验证器。

真实运行依赖外部可信监管进程在预留及无密守卫通过后向任务私有 FIFO 一次注入 DeepSeek 凭据，并以原始 trial、判分和费用对账后关闭预留。该进程及两家硬配额尚未完成现场验证。缺少条件时禁止计费。不能将密钥写入环境配置、命令、卷、轨迹或日志。不得以人工填入成功状态跳过核验。

评测现场应先封存再对账。evaluation.summary 只接受经过身份、原始结果、轨迹、判分和费用复核的记录。美元费用字段使用微美元，其他币种未经换算须留空。缺任何可判结果时保留分母并隐藏该阶段总分。离线合成回归与预演均不提供榜题成绩。
