# RCPT-003（CARD-003）

- 开始 2026-12-04 02:02:58 +0800；回执草稿 2026-12-04 03:15:55 +0800
- 起始 HEAD 9054ad012359fc4b895e415d98ea7dfb8e71c2f9
- 卡 sha256 a66293b923168de7f9e1b53f8f1fcd6e7c718b96576f1871023a7b20d34f8072
- 提交 bc4acca2aecf8baf13dec6187abf6a1ed1a7e7ab（2026-12-04 02:03:19 +0800）；提交 cc7c0e3ce23d6566e11bcedb902898e3fd9c67c6（2026-12-04 03:15:11 +0800）
- 状态：完成

## 偏差

正式仓开工前已预置卡面及载荷。逐字核对投放 ZIP 的清单和载荷后复用，忽略目录的卡面副本也与正式卡面同字节。

Snowset 单连接 GET 在 5,132,288 字节处因 TLS 连接提前关闭退出 56。无代理 4 MiB 探测也遇到重置。保留同一官方 URL 的临时件，在验证 Range 响应后采用 16 个并发连接，逐段核对 Content-Range、Content-Length 和 Last-Modified，以官方响应逐字复核已有前缀。10 次分段重试均从同源偏移恢复。

官网交互页面加载超时，以官网 HTML 实际引用的脚本复核了 OpenRCA 1.0 控件、数据映射、表头及原始成绩行。回执所附输出中省略了 HTTP 会话 Cookie 和单条样本字段原值，原始日志及样本保留在本地忽略目录。 回执初次提交 `30b9ff7d7ac2` 的复查指出榜单脚本片段行末有一处空格，补充提交仅清理该展示格式并保留原始证据。

## 新发现

BGL 官方 MD5、ZIP CRC 与行数均吻合。固定字段切分下有 34,470 行无独立消息字段，全量事件时间和首列标签可读。34,470 行均在首列非告警组，实际非告警共 4,399,503 行，告警 348,460 行。

Snowset 主表实见 92 列。作者文档与实际文件有三组非核心列名集合差异，六个核心字段吻合。作者未发布可对照的同文件强摘要，登记的是本地实算 SHA-256 与完整性证据。

治理检查的 CODE 项仍使用登记簿已登记的 `v3-card-001` 文档基线。CARD-003 的专用入库标签由本卡 files 提交产生，A9-scope 另核对其父提交和本卡路径范围。本卡输出只回填 DATA 行，正式评测仍处于 G0。

## 数据原件与来源

| 原件 | 来源与结果 | 行数与本机身份 |
|---|---|---|
| BGL | 国内候选无可核验同版直链。Zenodo 官方 GET 200，57,489,019 字节，MD5 为 `4452953c470f2d95fcb32d5f6e733f7a`。ZIP 成员读至 EOF，CRC 校验无错误。 | 4,747,963 行，原始时间 2005-06-03 15:42:50.363779 至 2006-01-04 08:00:05.233639，原始时区待确认。SHA-256 为 `d67fd82a711aea0157a9b83175892c6ee60e384a2ddf5bc51f39118453816da8`。 |
| Snowset | 国内候选无作者背书或官方强摘要。Cornell 官方同源分段返回 206，核对覆盖 7,574,674,365 字节。gzip 流式读至 EOF。 | 69,182,074 条数据行、92 列，列宽异常 0。首尾各 100 条核心字段缺失、无效和时间倒序均为 0。SHA-256 为 `b98fa6eea864c647fac3f88ad82f50b36174aa006f03c3fb9763c3df1b1d4e66`。 |

原件登记为 `DATA-CARD-003-v1`，`data/MANIFEST.sha256` 的 SHA-256 为 `6c1812779bc06012d171c5231e25f217c67dc77c1293c7c990963757dcf82be7`。官方来源、许可和抽样范围见 `refs/CARD-003-data-and-openrca.md`。本地可复查文件与校验脚本位于 `scratch/card-003/`，由取证报告列出。

## OpenRCA 1.0

- 官网 1.0 榜单，RCA-Agent / Claude 3.5 Sonnet **11.34%**（2025-01-23），RCA-Agent / Claude 4.6 Opus **36.42%**（2026-02-10）。ICLR 2025 论文的 1.0 基准为 335 案，表 2 的同框架 Claude 3.5 Sonnet 完全正确率为 11.34%。
- 电商 Market/cloudbed-1 历史归档按已存分数重计，70 条有效题中零分 53、部分分 14、满分 3，严格正确为 **3/70 = 4.29%**。无缺失或非法分数、缺失键、列宽异常或重复键。原 CSV SHA-256 为 `2c45a455b133d46f38cd057331b4fb05bd371308c19ed8db0ab060435c024d47`。归档模型未获一手材料确认。
- 官网 1.0 证据片段、固定版本的评分器、原归档和复算摘要保存在 `scratch/card-003/`。

