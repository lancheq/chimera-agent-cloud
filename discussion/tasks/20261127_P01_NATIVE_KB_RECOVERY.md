# P01-NATIVE-KB-RECOVERY · 原生 CPU 复验与知识快照恢复

[公开版省略逐例记录；汇总与机制结论保留。]

## 裁定与已知证据

- `p01-st57-ab-20261127-1601` 终报 BLOCKED。镜像 A/B 六项余弦均相同且低于 0.999。此证据支持 5.7.0 单包未恢复向量准入，适用范围限于所报设置与样本。余弦相同不证明两个编码路径、完整向量或全库相同。上轮 5/5 导入、47 项 G1T、49/49 源码均为待回读的技术回报，正式 stdio、指南召回与清单负例 NOT_RUN。三次启动、24 分钟。[原任务卡](20261127_P01_ST57_KNOWLEDGE_AB.md)
- **冻结边界偏差。** A/B 首轮打开冻结 staging 副本，Chroma 写入后被知识摘要守卫拦截。把该副本及首次日志标记为受影响、只读保留，不作接续输入。后续在临时副本运行并还原的声明须以各轮读挂载、来源及前后全部指纹核对。在独立隔离证据闭合前，六项结果仅用于诊断与本轮优先级。规划已重算服务器 S2/v4 原清单和原几何报告摘要，与登记相符。Mac 日志和完整 48 项未独立回读。
- 当前服务器 `d208-PowerEdge-R740` 为原生 x86_64，PATH 内未找到 Docker、Podman、Apptainer、Singularity。已回读 `/home/hedongze/venvs/chimera_access/bin/python` 为 CPython 3.11.15，六项知识依赖精确匹配 S2/v4（Chroma 1.5.9、ST 5.7.0、Transformers 4.57.6、Torch 2.6.0+cpu、NumPy 2.4.6、rank-bm25 0.2.2）。该环境启用了系统 site-packages。执行前核实际导入路径和解释器环境，不把历史环境结果当目标镜像证明。
- 延后直接回退 Transformers。4.57.6 要求 Hub >=0.34,<1.0，5.12.1 要求 Hub >=1.5,<2.0。可另立依赖栈对照，不能当作现有闭包下的单包消融。[4.57.6 依赖](https://raw.githubusercontent.com/huggingface/transformers/v4.57.6/setup.py) · [5.12.1 依赖](https://raw.githubusercontent.com/huggingface/transformers/v5.12.1/setup.py)

## 卡内连续执行

1. **证据和隔离预检。** 若现有授权可读，核 MAC 私有 `st57-knowledge-ab/` 的回执与日志，逐轮记录误写、摘要守卫拦截、后续输入是否可独立复原；缺材料标 UNVERIFIED。后续取服务器[原清单](../../output/s2_knowledge_snapshot_20261113_v4/manifest.json)为父来源，完整比对 corpus 8、encoder 13、reranker 27 项和[原报告](../../output/s2_knowledge_snapshot_20261113_v4/vector_compatibility.json)。源资源只做读及摘要，从已验原件新建冻结副本及彼此分开的临时工作副本、回执目录。可用时只读挂载冻结副本。Chroma 读写指向测试临时副本，见证脚本和几何脚本不得直接打开源库或冻结库。先用隔离合成副本验证误写或摘要变化会在继续前拒绝。冻结资源前后全哈希，若有变化立刻停本路径、保留证据，禁止用修复后摘要替代失败现场。
2. **原生参考短测。** 运行六样本固定几何及分段计时，记录原始 manifest 与 record ID/QA 摘要、语料长短、线程/批次、有限性和维数。复用[几何筛查](../../tools/validate_knowledge_geometry.py)，在现有 S2/v4 版本组只读计算，结果标 `NATIVE_REFERENCE`。若原生参考未达到 6/6，先记录并在限额内排查源资源、依赖导入或算子差异，参考未闭合停在重建门。
3. **目标环境短测。** 只用已经获准使用且本地已有的镜像运行时或隔离环境物料。优先 SDK 对齐的 5.6.0 镜像锁，因为 5.7.0 升级尚无收益证据，避免将实验镜像自动晋级。若可建立原生 amd64 目标环境，核 Python 3.11、六项知识包精确版本与 wheel 证据（含 Torch CUDA 构建但在 CPU 计算）、编码器、reranker、可影响编码的已锁 NumPy/Transformers/Hub/tokenizers 等实际确认包和导入路径。宿主环境只能标 `TARGET_STACK_HOST`，同镜像原生运行才标 `TARGET_IMAGE_NATIVE`。无完整本地物料则列出精确缺项、是否需获准传输或运行时，止于 `NATIVE_REFERENCE`，现有主机 CPU 无需 GPU。目标六样本几何仍未过时，用含短长文本的确定性最多 32 条做分段吞吐测试。预算预测使用代表不同长度的最慢有效批次及初始化，乘 1.5 余量，并单独预留独立校验和交付时间。若目标几何达标，制作同字节独立清单与新报告，跳过重编码。
4. **目标闭包和预算都过门时，单次全量。** 仅在步骤 1–3 闭合且二者确证后，允许在卡内按[既有流程](../../reports/ROUND2_S2_FULL_SCOPE_ACCEPTANCE_20261113.md)在新工作副本上重编码 2,889 段文档加 428 条 QA。原始正文、record ID、元数据、QA 顺序、权重与检索配置保持一致。用[全量写入复核](../../tools/check_rebuilt_knowledge_vectors.py)独立核对顺序和写入，再在已冻结的新候选上通过六样本 ≥0.999。复用或重建成品分列，单独登记新清单和报告，不更换 S2/v4 或生产锁。本机若已有合规的目标容器和同一配对，则在总预算内继续[前卡入口回归](20261127_P01_KNOWLEDGE_ENV_REBIND.md)的 stdio、召回/缓存和清单负例；只有宿主环境时交付待验快照，容器准入保留 NOT_RUN。
5. **一次性交付。** 写入服务器私有 `output/p01_native_kb_recovery_20261127/`（目录 700，文件 600）。交付 `report.md`、`handoff.json`、环境与导入回执、审计与前后摘要、六样本几何和吞吐计时，以及适用的新快照/报告与独立复核。明确 `NATIVE_REFERENCE`、`TARGET_STACK_HOST`、`TARGET_IMAGE_NATIVE` 各自的完成门，若止步列明缺少的具体物料和预算。Mac 原数据、源码、冻结夹具和公开仓库保留原状。

## 预算与权限

总墙钟 120 分钟，单实例 4 CPU、8 GiB RAM，额外磁盘上限 10 GiB，零 GPU、零 GGUF、零患者/GT、零模型生成。短测与必要复验共用总预算，完整重编码最多一遍，若不能预留独立校验即不进入全量。零外部下载、零跨机传资产、零 sudo、零系统运行时安装、零镜像构建。可在独立路径只读复用现有解释器/经核物料并修复局部测试封装。任何冻结资源被写，立即隔离并停止受影响路径。新环境准入或传输、GPU、生产配对及平台操作各保留原授权门。
