# P01-PROFILE 三任务离线候选与生产准入裁定

2026-11-19，北京时间。内部规划。A-F06-RECHECK 已通过真实预算停止、诊断、填表和双 Socket 工程验收。首批 G2-CASE-PILOT 三个冻结病例均有完整推理和双 Socket，T2 的冻结 RAG 回执进入诊断。正式裁定为唯一受控生产候选 **P01-PROD-CANDIDATE-V1**，现阶段允许独立离线 staging。生产晋级、T3 数值和正式 validation 仍为 HOLD。[候选锁定清单](../configs/p01_prod_candidate_v1.lock.json) · [私有首批验收](ROUND2_G2_CASE_PILOT_BATCH_PLANNING_REVIEW_20261119.md)

| 门槛 | T1 | T2 | T3 | 正式裁定所需 |
|---|---|---|---|---|
| D01 控制 | Adaptive v2 正式入口宿主验证、自然停止 | 同链宿主验证、观察后改订 | 同链宿主验证、改订；A-F06-RECHECK 在派发前预算停止并进入诊断 | 冻结共享入口、逐任务 profile、合法动作集合及耗尽后的停止合同 |
| D02 审核 | 试跑不启用 Reflection/atomic | 同 T1 | 同 T1 | 结构化纠正需可认证来源、审核与最终写回绑定；G1R 已有合成边界，生产批准待裁 |
| D03 边界 | 任务许可初始输入与工具，暂不启用 predictor/few-shot/额外影像 | 同基础约束，T2 资产身份单列，不授权覆写 | 修复后窄字段准入、本任务工具；禁结局与跨任务取材 | 逐任务审核权限和数据身份，独立证明额外取材收益和写回授权 |
| D04 证据 | 试跑冻结 RAG，与 C02 分列；B 候选关闭 | 同 T1 | B 纵向显式跳过，与合法术后病理/既往工具分列 | B-DATA 证据和 B-TIME 安全视图验收。缺可靠时间时仅评估合法来源与并列保留未裁冲突，不给出趋势；C02 另需获准消费证据 |
| D05 输出 | `biopsy_decision` 来自结构化表单。理由、confidence、变量权重和工具使用顺序按官方 schema 投影 | `treatment_recommendation.primary` 来自结构化表单。理由侧同样只按 schema 投影 | 保留 `event`、`months_to_recurrence` 接口。理由来自 `free_text`。时间字段只准无患者夹具形状测试，真实数值晋级 HOLD | 禁用 predictor/后验权重及置信度重写。每任务验两份输出；T3 不能指定固定 60 或以观察随访填补 |
| D06 计量 | 实例原生精确计数与 HTTP 对照 | 同 T1 | 同 T1 | 计量随实际镜像 SDK、模板及 slot 复验，模型用量、工具成本、墙时分账 |
| D07 审计 | 输入、工具、决策、最终结果私有持久化 | 同 T1 | 同 T1，原件与准入视图分开 | 验收失败导出与非 root 的审计挂载、退敏公开规则 |

基线为 [A-G2](ROUND2_A_G2_ADAPTIVE_HOST_SMOKE_PLANNING_REVIEW_20261119.md)、[A-T3-INPUT](ROUND2_A_T3_INPUT_UPLOAD_PLANNING_REVIEW_20261119.md)、[B-TIME](ROUND2_B_TIME_PLANNING_REVIEW_20261118.md)、[B-MCP-SDK](ROUND2_B_MCP_SDK_PLANNING_REVIEW_20261118.md) 与 [G1R](ROUND2_P01_G1R_PLANNING_REVIEW_20261118.md)。A-G2 的 15 次真实生成是无患者工程证据，不能认证真实病例、生产机制覆盖或性能。

## 离线候选和生产缺口

- **D01/D05/D06/D07 入离线候选。** 冻结 Adaptive v2 控制与预算停止、共同诊断、正式表单和两路 Socket、原生计数与私有审计。以零生成与隔离验证先行。现场的病例专用投影许可、只读工具筛选和监督器属于首批试跑材料。生产验收需要通用的任务权限配置和平台官方入口。核验失败应在输出前明确拒绝，并保存私有事后证据。
- **D02/D03 按已验范围。** 保留 T3 目标排除、原任务工具许可和共同 Guard。Reflection/atomic、predictor、few-shot、额外影像和诊断覆写继续待单项验收。T3 预测时域及实际随访分开记录；当前证据仅支持接口与流程，时域依据与校准仍待研究。
- **D04 的开关。** 保留已冻结的指南 RAG。单例工程证据支持回执进入诊断，应用正确性由 P0-1 逐层复核。C02 保持关闭。B 线按用户指示暂停，已完成的 B-DATA/B-TIME 保留作讨论依据。T1/T2 的无日期来源范围、可比性及 UNKNOWN 规则等待会审。T3 纵向保持显式跳过，合法的任务工具独立保留。[资格报告](ROUND2_B_REAL_DATA_ELIGIBILITY_20261119.md) · [隔离方案验收](ROUND2_B_TIME_PLANNING_REVIEW_20261118.md)

工作树基线 `7301642d0eedda2f143ba44b93d42f948249d813`，逐一匹配首批冻结 49 项可执行源码指纹，24 个 AppleDouble 项排除。锁定 Qwen3.6-35B-A3B-UD-Q4_K_M、对应 llama-server、SDK 模板及冻结 RAG manifest 的 SHA-256。v15 只作 ABI 与路径基线，生产镜像配方、资产归档成员、发行许可及 phase 环境仍需实机回执。初期 staging 零新增生成。后续离线真实三任务预算待核，最多三份无患者固定夹具、每任务 12 次请求／3 信息单位／195,072 预留 token、单 GPU 单并发，整批最多 36 次／585,216 预留 token，30 分钟 GPU 墙时。[候选锁定清单](../configs/p01_prod_candidate_v1.lock.json)

由独立《P01-UPLOAD-PREP 构建与平台前置》执行实物 staging 和离线准备，环境持有人核对 Mac/phase。原《主会话》保留完成状态。正式 validation 仍需 B 正式范围、T3 输出语义、同一镜像／模型／profile 离线通过和平台机会确认。[独立接续卡](../discussion/tasks/20261119_P01_OFFLINE_STAGING.md) · [前置调查](ROUND2_P01_UPLOAD_PREPARATION_20261119.md)

真实工程结果见 [A-F06-RECHECK 规划验收](ROUND2_A_F06_BUDGET_RECHECK_LIVE_PLANNING_REVIEW_20261119.md)与同批私有 G2 验收。[构建前复盘](ROUND2_P01_PREBUILD_PLANNING_REVIEW_20261119.md)更正了 T3 点估计首次出现的阶段，并记录实际 staging 与 AVX2 兼容要求。旧 native SHA 保留为已验参考，新二进制经签署与重验后另登记。Docker 后续由用户转交[唯一提示词](../discussion/tasks/20261119_P01_DOCKER_BUILD_HANDOFF.md)。依赛事规则，训练集结果和个案材料留在本机。