## 治理检查

A9 退出码为 0，阶段 G0。ENV、DATA、CODE、AUTH 为 OK，RES、TRACE、REPORT 为 SKIP。DATA 识别到两份本机文件。文件提交和输出提交的路径各与卡面一致，原件和临时件均在 Git 忽略目录。

## 原始输出

### 00_start

~~~~text
卡 CARD-003
开始 2026-12-04 02:02:58 +0800
HEAD 9054ad012359fc4b895e415d98ea7dfb8e71c2f9
卡 sha256 a66293b923168de7f9e1b53f8f1fcd6e7c718b96576f1871023a7b20d34f8072
manifest sha256 bedc1e384ce9b6aad8081d54a0e3a249fd6c752c53a47656c80154b03c9ad567
文件 2 个
~~~~

### 01_apply

~~~~text
写入 2 个文件（2026-12-04 02:03:06 +0800）
authority/REGISTRY.md  c7b921ecca78009c → 47a37173736ada6daa31b86675a3225e045cb347bb1177c9ed3e6d79549762a2
data/.gitignore  （新文件） → fa7cadf041a79b6b93bb9853e479d62cf3e83f2e12a71939ba1dd2db9916aadc
~~~~

### 90_commit_files

~~~~text
提交 bc4acca2aecf8baf13dec6187abf6a1ed1a7e7ab（2026-12-04 02:03:19 +0800）
标签 v3-card-003
路径 3 个：
authority/REGISTRY.md
authority/cards/CARD-003.md
data/.gitignore
~~~~

### 91_commit_outputs

~~~~text
提交 cc7c0e3ce23d6566e11bcedb902898e3fd9c67c6（2026-12-04 03:15:11 +0800）
标签 （不打）
路径 3 个：
authority/REGISTRY.md
data/MANIFEST.sha256
refs/CARD-003-data-and-openrca.md
~~~~

### A0-capacity

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 02:03:35 +0800  结束 2026-12-04 02:03:35 +0800  退出码 0
--- stdout ---
BGL.zip: expected bytes 57489019; existing files: []
snowset-main.csv.gz: expected bytes 7574674365; existing files: []
D: free=189759717376, required=9779647032, margin=179980070344 bytes
worktree D:/projects/rollouttrace
HEAD bc4acca2aecf8baf13dec6187abf6a1ed1a7e7ab
branch refs/heads/main


--- stderr ---
~~~~

### A0-diff

~~~~text
$ git diff --check
开始 2026-12-04 02:03:14 +0800  结束 2026-12-04 02:03:14 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A0-ignore

~~~~text
$ git check-ignore data/raw/card-003/BGL.zip data/raw/card-003/snowset-main.csv.gz
开始 2026-12-04 02:03:10 +0800  结束 2026-12-04 02:03:10 +0800  退出码 0
--- stdout ---
data/raw/card-003/BGL.zip
data/raw/card-003/snowset-main.csv.gz
--- stderr ---
~~~~

### A0-status

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-04 02:03:02 +0800  结束 2026-12-04 02:03:02 +0800  退出码 0
--- stdout ---
?? authority/cards/CARD-003.md
--- stderr ---
~~~~

### A1-download

~~~~text
$ curl.exe --location --fail --show-error --silent --connect-timeout 20 --speed-limit 1024 --speed-time 120 --output data/raw/card-003/BGL.zip.part --write-out HTTP=%{http_code} bytes=%{size_download} url=%{url_effective} seconds=%{time_total}\n https://zenodo.org/records/8196385/files/BGL.zip?download=1
开始 2026-12-04 02:04:05 +0800  结束 2026-12-04 02:11:58 +0800  退出码 0
--- stdout ---
HTTP=200 bytes=57489019 url=https://zenodo.org/records/8196385/files/BGL.zip?download=1 seconds=473.008514
--- stderr ---
~~~~

### A1-field-detail

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 02:12:44 +0800  结束 2026-12-04 02:12:50 +0800  退出码 0
--- stdout ---
{'non_alert': 4399503, 'alert': 348460, 'no_message_under_fixed_split': 34470}
--- stderr ---
~~~~

### A1-HEAD

