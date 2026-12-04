# CARD-004 执行取证索引

## 发卡与入库

| 项目 | 实查 |
|---|---|
| CARD-004 原始宣告 | 负责人于 2026-12-05 04:55:27.247（+08:00）发送「执行卡四，做完写回执」，早于 05:00:08 的正式 start。 |
| CARD-003-A 原始宣告 | **原始宣告已核实**。负责人于 2026-12-05 04:23:23.962（+08:00）发出卡面路径和“执行”，早于 04:25:27 的 A0。3A 开发回放数据已通过验收。 |
| 定位 | 原执行会话为 `01a23cc7-f9e7-7492-982c-abe775ef6b80`。原话、消息 ID、时间、源行号和查找范围见本机 `scratch/card-004/A0-declaration-check.md`。 |
| 基线和包 | 起始 HEAD `3ee1025523863b7cc88412cbbff4f5a5d37a046f`，清单 SHA-256 `c248666bdbd7e5156e0430255026a169dc896d789b44818b00f42b920f832cab`。标签 `v3-card-004` 指向卡面与治理载荷提交 `6b0b8c7b27422cb2afaf68127b2259136ef16cfe`。3A 三份制卡文档与 Agent 清单下 40 文件逐一复核。 |

## 串行后端离线检查

正式 `backend/check_offline.py` 在已验收的 3A 调查数据上检查 15 项行为，退出码 0。正例用明确标记的测试替身，生成一个持久任务、一份报告和一份本地送达回执。原样重投复用既有调查 ID，同键异内容登记冲突。重启后能查询已完成状态，回执写入中断后也可接续已保存的报告。

缺证案生成证据不足报告。超窗、跨案、非法证据引用、预算耗尽和实际读超时均留下结果，含已消耗查询和失败回执。晚到测试探针在物理挂载前被拒，已验收的 Agent 数据仅使用单案可见文件。正例替身触发外层程序 1 次、子调用 3 次、真实本地查询 3 次。由原始事件复算同进程单调耗时、缓存扫描 4 行和返回 3 行。模型 token、费用、Loki 扫描量和进程内存因本轮缺乏实测来源记为 `null`。

离线证据见 `scratch/card-004/runs/formal-before-commit/summary.json` 及同目录各场景，命令日志见 `scratch/card-004/log/A3-offline.txt`。对照 [后端复跑说明](../backend/README.md)。

## 真实 DSH＋PTC 待联调

产品入口显式绑定 DSH＋PTC。实查 Python 3.11.9、Node 24.19.0、DSH 桌面内置包 0.2.2-rc.3。PATH 上的 `dsh.cmd --version` 因目标 CLI 文件缺失而退出 1。桌面配置可见模型名为 `deepseek-flash`。本案可启动的独立 DSH SDK、项目授权模型和单案隔离启动配置待落实。产品运行返回 `dsh_profile_unavailable`，会话、外层程序及读调用均为 0。基于实查 SDK 接口实现的桥接代码已做 Node 语法检查。

环境明细见 `scratch/card-004/A0-environment.json`。真实启动配置契约和隔离要求见 [后端说明](../backend/README.md) 与 [版本锁](../backend/runtime-lock.json)。

## 正式源文件身份

| 文件 | SHA-256 |
|---|---|
| `backend/check_offline.py` | `03e67d5d284e7cd0181845dda5e991eac9c5fe135f55d28b147424c60899b1c0` |
| `backend/cli.py` | `fc0c75a7b99bedd58a3d5bacdecc23d13d6c58c7ec702456ac866556b2a03702` |
| `backend/dsh.py` | `656a783c16d1af59b230d189b2a5b86d37b99a61ce1d6eed51b69e0c4fb66265` |
| `backend/dsh_bridge.mjs` | `a0d908066ad904b9d6c4cde092af64c5ddb1783cdecc3d47ceef320c65140e63` |
| `backend/engine.py` | `3eec5911df949a3d397b3dcb14bea2585b1789f71223909253c9ac64aefcaf2b` |
| `backend/queries.py` | `5df84ca746e2b0342d95e7c7703ca8c8bf05ce6d60e8be7593797f07ecfa9d0b` |
| `backend/README.md` | `e2748667e7e97a75070c8742ae2cc94380982de14b9e18a93cd0309163b88347` |
| `backend/replay.py` | `3a164624b92f0d522193fe77ee42d1f9a4a1fd7bf22ce23078465f25e01d2613` |
| `backend/runtime-lock.json` | `0303a7d125872a0ea47adb7215bdc4a6b64a861598491a90dc6fe83f115cc03e` |
| `backend/store.py` | `b0db430ffe59c3da17862fe6bb5d2608e5b17ee2e09ee8755eff07c8b685b51f` |
