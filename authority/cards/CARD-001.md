# CARD-001｜定下告警首报的评分办法

| 字段 | 内容 |
|---|---|
| 依据 | DEC-005、DEC-006、DEC-007、ISSUE-002、CARD-000 回执及负责人的制卡决定 |
| base | edc1b6eb23fe267744a7ab2fa3de43ac3d25b935 |
| manifest sha256 | 8b66260c2842582f86ee6b4854a3b601a51fa96e6d9e4132eeb5b97b38a7a564 |
| 对应产物 | `authority/protocols/G0-EVAL.md` |
| 入库标签 | `v3-card-001` |

## 1. 为什么做

000 确定了竞品目标。001 让两个人拿到同一批调查记录时，能独立数出相同的合格首报，并说明一次错误回滚建议算在哪个分母里。评分协议供负责人确认盲测口径。

## 2. 改什么

评分协议含七行手算样例、三路对照及待定参数。卡包同时更新 `authority/AUTHORITY.md`、`authority/templates/CARD.md`、`authority/prompts/推理AI.md` 及 `authority/REGISTRY.md`，明确连续编号、Codex 制卡与验收、执行 AI 执行与交回执。回执路径为 `authority/receipts/RCPT-001.md`。本卡交付文档。

## 3. 怎么做

在正式库根目录、已激活的项目 Python 环境中逐条执行。卡包清单列出允许写入的文档及校验值。

~~~text
python tools/card.py start 001
python tools/card.py run 001 A0 -- git status --short --untracked-files=all
python tools/card.py apply 001
python tools/card.py run 001 A1 -- git diff --check
python tools/card.py run 001 A2 -- python -c "from pathlib import Path; r=[[v.strip() for v in t.strip('|').split('|')] for t in Path('authority/protocols/G0-EVAL.md').read_text(encoding='utf-8').splitlines() if t.startswith('| S')]; ok=[x[0] for x in r if x[5].isdigit() and int(x[5])<=120 and x[2]==x[3] and x[4]=='可核']; neg=[x for x in r if x[1]=='无关']; err=[x[0] for x in neg if x[6]=='是']; print(ok,len(r),err,len(neg)); assert (ok,len(r),err,len(neg))==(['S1','S2','S3'],7,['S4'],3)"
python tools/card.py commit 001 --part all -m "CARD-001: define first-report scoring protocol"
python tools/card.py run 001 A9 -- python tools/check.py
python tools/card.py receipt 001
~~~

回执写入 A2 的实际案号和分母、偏差及新发现，填完运行 `python tools/card.py receipt 001 --final`，由我（Codex）按第 4 节核验并办理验收。

## 4. 怎样验收

| 步骤 | 卡面预期 |
|---|---|
| start、A0 | base 与正式 HEAD 一致；只出现本卡未跟踪卡面，scratch 按仓库现有规则处理。 |
| apply、A1 | 五份清单文档逐一校验，差异格式检查返回 0。 |
| A2 | 成功案 S1、S2、S3，错误操作案 S4，两个分母分别为 7、3。另按样例手算，解释 S2 恰好截止、S5 借用了复盘、S7 未送达的处理。 |
| A9 | G0，ENV、DATA、CODE、AUTH 均为 OK，RES、TRACE、REPORT 为 SKIP。登记簿保有 000 的真实状态，001 的证据指向新协议。 |

## 5. 不符时怎样交接

校验或复算不符时，回执保留失败步骤、实际案号、分母与输出。若样例有歧义，注明哪一行哪一列产生了两种解读。正式样本、预算、容差或负责人决定缺失时，在回执里列出对应项，G0 保持待确认。
