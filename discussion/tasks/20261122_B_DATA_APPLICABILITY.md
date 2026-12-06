# P0 B-DATA-APPLICABILITY · Phase 2 真实数据适用性

[公开版省略逐例记录；汇总与机制结论保留。]

## 本卡启动范围

用户人工转交后可先做只读合同核对和历史汇总复核。读取统一决策报告，再复用下列已有结论，逐项登记新增证据或准确的证据缺口。上游已核的网页、P3、B01 与隔离候选仅作输入，无需重复综述、全库扫描或重新运行合成矩阵。

- [11-21 接收与 schema](../../reports/ROUND2_PHASE2_SCHEMA_INTAKE_20261121.md)及接收批次 `/home/hedongze/CHIMERA-agent/data/round2_materials_20261121/train_release_transfer/20261121_104011_78d1168e/` 的 `MANIFEST.json`、`SHA256SUMS`、`VERIFY_RECEIPT.json`。本阶段只读这些传输元数据，沿用已验证的逐文件结果。
- [既有真实时间资格](../../reports/ROUND2_B_REAL_DATA_ELIGIBILITY_20261119.md)、[P3 筛查报告](../../reports/ROUND2_CONFLICT_SOURCE_REVIEW_20261113.md)、[B01 恢复与成本汇总](../../reports/ROUND2_EVIDENCE_RECOVERY_FEASIBILITY_20261117.md)和[历史去重验收](../../reports/ROUND2_B_SOURCE_TIME_STATIC_PLANNING_REVIEW_20261120.md)。这些历史结果不混入新批次抽样计数。
- [R11 定界](../../reports/B12_R11_BOUNDARY_PLANNING_REVIEW_20261122.md)和 [T1 隔离验收](../../reports/B12_R11_VIEW_FIX_PLANNING_REVIEW_20261122.md)。合成可达性和真实发生频率分别登记。

## 三道证据门

逐任务及适用路径记录 `PASS` 或 `BLOCKED`、可证明的最窄主张、权威出处、未证明项。嵌套子项允许有不同状态。就绪判定不授予数据读取权限。

| 门槛 | PASS 证据 | BLOCKED 边界与当前已知状态 |
| --- | --- | --- |
| 版本与快照身份 | 本地冻结以批次 ID、manifest/清单回执及 423 个任务目录、1,666 个文件的已验传输身份为准。上游 v5 身份另需权威档案标识及摘要链，或发布方确认等价对照 | 当前本地批次可冻结。上游 archive 到接收批次的独立对照未取得，标 `BLOCKED` 于 v5 认证快照主张。仅说明公开字段说明相符，不借 v5 标签外推 |
| 决策时点及历史可得性 | 逐任务取得可归属该批版本的 index 事件、时间角色、精度、同日规则及路径级凭证，或等价的版本绑定 as-of 成员保证。区分历史可得与运行时取得 | 官方任务描述支持 T1 活检确认前、T2 活检后管理决策、T3 术后预测的任务阶段。当前没有字段被认证为 index 截止。**`enc_date` 仅是 encounter 元数据，不能用来筛除合法资料。** 无批次绑定凭证时，时间判定 `BLOCKED`，结果保留 `UNKNOWN` |
| 合法来源及抽查资格 | 对首屏、既有 MCP 回执、独立 AI 字段及 T3 结局隔离逐一路径绑定发布、任务、病例、快照、字段与权限。新增病例检查还需单独准入、GT 盲样本冻结和获准读取路径 | P3/B01 的 36 个互异标记仅为历史已审计候选，不能作新批次分母，也不证明已发生临床重新取证。无合法路径或未获新增病例准入时，该检查 `BLOCKED`。当前六项真实发生率 `UNKNOWN`，是证据范围内的结论 |

首轮结束时可交付完整合同矩阵和明确的 `UNKNOWN`，即使抽查仍 `BLOCKED`。缺口写清责任方、需取得的凭证和证据能解锁的具体主张。联系发布方须另有明确授权，本卡只准备最小问题清单。

## 获另行授权后的抽查上限

最多 18 槽，每任务最多 6 个互不复用的保守风险组，每组一个当前批次记录。先用版本及冻结元数据按报告第 3 节去重、固定种子和顺序。T3 缺合规路径时保留跳过，T1/T2 合计最多 12 槽。保留未入组、读失败、撤销与缺证原因，不用新例替换。分别登记病例目录、记录版本、互异标记和风险组，禁止按 GT、参考推理、结局、旧模型预测或对错筛选。

逐任务六项分别登记：跨来源/时点差异、已认证合法不同观察、已认证同次未裁冲突、误读/单位/重复/转述、确证晚到并区分静态可达与实际请求、合格可比纵向资料。每项列已确认、已排除、UNKNOWN 的计数及分母。未抽查或分母不可比时保持 UNKNOWN，数字用 `null` 表示未估计；抽查完成后的实际零计数可填 0，并注明覆盖范围。

## 私有交付及验收

执行报告为 `/home/hedongze/CHIMERA-agent/reports/ROUND2_B_DATA_APPLICABILITY_EXECUTION.md`，汇总版本、三道门、六类结论、范围限制、M0/M1/M2 的证据增量及停止点。单独新建私有目录 `/home/hedongze/CHIMERA-agent/output/b_data_applicability_20261122/`，交付以下四件套。即使抽查未启动，仍提交四件，区分计划槽与实际执行量。

| 文件 | 至少包含 |
| --- | --- |
| `official_contract.md` | 发布及本地批次身份、官方任务事件、日期角色、T1/T2/T3 路径和独立 AI 字段、出处与版本、三道门的各子项状态、最小凭证缺口 |
| `sampling_receipt.json` | `status`（`NOT_RUN` / `PARTIAL` / `COMPLETE`）、`authorization`、`release_scope`、`seed`、`dedup_rule`、`planned_slots_by_task`、`attempted_slots_by_task`、`read_records_by_task`、`skipped_by_reason`、`gt_access_count`。无授权时记录 `NOT_RUN`、实际执行 0 和阻断原因 |
| `aggregate_counts.json` | `release_scope`、`sampling_status`、任务级 `denominators`、`categories`。每类含 `confirmed`、`excluded`、`unknown`、`unit`、`rate`、`status`、`coverage_limits`，区分 0 与 `null`。历史分账另列 |
| `handoff.json` | `task_id`、`status`、`gates`、`blockers`、`inputs`、`deliverables`、`resources`、`background_tasks`。记录输入与产物指纹、绝对地址、实际读入范围、新增凭证及资源。保持报告私有，交《研究规划》独立验收 |

验收通过要求结论可追溯、三态与分母一致、实际资源和读入范围可复核。禁止重扫全库、打开 GT/参考推理/病例预测/结局文件、越权访问新增病例、运行真实临床工具或 35B、占用 GPU、实现 R12、改生产源码或 profile、发外部消息和操作官网。若关键凭证或权限不足，封存报告与回执后结束，等待规划裁定。不得自行触发下一阶段。