~~~~text
$ curl.exe --head --location --fail --connect-timeout 20 --max-time 35 https://zenodo.org/records/8196385/files/BGL.zip?download=1
开始 2026-12-04 02:03:52 +0800  结束 2026-12-04 02:03:56 +0800  退出码 0
--- stdout ---
HTTP/1.1 200 Connection established

HTTP/1.1 200 OK
server: nginx
content-type: application/octet-stream
content-length: 57489019
content-security-policy: default-src 'self' fonts.googleapis.com *.gstatic.com data: 'unsafe-inline' 'unsafe-eval' blob: zenodo-broker.web.cern.ch zenodo-broker-qa.web.cern.ch maxcdn.bootstrapcdn.com cdnjs.cloudflare.com ajax.googleapis.com webanalytics.web.cern.ch
x-content-type-options: nosniff
x-download-options: noopen
x-permitted-cross-domain-policies: none
x-frame-options: sameorigin
x-xss-protection: 1; mode=block
content-disposition: attachment; filename=BGL.zip
last-modified: Wed, 29 Apr 2026 02:37:48 GMT
cache-control: no-cache
date: Thu, 03 Dec 2026 18:03:56 GMT
link: <https://zenodo.org/records/8196385> ; rel="collection" ; type="text/html" , <https://zenodo.org/api/records/8196385> ; rel="linkset" ; type="application/linkset+json"
x-ratelimit-limit: 133
x-ratelimit-remaining: 132
x-ratelimit-reset: 1796321097
retry-after: 60
strict-transport-security: max-age=31556926; includeSubDomains
referrer-policy: strict-origin-when-cross-origin
[会话 Cookie 已省略，见本地原始 HTTP 日志]
x-source: ui

--- stderr ---
  % Total    % Received % Xferd  Average Speed  Time    Time    Time   Current
                                 Dload  Upload  Total   Spent   Left   Speed

  0      0   0      0   0      0      0      0                              0
  0      0   0      0   0      0      0      0           00:03              0
  0 54.82M   0      0   0      0      0      0           00:03              0
  0 54.82M   0      0   0      0      0      0           00:03              0
  0 54.82M   0      0   0      0      0      0           00:03              0
~~~~

### A1-verify

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-003/verify_bgl.py
开始 2026-12-04 02:12:07 +0800  结束 2026-12-04 02:12:17 +0800  退出码 0
--- stdout ---
bytes=57489019 md5=4452953c470f2d95fcb32d5f6e733f7a sha256=d67fd82a711aea0157a9b83175892c6ee60e384a2ddf5bc51f39118453816da8
zip members: [{'name': 'BGL.log', 'bytes': 743185031, 'crc32': '4f892c3c'}, {'name': 'README.md', 'bytes': 1246, 'crc32': 'e6c0cacf'}]
{
  "path": "data/raw/card-003/BGL.zip",
  "bytes": 57489019,
  "sha256": "d67fd82a711aea0157a9b83175892c6ee60e384a2ddf5bc51f39118453816da8",
  "md5": "4452953c470f2d95fcb32d5f6e733f7a",
  "zip_members": [
    {
      "name": "BGL.log",
      "bytes": 743185031,
      "crc32": "4f892c3c"
    },
    {
      "name": "README.md",
      "bytes": 1246,
      "crc32": "e6c0cacf"
    }
  ],
  "bgl_log_member": "BGL.log",
  "uncompressed_bytes": 743185031,
  "rows": 4747963,
  "crc_eof_ok": true,
  "readable_event_timestamps": 4747963,
  "malformed_field_rows": 34470,
  "times": {
    "first_row": "2005-06-03-15.42.50.363779",
    "last_row": "2006-01-04-08.00.05.233639",
    "actual_earliest": "2005-06-03-15.42.50.363779",
    "actual_latest": "2006-01-04-08.00.05.233639"
  },
  "time_parse_format": "%Y-%m-%d-%H.%M.%S.%f",
  "time_basis": "As recorded; original timezone unconfirmed.",
  "readable_fields": [
    "alert label",
    "event time",
    "node",
    "level",
    "message"
  ],
  "label_counts_readable_records": {
    "non_alert": 4365033,
    "alert": 348460
  },
  "level_counts_readable_records": {
    "INFO": 3701880,
    "FATAL": 854658,
    "WARNING": 23357,
    "SEVERE": 19213,
    "ERROR": 112355,
    "Kill": 306,
    "FAILURE": 1714,
    "single": 4,
    "microseconds": 4,
    "0x00544eb8,": 2
  }
}
--- stderr ---
~~~~

