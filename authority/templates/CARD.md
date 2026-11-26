# CARD-NNN：<一句话意图>

| 字段 | 内容 |
|---|---|
| 类型 | D / C / R |
| 依据 | <DEC-xxx 或问题编号；没有就写"例行"> |
| base | <manifest.base，执行前 HEAD 必须等于它> |
| manifest sha256 | <pack.py 打印的值> |
| 预计用时 | <分钟> |

## 1. 为什么

<两三句：要解决什么，和上一卡的关系。>

## 2. 改什么

文件清单与校验值见 `scratch/card-NNN/manifest.json`（由 `tools/pack.py` 生成）。要点：

- <路径>：<改了什么>
- 登记簿：第 2 节加本卡一行；<其他登记改动>

不改：<列出容易误碰的目录，例：data/、results/rv/ 已有文件>

## 3. 动作（每步单独执行，退出码非 0 即停并写阻断回执）

```
python tools/card.py start NNN
python tools/card.py run NNN A0 -- python tools/check.py        # 预期见第 4 节
python tools/card.py apply NNN
python tools/card.py run NNN A1 -- <测试或运行命令>
python tools/card.py commit NNN -m "CARD-NNN: <意图>"            # R 卡：--part files，跑完实验再 --part outputs
python tools/card.py run NNN A9 -- python tools/check.py        # 须退出码 0
python tools/card.py receipt NNN                                 # 填偏差、新发现
python tools/card.py receipt NNN --final
```

不推送；不安装；不联网；不运行上面以外的写操作（只读检查可以做，写进"偏差"）。

## 4. 预期

| 步骤 | 预期 | 不符时 |
|---|---|---|
| A0 | 只有 CODE 为 DRIFT（原因只有未跟踪的本卡与卡包外的 scratch 已忽略）；退出码 1 属预期 | 停 |
| A1 | <例：测试 12 个全部通过；或 payload_sha256 = …> | 停 |
| A9 | 退出码 0；<例：RES 为"3 个结果文件；登记的 2 个 payload 一致"> | 停 |

## 5. 额外的暂停条件

<本卡特有的，例："训练 loss 在第 1 个 epoch 后为 NaN"；没有就写"无"。>
