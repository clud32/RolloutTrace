# CARD-010｜GPU MODE 直方图首次实机对照与 B200 评分取证

| 字段 | 内容 |
|---|---|
| 依据 | 主权威 v3.4 §5.5、DEC-009、专题 06、已验收 CARD-008。DEC-009 只覆盖离线准备。执行范围取决于本卡发卡宣告。 |
| base | `f314c29c3771f09b699ff2895e4674ed0e48376c` |
| manifest sha256 | `1c09b75e630c52821a844b6b0e894ef67b00c98cc89325c9c771530af5788310` |
| 分工 | 负责人确认范围，执行 AI 2 运行并交回执，审计 AI 独立验收。卡包存在不代表已授权。 |

## 1. 为什么做

用同一份分块直方图实现回答两个问题。在 5090 上，哪些输入下分块统计比直接累加快，快多少？在 GPU MODE 的 PMPP v3 练习榜 histogram_v3、B200 组，平台接受的首次耗时是多少，能否核对当时名次？首轮保留较慢组、失败及未测项，不预设必须跑赢。此题只测内核，不据此推断日志调查耗时、训练集群或产品吞吐。

## 2. 改什么

清单只更新 authority/REGISTRY.md 的卡片位置与第 2 节，增加 benchmarks/gpumode/round1.json 冻结输入、计时和次数。工具另行登记本卡及回执。禁止改候选、题面、主权威、既有结果和其他卡状态。禁止推送、替换题目、改投其他设备、申请新实例、安装环境、结束其他任务、调用付费备用资源。

本卡先取证。现场原件仅放在被忽略的 scratch/card-010/runs/ 下。可核实的外部回执与内部正式结果分开。未按主权威由 tools/rv.py 生成并登记 RV、指标和结论前，禁止把现场观察写成项目正式结论。

## 3. 怎么做

### 3.1 发卡后才初始化一次

确认本轮获准的阶段、实例、计费边界、是否允许发送源码及公开打榜。仅授权实机就止于 3.3。未授权的后续阶段留待续跑。宣告时间和范围仅存本地，不复制私聊、地址或口令到仓库。不得沿用旧卡的授权、费用或登录信息。

在正式仓库根用 PowerShell。下面每条命令独立执行，非零或与预期不符即停。先核对 HEAD 等于 base、工作树干净、没有 card-010 标签、既有运行目录或回执。逐项复核 manifest 及其 files 哈希，核对下述候选和最小包。正式卡不存在时将待发文件原样复制一次，已有则只核对字节一致，唯一允许的初始改动是未跟踪的正式卡。续跑按第 5 节。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$py='.\.venv\Scripts\python.exe'
$pkg='.\scratch\card-010'
$old='.\scratch\card-008'
$src='.\benchmarks\gpumode\submission.py'
$cli="$old\cli\popcorn-cli.exe"
git status --porcelain=v1
git rev-parse HEAD
git tag --list card-010
Get-FileHash -Algorithm SHA256 -LiteralPath "$pkg\manifest.json",$src,"$old\ready\histogram-5090.tar.gz"
$m=Get-Content -Raw -Encoding UTF8 "$pkg\manifest.json" | ConvertFrom-Json
foreach($p in $m.files.psobject.Properties){if((Get-FileHash -LiteralPath (Join-Path "$pkg\files" $p.Name)).Hash -ne $p.Value){throw $p.Name}}
$dst='authority\cards\CARD-010.md'
if(!(Test-Path -LiteralPath $dst)){[IO.File]::Copy((Resolve-Path "$pkg\CARD-010.md").Path,(Join-Path (Get-Location).Path $dst),$false)}
if((Get-FileHash -LiteralPath $dst).Hash -ne (Get-FileHash -LiteralPath "$pkg\CARD-010.md").Hash){throw 'card mismatch'}
& $py -B tools/card.py start 010
& $py -B tools/card.py apply 010
& $py -B tools/card.py run 010 02_offline -- $py -I -B benchmarks/gpumode/test_offline.py
& $py -B tools/card.py run 010 03_diff -- git diff --check
& $py -B tools/card.py commit 010 --part files -m "CARD-010: freeze histogram inputs and first-run protocol"
& $py -B tools/card.py run 010 04_g0 -- $py -B tools/check.py
git status --porcelain=v1
git rev-parse HEAD card-010
~~~

