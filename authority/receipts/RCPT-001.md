# RCPT-001（CARD-001）

- 开始 2026-12-04 01:15:32 +0800；回执草稿 2026-12-04 01:16:28 +0800
- 起始 HEAD edc1b6eb23fe267744a7ab2fa3de43ac3d25b935
- 卡 sha256 8864dc344a312b901e02faf20da1ecc693cd42b656390d89968e4fe31a21c11a
- 提交 de3da860993f3fdde7260b6d360907dbaa89cca0（2026-12-04 01:16:00 +0800）
- 状态：完成

## 偏差

卡面步骤和顺序无偏差。Python 使用正式仓已有的 `.venv\Scripts\python.exe`。补充核验解包前的清单与文件 SHA-256、标签中的五份文件、基线父提交，以及登记簿的 CARD-000 原行和评分协议摘要。

## 新发现

登记簿沿用了两处历史表述。DEC-004 的状态仍写「验收待登记」，第 7 节「仓库来处」仍写「v3 当前卡为 CARD-000」。同一登记簿第 2 节保留 CARD-000 的实际验收日期与「已验收」状态，DEC-007 指向验收提交，快照 LAST_CARD 指向 CARD-001。两处旧表述均存在于本卡基线，本次按清单入库并在回执指出。

## A2 手算与实际案号

- 按时正确首报为 **3/7**，分子是 S1、S2、S3，分母是 S1 至 S7 全部七个计划案。
- 错误操作建议为 **1/3**，分子是 S4，发布真值无关的分母是 S2、S4、S7。
- S2 恰在 120 秒送达，按「小于或等于 120 秒」计入成功。S5 在 80 秒送达，但归因所需依据只在复盘可见；首报应答「缺证」，故得 0。S7 未送达，留在两个分母，两个分子均不计。
- S3 正确说明可核实的证据缺项，计入成功。S6 在 121 秒送达，留在计划案分母。

## G0 检查及待确认口径

A9 退出码为 0，阶段 G0。ENV、DATA、CODE、AUTH 是 OK，RES、TRACE、REPORT 是 SKIP，WARN 和 DRIFT 都是 0。CARD-000 实际验收行按起始提交原样保留，登记簿给出了新评分协议的路径和 SHA-256。

负责人尚待确认开发与盲测切分、事故或批次数、样本组成和主负载，以及正式截止、质量权重、双故障和缺证判法。最小有用改善、误操作与简单案等待容差、费用和资源上限、失败及重跑规则、首版选择标准也待冻结。120 秒是本卡演算时限，95% 按时正确送达率是候选目标。正式 G0 评测口径仍待负责人确认。

## 原始输出

### 00_start

~~~~text
卡 CARD-001
开始 2026-12-04 01:15:32 +0800
HEAD edc1b6eb23fe267744a7ab2fa3de43ac3d25b935
卡 sha256 8864dc344a312b901e02faf20da1ecc693cd42b656390d89968e4fe31a21c11a
manifest sha256 8b66260c2842582f86ee6b4854a3b601a51fa96e6d9e4132eeb5b97b38a7a564
文件 5 个
~~~~

### 01_apply

~~~~text
写入 5 个文件（2026-12-04 01:15:40 +0800）
authority/AUTHORITY.md  12782f992719a5b2 → fa9cac2e6f8c5eb548ce228716063e41e9238c8f6c98b7d52b47bacb8b227d6f
authority/REGISTRY.md  19c997e1094883ba → 768c62d7a68b92ad162864b6f35b84c90574fba7db49f0e8aa3a77419338625c
authority/prompts/推理AI.md  b177b2affef6f051 → ae4ed2c78d491977fb614878be1857f7dd0a809a9b5027daef1c7ce4fd8a8e74
authority/protocols/G0-EVAL.md  （新文件） → 849e3d63cf46108cf987b55995d0dc0a208732e60306e27eb27bbb5e12c11411
authority/templates/CARD.md  8785922c0ef34add → 9dc4fcf5d53bcede005532f9cef5bc17eb27b4b875582726cf0cf3decf9c21d0
~~~~

### 90_commit_all

~~~~text
提交 de3da860993f3fdde7260b6d360907dbaa89cca0（2026-12-04 01:16:00 +0800）
标签 v3-card-001
路径 6 个：
authority/AUTHORITY.md
authority/REGISTRY.md
authority/cards/CARD-001.md
authority/prompts/推理AI.md
authority/protocols/G0-EVAL.md
authority/templates/CARD.md
~~~~

### A0

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-04 01:15:36 +0800  结束 2026-12-04 01:15:36 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-001.md
--- stderr ---
~~~~

### A1

~~~~text
$ git diff --check
开始 2026-12-04 01:15:44 +0800  结束 2026-12-04 01:15:44 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A2

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -c from pathlib import Path; r=[[v.strip() for v in t.strip('|').split('|')] for t in Path('authority/protocols/G0-EVAL.md').read_text(encoding='utf-8').splitlines() if t.startswith('| S')]; ok=[x[0] for x in r if x[5].isdigit() and int(x[5])<=120 and x[2]==x[3] and x[4]=='可核']; neg=[x for x in r if x[1]=='无关']; err=[x[0] for x in neg if x[6]=='是']; print(ok,len(r),err,len(neg)); assert (ok,len(r),err,len(neg))==(['S1','S2','S3'],7,['S4'],3)
开始 2026-12-04 01:15:52 +0800  结束 2026-12-04 01:15:52 +0800  退出码 0
--- stdout ---
['S1', 'S2', 'S3'] 7 ['S4'] 3
--- stderr ---
~~~~

### A9-evidence

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 01:16:23 +0800  结束 2026-12-04 01:16:24 +0800  退出码 0
--- stdout ---
v3-card-001 = de3da860993f3fdde7260b6d360907dbaa89cca0; parent = edc1b6eb23fe267744a7ab2fa3de43ac3d25b935
All five manifest blobs match their registered hashes and working copies.
| CARD-000 | D | v3 首卡：确认技术路线、证据边界与选型交付口径 | 2026-12-04 00:42 | 2026-12-04 00:44 | fa5e77f2aa44 | 2026-12-04 01:07 | 已验收 |
authority/protocols/G0-EVAL.md 849e3d63cf46108cf987b55995d0dc0a208732e60306e27eb27bbb5e12c11411
--- stderr ---
~~~~

### A9

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe tools/check.py
开始 2026-12-04 01:16:04 +0800  结束 2026-12-04 01:16:05 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-BOOTSTRAP-v0.1，0 个文件
[OK] CODE：干净，HEAD de3da86 是 v3-card-001 的后继
[OK] AUTH：AUTHORITY v3.2；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~