### A2-author-evidence

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 02:18:54 +0800  结束 2026-12-04 02:18:58 +0800  退出码 0
--- stdout ---
README.md f1e414444be35009cab4a8c1d45e985ec19aed78700bcfffb9d198e39675155a
schema.md d2338e4484d471ac8d204d130adf557748328610e674cdf1e6994c7de58b1305
download.md d8fba9f1bfa04a115d3dfa02a14453bafa35be2d5f66fb26e178f2ed9b1cdedb
LICENSE c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4
Columns: CSV 92 schema 92
CSV-only ['compilationTime', 'ioRemoteExternalReadBytes', 'ioRemoteExternalReadRequests']
Schema-only ['profOtherRso', 'readBytesRemoteExternal', 'readRequestsRemoteExternal']
Core CSV header matches source documentation: UTC times, durationTotal milliseconds, serverCount servers.
--- stderr ---
~~~~

### A2-download

~~~~text
$ curl.exe --location --fail --show-error --silent --connect-timeout 20 --speed-limit 1024 --speed-time 120 --output data/raw/card-003/snowset-main.csv.gz.part --write-out HTTP=%{http_code} bytes=%{size_download} url=%{url_effective} seconds=%{time_total}\n https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz
开始 2026-12-04 02:13:25 +0800  结束 2026-12-04 02:14:06 +0800  退出码 56
--- stdout ---
HTTP=200 bytes=5132288 url=https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz seconds=41.023266
--- stderr ---
curl: (56) schannel: server closed abruptly (missing close_notify)
~~~~

### A2-HEAD

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 02:12:44 +0800  结束 2026-12-04 02:12:48 +0800  退出码 0
--- stdout ---
configured exit 0
HTTP/1.1 200 Connection established
HTTP/1.1 200 OK
Content-Type: application/x-gzip
Content-Length: 7574674365
Last-Modified: Sun, 23 Feb 2020 17:47:38 GMT
Accept-Ranges: bytes
EFFECTIVE=https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz HTTP=200
direct exit 0
HTTP/1.1 200 OK
Content-Type: application/x-gzip
Content-Length: 7574674365
Last-Modified: Sun, 23 Feb 2020 17:47:38 GMT
Accept-Ranges: bytes
EFFECTIVE=https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz HTTP=200
--- stderr ---
~~~~

### A2-header-probe

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 02:14:39 +0800  结束 2026-12-04 02:14:39 +0800  退出码 0
--- stdout ---
WIDTH 92 HEADER_PRESENT True HEADER_HEAD ['queryId', 'warehouseId', 'databaseId', 'createdTime', 'endTime', 'durationTotal', 'durationExec', 'durationControlPlane', 'durationCompiling', 'compilationTime', 'scheduleTime', 'serverCount']
[首条记录核心字段已核对，原值见本地原始输出及抽样记录]
--- stderr ---
~~~~

### A2-promote

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:09:01 +0800  结束 2026-12-04 03:09:01 +0800  退出码 0
--- stdout ---
data/raw/card-003/snowset-main.csv.gz | 7574674365 bytes | b98fa6eea864c647fac3f88ad82f50b36174aa006f03c3fb9763c3df1b1d4e66 | 69182074 data rows
--- stderr ---
~~~~

