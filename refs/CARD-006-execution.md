# CARD-006 执行取证

## 授权、基线与资源

负责人于北京时间 2026-12-05 06:52:13.646 发出「/D:/projects/rollouttrace/authority/cards/CARD-006.md做这个」。原消息角色 `user`，会话 `01a23cc7-f9e7-7492-982c-abe775ef6b80`，消息 `msg_01a24342-13ce-7751-9eae-211e5c11d3ed`，原生会话第 2480 行。基线 `fc896126ea9360ce2554e63a36523dacce6d37c3`，CARD-005 已验收。清单 SHA-256 `51054e4c01fbd8d109c78951a440997ba81ec9267dd2de5ca4f8d77da64dffca`，标签 `v3-card-006` 指向 `0fb20f7aa05c3c9da7ec6b26cfd549d71a2ab79e`。[授权](../scratch/card-006/authorization.md) [A0 事实](../scratch/card-006/A0-facts.json)

Windows 11 26200、i7-12800HX、16 核 24 线程、15.74 GiB 总内存、Python 3.11.9。A0 于北京时间 06:53:52 和 06:53:54 采样，可用内存分别为 3,311,214,592 和 3,308,920,832 字节，D 盘两次均有 178,623,467,520 字节可用。正式健康案另在启动前做两次采样并通过。已核查 Desktop 内嵌 Node 24.21.0、DSH 0.2.2-rc.3、`deepseek-official/deepseek-flash`。无模型预检验证 `run_code` 及三项宿主能力。[开工资源](../scratch/card-006/A0-resources.json) [实际启动采样](../scratch/card-006/h/prestart-resources.json) [隔离预检](../scratch/card-006/dsh-preflight/summary.json)

## 正式现场的已验证范围

健康案 `RTLIVE-006-H` 在本机回环地址运行。基线 PID 40424、端口 52135，候选 PID 13696、端口 50964，两个端口均已关闭，服务进程均退出 0。候选制品 `sha256:79d3ee49e6accc538a86118b9f3ebc0386d6cd9a6ada82fdb7d73332d82b9cfe` 的启动记录绑定真实源码及配置摘要。每条已收到的 HTTP 响应都与实际服务请求 ID、原生字节位置和摘要相符。[原生服务日志](../scratch/card-006/h/RTLIVE-006-H/candidate-server.ndjson) [部分现场复核](../scratch/card-006/health-partial-proof.json)

| 正式健康案档位 | 计划 | 发出并进入服务 | 实际 HTTP 响应 | 原生请求日志行／字节 |
|---|---:|---:|---:|---:|
| 基线探针 | 5 | 5 | 200 × 5 | 5 / 1,878 |
| 冒烟 | 5 | 5 | 200 × 5 | 5 / 1,870 |
| 预热 | 300 | 300 | 200 × 300 | 300 / 111,796 |
| 持续 | 6,000 | 4,782 | 200 × 4,782 | 4,782 / 1,796,422 |

健康案持续档使用实际首个计划时刻与原生服务关闭 UTC 重建观测长度，为 239.115 秒，约 19.999 次/秒。剩余 1,218 个计划槽未发。逐秒计数、原始到达时间及记录位置保存在现场复核文件。5,096 条采集记录覆盖两个进程文件的全部 1,913,437 个原生日志字节，含部署起停记录。[逐秒与资源复核](../scratch/card-006/health-partial-proof.json) [请求计划和响应](../scratch/card-006/h/RTLIVE-006-H/requests.ndjson)

采样 155 次，最低可用内存 1,591,431,168 字节，最高宿主已用 15,306,735,616 字节，最低 D 盘可用 177,400,741,888 字节。宿主 CPU 忙占比采样峰值 31.55%，仅代表两秒相邻采样差；驱动和候选服务的采样峰值工作集为 36,061,184 和 24,780,800 字节。记录到的本卡目录峰值 8,434,202 字节。现场正式回归案、两案实际自动调查、模型用量及告警到回执耗时均待补证。[逐次资源采样](../scratch/card-006/h/RTLIVE-006-H/resources.ndjson)

## 首个中断与修复验证

健康持续档期间执行了无模型 DSH 预检。普通路径遍历在 Windows 上进入该预检创建的超长会话子目录时复现 `FileNotFoundError / WinError 3`。最后一条资源采样约在原生服务停止前两秒，资源采样未触及内存、磁盘和产物阈值。原监控提前停止新请求。收尾统计随后因将原生 `handler_ns` 读作 `latency_ms` 退出 1，覆盖了现场停止原因。按原生记录重建的计数和源码保持单独留档。[原始失败输出](../scratch/card-006/log/A1-live-health.txt) [原始驱动](../scratch/card-006/h/capture_driver_as_launched.py)

已修复 Windows 扩展路径计量、原生延时字段和收尾前停止原因持久化。修复后可读取复现中的超长目录，新增回归使用超过 MAX_PATH 的路径。真实健康结果继续按部分标记。补测需要负责人同意后重新取两次资源样本，先完成无模型预检，再串行执行完整工况和正式调查。[目录边界回归](../scratch/card-006/log/A2-catalog-isolation.txt)

## 接入和离线验证

正式入口可由宿主批准目录、清单摘要和来源，保留历史 3A 默认入口。缩档开发验证两种工况各实际收到 60 个持续档请求，健康返回 200、回归返回 503。已从缩档回归案构造可核验的冻结目录，验证不受信根、错误来源、目录穿越、哈希变更、额外文件、跨案与晚到证据的边界。旧入口的 15 项离线行为和 11 项传输回归通过。缩档调用与离线替身计量归档为开发验证。[缩档捕获](../scratch/card-006/capture-dev6/capture-summary.json) [冻结快照样例](../scratch/card-006/catalog-offline-final/converted/conversion.json) [旧链路回归](../scratch/card-006/legacy-before/summary.json) [传输回归](../scratch/card-006/transport-before/summary.json)
