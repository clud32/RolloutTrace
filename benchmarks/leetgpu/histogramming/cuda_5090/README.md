# 固定 256 桶的 CUDA 计数与同机复测

面向 Linux 上的一张 RTX 5090，输入为连续 CUDA int32 一维张量，0 到 500,000,000 个元素。输出为同设备连续 int32[256]。负数与大于 255 的值忽略，空输入覆盖为零。对齐到 16 字节时用 int4、单独处理尾部，其他连续切片用标量读取。按线程编号分配带填充的共享副本。网格按 SM 数量确定，不读取输入分布、种子或历史结果。

## 接口

用包内编译选项编译 histogram.cu，头文件 configs.inc 由 candidate.declarations() 生成。编译命令及哈希记录在每个阶段 results/compile.json。调用方负责在所传流上准备张量并同步。示例在已导入 torch、candidate 并取得 x、out、stream、lib 和冻结配置 cfg 后执行。lib 用 candidate.load 加载，stream 为该 GPU 的非默认流。

```python
sms = torch.cuda.get_device_properties(x.device).multi_processor_count
size = candidate.workspace_bytes(cfg, sms)
with torch.cuda.stream(stream):
    tmp = torch.empty(size, device=x.device, dtype=torch.uint8)
    count = candidate.Bound(lib, x, out, tmp, stream, cfg)
    count()
stream.synchronize()
```

保持绑定对象存活到流完成。绑定时校验设备、类型、长度、连续性、地址和工作区。每次调用同一个 C 入口，原子合并的输出清零在调用内，矩阵方案在调用内完整覆盖临时区再归并。选择配置见 freeze.json，所有规模使用同一参数。候选与 CUB 都经 ctypes 预绑定。实际调用、启动检查、写回、结束事件及流同步计入墙钟。CUDA 事件用同一流，毫秒乘 1000 为微秒。预填、额外正确性检查、输入构造、传输、预绑定、预分配与库编译在计时外。每个进程的最先调用在 edges.jsonl，可能含上下文或编译开销。每种子首调和两次预热单列。

## 离线与复算

仓库根可用 python -I -B benchmarks/leetgpu/histogramming/cuda_5090/test_offline.py 运行 CPU 检查。封包从干净提交取本目录和未改的 B 计时、CUB、题目源码。实机操作仅限发卡授权，每阶段使用单独目录。开发阶段仅用 1015 至 1017，主组 15 个值，两个偏斜输入各 5 个值。冻结后 first、repeat 和 extend 各使用新进程，repeat 从逆序实现列表开始左转。每次仅运行一次。

在已核对包摘要的正式解包目录，用 python -I -B payload/audit.py results first 复算原始样本。重复组用 repeat，扩展用 extend。加 --inputs 可用 CPU 重建完整输入并逐一核对摘要和桶，需足够主存。独立重建在有余量的机器上进行。脚本不加载 GPU 库。普通模式按已记录参考值复核，校验原件摘要后结合重建结果使用。保留每个样本，重复零数组只算一份输入。仅可报告此次同机同场结果。