### A2-range-capacity

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 02:14:18 +0800  结束 2026-12-04 02:14:32 +0800  退出码 0
--- stdout ---
probe (0, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (5000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (10000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (15000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (20000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (25000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (30000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
probe (35000000, 206, 2097152, 'Sun, 23 Feb 2020 17:47:38 GMT', 2097152)
Verified 16,777,216 bytes across requests in 14.6s, aggregate 1.10 MiB/s.
--- stderr ---
~~~~

### A2-range-configured

~~~~text
$ curl.exe --range 0-4194303 --max-filesize 4194304 --location --silent --show-error --connect-timeout 12 --max-time 35 --output NUL --write-out HTTP=%{http_code} bytes=%{size_download} speed=%{speed_download} time=%{time_total}\n https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz
开始 2026-12-04 02:13:05 +0800  结束 2026-12-04 02:13:22 +0800  退出码 0
--- stdout ---
HTTP=206 bytes=4194304 speed=254274 time=16.495201
--- stderr ---
~~~~

### A2-range-direct

~~~~text
$ curl.exe --noproxy www.cs.cornell.edu --range 0-4194303 --max-filesize 4194304 --location --silent --show-error --connect-timeout 12 --max-time 35 --output NUL --write-out HTTP=%{http_code} bytes=%{size_download} speed=%{speed_download} time=%{time_total}\n https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz
开始 2026-12-04 02:13:05 +0800  结束 2026-12-04 02:13:10 +0800  退出码 56
--- stdout ---
HTTP=206 bytes=77824 speed=15076 time=5.162184
--- stderr ---
curl: (56) Recv failure: Connection was reset
~~~~

### A2-range-download

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-003/download_snowset.py --workers 16
开始 2026-12-04 02:16:23 +0800  结束 2026-12-04 02:59:55 +0800  退出码 0
--- stdout ---
Official URL https://www.cs.cornell.edu/~midhul/snowset/snowset-main.csv.gz; 7574674365 bytes; Last-Modified Sun, 23 Feb 2020 17:47:38 GMT; 16 connections; prior prefix 5132288.
HTTP 206, all 7574674365 bytes accounted for; 227 ranges; 2611.2 seconds; retries 10; 2026-12-04T02:59:55+08:00.
--- stderr ---
~~~~

### A2-verify

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B scratch/card-003/verify_snowset.py
开始 2026-12-04 03:00:03 +0800  结束 2026-12-04 03:08:51 +0800  退出码 0
--- stdout ---
CSV header: ['queryId', 'warehouseId', 'databaseId', 'createdTime', 'endTime', 'durationTotal', 'durationExec', 'durationControlPlane', 'durationCompiling', 'compilationTime', 'scheduleTime', 'serverCount', 'execTime', 'warehouseSize', 'perServerCores', 'persistentReadBytesS3', 'persistentReadRequestsS3', 'persistentReadBytesCache', 'persistentReadRequestsCache', 'persistentWriteBytesCache', 'persistentWriteRequestsCache', 'persistentWriteBytesS3', 'persistentWriteRequestsS3', 'intDataWriteBytesLocalSSD', 'intDataWriteRequestsLocalSSD', 'intDataReadBytesLocalSSD', 'intDataReadRequestsLocalSSD', 'intDataWriteBytesS3', 'intDataWriteRequestsS3', 'intDataReadBytesS3', 'intDataReadRequestsS3', 'intDataWriteBytesUncompressed', 'ioRemoteExternalReadBytes', 'ioRemoteExternalReadRequests', 'intDataNetReceivedBytes', 'intDataNetSentBytes', 'intDataNetSentRequests', 'intDataNetSentBytesUncompressed', 'producedRows', 'returnedRows', 'fileStolenCount', 'remoteSeqScanFileOps', 'localSeqScanFileOps', 'localWriteFileOps', 'remoteSkipScanFileOps', 'remoteWriteFileOps', 'filesCreated', 'scanAssignedBytes', 'scanAssignedFiles', 'scanBytes', 'scanFiles', 'scanOriginalFiles', 'userCpuTime', 'systemCpuTime', 'profIdle', 'profCpu', 'profPersistentReadCache', 'profPersistentWriteCache', 'profPersistentReadS3', 'profPersistentWriteS3', 'profIntDataReadLocalSSD', 'profIntDataWriteLocalSSD', 'profIntDataReadS3', 'profIntDataWriteS3', 'profRemoteExtRead', 'profRemoteExtWrite', 'profResWriteS3', 'profFsMeta', 'profDataExchangeNet', 'profDataExchangeMsg', 'profControlPlaneMsg', 'profOs', 'profMutex', 'profSetup', 'profSetupMesh', 'profTeardown', 'profScanRso', 'profXtScanRso', 'profProjRso', 'profSortRso', 'profFilterRso', 'profResRso', 'profDmlRso', 'profHjRso', 'profBufRso', 'profFlatRso', 'profBloomRso', 'profAggRso', 'profBandRso', 'profPercentileRso', 'profUdtfRso', 'memoryUsed']
rows read 5,000,000 after 37.8s
rows read 10,000,000 after 74.3s
rows read 15,000,000 after 111.2s
rows read 20,000,000 after 149.6s
rows read 25,000,000 after 189.0s
rows read 30,000,000 after 227.8s
rows read 35,000,000 after 265.6s
rows read 40,000,000 after 303.5s
rows read 45,000,000 after 340.0s
rows read 50,000,000 after 375.7s
rows read 55,000,000 after 412.2s
rows read 60,000,000 after 450.8s
rows read 65,000,000 after 488.5s
{
  "path": "data/raw/card-003/snowset-main.csv.gz",
  "bytes": 7574674365,
  "sha256": "b98fa6eea864c647fac3f88ad82f50b36174aa006f03c3fb9763c3df1b1d4e66",
  "gzip_eof_ok": true,
  "rows_excluding_header": 69182074,
  "column_count": 92,
  "header": [
    "queryId",
    "warehouseId",
    "databaseId",
    "createdTime",
    "endTime",
    "durationTotal",
    "durationExec",
    "durationControlPlane",
    "durationCompiling",
    "compilationTime",
    "scheduleTime",
    "serverCount",
    "execTime",
    "warehouseSize",
    "perServerCores",
    "persistentReadBytesS3",
    "persistentReadRequestsS3",
    "persistentReadBytesCache",
    "persistentReadRequestsCache",
    "persistentWriteBytesCache",
    "persistentWriteRequestsCache",
    "persistentWriteBytesS3",
    "persistentWriteRequestsS3",
    "intDataWriteBytesLocalSSD",
    "intDataWriteRequestsLocalSSD",
    "intDataReadBytesLocalSSD",
    "intDataReadRequestsLocalSSD",
    "intDataWriteBytesS3",
    "intDataWriteRequestsS3",
    "intDataReadBytesS3",
    "intDataReadRequestsS3",
    "intDataWriteBytesUncompressed",
    "ioRemoteExternalReadBytes",
    "ioRemoteExternalReadRequests",
    "intDataNetReceivedBytes",
    "intDataNetSentBytes",
    "intDataNetSentRequests",
    "intDataNetSentBytesUncompressed",
    "producedRows",
    "returnedRows",
    "fileStolenCount",
    "remoteSeqScanFileOps",
    "localSeqScanFileOps",
    "localWriteFileOps",
    "remoteSkipScanFileOps",
    "remoteWriteFileOps",
    "filesCreated",
    "scanAssignedBytes",
    "scanAssignedFiles",
    "scanBytes",
    "scanFiles",
    "scanOriginalFiles",
    "userCpuTime",
    "systemCpuTime",
    "profIdle",
    "profCpu",
    "profPersistentReadCache",
    "profPersistentWriteCache",
    "profPersistentReadS3",
    "profPersistentWriteS3",
    "profIntDataReadLocalSSD",
    "profIntDataWriteLocalSSD",
    "profIntDataReadS3",
    "profIntDataWriteS3",
    "profRemoteExtRead",
    "profRemoteExtWrite",
    "profResWriteS3",
    "profFsMeta",
    "profDataExchangeNet",
    "profDataExchangeMsg",
    "profControlPlaneMsg",
    "profOs",
    "profMutex",
    "profSetup",
    "profSetupMesh",
    "profTeardown",
    "profScanRso",
    "profXtScanRso",
    "profProjRso",
    "profSortRso",
    "profFilterRso",
    "profResRso",
    "profDmlRso",
    "profHjRso",
    "profBufRso",
    "profFlatRso",
    "profBloomRso",
    "profAggRso",
    "profBandRso",
    "profPercentileRso",
    "profUdtfRso",
    "memoryUsed"
  ],
  "row_width_anomaly_count": 0,
  "first_width_anomalies": [],
  "time_parse": "ISO timestamps; author schema UTC",
  "missing_markers": [
    "",
    "\\N"
  ],
  "first": {
    "first_data_row": 1,
    "last_data_row": 100,
    "sample_size": 100,
    "missing": {
      "queryId": 0,
      "warehouseId": 0,
      "createdTime": 0,
      "endTime": 0,
      "durationTotal": 0,
      "serverCount": 0
    },
    "invalid": {
      "createdTime": 0,
      "endTime": 0,
      "durationTotal": 0,
      "serverCount": 0
    },
    "end_before_created": 0,
    "utc_ranges": {
      "createdTime": [
        "2018-03-02T13:10:25.552000+00:00",
        "2018-03-02T15:03:02.804000+00:00"
      ],
      "endTime": [
        "2018-03-02T13:11:02.346000+00:00",
        "2018-03-02T15:03:45.544000+00:00"
      ]
    }
  },
  "last": {
    "first_data_row": 69181975,
    "last_data_row": 69182074,
    "sample_size": 100,
    "missing": {
      "queryId": 0,
      "warehouseId": 0,
      "createdTime": 0,
      "endTime": 0,
      "durationTotal": 0,
      "serverCount": 0
    },
    "invalid": {
      "createdTime": 0,
      "endTime": 0,
      "durationTotal": 0,
      "serverCount": 0
    },
    "end_before_created": 0,
    "utc_ranges": {
      "createdTime": [
        "2018-03-06T11:50:37.399000+00:00",
        "2018-03-06T16:49:00.185000+00:00"
      ],
      "endTime": [
        "2018-03-06T11:50:38.516000+00:00",
        "2018-03-06T16:49:01.622000+00:00"
      ]
    }
  }
}
--- stderr ---
~~~~

### A3-bundle

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:10:06 +0800  结束 2026-12-04 03:10:50 +0800  退出码 0
--- stdout ---
Observed 2026-12-04T03:10:50+08:00 https://microsoft.github.io/OpenRCA/assets/index-DwzR5AWG.js 487357 a0f9440b663b092337aa60040fb60f3271740769fefabe749772235faaae0215
11.34 1
//example.com/traj/rca-agent-gemini`},{name:`RCA-Agent`,model:`Claude 3.5 Sonnet`,org:`OpenRCA`,correct:`11.34%`,date:`2025/1/23`,frameworkOpen:!0,modelOpen:!1,trajUrl:`https://example.com/traj/rca-agent-claude`},{name:`RCA-Agent`,model:`GPT-4o`
36.42 1
 has been accepted by ICLR 2025.`}],jE=[{name:`RCA-Agent`,model:`Claude 4.6 Opus`,org:`OpenRCA`,correct:`36.42%`,date:`2026/2/10`,frameworkOpen:!0,modelOpen:!1,trajUrl:`https://example.com/traj/rca-agent-claude`},{name:`RCA-Agent`,model:`Claude
Claude 4.6 Opus 2
,xE=u(mE()),SE=u(hE()),CE=u(gE()),wE=u(_E()),TE=u(vE()),EE=u(yE()),DE=`/OpenRCA/`.replace(/\/$/,``),OE={"Claude 4.6 Opus":{color:`#0d1b4d`,backgroundColor:`#9fa8da`},"Claude 4.5 Opus":{color:`#283593`,backgroundColor:`#c5cae9`},"Claude 3.5 Sonnet":{color:
23`,content:`Our OpenRCA benchmark paper has been accepted by ICLR 2025.`}],jE=[{name:`RCA-Agent`,model:`Claude 4.6 Opus`,org:`OpenRCA`,correct:`36.42%`,date:`2026/2/10`,frameworkOpen:!0,modelOpen:!1,trajUrl:`https://example.com/traj/rca-agent-claude`},{n
OpenRCA 1.0 1
adow:T===`OpenRCA`?`0 10px 24px rgba(14, 116, 211, 0.35)`:`0 6px 16px rgba(15, 23, 42, 0.08)`},children:`OpenRCA 1.0`}),(0,W.jsx)($T,{size:`large`,type:T===`OpenRCA 2.0`?`primary`:`default`,onClick:()=>E(`OpenRCA 2.0`),style:{padding:`8px 22px`,fontSi
leaderboard.json 0
.csv 0
--- stderr ---
~~~~

### A3-capture

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:09:20 +0800  结束 2026-12-04 03:09:22 +0800  退出码 0
--- stdout ---
{'file': 'A3-OpenRCA-site.html', 'source': 'https://microsoft.github.io/OpenRCA/', 'effective': 'https://microsoft.github.io/OpenRCA/', 'http': 200, 'size': 492, 'sha256': '76c6a42b6e26d2a64c64dc3525c3ea5b3a56feec725d1bdba94612a4a929a2c9', 'checked_at': '2026-12-04T03:09:21+08:00'}
{'file': 'A3-OpenRCA-evaluate.py', 'source': 'https://raw.githubusercontent.com/microsoft/OpenRCA/2a481ae63cb045c3eadbeca9eddaa10ec1151979/main/evaluate.py', 'effective': 'https://raw.githubusercontent.com/microsoft/OpenRCA/2a481ae63cb045c3eadbeca9eddaa10ec1151979/main/evaluate.py', 'http': 200, 'size': 10536, 'sha256': '9a1c235139266c32b0e95c7e9938591b8fe014aad4cde95580f73f13a54d53f1', 'checked_at': '2026-12-04T03:09:21+08:00'}
{'file': 'A3-OpenRCA-Market-cloudbed-1.csv', 'source': 'https://raw.githubusercontent.com/microsoft/OpenRCA/2a481ae63cb045c3eadbeca9eddaa10ec1151979/rca/archive/agent-Market-cloudbed-1.csv', 'effective': 'https://raw.githubusercontent.com/microsoft/OpenRCA/2a481ae63cb045c3eadbeca9eddaa10ec1151979/rca/archive/agent-Market-cloudbed-1.csv', 'http': 200, 'size': 50493, 'sha256': '2c45a455b133d46f38cd057331b4fb05bd371308c19ed8db0ab060435c024d47', 'checked_at': '2026-12-04T03:09:22+08:00'}
--- stderr ---
~~~~

### A3-leaderboard-proof

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:13:41 +0800  结束 2026-12-04 03:13:41 +0800  退出码 0
--- stdout ---
{
  "version": "OpenRCA 1.0",
  "url": "https://microsoft.github.io/OpenRCA/",
  "observed": "2026-12-04T03:10:50+08:00",
  "bundle_sha256": "a0f9440b663b092337aa60040fb60f3271740769fefabe749772235faaae0215",
  "rows": [
    {
      "method": "RCA-Agent",
      "model": "Claude 4.6 Opus",
      "org": "OpenRCA",
      "accuracy": "36.42%",
      "date": "2026/2/10"
    },
    {
      "method": "RCA-Agent",
      "model": "Claude 3.5 Sonnet",
      "org": "OpenRCA",
      "accuracy": "11.34%",
      "date": "2025/1/23"
    }
  ],
  "paper_total_cases": 335
}
--- stderr ---
~~~~

### A3-Market-count

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:10:06 +0800  结束 2026-12-04 03:10:06 +0800  退出码 0
--- stdout ---
{
  "all_rows": 70,
  "valid": 70,
  "zero": 53,
  "partial": 14,
  "full": 3,
  "missing_score": 0,
  "invalid_score": 0,
  "missing_keys": 0,
  "row_width_issue": 0,
  "duplicate_row_ids": 0,
  "duplicate_row_task_keys": 0,
  "strict_accuracy_percent": "4.29",
  "sha256": "2c45a455b133d46f38cd057331b4fb05bd371308c19ed8db0ab060435c024d47"
}
--- stderr ---
~~~~

### A4-diff

~~~~text
$ git diff --check
开始 2026-12-04 03:15:07 +0800  结束 2026-12-04 03:15:07 +0800  退出码 0
--- stdout ---
--- stderr ---
~~~~

### A4-register

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:14:58 +0800  结束 2026-12-04 03:14:58 +0800  退出码 0
--- stdout ---
refs/CARD-003-data-and-openrca.md 993f0b9fbe8e77d04dd2e646bb76ad32e720cd7133db7615353f79af9326b529
data/MANIFEST.sha256 6c1812779bc06012d171c5231e25f217c67dc77c1293c7c990963757dcf82be7
| DATA | DATA-CARD-003-v1 | 6c1812779bc06012d171c5231e25f217c67dc77c1293c7c990963757dcf82be7 | 本机已核验 BGL 与 Snowset |
--- stderr ---
~~~~

### A4-status

~~~~text
$ git status --short --untracked-files=all
开始 2026-12-04 03:15:03 +0800  结束 2026-12-04 03:15:03 +0800  退出码 0
--- stdout ---
 M authority/REGISTRY.md
 M data/MANIFEST.sha256
?? refs/CARD-003-data-and-openrca.md
--- stderr ---
~~~~

### A9-check

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe tools/check.py
开始 2026-12-04 03:15:17 +0800  结束 2026-12-04 03:15:24 +0800  退出码 0
--- stdout ---
[OK] ENV：LOCK-BOOTSTRAP-v0.1，0 个包，Python 3.11.9
[OK] DATA：DATA-CARD-003-v1，2 个文件
[OK] CODE：干净，HEAD cc7c0e3 是 v3-card-001 的后继
[OK] AUTH：AUTHORITY v3.2；20 条规则都有检查方式
[SKIP] RES：还没有结果文件
[SKIP] TRACE：number_trace.csv 为空
[SKIP] REPORT：没有 report/*.tex
汇总：OK 4，WARN 0，DRIFT 0，SKIP 3；阶段 G0
--- stderr ---
~~~~

### A9-scope

~~~~text
$ D:\projects\rollouttrace\.venv\Scripts\python.exe -B -
开始 2026-12-04 03:15:50 +0800  结束 2026-12-04 03:15:50 +0800  退出码 0
--- stdout ---
Pre-staged ignored card copy byte-identical: True
files: ['authority/REGISTRY.md', 'authority/cards/CARD-003.md', 'data/.gitignore']
outputs: ['authority/REGISTRY.md', 'data/MANIFEST.sha256', 'refs/CARD-003-data-and-openrca.md']
Worktree clean; data/raw has no tracked entries.
--- stderr ---
~~~~
