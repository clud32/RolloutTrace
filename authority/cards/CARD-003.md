# CARD-003｜登记 BGL、Snowset，核对 OpenRCA 1.0 榜单

状态：已制备，待负责人宣告。负责人发卡，执行 AI 下载和取证，Codex 验收。

| 字段 | 内容 |
|---|---|
| 依据 | 主权威第 5 节、DEC-002、CARD-001 验收与负责人本次指令 |
| base | 9054ad012359fc4b895e415d98ea7dfb8e71c2f9 |
| manifest SHA-256 | bedc1e384ce9b6aad8081d54a0e3a249fd6c752c53a47656c80154b03c9ad567 |
| 入库标签 | `v3-card-003` |
| 正式库 | `D:/projects/rollouttrace` |
| 回执 | `authority/receipts/RCPT-003.md` |
| 顺序 | BGL 下载与校验 → Snowset 下载与校验 → OpenRCA 1.0 榜单核对 → 入库登记与回执 |

## 1. 目标和允许路径

取得两个完整公开数据包并登记身份。BGL 提供真实系统日志背景，Snowset 提供查询到达与重叠的参考。OpenRCA 只核对外部诊断成绩和评分方法。本卡止于数据准备与核对，不建模、不启动服务、不做压测、不接 DSH、不下载 OpenRCA 原始遥测、不推送仓库。

| 路径 | 用途 |
|---|---|
| `authority/cards/CARD-003.md`、`authority/REGISTRY.md`、`data/.gitignore` | 随卡包入库。登记簿先增加本卡行，数据核验完成后才更新 DATA 行。 |
| `data/raw/card-003/BGL.zip`、`data/raw/card-003/snowset-main.csv.gz` | D 盘本地原件。原件、同目录临时件由 `data/.gitignore` 排除。 |
| `scratch/card-003/` | 卡包、行数与字段检查脚本、下载和校验日志、榜单证据、临时样本。 |
| `data/MANIFEST.sha256`、`refs/CARD-003-data-and-openrca.md` | 两份正式输出。登记文件哈希、来源、读到的字段与榜单核对结果。 |
| `authority/receipts/RCPT-003.md` | 执行事实、步骤状态、偏差和证据位置。 |

## 2. 数据来源与镜像顺序

优先查国内托管处已有的**同一原版归档**。只核对下载地址、发布者、文件名、字节数、版本和校验依据。项目主页的国内镜像、2K 样本、重打包数据和转换成 Parquet 的第三方 BGL 均不是本卡的原件。制卡时未找到可确认同版的国内镜像；执行时如仍未找到，记下查过的候选及原因，直接使用下表的官方 HTTPS 来源。

