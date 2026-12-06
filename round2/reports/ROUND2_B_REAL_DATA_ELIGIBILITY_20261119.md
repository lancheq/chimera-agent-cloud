# B-DATA · B 线真实时间资料资格证据核查

2026-11-19，北京时间 · 只读交付，待规划审查

**T1、T2、T3 的真实时间资格继续 HOLD。** 新查到的作者摘要明确说，病例由既有档案按泌尿科医生决策时的资料回顾重建。它提供了历史可得性设计的出处。当前可见材料仍缺少适用于本地 Phase2 的版本绑定、逐任务冻结事件和合法输入路径的可得性证明。三任务的时间合格分子及可比对覆盖仍为 **UNKNOWN**。建议规划先找发布负责人核实最小合同，并可独立审查 T1/T2 的无日期 B 合成接线提案。 [作者摘要](https://urosource.uroweb.org/272206/abstract) · [逐任务来源资格](../output/b_data_eligibility_20261119/task_source_eligibility.md)

## 新证据改变了什么

- **T1** 的官方任务是活检确认前的决策。既有 8.25 版本差异汇总支持移除当前活检所得病理键的类别约束。原公告未重新取得，这个旧版本差异也无法认证 Phase2 的 `enc_date` 或 PSA 样本日期。**T2** 的官方任务在活检后进行管理建议，允许 T2 活检病理。仍缺实际冻结事件、面向目标角色的报告版本可得性，以及同观察的样本、方法和单位证明。 [官方 T1](https://chimera-agent.grand-challenge.org/task-1-mri-only-diagnostic-decision/) · [官方 T2](https://chimera-agent.grand-challenge.org/task-2-mri-biopsy-risk-stratification/)
- **T3** 的官网材料和 P047 摘要所述 BCR 端点口径有差异。当前 Phase2 的端点版本、独立的结局时间零点、预测输入截止和手术病理报告可得性均待发布方确认。T3 纵向分支显式跳过，保留自身 MRI、两类病理、既往 notes 与家族史权限。合同无 T3 lab/trend，复发、随访和删失信息留在结果侧。 [官方 T3](https://chimera-agent.grand-challenge.org/task-3-prostatectomy-pathology-prediction/) · [P047 方法](https://urosource.uroweb.org/272206/abstract)
- **来源覆盖已登记。** Phase2 的 T1/T2/T3 各 195/153/75 条版本记录，S2 的 423/423 通过字节来源、路由和初始权限绑定。旧版与 Phase2 分开计算。B01 的 66 标记、59 版本记录及 29 保守组只说明历史选中 T1 范围，不能形成日期或成对可比的全池分子。 [来源与风险组](../output/round2_data_pool_20261113_v2/summary.json) · [适配预检](../output/s2_official_input_preflight_20261113_v2/summary.json) · [B01](ROUND2_EVIDENCE_RECOVERY_FEASIBILITY_20261117.md)

待规划核实的最小问题已按责任方列出。组织方或委托的数据保管人需给 release ID/包摘要、index 事件、精度及同日规则。原来源负责人只需证明拟纳入路径的观察语义与历史可得，可用快照级 as-of 成员证明或相对顺序。T3 另需端点版本与输入截止关系说明。当前未定位到具备这些内容的可读正式发布合同，未进入账户下载区，也未对外发问。 [待问对象与证明](../output/b_data_eligibility_20261119/task_source_eligibility.md)

## B 能继续审查的范围

可以先审查 T1/T2 的合成接线。真实日期缺失时，有绑定明确的 as-of 证明才可准入相应原件，保留两个合法来源的不同记载。有同观察及口径证据才标“未裁冲突”，其余保留为不可比来源。禁止排序、推导变化或裁定真值。安全视图要在初始渲染和工具进入决策状态之前生效。无法安全分割的块整体扣留。仍需逐段回读真实 B 入口、最终发送、模型对两条记载的实际处理与结果承接。B 的真实 stdio＋合成消费者通过，以及 A 路真实生成，均有各自的验收范围。 [拟最小范围](../output/b_data_eligibility_20261119/minimal_scope.md) · [B-MCP-SDK](ROUND2_B_MCP_SDK_PLANNING_REVIEW_20261118.md) · [A-G2 规划验收](ROUND2_A_G2_ADAPTIVE_HOST_SMOKE_PLANNING_REVIEW_20261119.md)

正式 GT 盲抽查仍待证明和单独审批。条件草案保留原上限 18 个 Phase2 版本记录，每任务最多 6 个互不复用的风险组。T3 缺证时保留跳过，最高范围为 T1/T2 共 12 个。实际选样、临床工具、真实生成、GPU、病例源文件读取、临床下载和平台账号操作均为 0。既有 8.25 报告读取时显示了一条历史逐例说明，仅其聚合信息用于核查。官方索引和 Zenodo 登记的访问限制已登记。B-TIME 原交付保持原状，未改源码、配置、数据或共享队列。F06 与 G2-CASE-PILOT 保持独立。无后台任务，无需等待。 [机器可读交接](../output/b_data_eligibility_20261119/handoff.json)
