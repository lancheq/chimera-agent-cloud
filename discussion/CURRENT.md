# 当前任务与验收状态（2026-12-07）

本页登记当前任务和历史验收。规划维护范围并独立验收，执行会话在原任务内连续完成实现、基础检查、获准实验和复验。耗时、调用与 GPU 作为实验成本记录。数据使用、独立审阅、对照公平性和生产写入按实际授权执行。统一 GPT-6.2 Sol High。[派发与回传入口](codex-dispatch-return.py) · [研究探索与交付顺序](LINE_TASK_RULES.md#研究探索与交付顺序) · [服务器私有旧队列](../output/planning_line_handoff_20261122/CURRENT_HISTORY_20261122.md)

## 2026-12-07 T1 补充交付复核与原会话接续

独立对账通过 225/225 次真实请求及返回。指南 55 次限前轮候选，CASE-RAG 合成 111 次、历史 59 次，历史患者观察沿既有回执。病例工程盲审与 Predictor 五折回顾性结果照用。原 C1 与病例会话的接续已回收，验收范围见下表。[接管复核](../output/t1_supplement_resume_20261207/report.md) · [外层派发与回传入口](../output/t1_supplement_resume_20261207/dispatch.md)

| 剩余工作与顺序 | 原接收会话 | 唯一接续入口与私有交付 |
| --- | --- | --- |
| P0 · GUIDE 覆盖与质量 · EAU 限定工程范围已验收 | 《定位 C01 检索损失》 `01a1edb8-cde8-70f0-9696-0111d85a1cc6` | 接续 `d20261207153259-ce7c01` 完成 42 个旧缺口的裁定。32 个 T1 直接项中完整 10、部分 2、EAU 待审 2、AUA 缺原件 18。本地工程消费限明示白名单的 23 个 EAU 行动。新增 35B 冻结 13 个视图，连接在生成前被拒，实跑 0。[固定范围](../output/t1_supplement_resume_20261207/guide/eligible_scope.json) · [独立验收](../output/t1_supplement_resume_20261207/guide/planning_acceptance_d20261207153259-ce7c01.json) |
| P0 · 病例最终质量 · 工程范围已验收 | 《接通核验反馈并构建病例数据》 `01a24ae7-28d0-73c2-963f-a70bb0d60d9e` | 接续 `d20261207153259-8ef087` 已完成。9 条新合成病例覆盖 5 类缺陷，177 条按已知重复归到最多 140 组。A/B 原评分及 B-v2 保留。B 两个复查情境的条款适用性和独立临床审阅待证。[执行入口](../output/t1_supplement_resume_20261207/case_quality.md) · [独立验收](../output/t1_supplement_resume_20261207/case/planning_acceptance_d20261207153259-8ef087.json) |
| Predictor 动态取证、CASE-RAG 有限补充与集成 | 原《主执行会话》 `01a1c5dc-e5e9-7730-8606-7bd7a57a98e2`，沿既有 Predictor 接续 | 五折已验，优先真实比较工具选择。CASE-RAG 补获取事实后的跨类别与场景对照。同一执行者负责集成。[执行入口](../output/t1_supplement_resume_20261207/main_predictor_case_rag.md) · `output/t1_supplement_resume_20261207/main/handoff.json` |

## 2026-12-07 T1 结项后补充任务（已验范围）

用户授权接续四项研究。[范围与验收](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md#2026-12-07--t1-结项后补充验收与开发)。本协调会话是四份共享登记的唯一写入者，35B 使用现行共同资源锁。

| 任务 | 接收与唯一入口 | 私有交付 |
| --- | --- | --- |
| GUIDE-ACCEPT | 原 C 线 `01a1edb8-cde8-70f0-9696-0111d85a1cc6`，[执行卡](../output/t1_supplement_20261207/guide_accept/task.md) | 首轮 `d20261207092411-93d70c` 完成。69 项分母及 32 条原目录已审，55 次 35B 合计完成。续派 `d20261207093907-6cceaa` 因额度中断，本会话完成修复与新措辞复验。限定 EAU 工程候选 18 个来源单元、19 个行动，AUA PDF 坐标待补。[原件与覆盖](../output/t1_supplement_20261207/guide_accept/report.md) · [修复复验](../output/t1_supplement_20261207/guide_accept/followup_v2/report.md) |
| CASE-ACCEPT | 原病例执行 `01a24ae7-28d0-73c2-963f-a70bb0d60d9e`，[执行卡](../output/t1_supplement_20261207/case_accept/task.md) | `d20261207092412-ddb8ed` 完成。177 条版本记录工程盲审与患者工具核查，40 条封存逐例复核；B 层参照另存 v2 和原锁定输出重评分。[报告](../output/t1_supplement_20261207/case_accept/report.md) |
| PREDICTOR-V2 | 原 Predictor 聊天无法由服务器派发通道续写，由原 T1 Predictor 集成主会话 `01a1c5dc-e5e9-7730-8606-7bd7a57a98e2` 接续。[执行卡](../output/t1_supplement_20261207/predictor_v2/task.md) | 首轮 `d20261207092430-414a34` 完成。91 人五折回顾性开发。续派 `d20261207093943-4a297b` 因额度中断，本会话复跑核对 326 个前缀的同家族五臂。缺失感知模型和重要性回放未达到决策晋级。[总报告](../output/t1_supplement_20261207/predictor_v2/report.md) · [同家族结果](../output/t1_supplement_20261207/predictor_v2/same_family/report.md) |
| CASE-RAG | 本协调会话，沿既有 `knn_features.py` 和 ReAct | 合成 12 例与时点未知真实历史 6 例均完成四臂，共 72 槽、170 次请求。普通 ReAct 继续作为主参照。[报告](../output/t1_supplement_20261207/case_rag/report.md) |

四项补充任务的可授权范围已验收，未通过项目已登记。限定指南候选和已验合成案例进入下一阶段工程比较，病例 B 保留更正版本。严格临床时点评价待相应资格；无后台运行。[总报告](../reports/T1_SUPPLEMENT_ACCEPTANCE_20261207.md) · [总回执](../output/t1_supplement_20261207/handoff.json) · [公开回读](../output/t1_supplement_20261207/public_stage/published_receipt.json)

## 2026-12-07 T1 开发性研究结项

已完成最后一批独立封存复验。新规则题普通 ReAct 6/9、旧核验 3/9、作用域修复 9/9。患者级边界的两种核验均为 3/3。旧 A/B 封存未改。12 个推理错误弃答完成归因、路由修复和离线回读，旧负结果保留。32 条指南完成任务覆盖和 PDF 流程归档。[结项报告](../output/thesis_dev_close_20261207/report.md) · [机器回执](../output/thesis_dev_close_20261207/handoff.json)

正式评价沿已登记分组与适配合同接续。历史发布队列 91 例对账保留，时点凭证不可由现有合法材料恢复，临床 Predictor 训练及 C 层合资格评价分母为 0。只在数据方提供绑定证据、临床数据许可和所需独立参考后接续对应路径。无后台批次。[正式接口和分组](../output/thesis_dev_close_20261207/formal_evaluation.md) · [最终资格裁定](../output/thesis_dev_close_20261207/historical_final.json)

## 2026-12-06 连续执行纠正与接续

用户明确继续合成独立评估、自然错误分析、组件消融和指南覆盖。临床数据资格只阻断 C 层临床评价及临床 Predictor。主会话 `d20261206193531-add0df` 和 C1 `d20261206193532-d5683c` 均为 `turn.failed`，记录为额度拒绝。当前会话接管，新增运行留在 [接续目录](../output/research_continuation_20261206/)。

| 现有任务 | 当前状态与执行入口 |
| --- | --- |
| VERIFY-LOOP／FULL-INTEGRATE | 已回读 11 个错误弃答。按冻结 J0 完成 476 个七项单开槽、43 个同案恢复槽。定向补源完成 24 槽，正确由 8 到 20，恢复 10/11 旧错误弃答。事实／冲突交互完成 24 槽，组合 13/24 并引入 1 个错误确定判断。复查规则作用域 4 槽开发复验完成。[归因](../output/research_continuation_20261206/attribution.json) · [实际批次](../output/research_continuation_20261206/components/evaluation.json) · [定向补源](../output/research_continuation_20261206/source_repair/evaluation.json) |
| GUIDE-KB | 已绑定 8 个复查与取样单元及 2 个筛查分流单元，现行增量总数 32。第 44 页图示及脚注另存程序准备见证。[目录](../output/research_continuation_20261206/catalog_v5/) · [取证回执](../output/research_continuation_20261206/guide_v5_coverage.json) |
| CASE-BUILD／THESIS-BASELINE | A 层 16 个已知规则的新情境六臂完成 96 槽，普通／固定重读／结构化／拦截／反馈／恢复正确数为 8／8／12／11／11／13。B 层 12 个新情境六臂完成 72 槽，单规则普通 ReAct 8/8、恢复 1/8；患者边界普通 0/4、恢复 4/4。[A 层封存](../output/research_continuation_20261206/a_data/freeze.json) · [B 层封存](../output/research_continuation_20261206/b_data/freeze.json) · [独立对照](../output/research_continuation_20261206/report.md#两层独立合成评价) |
| PREDICTOR-MISSING | 91 个发布槽、标签、独立患者分组与实际工具账本已绑定。合格临床训练仍缺历史预测时点和证据可得性见证。沿用合成折外负结果和临床融合关闭状态。[历史准入](../output/research_continuation_20261206/historical_qualification.json) |

阶段回执已核对，739 运行槽合计 670 次新请求。A/B 是独立合成评价，复查修订以另建开发样本验证。临床 C 及 Predictor 的可恢复条件是历史决策时点、证据当时可得性，C 另需独立参考及相应授权。当前没有后台批次。[报告](../output/research_continuation_20261206/report.md) · [机器回执](../output/research_continuation_20261206/handoff.json) · [接续](../output/research_continuation_20261206/resume.md)

## 2026-12-06 自主连续执行历史交付

用户已授权在现有规划内自主派发、真实运行、验收、修复和续派。P0 已验结果沿用，旧任务的病例、冻结、信息权限和生产边界继续适用。

| 现有任务入口 | 接收与唯一写入范围 | 当前状态 |
| --- | --- | --- |
| [VERIFY-LOOP／FULL-INTEGRATE](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md#p1--guide-kb-与-full-integrate) | 当前会话接管，统一写入集成模块及 `output/full_integrate_20261206/`。[执行入口](../output/continuous_research_20261206/full_integrate.md) | 工程配对完成 68×4；恢复 49/68，11 个错误弃答。22 条目录实跑 6/6，候选已冻结。[回执](../output/full_integrate_20261206/report.md) |
| [CASE-BUILD](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md#p0--case-build) | 当前协调会话。[病例扩展入口](../experiments/case_build/expand.py) · [运行目录](../output/continuous_research_20261206/case_build/) | 32 个新病例与 32 个普通 ReAct 终态完成。两批基线累计 1,288 条真实缺失记录。[报告](../output/continuous_research_20261206/case_build/report.md) |
| [GUIDE-KB](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md#p1--guide-kb-与-full-integrate) | 当前会话接管，沿原私有目录增量续接。[执行入口](../output/continuous_research_20261206/guide_kb.md) | 原派发额度拒绝。当前会话完成 22 条合并目录及 7/7 新增查询验收。[交付](../output/p0_guide_kb_20261206/continuation/report.md) |
| [PREDICTOR-MISSING](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md#p2--predictor-missing-与后置-case-rag) | 当前会话，真实轨迹驱动的合成工程折外接口 | 68 个情境五臂工程折外完成。临床训练和融合待合资格患者。[报告](../output/continuous_research_20261206/predictor_missing/report.md) |
| [THESIS-BASELINE](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md#正式毕设--从基线和错误分析开始) | 当前会话，冻结候选的强基线工程对照及正式独立准入 | 工程强基线和组件对照已完成 36 槽。拟用 6 家族已接触，正式独立样本未准入。[对照](../output/continuous_research_20261206/thesis_baseline/report.md)[资格回执](../output/continuous_research_20261206/formal_admission.json) |


上一轮的产物、外部缺件及原始交接见 [历史接续点](../output/continuous_research_20261206/resume.md) 与 [历史机器回执](../output/continuous_research_20261206/handoff.json)。停止判断已由本页顶部接续替代。

## 2026-12-06 当前规划

先完善可独立启停组件的完整系统，再从简单 ReAct＋RAG＋合法患者工具开始正式毕设，通过错误分析与消融确定核心机制。近期规划为 `VERIFY-LOOP`、`CASE-BUILD`，以及可并行的 `GUIDE-KB`。本页登记任务和续派回执。[系统完善与毕设研究规划](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md)

下方 12 月 5 日条目是既有受控实验的冻结与任务状态记录。

## 2026-12-06 当前队列

| 唯一入口 | 状态与范围 | 接收方与交付 |
| --- | --- | --- |
| [P0 基础机制与病例构建](../experiments/p0/) | **工程交付与复验完成**。四臂实跑 64 槽，恢复臂 15/16、取得 5 份新增报告。60 个新情境普通 ReAct 完成，患者级 24/42，导出 840 条实际可见性记录。冻结 152 槽单列。 | 本轮主会话统一写入。工程缺失数据可用，正式患者训练资格待独立数据。[执行报告](../output/p0_development_20261206/report.md) · [机器回执](../output/p0_development_20261206/handoff.json) |
| [GUIDE-KB 原 C 线接续](../output/p0_development_20261206/guide_kb_handoff.md) | **执行交付已回读**。首版 3 条，增量 5 条，4 条含跨页见证，另外 3 条只保留审校记录。增量目录已从 P0 检索入口读回。 | 原 C 线 `01a1edb8-cde8-70f0-9696-0111d85a1cc6`，私有目录 `output/p0_guide_kb_20261206/`。[共享接口](../experiments/p0/GUIDE_KB.md) · [执行报告](../output/p0_guide_kb_20261206/report.md) · [机器回执](../output/p0_guide_kb_20261206/handoff.json) |

## 2026-12-05 当前队列

| 唯一入口 | 状态与范围 | 接收方与交付 |
| --- | --- | --- |
| [THESIS-EVIDENCE-RECOVERY](tasks/20261204_THESIS_EVIDENCE_RECOVERY.md) | **受控实验已复核，毕设基线已冻结。** 唯一研究主线为指南关键条件遗漏检测与定向恢复，首期限定前列腺癌活检决策。四臂与正式五臂沿原批保留。L1/L2 负结果纳入论文，后续问题集中在完整推荐单元的版面绑定和条件核验。 | 原 C 线执行和《研究规划》统括。已有可运行入口、前期归档、方法冻结、四臂、目录依赖、留出与局限。下一交付为毕设论文材料。[毕设路线](ROADMAP.md#2026-12-05-毕设主线--指南关键条件遗漏检测与定向恢复) · [复核回执](../output/thesis_focus_20261205/verified/handoff.json) |
| [CHALLENGE-FINAL-PROFILE · Phase 1](tasks/20261204_CHALLENGE_FINAL_PROFILE.md#先核-phase-1-历史提交材料) | 历史仓库交付单独保留。原 Test 的实际镜像、构建与源码绑定及专项通知缺原始凭证。既有 Phase 2 本地成果归档，挑战赛性能优化及新增跑批暂停。 | 原《主会话》。保留已核 v13 复现材料和候选身份线索。[复现准备](../output/challenge_final_profile_20261204/phase1_reproduction.md) |

本轮实际回读 43 件冻结交付、216／576／720 槽模型回执，复跑 54 组合成 ReAct 功能检查和 L1/L2 共 448 个 CPU 槽，非计时字段与原结果一致。L0 保留条件表臂，程序补证退出基线。导师数据等待资格核对，A/B/C/D 的前期取舍见毕设路线。

## 2026-12-04 独立里程碑（历史）

独立任务由用户手动启动。每项启动后沿本卡连续完成各阶段。原《主会话》统一正式代码集成。两项共用现有单卡 35B，GPU 批次串行，CPU 工作可并行，临近截止的正式提交事项优先。

| 任务与唯一入口 | 接收会话 | 工作范围 | 交付物 |
| --- | --- | --- | --- |
| [CHALLENGE-FINAL-PROFILE](tasks/20261204_CHALLENGE_FINAL_PROFILE.md) · 本地全量已验收 | 原《主会话》 `01a1c5dc-e5e9-7730-8606-7bd7a57a98e2` | 历史 C 的 T1/T3 与最新 T2 Direct ReAct 交接修复。Phase 2 合法输入、MCP 与预算已冻结，三任务真实冒烟和 236 例本地评价已完成。Phase 1 实际提交身份待证，新候选原生容器未运行。 | 分任务配置及权限依据、冒烟及全量评分、Phase 1 历史复现材料、基底元数据和容器准备说明。[执行报告](../output/challenge_final_profile_20261204/report.md) · [独立验收回执](../output/challenge_final_profile_20261204/planning_acceptance_d20261204184853-6946d8.json) |
| [THESIS-EVIDENCE-RECOVERY](tasks/20261204_THESIS_EVIDENCE_RECOVERY.md) · 已验收结项 | 原 C 线《定位 C01 检索损失》 `01a1edb8-cde8-70f0-9696-0111d85a1cc6` | 复用 A 线 ReAct、B 线证据状态及 FactCheck。完成 18 例四臂补证对照与反例，扩至 144 个变体，完成 L1/L2 开发与规则族留出、L0 正式五臂评价。L3 按预设门槛未启动。 | 可运行研究实现、配对与正式评价、目录依赖和留出结果、失败案例、可靠性与成本比较。[执行报告](../output/thesis_evidence_recovery_20261204/report.md) · [验收回执](../output/thesis_evidence_recovery_20261204/planning_acceptance_d20261204184858-3f09da.json) |

**CHALLENGE-FINAL-PROFILE · 本地全量验收（2026-12-05）** 236/236 例、472/472 个 Socket 与评分副本哈希一致。已接触的 Phase 2 训练发布队列用固定官方评估器实测 **0.551337**，理由 Judge 关闭。12 月 4 日中断的五份已完成回执经核对照用，12 月 5 日用原冻结配置接续未完成槽。Phase 1 的 v13 复现候选已核，实际 Test 提交与镜像、源码和模型的绑定仍待证。12 月 10 日沿用用户待办，专项通知待证。基底 registry 元数据已核验，现场无原生 OCI 构建器，未构建或运行新镜像。[本地评分](../output/challenge_final_profile_20261204/official/aggregate.json) · [恢复见证](../output/milestone_execution_20261204/challenge_20261205_recovery.json)

**THESIS-EVIDENCE-RECOVERY · 受控范围验收（2026-12-05）** 43 项登记产物哈希全匹配。在合成病例的 35B 实跑中，L0 条件表使 18 个可补证例的事实获取与有支撑正确终态均从 10/18 升至 18/18。四臂扩展的条件表为 144/144 个协议正确终态，含 72 个正确保留的 UNKNOWN。程序补证实际触发 0 次。L1/L2 无目录接入的精确恢复各为开发 0/72、留出 0/27，记负结果。保留 L0 条件表作受控候选，生产集成未评估。[实验索引](EXPERIMENT_INDEX.md)

**SYSTEM-INTEGRATION · COMPLETED / NOT_PROMOTED（2026-12-04）** 236/236 真实病例完成冻结官方评估，472 份输出已回读验证。总体投影 0.539，历史同队列 A 0.545、C 0.587。T3 C-index 0.692，T2 决策匹配 34/72。11 例同初判补证对照纠错 0、误改 0。B 完成 8 例真实来源注记对照，进一步时间冲突认证缺发布侧来源见证。毕设 144 变体已真实执行。 [最终报告](../output/system_integration_20261203/live/final_report.md) · [机器回执](../output/system_integration_20261203/live/terminal_handoff.json)

同任务归因与复验已完成。冻结 T2 中 29 例取证轮数耗尽后丢失病例评估。用原证据补做诊断交接，匹配 9/29→15/29，纠错 12、误改 6，新增取证 0。换入 29 例输出后 T2 排行分 0.355→0.427，历史 C 为 0.465。真实入口已验证触发与填表，修复保留为默认关闭的研究候选。T3 的排序增量主要来自早发事件与较晚删失配对。[归因与复验](../output/system_integration_20261203/attribution_20261204/report.md) · [机器回执](../output/system_integration_20261203/attribution_20261204/handoff.json)

**分 Task 配置与毕设消融 · COMPLETED / NOT_PROMOTED（2026-12-04）** 锁定候选完成唯一一次 236 例全量，472 份输出核验通过，官方排行分 0.569，前一集成 0.539，历史 C 0.587。T1/T2 保留 Direct ReAct，预算耗尽分别使用额外病例评估和直接证据交接。T2 43/72、排行分 0.481。T3 C-index 0.609，首轮 0.692 未复现，保留独立预后接口与预算终止，Adaptive v2 留作研究对照。Predictor 和固定证据 Reflection 关闭。毕设 144 例普通基线、程序 FactCheck、同初判再判断与指南条件缺口对照完成。[全量结果](../output/task_configuration_20261204/final_report.md) · [配置](../output/task_configuration_20261204/task_settings.json) · [毕设对照](../output/task_configuration_20261204/thesis_report.md) · [机器回执](../output/task_configuration_20261204/handoff.json)

**挑战赛收口与毕设单条件遗漏 · 已完成（2026-12-04）** 挑战赛冻结 T1 历史 C、T2 最新交接修复、T3 历史 C 的 0.593590 纸面投影，组合的统一输入、原生容器和提交仍待独立验证。毕设运行 144 个病例的五臂对照，720 份结果和 998 个实际模型请求核验通过。定向核验精确恢复 72/72 个遗漏，完整组误报 0/72。统一终止与证据核验后，遗漏组有支撑正确终态定向 62/72、重读 66/72，定向少 67.0% 输入 token。定向臂 18 个可补证例中有 8 个恢复了指南条件却跳过患者事实申请。保留重读作可靠性参照，定向恢复作低成本结构化候选。[挑战赛收口](../output/guideline_omission_20261204/challenge.md) · [毕设报告](../output/guideline_omission_20261204/thesis.md) · [机器回执](../output/guideline_omission_20261204/handoff.json)

**当前实验 P0 · COMPLETED / PASS** C-RECOVERY-POLICY-HELDOUT 已验收，派发 `d20261201224629-75b3dd` 自动回传，原生 Goal 已完成。同预算下，12 个新规则组的有支持确定终态由 24/48 增至 36/48，两臂的无支持确定终态均为 0/48。分流保留为结构化证据恢复的程序候选。[留出对照验收](tasks/20261201_C_RECOVERY_POLICY_HELDOUT.md#独立验收2026-12-01)

**最新实验 P0 · COMPLETED / PASS（负结果）** C-RAW-GUIDELINE-INTAKE 已完成，派发 `d20261201230125-a74187` 自动回传，原生 Goal 已结束。11 个新规则组测试中，自动提取的条件完整匹配 0/11。两种自动臂均为 0/44 有支持、4/44 无支持确定终态。同预算的人工结构分流为 33/44 有支持。冻结的原文接入候选停止。[独立验收](tasks/20261201_C_RAW_GUIDELINE_INTAKE.md#独立验收2026-12-01)

**当前实验 P0 · COMPLETED / PASS** C-TABLE-SCOPE-BINDING 已验收，派发 `d20261201234005-a21614`。11 个新规则组中，版面绑定使来源错接准入由 4/11 降至 0/11，正确绑定 6/11→7/11。有支持确定终态仍为 3/33，且新版产生 3 个新无支持判断。保留版面来源见证和准入保护，自动提取链不晋级。[独立验收](tasks/20261201_C_TABLE_SCOPE_BINDING.md#独立验收2026-12-01)

**最新实验 P0 · COMPLETED / PASS** C-COMPOUND-SCOPE 接续 `d20261202194045-5fa26e` 已验收，原生 Goal 完成。11 个新规则组的主对照有支持确定终态 3/33→9/33，无支持确定终态 6/33→3/33，无新增无支持判断。保留多层语义候选；复杂行条件仍有遗漏，自动链不晋级。[独立验收](tasks/20261202_C_COMPOUND_SCOPE.md#独立验收2026-12-02)

**最新实验 P0 · COMPLETED / PASS** C-INLINE-GUARD-COMPLETENESS 已验收，派发 `d20261202200414-0ae384` 自动回传，原生 Goal 已完成。12 个新规则组、91 个场景中，行内核查使无支持确定判断 24/91→7/91，普通条款有支持覆盖保持 16/26，复杂条款两臂均为 0/65。仅保留语义准入保护。[独立验收](tasks/20261202_C_INLINE_GUARD_COMPLETENESS.md#独立验收2026-12-02)

**A · 服务器入口核验 PASS。** 隔离接续入口已匹配服务器现有 35B，4 份合成请求的服务端计量与原生分词一致。此入口已用于下述探索性对照。[准备回执](tasks/20261202_A_T1_REFLECTION_FIXED_EVIDENCE.md#服务器接续核验2026-12-02)

**A · T1 Reflection 探索性对照已完成。** 服务器现有 35B 完成 3 例历史错例的同证据 OFF/ON，决策纠错 0/3，1 例只改理由与权重。唯一改判提议未写回，且忽略指南所需的未知条件。发布标签在两臂输出锁定后评分。本轮为历史错例上的功能验证。[私有报告](../output/a_t1_reflection_exploratory_20261202/report.md)

**A · T1 补丁提示真实复验已完成。** 同 3 例、同 J0、同证据及固定原 Critique，实际 Refine 请求仅提示追加段不同。发布标签匹配由 0/3 变为 1/3，唯一改判漏掉指南必要条件，并通过同模型审核。证据支持的决策纠错仍为 0/3，候选不晋级。[私有复验报告](../output/a_t1_reflection_exploratory_20261202/refine_conditions/report.md)

**A · T1 条件核验与扩样已完成。** 同案 6 例中，原 Reflection 将 1 个原本正确的决策改错，程序核验版拦下该改判，两版均纠错 0/3。真实定向复验验证了引用格式修复和独立理由写回。历史小样本只支持该机制观察。[私有复验报告](../output/a_t1_reflection_grounding_20261203/report.md)

**A · T1 独立复判三臂对照完成（负结果）。** 新增 10 例中，OFF、原 Reflection 和证据先行复判均为 5/10，纠错 0/5，误改 0/5。改进版报告更多方向疑点，3 个改判提议均未写回。扩样由 18 增至 21 次模型请求，token 约 1.95 倍。固定证据下继续增加同模型反思不再作为提分主线。[私有报告](../output/a_t1_reflection_redecision_20261203/report.md)

**公开主线止损 · COMPLETED / PASS** 206 项已从当前公开 `main` 移除。独立回读目标路径及 blob 均为 0，1,511 个非目标 blob 的路径、模式和指纹一致。脱敏汇总 `NOT_RUN`，历史处置 `HISTORY_OPEN`。A/B/C/D 与 P01 独立推进。[结项验收](tasks/20261130_PUBLIC_SCOPE_RECOVERY.md#独立验收2026-12-01)

## 前期分线结项与转入

| 研究线 | 本轮收件与验收 | 唯一下一项与状态 | 接收角色与入口 |
| --- | --- | --- | --- |
| **A · 结项** | T1 三臂真实对照新增 10 例，三臂 5/10，两种反思均纠错 0/5、误改 0/5。 | Plan / Adaptive 和固定证据 Reflection 归档。复用 Direct ReAct。T3 暂停。 | [私有结果](../output/a_t1_reflection_redecision_20261203/report.md) |
| **B · 等待合格数据** | B-DATA-SEMANTIC-FIX 通过，18/18 槽和 54 对访问回执闭合。T1 78/85、T2 74/87 为比较对。 | 保留来源、时间与可见状态。纵向冲突等待真实观察资格见证。 | [复跑报告](../output/b_data_semantic_fix_replay_20261122/report.md) · [回执](../output/b_data_semantic_fix_replay_20261122/handoff.json) |
| **C · RAG 重构结项** | 行内核查拦下 17 个无支持判断。复杂条款有支持覆盖为 0/65。 | 父子分块、原文定位和行内保护并入毕设。自动提取和核验只在毕设主线继续。旧正式投影保持 `NOT_RUN`。 | [行内检查验收](tasks/20261202_C_INLINE_GUARD_COMPLETENESS.md#独立验收2026-12-02) · [多层限定验收](tasks/20261202_C_COMPOUND_SCOPE.md#独立验收2026-12-02) |
| **D · 等待导师数据** | D01 三个来源完成资格核对，0 ADMIT。 | 收到数据按决策任务、时点、指南、变量与标签审查。现有预后候选归档。 | [D01 报告](../reports/ROUND2_EXTERNAL_DATA_FEASIBILITY_20261117.md) · [回执](../output/planning_D01_external_20261117/handoff.json) |

## Reflection · 单例回执与证据隔离

- 11-28 真实单例端到端执行，7 次，累计 21/26。J0 首次通过，Critique / Refine 实际触发。保留初始判断。最终时间 10→1 的执行审计归于 `predictor_override`，与报告的校准归因及运行摘要标注的 Predictor 关闭冲突。独立审核和真实接受后写回仍未覆盖。单例原推理目录含目标文件，已限权封存。确认入目录，是否进模型未证。仅作开发排错，不进效果分母。
- **A-REFLECTION-EVIDENCE-VIEW0 已验收 PASS（合成范围）**。派发 `d20261128104142-65f4d0` 有完成回执，41 项交付及 69 项候选文件摘要一致，30/30 定向检查通过，共用 J0 和理由写回差分闭合。实际 Graph/MCP 宿主接线尚未验收，真病例/35B 为 0。[已验回执](../output/reflection_evidence_view0_20261128/handoff.json)
- **A-REFLECTION-HOST-ADAPTER 已验收 PASS（合成病例、真实宿主 stdio）**。`d20261128110501-bbaa49` 有完成回执，47 项交付摘要一致。同一 Guard 结算能绑定原 MCP 返回、Graph 和 Agent 的实际 SDK/HTTP 请求，合成两臂共享一份 J0。有效 Predictor 开关均关，三次探针无注入，执行及覆写均为零，六条反例无发送。MockTransport 8 次，真实病例、35B 与 GPU 均为零。[交付回执](../output/reflection_host_adapter_20261128/handoff.json)
- **A-REFLECTION-REAL-PAIR · 真实机制回读完成。** 最新配对 8 次，A/B 批判 3/1 条且均未改判；同例早一轮 2/3 条，同样未改判。恢复了实际工具正文、Critique 和补丁拒绝码。15 轮当前开发序列共 38 次真实生成，旧 21 次另列。临床正确性 UNKNOWN，下一项小批量 OFF/ON。[独立回读](../output/reflection_real_pair_20261128/planning_real_pair_live_review.json) · [接续](tasks/20261128_REFLECTION_REAL_PAIR.md#小批量真实-offon-接续)

## Predictor · 已结项

| 项 | 状态 |
| --- | --- |
| 研究线状态 | **CLOSED_NEGATIVE**（2026-11-26 验收通过，结项核查 PRED-CLOSE-01） |
| 折外验证 | PRED-EVAL-02 完成，负面结果：T1 0.5275（多数类 0.6154）/ T2 0.3889（多数类 0.4306）/ T3 C-index 0.5199 |
| 失败归因与消融 | PRED-EVAL-03 G0–G3 完成，七臂逐项修正后未恢复预测优势 |
| 结项审计 | 历史指标 22 项追溯、21 项可重算、1 项撤销（in-sample 0.9538 不可溯源） |
| 决策覆盖 | 冻结 |
| LLM–Predictor 融合 | 冻结 |
| 伪标签增强训练 | 冻结 |
| 后续模型优化 | 停止 |

- **T2 配对通过，输入信息等价性未通过，两者分开登记。** 72 例同病例配对：LLM 42/72=58.33%，Predictor 28/72=38.89%，理想择优上限 48/72=66.67%，McNemar 6 比 20、p=0.0094。四个准入前提（病例集合、标签一致、决策时间点、账本匹配）全部 PASS，但 E 臂七个核心特征全部来自首屏，信息集是 LLM 信息集的真子集，19.44 个百分点的差距不能全部归因于模型能力。不追加信息匹配实验。
- **T3 患者级隔离 BLOCKED。** `structured-prompt.json` 只有六个字段、无 pid，73 例"73 个患者"是 case 名兜底；病例级隔离 PASS（73 个 case_id 唯一）。
- **状态登记与产物**：`output/predictor_close_01/`（12 文件）。研究过程 `predictor_research_summary.md`；已撤销与降级指标 `REVISION_LOG.md`；可迁移经验 `reusable_findings.md`；重启条件 `resume_conditions.md`。
- **重启条件**五条（队列规模、患者标识、时间权限、独立评估队列、新假设）均未满足或未完全满足，未实质变化前不重启。

## P01 · 服务器原生容器验收

- `P01-SERVER-OFFLINE-IMAGE` 已验收 **OFFLINE_INPUTS / HOST_STDIO PASS**。独立重算 151 个 wheel 和 49 份源码摘要，回读空 venv 离线安装、候选 venv 入口 2/2、G1T 47/47、两个清单负例及干净对照。宿主入口日志保留一条 Pydantic 序列化警告。先前知识向量与召回证据沿用。[已验交付](../output/p01_server_offline_image_20261127/handoff.json)
- **TARGET_IMAGE_NATIVE NOT_RUN**。两项并列前置为项目账号可用的原生 amd64 CPU 构建与运行通道，以及可验的基底供给（优先站点内网镜像，或单独授权的非 Mac 离线归档）。执行端 Docker Hub 直连超时；规划侧经代理回读的 manifest `28fb5491…`、config `14379722…` 在执行侧标 `REPORTED_BY_PLANNING`，基底尚未导入。两门齐后由用户向现有《P01-UPLOAD-PREP 构建与平台前置》 `01a1f1bb-a7d8-7c01-bc52-842bccba570c` 手动续接原卡第 3 步，承接既有实耗。[唯一接续入口](tasks/20261127_P01_SERVER_OFFLINE_IMAGE.md#2026-11-27-手动接续入口)
- 继续仅服务器。CPU 容器不需 NVIDIA Toolkit/CDI。正式 phase、GPU 与平台按各自门槛。

## 本轮验收裁定

- **11-26 Predictor 结项** PRED-CLOSE-01 验收通过，Predictor 正式标记 `CLOSED_NEGATIVE`，决策覆盖、LLM–Predictor 融合、伪标签增强训练三项冻结，后续模型优化停止。历史指标 22 项追溯完成：`np.ones` 事件指示缺陷仅存在于 `pred_eval_02.py:237` 一处，四个 T3 C-index 重算为 0.5199/0.5580/0.5236/0.5679；in-sample 0.9538 无可承载产物，撤销；平台评价器 `evaluate.py:575` 经 lifelines 交叉验证一致（0.6476 vs 0.6476）。跨折风险可比性：直接汇总折外风险与折内加权平均的差异最大 0.0449，超过七臂间差异跨度 0.0244，臂间比较不作优劣判断。T2 同病例配对四前提全部通过，LLM 42/72、Predictor 28/72、上限 48/72，但输入信息不等价，差异不归因于模型能力。T3 患者级隔离 BLOCKED。原始报告未覆盖，撤销项登记于 `output/predictor_close_01/REVISION_LOG.md`。

- **11-26 只读回读** A 合成审计链和 C 合成探针回执闭合，限于文件准入模拟及隔离软件路径。C 新开发对照结果独立列账，未提升原 C04 工作级别。Reflection 已有历史纯度审计与冻结材料，生产候选仍缺独立绑定审核、闭环与仲裁验收。Predictor 折外回报保留为研究结果，决策覆盖不晋级。
- **公开同步历史处置** 当前主线止损已验收，既有历史仍记 `HISTORY_OPEN`。本轮脱敏汇总未发布。历史操作继续按所有者权限处理。[止损验收](tasks/20261130_PUBLIC_SCOPE_RECOVERY.md#独立验收2026-12-01)
- **11-30 发布范围勘误** 本地提交 `556e862` 曾在审计及任务卡写入单例发布标签，已将当前版本改为汇总口径。历史提交保留在本地。恢复公开同步时，按审查后的公开文本快照生成发布件，排除含该单例标签的提交历史。
- **真值目录拦截验收 PASS** `ad77306` 的 24 项回归通过。独立合成打包确认 `configs/`、`discussion/` 经父目录软链指向真值或仓外时，受限正文读取为 0，未生成 bundle、待发布指针或归档提交；正常文件打包通过。上传入口继承 `35ff76b` 的仅 `python3` 模拟全流程验收。历史索引软链扫描后置。公开同步仍因既有发布范围问题暂停。[发布工作流](SYNC_WORKFLOW.md#真值目录拦截2026-11-30)
- **续执行检查** 两次交付都把阶段回报当成终点，遗漏了与真实材料无依赖的合成余项。A 的输出断言未覆盖实际读、摘要、枚举及全程审计。C 需隔离旧静态入口，补独立摘要拒绝与真正根外探针，同时把三次启动的实耗按原合同计入。各自只补缺项。权限违规影响的 C 真实路径保持隔离，不能使用其产物作准入证据。验收结论保持 PARTIAL，卡内继续条件见[A 原卡](tasks/20261123_A_T1_REVIEW_EVIDENCE_MILESTONE.md#手动接续入口)、[C 原卡](tasks/20261123_C04_1_P2_OFFLINE_MILESTONE.md#手动接续入口)。
- **A/C 独立验收** 两项均 PARTIAL。A 接受协议核心及合成投影，旧采集规格的访问原对账键、调用代替送达和以禁读正文作探针不获准。C 接受有限合成结果，实证缺独立哈希拒绝与真实根外探针。P0 读整行事件而后筛字段，先行 12 次环回未见 G3 明确授权。实际配对保持 HOLD。规划未开病例、标签或封存投影正文。[私有独立验收](../output/planning_ac_milestone_review_20261123/review.md)
- **验收前队列记录** 截至本轮收件，A 协议与 C P0 已有执行回执，移出未派发入口，原卡及既有验收证据保留。实际收件状态与独立验收分开。A 的 C1/C2 采集须走获准保管方，旧对账键保持隔离；C 复验先核 P0 的授权依据、封存和查询可见性，再按 G3 授权。B 局部修复已结项、M1 待验，D02 继续等待来源与输入空间资格。两条后续卡完整定义、当前均为 HOLD。
- **A** 核对报告与 11 个工件指纹，重算两臂各 64/91、24 组共同错误和 6 处分歧。按本轮谓词可证明无合法动作的病例 0/91，预算满后仍有 32 例共 44 次实际派发。停止理由记录存在，理由质量待审。24 组共同错误均为基准标签 `no` 与两臂 `yes`；目标混淆及标签口径仍为待审假设。仅按原 91 风险组排除后剩 101 个纯 T1 保守组，独立患者与实际可用留出分母未认证。[归因回执](../output/a_attribution_20261122/handoff.json)
- **A 制包** 核到表单询问是否建议本次活检，`no` 为推迟本次。决策截止、随访窗与独立平台措辞仍 UNKNOWN。6 份交付和 30 份盲包摘要一致；当前未收到盲审或锁后对账。放行前需验证角色访问隔离、把说明书示例替换为合成值，并对字段剔除逐项补证。字段方向相关性本身不足以认定泄漏。原盲包、标签和基准得分封存。[私有制包报告](../output/a_t1_intent_adjudication_20261122/report.md)
- **A 放行前核查** 3 份交付摘要一致，`proofs/` 为空。中立说明和角色方案可用；原 12 已证／2 部分／23 UNKNOWN 基于局部清单。`buildSummary()` 决策页明确渲染 `enc_type`，并在有内容时展示 `pmhx`；部分病史和检查需要点击展开。`getClinical()` 用 `L.psap` 映射表单 `prior_psa`，仍须按版本核 agent 侧语义。这些证明模板可见性，不证明历史每次裁定看到同样内容。先定视图：原标签一致性以证实的标签侧视图为主；agent 合法视图另立适用性判断。身份、未暴露、实际访问及历史视图凭证仍缺。[决策页源码](../CHIMERA-agent/evaluation/pathologist_forms/task1_pathologist_form.html#L9736) · [字段清单](../output/a_t1_blind_release_preflight_20261122/field_evidence_gaps.json)
- **A 静态合同** 3 份交付、4 个来源指纹与 50 个唯一字段状态核对。视图关系为一致 17、掩码/工具层一致 12、agent 更宽 12、较窄 3、不可比 1、不适用 5。模板中内联所有 `note_sections` 与表单主动过滤结论/评估确有静态差异；历史病例含此段及实际临床影响未证。正式裁定优先独立适用性，合格审阅与实际合法视图仍需凭证；首屏与掩码等价改造另作为干预，不据此解释原 24 例方向偏差或改历史标签。执行回报披露 5 行内嵌材料检索命中且未使用，保留在源回执。[视图决策书](../output/a_t1_visibility_contract_20261123/view_decision.md)
- **B** 新复跑日志 108 行，54 个尝试和 54 个结果都与原白名单、槽位和摘要匹配。36 次内容读、18 次存在性检查，未见重试，15 项合成回执一致；旧失败轮缺档依然保留在历史中。独立聚合为 T1 78/85、T2 74/87，T3 无合格比较对。四项资格继续 UNKNOWN，限值规则仅有合成覆盖。旧方向性差异率不恢复为可比指标。
- **C** `C04-1` 旧臂六条请求摘要与 S1 一致，六查询的 48 位置及冻结正文身份未变。Q02 参考 0→1、可见条件仍 UNKNOWN，Q06 作用域排除，Q03/Q04 缺分级原文。其它五条参考数与字节长度相同；候选 overlay 身份随载荷变化，不能称请求字节完全相同。新增映射外还更新了 `scope` 说明文字。合成共命中返回 2 条参考但只有 1 条不同正文，生产 HOLD。
- **C 输入偏差** [执行源码](../output/c04_1_isolated_mapping_20261122/isolated_mapping.py#L341)打开 T1 决策目标文件求摘要并用于快照绑定，超出原任务白名单。12 个账本里的绑定可与 S1 已记录的目标摘要对上；历史 S1 同类路径也保留为复核项。“零病例读取”不能接受。未重新打开任何目标文件，未证实原始标签进入序列化请求，无真实模型调用。原回执及技术结果留私有，下一步仅修复输入边界和合成验收。
- **C 输入修复回报** 最终存档 10 个合成文件摘要一致，738 行含 716 个分类块记录、2 个收尾写入、19 条 Guard 记录和 1 次环回连接；最终记录无受禁止的病例、目标、轨迹或真实配置访问。合成参考确实进入 3,259 字节请求。五个负例均走 `read_text`，N2/N4 回执不能验收实际 `digest`/`listdir`。白名单只判批准目录，未按文件清单拒绝目录内未列文件。三次执行中首轮白名单外读取后应停，后两轮续跑和总实耗不由最终审计覆盖。保留合成送达证据，输入边界判 PARTIAL；原六查询投影无独立证明，C04-2／3及生产继续 HOLD。[复核线索](../output/c04_1_input_scope_repair_20261122/replay_scope.py#L308) · [原报告](../output/c04_1_input_scope_repair_20261122/report.md)
- **C 合成复核回报** 已核最终 11 项清单、11 项负例和 4 项正例。实际 `digest`／`listdir` 拒绝，含未列文件和清单内越界符号链接负例。负例期间只有审计文件追加。一条引用经 3,257 字节环回请求送达，零外连。第一轮计账错误，第二轮路径错误；两轮均保留且无消费者回执，第三轮技术通过。原卡要求失败后再启动单独授权，未见对应凭证，保留执行偏差，整体 PARTIAL。复核无需重复派发或再跑；下一项仅作输入投影设计。[复核报告](../output/c04_1_scope_verify_20261122/report.md)
- **C 投影设计** 8 个冻结源码/配置摘要相符，5 个工件齐。T1 评测标签与授权临床取数分属不同文件。冻结账本 `response_digest` 覆盖完整工具响应，`require_visible()` 返回字段字典，未提供报告所称逐字段 `payload_digest`。M4 的 E1 只能作目标，M1 查询顺序需有请求/事件关联，M3 只认按合同重建的 E1c。正式 P0 制包前先核见证口径和最小白名单；没有独立合法见证保持 HOLD。原六查询未复跑。[冻结事件写入](../output/evidence_package_candidate_20261117/frozen/src/chimera_agent_baseline/information_access.py#L217) · [投影门槛](../output/c04_1_projection_design_20261122/replay_gate.md)
- **C 静态见证** 5 个工件、10 个源指纹核对。`fields` 是新增缓存字段，`cache_returned` 无整包摘要；条件来源记录可产生单字段 `payload_digest`，与整包账本摘要分开。临床缓存可能由首屏初始化或首次工具写入，按写入时点核对，不能用最后一次 `returned` 代替。完整响应允许 `note`，只有其经过授权且有独立证据才能纳入对账。只批 H7 时改记 E1c／UNRECONCILED。H6 与 H7 可同批申请，H6 先行并排除整表、目标派生身份。若 H7 授权只含字段片段，使用保管方投影；现有存储接口实际会读完整临床 JSON。正式封存后也不等于 P2 或生产准入。[静态报告](../output/c04_1_projection_witness_preflight_20261123/witness_contract.md) · [输入读取代码](../src/chimera_agent_baseline/information_access.py#L28)
- **D** PI-CAI 缺对应 T1 决策端点，患者重叠仍未证；SEER 现行候选的已实施治疗与 T2 推荐目标有别。该 T2 负结果仅覆盖所核来源。TCGA-PRAD 缺可绑定的单套时间原点、复发/末次随访/删失合同及输入空间凭证。接受其作为受限对照的研究定位，当前只保留可行性，未启动 D02。`INPUT_SPACE_UNALIGNED` 作为 `D-VISIBILITY` 子原因获准登记。

P01 受保护 M0 与已停机保留的 Colima 资产继续独立。平台通用 exec 兼容与 batch 需 invoke 已收件，目标 phase 与 Algorithm 实际形态待证。计划按 exec 准备本地零生成方案。正式入口和 GPU 容器冒烟分别待目标合同及获准宿主凭证。A10G 32 GiB 首测，10 GB 仅经验参考。A 现阶段是零生成，后续 GPU 预算另列。[P01 阶段补充回执](../reports/ROUND2_P01_OFFICIAL_PHASE_SUPPLEMENT_20261126.md)[路线和依赖](ROADMAP.md) · [实验索引](EXPERIMENT_INDEX.md)