CPU 自测 6/6，两种实现各 22 个输入。提交限三个文件。检查 G0 无 WARN 或 DRIFT，HEAD 与标签相等，工作树干净。逐项核对 round1.json 的 source_sha256 与 card_008_local_files_sha256，前者相对 benchmarks/gpumode，后者相对 scratch/card-008。源文件还应与公开 v3-card-008 相同。建立唯一运行目录，并保存本机记录。以下变量在续跑时取原值。

~~~powershell
$run=Join-Path (Resolve-Path $pkg).Path ('runs\'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $run -ErrorAction Stop
Copy-Item -LiteralPath "$old\ready\first-score.template.json" -Destination "$run\first-score.json" -ErrorAction Stop
~~~

写入干净提交、上游快照、阶段授权范围、计时起点和实际费用依据，未知值为 null。每次尝试先登记时间、操作和序号，随后补退出码、状态、原始文件摘要。禁止在会自动收入回执的 log 中记录远程连接、账号登录或平台原始输出。

### 3.2 现有 5090 实例，仅一轮

仅连接负责人本轮指定且已开启的实例。先读设备型号、驱动、空闲显存、利用率、运行任务、内存限制和可用磁盘。连续三次采样，间隔五秒，记录时间。结合进程与任务状态判断是否有共享负载，单次利用率为零不足以证明独占。无法判断或有其他计算任务就暂停。只在授权目录中新建空的本轮子目录，不改全局环境。

~~~bash
nvidia-smi --query-gpu=index,name,driver_version,memory.total,memory.free,utilization.gpu --format=csv
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
free -h
df -h .
python -I -B -c "import torch,triton; print(torch.__version__,torch.version.cuda,triton.__version__,torch.cuda.get_device_name(0),torch.cuda.get_device_capability(0))"
~~~

检查可用的 cgroup 限制和当前占用。设备 0 须为 NVIDIA GeForce RTX 5090，计算能力 (12, 0)。只传 scratch/card-008/ready/histogram-5090.tar.gz，SHA-256 为 `8dd7454506cac16091b63dba6af21afad75c2d073943c822ae0b794be0fd7cb2`。核对摘要再解包，只允许 baseline.py、submission.py、check_cuda.py、SHA256SUMS 四个普通文件。解包后与冻结清单再比一次。

~~~bash
sha256sum histogram-5090.tar.gz
tar -tzf histogram-5090.tar.gz
tar -xzf histogram-5090.tar.gz
sha256sum -c SHA256SUMS
python -I -B check_cuda.py --run-5090 --device 0 --warmup 3 --repeats 10 > local-5090.jsonl 2> local-5090.err
~~~

立即保留真实退出码。成功或失败均核对远端与取回文件的 SHA-256，保存运行前后负载及费用依据。核验完成后通知负责人可关机，不自行关机，不为等榜占用实例。

### 3.3 先验算再决定是否继续

按 check_cuda.py 固定的 section、index、n、seed、contention 精确匹配每组，拒绝缺行、重行和非正或非有限计时。核对 7 个公开测试、6 个基准和 5 个边界组，均有 start、两个首次调用、verified，零 failed，末行 passed 且计数为 7、6、5。两份实现每次用相同数据，非默认流，复用输出缓冲，输入未变，与 CPU 逐个核对 256 桶。

每组每实现首调一次、预热三次、稳定计时十次。首调同步墙钟用毫秒另列，稳定段只取 CUDA 事件微秒，每实现 180 个值。用原始数组复算中位数，列出全部六组基准的规模、争用率、两项中位数、对照除以候选的倍数及 1 − 候选除以对照的改善率。特别列出 2,621,440 字节在 10%、40%、90% 三种设置下的数据，种子不同，不能单独归因于争用率。负改善照录。未获准继续时写 CHECKPOINT.md 后交接。

### 3.4 外部平台须在宣告覆盖范围内

先复核 [官方题面](https://github.com/gpu-mode/reference-kernels/blob/5b8c7e99bf1fb04d20f23cd30e6da324330c33df/problems/pmpp_v3/histogram_py/task.yml)、当前同组开放状态、规则、AI 辅助披露、源码可见性、费用和授权账号。只在本人 Windows 环境使用已核验的 [CLI v1.3.34](https://github.com/gpu-mode/popcorn-cli/releases/tag/v1.3.34)。需要注册时由负责人选择登录方式并亲自完成。禁止把令牌发送到云端、保存在卡包或复制进回执。

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath $cli,$src
& $cli --version
~~~

每次提交前复核干净 HEAD、授权及候选 SHA-256 `9c6d10d3f2c6537758f6204cacfa45614fc927eae3c3090e19d284be78e13cb6`。每个模式都会向外发送同一个 submission.py。各模式最多一次，逐条执行，严禁批量连跑、自动重投和 --local。不得上传整个压缩包。先 test，平台确认为同题 B200 且全部正确才能继续。

~~~powershell
& $cli submit --leaderboard histogram_v3 --gpu B200 --mode test --no-tui --output "$run/test.json" $src
~~~

再 benchmark，核实六组都正确且耗时有限、为正，保留原单位。此阶段没有名次。

~~~powershell
& $cli submit --leaderboard histogram_v3 --gpu B200 --mode benchmark --no-tui --output "$run/benchmark.json" $src
~~~

只有授权涵盖正式发布且前两次均成功时才递交一次 leaderboard。

~~~powershell
& $cli submit --leaderboard histogram_v3 --gpu B200 --mode leaderboard --no-tui --output "$run/ranked.json" $src
~~~

只读核对平台记录和同一时刻的榜单。保存去敏回执、官方提交 ID、题名、设备、提交和接受时间、官方耗时原值与微秒值、链接、观察时间及时区、名次、可核实的有效账号数、榜首耗时与证据摘要。相对榜首倍数为本人官方耗时除以同组同期榜首耗时。未展示的字段留 null，名次不可核实时标为“名次待核”。不以提交次数替代账号数，不用自算的平均值替代官方成绩。

### 3.5 交回执

在本次目录核对 first-score.json、各次尝试、两端日志摘要、阶段状态与费用。成功后执行下列第一条，核查 authority/receipts/RCPT-010.md，填全状态、偏差、新发现，加入去敏的阶段记录和证据索引。确认没有凭据、私有标识或占位符后再执行第二条。

~~~powershell
& $py -B tools/card.py receipt 010
& $py -B tools/card.py receipt 010 --final
~~~

交回执和本地证据路径，报告工作树与提交号。执行方不得自行 accept、推送或宣称已获得产品提升。

## 4. 怎样验收

- 版本、包、源码、设备和范围一致，第一提交只有卡、登记簿和测量方案，回执提交只有回执与登记簿。未改变既有 G0、007 状态或正式结果。
- 实机通过要求 18 组全部正确、共 360 个稳定读数、六组基准可独立复算。较慢不判为执行失败。
- 平台按 test、benchmark、leaderboard 各自取证。只有同题同卡官方有效回执才计为首次外部成绩，只有可核实快照才确认名次。仅实机完成时单独交付实机结果，平台与整卡保持待续。

## 5. 不符时怎样交接

出现失败、预算触限、授权不足或状态未知时立即停止相关阶段。写入本地运行目录 CHECKPOINT.md，记录最后成功步骤、首个异常、已尝试的模式与 ID、证据摘要、费用、下一项只读核查和未做事项。若初始化尚未完成，在 scratch/card-010 下单独记录阻断位置。不得覆盖旧记录或自行改基线。

续跑先核对已生成的标签、目录、日志、候选及平台历史。接续同一记录，不重复 start、apply、commit 或已执行的实验。网络中断、CLI 未生成 JSON 或排队未结束时先查原提交状态。无法确定是否已接收则保留未知状态，交审计方复核，不重复发送。
