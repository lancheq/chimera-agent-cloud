# P0-2 · P01-OFFLINE-STAGING · 实机、资产与候选镜像

[公开版省略逐例记录；汇总与机制结论保留。]

## 进场与实际执行

1. 请求可访问构建宿主的已有持有人执行 [实机与 phase 回执卡](20261119_P01_BUILDER_PHASE_RECEIPT.md)。当前服务器缺 Mac 直连时，留下回执地址与明确缺口，先做服务器可独立完成的配对和 staging 清单。已经完成的公共规则、历史台账和旧容器调查直接复用。实际 Mac 版本、空间、builder driver、`linux/amd64` 能力、所需基础镜像/cache 身份和测试回执要从现场读取。确认二轮具体 phase ID、运行模式 `exec`/`invoke`/`batch`、硬件、内存/VRAM、scratch、运行时限、模型安装路径和账号可用操作，未有当前证据登记 UNKNOWN；勿依据旧 9 月档推断。
2. 在服务器读取现有 v15 镜像与模型归档，核对实际路径、大小、OCI 配置 digest/image ID、已知逐资产指纹、需要的文件与当前模型 GGUF/本机服务/冻结 RAG 的 identity。优先使用可信回执和轻量元数据，必要时最多单次串行流式读取每个旧包，≤1 个 CPU 作业，避免并发 I/O 或把大归档完整复制到临时目录。历史 v15 作为 ABI、入口和构建快照对照，不作为候选代码替代；无法绑定旧模型包内的必要成员时记录可验证差异。当前构建所需版本以 `reports/ROUND2_P01_PROFILE_DECISION_20261119.md`、`output/g2_case_pilot_20261119/remaining/batch_lock.json`、原生服务和模型指纹为依据。模型部署许可、平台适配和可归档方式仍要校验。
3. 建 `output/p01_offline_staging_20261119/`，只用独立上下文和新镜像标签。生成配对清单、干净的 build context 或配方、依赖与 base 镜像指纹、模型资产挂载清单、预算和测试命令。排除病例、GT、逐例 trace、私人配置、凭据、`.git`、AppleDouble 和私有试跑启动器。通用候选只有一个 `P01-PROD-CANDIDATE-V1`，以文档和机器可读清单为准。B、C02、Reflection/atomic、predictor、few-shot、影像附加取材与最终诊断覆写按候选裁定冻结。T3 的 Socket 形状可用无患者固定夹具测试，`months_to_recurrence` 数值逻辑仍为 HOLD；禁默设 60、移除字段、绕过验证或回退旧版。正式目标 phase 和配对确认后并有可用 builder 时，基于本地／已有 cache 构建本地候选并记不可变 digest。有需要新下载、大规模传输、空间预算扩张或账户操作则记阻断，等待批准。
4. 用上一轮的防坑矩阵执行实际离线容器检查，包含 `linux/amd64`、ELF 与 glibc/AVX2、依赖和模型离线加载身份、非 root 和 `/input`、本机模型与官方 MCP stdio、隔离无外网、三个任务各两个平台 Socket 的真实入口与 Schema、错误清理与跨例隔离。优先先冷启动及零生成／固定响应检查，区分真实模型加载与推理。之后的三任务有限真实离线验收用三个固定无患者夹具；核对一次 35B 实例、单 GPU、单并发、每任务最多 12 次真实发送/3 信息单位/195,072 预留 token，总 36 次/9 单位/585,216，≤30 分钟 GPU 墙时，上线前交规划确认可用显卡和新生成预算。独立登记由 T3 数值 HOLD 阻断的生产晋级。无 phase 证据可以准备独立上下文和先行通用防坑验证，目标镜像标记条件状态。

## 交付

`reports/ROUND2_P01_OFFLINE_STAGING_20261119.md` 与 `output/p01_offline_staging_20261119/` 下的 `handoff.json`、模型／镜像配对、现场及 phase 回执、构建配方、context 指纹、实际镜像 digest 和离线回执。缺一个条件时交付已完成的实物和精确缺口。报资源、构建用量和背景活动。平台上传、正式 validation 和生产晋级另行授权。
