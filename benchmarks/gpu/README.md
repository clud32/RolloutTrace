# CARD-007-D 修订 3 内部 CUDA 对照

在仓库根目录用 Python 3.11 运行 `python -B benchmarks/gpu/test_prepare.py -v`。检查历史目录、运行号、重复、冲突及越界链接。无权创建链接的 Windows 主机在链接分支使用模拟。

`python -B benchmarks/gpu/prepare.py YYYYMMDD-HHMMSS` 只给现有 7D 运行目录生成一次本地候选副本。脚本核对本地制卡清单和历史 11 项摘要，仅替换启动器的目录、同机冲突与锁检查。运行号必须与后续云端目录完全一致。它不传输、不启动、不占用 GPU。

实际重放还要求负责人授权、独占与空闲证据、资源复检和唯一启动登记。满足卡面第五节全部条件后才可将候选副本与新摘要送入本轮 GPU 根目录。正式输出名限定为 `paired3`。历史[公开计时复算](../../refs/CARD-007-D/README.md)与新测分开。
