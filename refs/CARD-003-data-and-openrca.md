# CARD-003｜公开数据身份与 OpenRCA 1.0 取证

## BGL 与 Snowset 原件

| 原件 | 用途及版本 | 大小与 SHA-256 | 本机路径 |
|---|---|---|---|
| BGL | 真实系统日志背景，Zenodo Loghub 记录 8196385 v8 的原版 ZIP | 57,489,019 字节；`d67fd82a711aea0157a9b83175892c6ee60e384a2ddf5bc51f39118453816da8` | `data/raw/card-003/BGL.zip` |
| Snowset | 查询到达及重叠的参考，作者发布的 gzip 主表 CSV，远端最后修改为 2020-02-23 17:47:38 GMT | 7,574,674,365 字节；`b98fa6eea864c647fac3f88ad82f50b36174aa006f03c3fb9763c3df1b1d4e66` | `data/raw/card-003/snowset-main.csv.gz` |

国内渠道查找未得到满足本卡身份规则的同版归档。BGL 项目镜像与样本、Loghub-2.0 的另一版 ZIP 被排除，作者指向的 Zenodo 官方直链返回 HEAD 200，GET 200，最终地址同下载地址。下载起止为 2026-12-04 02:04:05 至 02:11:58（北京时间）。核对了 Zenodo 字节数和 MD5 `4452953c470f2d95fcb32d5f6e733f7a`。发布说明开放给研究或学术使用，使用或分发时按发布说明注明 Loghub 和适用论文，保留许可声明。[Loghub BGL](https://github.com/logpai/loghub/tree/master/BGL) · [Zenodo 记录](https://zenodo.org/records/8196385) · [实际下载地址](https://zenodo.org/records/8196385/files/BGL.zip?download=1)

BGL 包含唯一的 `BGL.log` 及 `README.md`。日志成员大小 743,185,031 字节，CRC32 `4f892c3c`，流式读至 EOF 共 4,747,963 行。时间按 `%Y-%m-%d-%H.%M.%S.%f` 解析。物理首行和实际最早同为 `2005-06-03-15.42.50.363779`，物理末行和实际最晚同为 `2006-01-04-08.00.05.233639`。原始时区待确认。首列标签可读，共 4,399,503 行非告警和 348,460 行告警。时间、节点、级别和消息可抽查，固定字段切分下 34,470 行无独立消息字段。告警标签供评分侧使用。

Snowset 采用作者列出的 Cornell 主表 HTTPS 原件。HEAD 200，长度 7,574,674,365 字节，UTC Last-Modified 为 `Sun, 23 Feb 2020 17:47:38 GMT`，支持字节范围，响应未见 ETag。作者资料未见同文件强哈希，因此以发布者指向、同一对象的 URL 和响应身份、完整 gzip 校验及本机 SHA-256 留证。单连接 GET 200 在 5,132,288 字节处断开；复取同一前缀确认一致，续传响应均为 206，共 227 个覆盖区间、10 次短请求重试。下载开始于 2026-12-04 02:13:25，所有范围于 2026-12-04T02:59:55+08:00 到齐。作者允许公开用于研究与教育，并要求引用 NSDI 2020 论文；文档仓库提供 Apache-2.0 许可文件。[作者下载页](https://github.com/resource-disaggregation/snowset/blob/master/download.md) · [实际下载地址](https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz) · [使用说明](https://github.com/resource-disaggregation/snowset#usage) · [作者许可文件](https://github.com/resource-disaggregation/snowset/blob/master/LICENSE) · [NSDI 2020 论文](https://www.usenix.org/conference/nsdi20/presentation/vuppalapati)

gzip 读至 EOF 无错误。剔除单行表头后实数为 **69,182,074 行**，比作者约七千万的近似值低 1.17%。CSV 表头 92 列，列宽异常 0。核对了 `queryId`、`warehouseId`、`createdTime`、`endTime`、`durationTotal` 和 `serverCount`。时间为 UTC，耗时为毫秒，serverCount 为服务器数量。实见表头中的 `compilationTime`、`ioRemoteExternalReadBytes`、`ioRemoteExternalReadRequests` 与文档所列非核心字段集合有差异，后续读取使用文件实际表头。[作者字段定义](https://github.com/resource-disaggregation/snowset/blob/master/schema.md)

| 按物理行抽样 | createdTime 的 UTC 范围 | endTime 的 UTC 范围 | 核心字段缺失、无效及时间倒序 |
|---|---|---|---|
| 1 至 100 | 2018-03-02T13:10:25.552000+00:00 至 2018-03-02T15:03:02.804000+00:00 | 2018-03-02T13:11:02.346000+00:00 至 2018-03-02T15:03:45.544000+00:00 | 分别为 0、0、0 |
| 69,181,975 至 69,182,074 | 2018-03-06T11:50:37.399000+00:00 至 2018-03-06T16:49:00.185000+00:00 | 2018-03-06T11:50:38.516000+00:00 至 2018-03-06T16:49:01.622000+00:00 | 分别为 0、0、0 |

作者说明的采集区间为 2018-02-21 至 2018-03-07。表中 UTC 范围仅对应首尾抽样，原值随本地抽样记录留存；作者定义的缺失标志为 `\N`。

## OpenRCA 1.0 榜单

在 2026-12-04T03:10:50+08:00 核对官网部署脚本中 `OpenRCA 1.0` 控件对应的数据和表头。交互页面加载超时，留存了官网脚本、1.0 的选项和渲染映射、表头及原始行片段。脚本 SHA-256 为 `a0f9440b663b092337aa60040fb60f3271740769fefabe749772235faaae0215`。[官方榜单](https://microsoft.github.io/OpenRCA/) · [现场部署脚本](https://microsoft.github.io/OpenRCA/assets/index-DwzR5AWG.js)

| 框架 | 模型 | 正确率 | 榜单行日期 |
|---|---|---|---|
| RCA-Agent | Claude 3.5 Sonnet | 11.34% | 2025/1/23 |
| RCA-Agent | Claude 4.6 Opus | 36.42% | 2026/2/10 |

ICLR 2025 论文第 2.2 节说明，1.0 由三个企业系统的 335 起故障组成。表 2 把完全答对的查询计为正确，RCA-agent 使用 Claude 3.5 Sonnet 的论文成绩为 11.34%。题目按指定的根因组件、原因或发生时刻等要素取证。36.42% 为官网后续榜单记录。[ICLR 2025 论文表 2](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf#page=7)

固定提交的官方评分器把 `score == 1.0` 计作严格正确，分母为本次覆盖的有效题目总数。按题目指定的要素判分，时间评分点使用 60 秒内的匹配容差。评分器文件 SHA-256 为 `9a1c235139266c32b0e95c7e9938591b8fe014aad4cde95580f73f13a54d53f1`。[官方评分器](https://github.com/microsoft/OpenRCA/blob/2a481ae63cb045c3eadbeca9eddaa10ec1151979/main/evaluate.py)

### Market/cloudbed-1 电商子集历史归档

按官方归档已存 `score` 重计。原 CSV 共 70 行，有效 70 行，零分 53、部分分 14、满分 3，严格正确率为 **3/70 = 4.29%**。缺失分数、非法分数、缺失键、重复 row_id、重复 row_id 与 task_index 组合及列宽异常均为 0。归档中的模型归属未获一手材料确认。CSV SHA-256 为 `2c45a455b133d46f38cd057331b4fb05bd371308c19ed8db0ab060435c024d47`。[官方归档](https://github.com/microsoft/OpenRCA/blob/2a481ae63cb045c3eadbeca9eddaa10ec1151979/rca/archive/agent-Market-cloudbed-1.csv)

## 本地复核入口

- 数据原件身份登记在 `data/MANIFEST.sha256`。清单 SHA-256 为 `6c1812779bc06012d171c5231e25f217c67dc77c1293c7c990963757dcf82be7`。
- BGL 的来源与字段检查见 `scratch/card-003/A1-sources.md`、`A1-BGL-inspection.json` 和 `log/A1-field-detail.txt`。核验脚本为 `verify_bgl.py`。
- Snowset 的来源、续传、全量检查和抽样见 `scratch/card-003/A2-sources.md`、`A2-Snowset-transfer.json`、`A2-Snowset-inspection.json`、`A2-Snowset-samples.json` 和 `log/A2-author-evidence.txt`。复核脚本为 `download_snowset.py` 与 `verify_snowset.py`。
- 官网 1.0 表头、映射和两条原始行见 `scratch/card-003/A3-OpenRCA-1.0-evidence.txt`；固定评分器、归档 CSV 及原始下载身份见该目录的 `A3-OpenRCA-evaluate.py`、`A3-OpenRCA-Market-cloudbed-1.csv`、`A3-OpenRCA-source-meta.json`；得分重计见 `A3-Market-score-summary.json`。
