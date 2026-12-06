# P01-COLIMA-ZERO-GEN · 不可变镜像内零生成验收

[公开版省略逐例记录；汇总与机制结论保留。]

## 证据和固定项

宿主回报 44 passed、5 failed、27 errors。失败和收集错误与缺少 ChromaDB、OmegaConf 等已装依赖有关，保留为宿主环境诊断。镜像结果单独登记。规划独立重算：当前工作区 48/49，唯一失配 `src/chimera_agent_baseline/agent/graph.py`；服务器冻结 staging 49/49。测试以当前已经构建的原 Colima 对象为准。

- 镜像 `p01-prod-candidate-v1:staging-20261120`，预期 config ID `sha256:2e791f690d5410dba723abda4118331b7a6b0c80a09ffae5a1ea6212ca8a0f3c`。
- Mac 构建时的 `requirements.lock` 预期 SHA-256 `1b8e715a2cf8cdad8950c2c286d3370c52d647af7877f2cdfcb19e583592ed70`。逐项验镜像内已安装版本，并单独核对六项知识运行依赖。由基础镜像提供且未列入锁的包另记来源。
- 归档来源：[前置回执](../../reports/ROUND2_P01_PRECHECK_RECEIPT_20261126.md) · [构建回执](../../output/p01_image_build_20261120/handoff.json) · [现有 staging](../../output/p01_offline_staging_20261119/context/)。
- 保持当前工作区 `graph.py` 原样。后续按冻结 staging 构建时复核源码锁；若选择吸收当前工作区的文件差异，另立镜像版本与配对回执，重新验收改动影响范围。镜像重新构建后重新记录 digest，并针对实际配对验收。

## 执行范围

1. 在 Mac 已有 Colima profile 核对镜像 config ID、`linux/amd64`、容器 UID/GID 和源码锁。用镜像默认 PATH 对应的解释器记录 `sys.executable`、sys.path、关键模块实际位置和发行包元数据。验收覆盖 `inference`、`reasoning_align` 和 `chimera_agent_baseline` 来自镜像的 `/opt/app` 或 `/opt/app/src`。用实际构建锁核对包版本。若镜像解释器自带 pip，再附 `pip check`。
2. 组装一个独立的验证目录。只纳入 `tests/test_knowledge_access.py`、`tests/test_phase2_acceptance.py` 以及后者导入的 `tools/phase2_acceptance.py`、`tools/review_phase2_acceptance.py`，留各文件 SHA-256。两份测试共六项，先验收这一组。若没有 pytest，复用已经取得且可核验的本地测试工具，限 pytest 及镜像中缺失的测试专用纯 Python 依赖。测试依赖目录不得包含同名运行时发行包或模块，不挂载整套宿主 Python 环境。不向镜像运行时解释器安装包。用临时目录和镜像内配置原件满足 test helper 的 `ROOT/configs` 寻址；测试输出和缓存落临时目录。
3. 用独立临时容器和只读验证输入，显式覆盖入口到镜像自身 Python 执行。容器禁用网络、不挂 GPU、不挂真实病例、GT、GGUF、Socket 或宿主源码。仅运行经前项复核的测试节点。保留测试收集名单、通过/失败/收集错误、首个异常、完整日志、退出码与资源回执。若测试能通过伪装包或错误导入路径得到绿灯，按验收不通过处理。可以在同一任务预算内修正合成测试工具或临时路径并有限复验；运行时源码、配置、镜像和依赖版本按既有锁保全。
4. 完成后核对原镜像 ID 与镜像内源码未变。该验收只覆盖镜像内依赖和指定合成契约。正式入口、同镜像 GPU 冷启动、真实 T1/T2/T3 容器输出和平台提交另有验收门。

## 资源、停点与交付

- 容器测试最多两次启动含失败与复验，最多 4 CPU、8 GiB，累计容器测试墙钟上限 30 分钟。0 真实病例、0 GGUF、0 GPU、0 实际模型生成。普通测试环境问题在卡内处理，合成日志集中一次回报。
- 镜像身份不互认、运行时包缺失或被宿主覆盖、需新增下载或修改冻结样本、任何真实数据接触、越权、预算已耗尽即停受影响步骤。回执区分依赖闭包、测试工具和功能断言。
- 交付 Mac 私有新目录 `/Users/lancheq/Desktop/项目汇总/CHIMERA-agent-P01-20261127/colima-zero-gen/` 下 `handoff.json`、`report.md`、夹具/测试哈希清单、镜像回读及测试日志。回报绝对路径、镜像指纹、总耗和三种门的状态。避免重新跑宿主失败组，Apptainer 等获准软件来源或管理员供包，不与本卡捆绑。
