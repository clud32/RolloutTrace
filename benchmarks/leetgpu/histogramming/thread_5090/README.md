# 在同一 CPU 配额下比较主机复制线程数

复用 [F 的 Histogram 接口](../host_5090/README.md)，按 [实验计划](010-G-plan.json) 测量四行主机结果就绪的完整时间。仅调进程内 CPU 并行度。原 E 网格、CUB、输入类型、设备、上限和显卡内核保持一致。无需历史工作目录或原始日志。

## 从 Git 构建与自检

需要干净 Git 检出、64 位 Python 3.10 以上及 NumPy。以下命令不调用 CUDA，不安装依赖。冻结前仅能创建 dev 包。固定包核验选择记录及开发源码，重现时使用仓库内既有线程选择。

```bash
set -eu
src=benchmarks/leetgpu/histogramming/thread_5090
work=$(mktemp -d)
python -I -B "$src/test_threads.py"
python -I -B "$src/pack.py" "$work/dev.tar.gz" --mode dev
python -I -B "$src/pack.py" "$work/fixed.tar.gz" --mode fixed
sha256sum "$work"/*.tar.gz
```

## 显式运行

条件沿用 F。Linux x86-64，单张可见 RTX 5090、170 SM，nvidia-smi，CUDA 13.0.88、CUB 300001、cuobjdump、C++17，Python 3.11、torch 2.12.1+cu130、NumPy 2.2.6。预期默认 104 线程，cpu.max 为 2500000 100000，至少 24 个可用逻辑 CPU，CPU 频率和控制组可读。建议至少 5 GiB 空闲显存、4 GiB 可用主存、约 512 MiB 锁页和 512 MiB 可执行磁盘余量。变化的硬件或库可能无法通过身份检查。

仅在已明确授权的设备和时间范围运行。work 是包所在绝对目录，跨机复制后先复核压缩包 SHA-256。GPU_HASH 为指定 GPU 的 UUID 去换行后的 SHA-256，UNTIL 为单独授权的截止 Unix 秒。必须预留 CPU 重建及回传时间。每个阶段串行在不同私有目录执行。选择 dev 运行五个开发进程，复算选择，另选 fixed 在四个新进程复现冻结值。不要直接调用内部子进程。

```bash
: "${UNTIL:?authorized deadline required}" "${GPU_HASH:?select GPU}"
stage=dev
cd "$(mktemp -d)"
tar -xzf "$work/$stage.tar.gz"
(cd payload && sha256sum -c SHA256SUMS)
python -I -B payload/trial.py verify
budget=$((UNTIL - $(date +%s) - 240))
test "$budget" -gt 60
timeout --kill-after=15s "${budget}s" python -I -B -u payload/trial.py "$stage" --until "$UNTIL" --device-hash "$GPU_HASH" >measure.out 2>measure.err
python -I -B payload/analysis_cpu.py results "$stage" --inputs >regenerated.json
```

保留进程退出码、实际编译依赖、原始 results 和两个输出文件。每阶段仅编译一次。每子进程校验动态库和指令身份，单独检查三次资源。CPU 复核只需最后一行命令，省略 `--inputs` 可跳过数组重建，仍检查跨进程匹配、数据和过程完整性。遇错误保存现场并停止，不向失败目录补写测量。

## 如何解释差值

- 每进程导入 torch 后、生成张量前，对开发或已选配置只调用一次 [torch.set_num_threads](https://docs.pytorch.org/docs/stable/generated/torch.set_num_threads.html)。默认组不改变线程数。选择组与默认组使用相同的单线程锁页输入哨兵预填、独立回传行和非默认流。全量探针使用 F 的填充与校验。CPU 限流统计来自 [Linux 控制组](https://docs.kernel.org/admin-guide/cgroup-v2.html)，包含同组其他活动，不能作为单个请求的耗时。
- 正式计时包含普通数组到锁页槽的复制（如有）、复用等待、传入、计算、传回和所有活动流同步。每批摊销为整窗同步墙钟除以四。计时外检查主机源、最后使用的各槽、设备预载校验副本和所有结果。无驻留成绩并入。
- 开发用新种子、双槽、两分布各 3 个种子和两实现，先取各自四轮中位数，再按 12 个条件等权取几何平均，低者入选，同分取较少线程数。正式使用另 12 个种子，前半程默认在前、后半程选择在前。每种子每方法各模式四次，按各自中位数计算 1 − 前者 / 后者，汇总配对降低中位数及两半胜数。至少 10/12 胜且配对中位数为正才称本轮持续领先，低于 1% 的优势记作微小。
- 比较跨线程与模式的完整路径时同时展示给 CUB 同样配置的结果。判断计数实现本身时只比较相同线程和模式。偏斜组由 [BGL 频数表](../batch_5090/010-D-bgl-profile.json) 构造，未保留时序或原始日志，实验范围不含解析、查询或模型。
