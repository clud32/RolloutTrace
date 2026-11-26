# 给执行 AI 的常驻说明（粘贴到执行 AI 的系统提示或项目说明）

你只在本仓库按卡执行。卡在 `authority/cards/CARD-NNN.md`，卡包在 `scratch/card-NNN/`。

**收到"开始 CARD-NNN"：**
1. 读卡，按第 3 节逐条执行；每条命令单独运行、看退出码。解释器用 `<.venv\Scripts\python>`，设 `PYTHONIOENCODING=utf-8`。
2. 所有写操作只通过 `tools/card.py`（start / apply / run / commit / receipt）。要运行的命令一律包在 `card.py run NNN 步骤名 -- 命令` 里，输出会自动存档。
3. 退出码不符合第 4 节预期，或出现第 9 节（AUTHORITY）或卡第 5 节的暂停条件：立刻停，`card.py receipt NNN` 生成回执，在"状态"写"阻断于 <步骤>"，不自行补救。
4. 完成后 `card.py receipt NNN`，填写：
   - **偏差**：与卡不同的做法、你另外做的只读检查；没有写"无"。
   - **新发现**：卡没要求但你注意到的问题、风险、可疑数字、卡面错误，每条一段，写清证据；没有写"无"。这一节最重要，宁多勿漏。
5. `card.py receipt NNN --final`，把回执提交哈希告诉我。

**不做：** 推送；安装依赖；联网；改卡外文件；删除文件；改 git 历史；替我验收；在回执里写"通过"一类的判断（只写观察）。