| 数据 | 国内镜像如何采信 | 官方回退与制卡时预期 |
|---|---|---|
| BGL 完整 ZIP | 找到来源明确的同名归档才下载。以 Zenodo 官方字节数和 MD5 验证内容，镜像不通过则在回执留证并回退官方。 | [Loghub](https://github.com/logpai/loghub/tree/master/BGL) · [Zenodo 官方记录](https://zenodo.org/records/8196385) · [直链](https://zenodo.org/records/8196385/files/BGL.zip?download=1)。ZIP **57,489,019 字节**，官方 MD5 **4452953c470f2d95fcb32d5f6e733f7a**。原始日志 **4,747,963 行**，约 **708.76 MiB**。 |
| Snowset 主表 CSV.gz | 只使用作者明确指向的同版国内镜像，或能用作者公布的强校验值核对的同版镜像。镜像自报哈希和相同大小只作记录。 | [作者下载页](https://github.com/resource-disaggregation/snowset/blob/master/download.md) · [Cornell 官方直链](https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz) · [字段定义](https://github.com/resource-disaggregation/snowset/blob/master/schema.md)。制卡时官方 HTTPS HEAD 为 200，长度 **7,574,674,365 字节**（约 **7.05 GiB**），支持字节范围。作者资料未找到公开的同文件哈希。保留本地 SHA-256，用于以后复查。仅下载主表这一种格式，省去重复格式及衍生时序表。 |

原件只用于本机研究。记录 Loghub 的引用条件与 Snowset 作者提供的使用说明及许可页面。封包和入库报告只放来源、摘要及统计，不放日志正文、原件或外部标准答案。[Snowset 作者仓库](https://github.com/resource-disaggregation/snowset) · [该仓库许可](https://github.com/resource-disaggregation/snowset/blob/master/LICENSE)

## 3. 执行步骤和预期

### A0 核对并装入卡包

1. 等负责人明确宣告 `开始 CARD-003`。用 PowerShell 进正式库，使用 `.venv/Scripts/python.exe`。解包前核对 zip 中只有本卡路径，将内容放入正式库。检查 `git rev-parse HEAD`、`git status --short --untracked-files=all`、`git worktree list --porcelain`。预期 HEAD 等于本卡 base，解包后唯一普通未跟踪路径为本卡卡面，现有其他工作保留。
2. 执行下列治理命令，逐条检查退出码。apply 后用 `git check-ignore data/raw/card-003/BGL.zip data/raw/card-003/snowset-main.csv.gz` 核对两条均被忽略，再做 files 提交。预期提交仅涉及卡面、登记簿和数据目录忽略规则，标签指到该提交。

~~~powershell
$rtPy = '.\.venv\Scripts\python.exe'
& $rtPy tools/card.py start 003
& $rtPy tools/card.py run 003 A0-status -- git status --short --untracked-files=all
& $rtPy tools/card.py apply 003
& $rtPy tools/card.py run 003 A0-ignore -- git check-ignore data/raw/card-003/BGL.zip data/raw/card-003/snowset-main.csv.gz
& $rtPy tools/card.py run 003 A0-diff -- git diff --check
& $rtPy tools/card.py commit 003 --part files -m 'CARD-003: define data intake and benchmark check'
~~~

3. 记录 D 盘可用字节、两个官方包的预期体积、已存在的原件或临时件。下载开始前，按**尚需下载的字节数加至少 2 GiB**核对余量。当前空目录至少需要约 9.11 GiB。全程保留压缩原件，检查时流式读，不落整份解压副本。已有原件先核对再复用，禁止无凭据覆盖。不能满足余量时写阻断回执。

### A1 下载 BGL，检查完整日志

1. 先按第 2 节核对国内来源。记录实际尝试的 URL、最终跳转地址、HTTP 状态、开止时间及字节数。只下载到 `BGL.zip.part`。已有同源的临时文件，仅在来源与对象身份一致且服务端支持续传时续传。示例命令中 `$rtUrl` 和 `$rtPart` 取本步骤实际值。

~~~powershell
curl.exe --head --location --fail --connect-timeout 20 $rtUrl
curl.exe --location --fail --show-error --silent --connect-timeout 20 --speed-limit 1024 --speed-time 120 --output $rtPart --write-out 'HTTP=%{http_code} bytes=%{size_download} url=%{url_effective}\n' $rtUrl
Get-Item -LiteralPath $rtPart | Select-Object Length
Get-FileHash -LiteralPath $rtPart -Algorithm MD5
Get-FileHash -LiteralPath $rtPart -Algorithm SHA256
~~~

有可续传临时件时在第二条增加 `--continue-at -`，核查响应和续传后的总大小。没有可用的 HEAD 时，记录原因，继续按官方元数据与下载结果核验。HTTP 失败、大小不符或校验不符的对象单独记为候选失败；按本卡约定换到已核实的官方源。官方源也无法取得合格文件时停止该卡，保留临时件和错误证据。

2. 大小和 MD5 对上后，用 Python `zipfile` 列出成员并流式打开唯一的 `BGL.log` 成员。读到 EOF 以验证 CRC，按行计数；记录包内原始字节数、首尾行时间、可读记录里的实际最早和最晚时间，以及首列标签、事件时间、节点、级别、消息字段是否可读。原时间和解析规则一起留存，时区缺证记“原始时区待确认”。抽查记录只在本机，回执保留字段和计数。首列 `-` 是非告警，其他标签进入评测侧观察，不写进未来的模型输入。
3. 预期官方 MD5 一致、**4,747,963 行**、时间大致从 2005 年 6 月至 2006 年 1 月。全部相符后把临时件改名为 `BGL.zip`，记录 SHA-256。保留完整校验的命令、输出和退出码。完成本步再进入 A2。

### A2 下载 Snowset，核对完整压缩主表

1. 按相同镜像顺序下载 `snowset-main.csv.gz.part`。官方源支持 Range 时，可以对同一对象使用 `--continue-at -`。如果远端版本或长度变动、续传身份无法确认，保留旧临时件，核实后另开同目录临时件。不得把两次不同来源的片段拼接。记录实际源、HTTP 状态、最终地址、Content-Length、Last-Modified 和 ETag（有则记）。
2. 用现有 Python 3.11 的 `gzip.open(..., 'rt', encoding='utf-8', newline='')` 与 `csv.reader` 流式读取到 EOF，确认 gzip 完整，记录实际数据行数、列数、字段名和行宽异常数，表头单列时不算数据行。以实际表头和作者 schema 核对，不用行位置猜字段；若遇无表头，只有作者资料或同版代码明确给出列序时才据此映射，否则记录阻断。分开抽查开头和末尾各 100 条，记录 `queryId`、`warehouseId`、`createdTime`、`endTime`、`durationTotal`、`serverCount`，并检查非空记录的时间顺序。记录抽样范围、空值数和异常数，作者文档的 `\N` 按缺失处理。保留 UTC 原值，记录抽样所见时间范围，不把样本最早、最晚时间当作全量精确边界。
3. 预期下载 **7,574,674,365 字节**，gzip 读至 EOF 无错误，全量记录数接近作者所述的 **7,000 万**，核心字段及单位可核。作者给出的采集区间为 **2018-02-21 至 2018-03-07**。记录实际行数及与公开值的关系，出现显著差异先检查是不是拿了样本包、损坏包或衍生表。不要用近似公开值补写实际结果。验证后改名为 `snowset-main.csv.gz`，记录 SHA-256。保留检查脚本在 scratch 和原始输出，便于验收独立复算。

### A3 核对 OpenRCA 1.0 榜单

1. 两份数据都通过 A1、A2 后，再打开 [OpenRCA 官方站](https://microsoft.github.io/OpenRCA/)，明确选择 **OpenRCA 1.0**。记北京时间、页面 URL、版本、实际查看的框架、模型、正确率、榜单行日期，留带版本与表头的截图或可复查原始片段于 scratch。制卡时查到 1.0 榜 `RCA-Agent / Claude 3.5 Sonnet` **11.34%**（2025-01-23），`RCA-Agent / Claude 4.6 Opus` **36.42%**（2026-02-10）。页面变化按实记新旧证据。另对照 [ICLR 2025 论文表 2](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf)，注明 1.0 整套基准为 335 案例，并描述正确率是哪类题的结果。
2. 查阅[官方评分器](https://github.com/microsoft/OpenRCA/blob/2a481ae63cb045c3eadbeca9eddaa10ec1151979/main/evaluate.py)。写明严格正确按 `score == 1.0` 计数，分母是本次覆盖的有效题目总数，得分项随题目要求检查组件、原因或发生时刻。论文成绩和网站成绩记录各自来源。
3. 读取同提交的 [Market/cloudbed-1 归档](https://github.com/microsoft/OpenRCA/blob/2a481ae63cb045c3eadbeca9eddaa10ec1151979/rca/archive/agent-Market-cloudbed-1.csv)，在 scratch 留链接、文件 SHA-256，并用标准库 CSV 重新汇总已存 `score`。输出记录总数、零分数、部分得分数、满分数、缺失或非法分数与重复键检查，以及分子、分母和百分比。有效记录的三档计数之和应等于有效分母；有缺失、非法值或重复先解释，不作静默剔除。仅在一手出处明确时填写归档对应模型。归档汇总标作“电商子集历史归档，按已存分数重计”，不称为从原始遥测重跑或对整榜的复现。标准答案只留在审计目录。

### A4 写清单、交回执

1. 写 `refs/CARD-003-data-and-openrca.md`。逐份数据列采集用途、版本、来源选择、实际 URL、字节数、SHA-256（完整 64 位）、BGL 官方 MD5、Snowset 校验依据、完整性与时间/字段检查、原件路径、许可条件。再列榜单两行、335 案的范围及子集得分汇总。注明证据文件在 scratch 的位置。
2. 两份数据和榜单都完成后，更新 `data/MANIFEST.sha256`。恰好两条非注释记录，每行为“小写 SHA-256、两个空格、正式库相对路径”，分别指向 `data/raw/card-003/BGL.zip` 和 `data/raw/card-003/snowset-main.csv.gz`。以 `Get-FileHash -LiteralPath data/MANIFEST.sha256 -Algorithm SHA256` 得到清单身份，登记簿的快照仅更新 DATA 行为 `DATA-CARD-003-v1`、该身份值及“本机已核验 BGL 与 Snowset”。LOCK、STAGE、AUTH、历史卡行按原值保留。
3. 用 `git diff --check` 和 `git status --short --untracked-files=all` 核对只出现 A4 允许的三个路径。逐条运行下列命令。回执写实际数据及对榜结果、源站选择、偏差、新发现与可复查文件路径。交给 Codex 验收。

~~~powershell
& $rtPy tools/card.py run 003 A4-diff -- git diff --check
& $rtPy tools/card.py commit 003 --part outputs -m 'CARD-003: record dataset identities and OpenRCA benchmark'
& $rtPy tools/card.py run 003 A9-check -- $rtPy tools/check.py
& $rtPy tools/card.py receipt 003
# 填妥回执正文后
& $rtPy tools/card.py receipt 003 --final
~~~

4. 预期 A9 退出 0，G0 保持原登记，ENV、DATA、CODE、AUTH 为 OK，DATA 为 `DATA-CARD-003-v1` 且识别 2 个文件，RES、TRACE、REPORT 按现行状态为 SKIP。正式回执入库后工作树干净，登记簿本卡为“待验收”。Codex 审查通过后办理 accept。

## 4. 失败和续跑

base、工作区、容量、官方文件身份、完整性或榜单证据不符时，停在该步并记录首次失败、实际值、可保留原件、剩余任务。已完成 files 提交时，按治理工具出回执并在正文写“阻断于 A×”；工具把登记行标为待验收时，以回执正文的阻断状态为准。files 提交之前的阻断保留在 scratch 并交负责人，不强行入库。已通过核验的原件可保留复用。全部条件满足前不把 DATA 标为完成，不运行后续阶段。
