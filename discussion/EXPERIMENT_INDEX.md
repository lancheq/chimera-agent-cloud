# 实验与过程索引

2026-12-07。GUIDE-ACCEPT 接续 `d20261207153259-ce7c01` 已验收 EAU 限定工程范围，42 件交付与 16 件冻结输入哈希一致。69 项总分母完整 18、部分 2，32 个 T1 直接项完整 10、部分 2、EAU 待审 2、AUA 缺原件 18。逐项裁定 42 个旧缺口。候选 25 单元、28 行动，准入 23 行动（继承 14、新增 9）。独立核对新增 7 单元的 84 个 PDF 行坐标，空目录复建 13 件内容一致，其中 7 件逐字节一致。经同一开发面板的两次路由修复，P0 工具复验正负各 10/10、条件边界 10/10。新增 35B 视图 13 个，环回连接拒绝，实跑 0；AUA 35 项均隔离，旧限定 55 次 35B 结果沿原批引用。[执行报告](../output/t1_supplement_resume_20261207/guide/report.md) · [独立验收](../output/t1_supplement_resume_20261207/guide/planning_acceptance_d20261207153259-ce7c01.json)

2026-12-07。CASE-ACCEPT 接续 `d20261207153259-8ef087` 已验收工程范围，12 件交付和 41 件历史冻结工件哈希一致。9 条新合成病例检出 5 类已植入缺陷，四份复跑核心产物逐字节一致。小样本文件访问验证参考在判读锁后读取，工程判读进程与生成器隔离，工具回放沿用共用 Agent。237 条版本记录去字节副本后为 177 条，已知重复合组上界为 140，三对未决同源假设下为 137。A 保留原 16 例主结果，排除两条近邻后普通 ReAct 8/14、恢复 11/14。原 B 与更正 B-v2 分开留存；两条复查情境的适用性及独立临床审阅待证。新增模型请求 0。[交付报告](../output/t1_supplement_resume_20261207/case/report.md) · [独立验收](../output/t1_supplement_resume_20261207/case/planning_acceptance_d20261207153259-8ef087.json)

2026-12-07。复核 T1 补充交付与接管。三批指南 22／21／12 次，两批 CASE-RAG 111／59 次，合计 225 次请求和返回、72 个 CASE-RAG 输出，均与账本及评分锁对应。病例 177 条工程盲审按已登记同基础情境与同文本归并最多 140 组，语义独立性待验证。Predictor 从原 91 人折外结果复算分折，无新增训练。指南覆盖、动态取证、后置案例检索及病例质量仍有限定的接续范围。当前沙箱派发失败，外层入口已具备。[复核报告](../output/t1_supplement_resume_20261207/report.md)

2026-12-07。T1 补充验收与回顾开发完成。GUIDE 验收 69 项分母与原 32 条，累计 55 次真实来源消费。CASE 盲审 177 条，其中封存 40 条，B 层更正另存。Predictor 91 人及 326 个历史取证前缀以患者分组做同家族五臂。CASE-RAG 共 72 槽，新增 170 次真实请求，合成 12 例及真实历史前缀 6 例分别计分。总计 225 次 35B，输入 338,549、输出 26,341 token。739 槽、独立 A/B 及最后作用域复验继续按原冻结结果引用。[总报告](../reports/T1_SUPPLEMENT_ACCEPTANCE_20261207.md) · [任务登记](CURRENT.md#2026-12-07-t1-结项后补充任务)

2026-12-07。T1 开发性研究结项。三个新原文条款与 12 个新合成情境完成固定证据同首判复验，规则题普通／旧核验／修复为 6／3／9 各以 9 为分母，患者级边界为 0／3／3 各以 3 为分母。正式计量 13 请求，工程重试另计 1 请求，原 A/B 指纹一致。12 个推理错误弃答路由修复完成，原负结果保留。32 条目录、历史 91 例最终数据资格以及正式实验和适配接口已归档。[交付](../output/thesis_dev_close_20261207/report.md) · [机器回执](../output/thesis_dev_close_20261207/handoff.json)

2026-12-06。纠正连续执行状态后，实际完成 739 个槽、670 次新 35B 请求，输入 2,110,144、输出 140,253 token。开发 68 例自然 J0 的七项单开 476 槽及选择性同案恢复 43 槽，冲突单开 6 次有效纠正、零错误引入，推理单开改对 22、错误弃答 12。24 个预选开发对上定向补源由 8/24 到 20/24，旧 11 个弃答修回 10 个，无新增错误。另完成事实／冲突交互及 4 槽复查作用域开发修正。A 层六臂 96 槽，恢复 13/16、直接规则 12/16、普通 ReAct 8/16。B 层六臂 72 槽，规则普通 8/8、恢复 1/8，4 个患者级边界普通 0/4、恢复 4/4。两层合成参考隔离，保留负结果及逐臂成本。GUIDE-KB 当前 32 条，另绑定第 44 页程序和脚注。历史临床 T1 的 91 个官方标签、患者分组及实跑账本已绑定，临床预测时点与可得性待证。C 层另需授权与独立参考。[交付总览](../output/research_continuation_20261206/report.md) · [机器回执](../output/research_continuation_20261206/handoff.json)

2026-12-06。FULL-INTEGRATE 用 68 例患者级自然初判完成四臂配对。普通 Baseline、拦截、反馈和恢复的工程参考一致数为 34/42/47/49，各以 68 为分母。恢复新增 92 次请求与 4 份实际患者报告，并出现 11 个正确转错误弃答。增量目录另独立完成 6 工程槽。68 例真实轨迹驱动的合成工程 Predictor 五臂折外完成，状态感知准确率按情境与规则族分别 0.500、0.368，无稳定增益。冻结候选进入简单 Baseline、固定原文重读、结构化规则直接执行与反馈／恢复工程对照，36 槽闭合。正式独立患者评价和真实 Predictor 已登记资格阻断。没有重跑冻结 P0 或挑战赛试验。[集成结果](../output/full_integrate_20261206/report.md) · [折外读数](../output/continuous_research_20261206/predictor_missing/report.md) · [强基线](../output/continuous_research_20261206/thesis_baseline/report.md) · [全阶段回执](../output/continuous_research_20261206/handoff.json)

2026-12-06。自主执行接续期间，原主与 C 线跨会话运行均收到 Codex 额度拒绝，当前会话按授权直接接管。CASE-BUILD 新增 32 个独立工程情境，143 份已回查报告，普通 ReAct 完成 32 槽，14/32 与工程参考一致，患者级 10/26，取得 5 份新增合法报告与 448 条字段轨迹。GUIDE-KB 沿旧快照接入为 22 条规则，保留原 8，复用 P0 7，新增 7。置信等级星号表格恢复 3 行，P0 三条受相邻行污染的原文在增量目录重新精确绑定。新增查询 7/7，3 条负控拒绝。旧冻结材料沿用。[病例扩展](../output/continuous_research_20261206/case_build/report.md) · [指南增量](../output/p0_guide_kb_20261206/continuation/report.md)

2026-12-06。P0 多维核验与 ReAct 反馈完成四臂 64 槽真实 35B 对照。无检查、拦截、明确反馈、明确反馈加恢复正确终态分别为 9、6、11、15，各以 16 为分母。恢复臂 13/13 检出、0/3 控制误报，取得 5 份患者报告与 6 个来源绑定条件，9 个带正确修订的结果进入输出。保留 1 次错误弃答，定向复验仍出现。患者 FormFill 的决策、理由及合法揭示逐项回读。60 个独立新工程病例普通 ReAct 得 36/60，患者级 24/42、单规则 12/18，导出 840 条实际字段轨迹。原 C 线交付 8 条编校规则，含 4 条跨页，增量正向检索 8/8，负向拒绝 6/6，P0 真实入口消费已验。工程缺失数据可用，正式 Predictor 训练尚无独立真实患者依据。152 槽冻结版本保持原登记。[执行与成本](../output/p0_development_20261206/report.md) · [机器回执](../output/p0_development_20261206/handoff.json)

2026-12-06。登记系统完善与毕设研究规划。完整系统作为候选组件平台，正式毕设从简单 Baseline 起步，以患者级 T1 的实际错误与消融结果选机制。本条为规划记录，12 月 5 日的 152 槽收尾批次继续按原冻结口径引用。[规划](../docs/SYSTEM_AND_THESIS_PLAN_20261206.md) · [152 槽收尾记录](../docs/THESIS_CORE_CLOSEOUT_20261205.md)

2026-12-05。毕设聚焦指南条件遗漏检测与定向恢复。沿原 `THESIS-EVIDENCE-RECOVERY` 卡核对 43 件冻结交付及 216／576／720 槽的实际 35B 回执，复跑 54 组合成 ReAct 功能检查、5 项边界探针和 L1/L2 共 448 个 CPU 槽。非计时结果一致。本轮新增模型请求及 GPU 批次均为 0。冻结选择为 L0 定向恢复加显式条件表。相对固定重读，四臂扩展有支撑正确终态 144/144 对 135/144，输入 token 少 31.5%，72 个正确 UNKNOWN 和 72 次无效或被拒申请单列。开发／留出的 L1/L2 精确恢复仍分别为 0/72、0/27。原先摘录的 36/36 为另一组患者事实不可用时的首轮 UNKNOWN，仍带未决工具申请。全条件移除组正确 UNKNOWN 为 1/36，该组条件保留时正确终态 34/36。回放、真实 35B、CPU 接入与生产验证按各自证据范围引用。[毕设路线](ROADMAP.md#2026-12-05-毕设主线--指南关键条件遗漏检测与定向恢复) · [复核回执](../output/thesis_focus_20261205/verified/handoff.json)

2026-12-05。CHALLENGE-FINAL-PROFILE 通过本地全量验收，派发 `d20261204184853-6946d8`。服务器原生接续按同一输入与源码冻结完成 236 例，472 个 Socket 及其评分副本、41 件登记产物均通过哈希核对。固定官方评估器关闭理由 Judge，在已接触的 Phase 2 训练发布队列实测 **0.551337**。T1 排行分 0.666253、决策匹配 63/91，T2 排行分 0.374226、决策匹配 35/72，T3 C-index 0.675725（发布事件 19、删失 54）。既有同任务组合 0.593590 为历史分数投影，前一分任务候选实测 0.569171，历史 C 实测 0.587339；跨版本输入视图有差异。12 月 4 日中断后留存五份已完成回执，12 月 5 日按原冻结接续。计入成品 1,358 次模型请求、656 信息单位；中断尝试单列 3 次发送、2 信息单位，其中 1 次缺返回计量。Phase 1 实际 Test 绑定待证，原生容器因缺构建器未运行，基底 registry 元数据已核。[执行报告](../output/challenge_final_profile_20261204/report.md) · [中断原始记录](../output/challenge_final_profile_20261204/recovery_20261205/interruption_receipt.json) · [独立验收回执](../output/challenge_final_profile_20261204/planning_acceptance_d20261204184853-6946d8.json)

2026-12-05。THESIS-EVIDENCE-RECOVERY 受控范围验收结项，派发 `d20261204184858-3f09da`，43 项交付哈希一致。35B 在合成输入上的四臂扩展中，原定向、条件表、条件表加程序补证、固定重读的协议正确终态分别为 131、144、144、135，各以 144 为分母，条件表结果含 72 个正确 UNKNOWN。条件表最初 18 例的事实获取从 10 升至 18。加程序补证的实跑触发量为 0，两条件表臂各有 72 次无效或被拒工具申请。条件表相对原定向输入 token 多 118.8%，相对固定重读少 31.5%。单独正式五臂中，未加条件表的定向为 131/144，固定重读为 135/144。L1/L2 离线接入各在开发遗漏 0/72、十个留出规则族遗漏 0/27 精确恢复，L3 按预设条件未运行。36 个冲突场景经未核验观测分支保留 UNKNOWN，显式冲突状态的效果未验证。本轮共新增 1,541 次模型请求，输入 1,282,689、输出 59,463 token。[执行报告](../output/thesis_evidence_recovery_20261204/report.md) · [独立验收回执](../output/thesis_evidence_recovery_20261204/planning_acceptance_d20261204184858-3f09da.json)

2026-12-04。新里程碑登记前只读复核既有合成批次，720 槽、998 条实际请求摘要。18 个可补证例中固定重读取事实 17/18、定向 10/18。定向漏取 8 例均在首轮工具申请前，完整有效谓词已送达，合成事实可合法取得，原 FactCheck 将 8 个首轮确定判断全部降为 UNKNOWN。6 例缺新恢复谓词对应事实，2 例缺另一条原有必要条件的事实。17/18 对的首轮只改来源载荷，1/18 同时改变谓词次序，现有记录未隔离具体原因。固定重读 66/72、定向 62/72 沿用旧批锁后口径。挑战赛 0.593590 为历史成绩组合投影，原生容器和可验基底待证。此次复核无新增模型请求。[复核报告](../output/planning_evidence_recovery_20261204/report.md) · [冻结审计](../output/planning_evidence_recovery_20261204/frozen_audit.json) · [历史组合依据](../output/guideline_omission_20261204/challenge.md)

2026-12-04。毕设单条件遗漏五臂据原 144 变体实跑。本地 35B 共 998 次生成，720 份输出核验。已有可信目录的定向机制精确恢复遗漏 72/72，保留组误报 0/72。统一终止与证据核验的回放中，遗漏组有支撑终态 A 36、固定重读 66、程序核验 36、定向恢复 62、Oracle 68，各以 72 为分母。定向相对重读少 67.0% 输入 token。18 个可补证例中，定向取得 10 份患者事实，固定重读取到 17 份。挑战赛收口为 0.593590 历史纸面组合，无新增临床推理。[毕设结果](../output/guideline_omission_20261204/thesis.md) · [能力边界与挑战赛状态](../output/guideline_omission_20261204/challenge.md)

2026-12-04。SYSTEM-INTEGRATION 分 Task 配置全量 236 例，官方 0.569，相比前一集成 0.539。T1 61/91，T2 43/72 及排行分 0.481，T3 事件 51/73、C-index 0.609，较早一轮 0.692 未复现。16 个新增控制器槽支持 T1/T2 继续 Direct，T3 保留独立预后接口，Adaptive v2 留作研究对照。毕设 144 变体普通基线完成，零调用程序 FactCheck 使缺失与冲突组都达到 36/36 合同终态，同初判可补证回放带证据复判 34/36、重复判断 0/36。[最终报告](../output/task_configuration_20261204/final_report.md)

2026-12-04。SYSTEM-INTEGRATION 原任务内完成 T2 交接修复的 29 例冻结证据配对回放，匹配 9→15，纠错 12、误改 6，59 次请求、463,950 输入及 44,038 输出 token、新增取证 0。用回放输出替换对应 29 例后，72 例匹配 34→40，官方 T2 排行分 0.355→0.427，历史 C 同队列为 0.465。修复作为默认关闭的研究候选。T3 以原 73 例分解 1,104 个可比对，C-index 增量集中在事件与较晚删失病例的排序。[报告与读数](../output/system_integration_20261203/attribution_20261204/report.md)

2026-12-04。SYSTEM-INTEGRATION 完成真实 236 例与冻结官方评分，整体 0.539，T1/T2 决策匹配为 62/91、34/72，T3 C-index 0.692。首轮两例上下文错误按同配置补跑。11 例同初判补证无决策纠错，T1 部分理由的官方段落支撑上升。候选不晋级，时间资格未知按原协议保留。35B 跑完 144 个条件化变体，可补证组 34/36 正确终态。[最终报告](../output/system_integration_20261203/live/final_report.md)

2026-12-03。SYSTEM-INTEGRATION 基础检查收件，78 项通过。新增 T1/T2 补证沿正式 Socket 与 MCP 守卫闭环完成合成消费，RAG 零信息单位探针通过。历史 472 份理由已盘点，236 对数值替换受控检查符合预期，真实事实核查效果和新模型运行未取得。T3 复用真实工程验收，冻结 73 例与后续发布 75 例口径已核。Predictor 融合继续关闭。毕设 36 个基础情境、144 个变体，既有 12 条指南规则族作为开发范围。[手动接续卡](tasks/20261203_SYSTEM_INTEGRATION.md)

2026-12-02。A 线 T1 固定证据先导准备验收通过。20 项交付与 74 项运行冻结指纹一致。合成一对共用证据和 J0，OFF 保留原判，ON 经 3 次模拟响应后实际写回决策与理由，两臂双输出回读一致。指定收件缺运行放行清单、逐例获准视图与独立参考锁，真实病例、模型调用与临床评分均为 0。原入口保留供接续。[独立验收](tasks/20261202_A_T1_REFLECTION_FIXED_EVIDENCE.md#独立验收2026-12-02)

2026-12-02。C 线行内条件完整性对照已验收。12 个新规则组、91 个场景。无支持确定判断 24/91→7/91，减少的 17 个均转为 UNKNOWN，无新增无支持判断。有支持覆盖普通条款维持 16/26，复杂条款为 0/65，人工参照为 52/65。剩余七个无支持判断集中于同一条遗漏适用人群与流程条件的规则。保留行内准入保护，自动提取链不晋级。执行轮次和原生 Goal 已完成，结果自动回传。[独立验收](tasks/20261202_C_INLINE_GUARD_COMPLETENESS.md#独立验收2026-12-02)

2026-12-02。C 线多层适用条件对照完成接续并验收。11 个新规则组、48 个场景。主对照有支持确定终态 3/33→9/33，无支持 6/33→3/33，各冻结面板无新增无支持判断。两组贡献全部主对照增量，其中一组同时受益于数值槽措辞规范化。人工结构有支持 33/33。另有一条复杂行在主对照和范围反例中合计保留四个无支持判断。候选保留待复验，自动链不晋级。[独立验收](tasks/20261202_C_COMPOUND_SCOPE.md#独立验收2026-12-02)

2026-12-01。C 线表格版面对照已验收。11 组完整首包错接准入 4/10→0/7，按全体为 4/11→0/11，正确绑定 6/11→7/11。主对照有支持确定终态两臂均 3/33，原 9 个无支持终态被拦下，B 另有 3 个来自同一规则的新增无支持终态。压力预登记 10 对含 1 个未实际去除证据的扰动，原分母保留。版面来源绑定及准入保护保留，自动提取链不晋级。[独立验收](tasks/20261201_C_TABLE_SCOPE_BINDING.md#独立验收2026-12-01)

2026-12-01。C 线原文接入留出对照已验收为负结果。11 组同版来源可定位，自动条件完整匹配 0/11，两组准入都遗漏脚注，一组还错接子组。主对照有支持确定终态 A 自动固定重读 0/44、B 自动分流 0/44、C 人工结构分流 33/44，无支持确定终态分别为 4/44、4/44、0/44。压力组无支持确定终态 1/66、1/66、0/66。结束此版自动提取，结构化分流的受控证据保留。原生 Goal 已完成，结果自动回传。[验收](tasks/20261201_C_RAW_GUIDELINE_INTAKE.md#独立验收2026-12-01)

2026-12-01。C 线 12 个新规则组的恢复分流留出对照已验收。主对照有支持确定终态 24/48→36/48，12 组均增 1，增量均来自单项必要事实可获准补取。两臂无支持确定终态各 0/48，实际恢复单位 36→24。另 72 对压力场景为 6/72→12/72，有支持覆盖增加且无新增无支持确定终态。受控程序候选保留，证据范围为同版指南和合成事实。派发已自动回传，原生 Goal 完成。[独立验收](tasks/20261201_C_RECOVERY_POLICY_HELDOUT.md#独立验收2026-12-01)

2026-12-01。C02 格式退化的模板归因已完成。当前 Qwen 原生模板自动合并连续两条系统消息，手动合并后 B 臂 10/10 个提示逐字节相同。A/B 渲染差异为状态行，重新分词与上一轮实际用量 20/20 一致。本轮零生成。无需为消息合并重复实测，七条工具调用样式回复的生成原因仍未确定。[回读结论](tasks/20261201_C_C02_LIVE_CONSUMPTION.md#模型模板归因)

2026-12-01。C02 真实模型配对在服务器原生接续完成。10 对、20 次真实请求，实际消息唯一变项为 B 的状态说明。状态识别双臂 3/10，动作匹配 A 2/10、B 1/10，合规 JSON A 10/10、B 3/10。B 的 7 条不合规响应都是工具调用样式文本，实际工具调用为 0。B 无支持确定判断 0/10，同时 7/10 终态不可评价，无法据此判为更安全。保留诊断用途，当前模型接入不晋级。[接续与结项](tasks/20261201_C_C02_LIVE_CONSUMPTION.md#服务器原生接续与结项)

2026-12-01。C02 真实模型配对执行轮次完成并自动回传。30 份交付和 25 份输入指纹一致，移除 B 的状态说明后 10/10 对离线 SDK 首包字节一致。执行会话连接唯一获准的既有 35B 端点时返回 `EPERM`，真实请求 0/20、完成配对 0/10，模型效果 UNKNOWN。续执行复用已冻结入口。[验收](tasks/20261201_C_C02_LIVE_CONSUMPTION.md#独立验收2026-12-01)

2026-12-01。C02 消费请求对照验收通过。10 对合成输入、27 份实际 SDK 序列化字节，模型生成和网络调用均为 0。状态识别 7/10→10/10，动作匹配 9/10→10/10，两臂支持充分的确定终态均 4/10、无支持的确定终态均 0/10。B 多 1 恢复动作单位，原载体仍未获认证。状态说明保留供诊断和路由核查，自动重查未晋级。派发端的自动回传已到达规划会话。[验收](tasks/20261201_C_C02_CONSUMER_DELIVERY.md#独立验收2026-12-01)

2026-12-01。C 线 30 对历史开发评估和 8 组合成功能对照已验收。历史两臂均 22/30、共同错误 8 对，请求层送达与错误因果 UNKNOWN。合成同预算下，按缺损类型恢复使支持充分的确定回答从 16/32 到 24/32，留出 8/16 到 12/16。无支持确定回答两臂均为 0，消耗 24 到 16 动作单位。真实生成、GPU 和病例原件读取均为 0。[执行卡与验收](tasks/20261201_C_EVIDENCE_CONSUMPTION_PILOT.md#独立验收2026-12-01)

2026-11-30。T3 标签溯源审计收口。两批共覆盖同一组 75 例，现有字段和时间线索不足以独立核对事件时间原点及复发或末次随访。单例两臂按发布标签评分相同，理由修正已写回。停止追加 T3 数值效果样本，逐例记录留私有归档。[标签溯源审计](T3_LABEL_PROVENANCE_AUDIT_20261130.md)

2026-11-28。Reflection T3-040 真实单例首次接受并写回理由补丁，数值 0 / 60.0 不变，临床正确性 UNKNOWN。SDK 七次实返，共享 4、ON 3；病理报告扣费 1，手术病理三次仅预算拒绝。实运行工具范围与名单一致，但 MCP/Guard 未绑定到名单子集。两份 prediction 已回读，独立 Socket 未生成。三例批次原计 24 次，本次另记 7。暂不扩大原协议，下一实验按固定证据类型和独立数值评价设计。[独立回读](../output/reflection_real_pair_20261128/planning_t3040_live_offon_review.json)

2026-11-28。Reflection 入口零生成修复独立验收 PARTIAL。第三例旧归档病理实际成功；旧日志重筛的全跳过不外推。Guard 合成直测无字段、首次入缓存、缓存命中的临床计费为 0、1、0；保持 1 单位、3 次获准尝试。现版尚可接受同调用编号但不同正文的一条记录。把工具范围、正文一致性和一例真实 OFF/ON 收进同次接续。[独立回执](../output/reflection_real_pair_20261128/planning_off_on_fix_review.json) · [原卡接续](tasks/20261128_REFLECTION_REAL_PAIR.md#预算裁定与一例真实接续)

2026-11-28。Reflection 三例 T3 OFF/ON 实跑已回读，效果验收 PARTIAL。三例均保留 J0，实际 24 次请求（成品 18、失败重跑 6）。两例共同段取得并送达清单外的既往记录，ON 使用被预算拒绝的手术病理消息。第三例的手术病理证据可复核，三个候选引用在原文中均不存在，共同段有清单外工具尝试但无对应病历正文送达。引用机制可分析 1 例，严格协议效果分母为 0。临床正确性 UNKNOWN。[只读独立回执](../output/reflection_real_pair_20261128/planning_off_on_batch_review.json) · [接续任务](tasks/20261128_REFLECTION_REAL_PAIR.md#三例回读与实验入口修复接续)

2026-11-28。Reflection OFF/ON 开发先导已锁定三个不同保守风险组的 T3 槽。一例有历史随访未送达记录，两例复用冻结的 B 线审计槽。病例许可与入口适配纳入同一次手动启动。当前仅锁定登记，真实批次未执行，规划阶段病例读取与模型请求均为 0。[原卡接续](tasks/20261128_REFLECTION_REAL_PAIR.md#小批量真实-offon-接续)

2026-11-28。Reflection T3-001 真实机制回读。最新配对 8 次，A/B 的 Critique 3/1 条，补丁因 `evidence_not_in_record` 整组被拒，双方保留 J0。摘要差异定位为 trace 列表包装，SDK 正文、Guard 摘要与 B 实际可见内容闭合。Critique 原文从 SDK 响应恢复，拒绝码离线复算。同例另有较早一次配对，2/3 条且无改判，保留重复和不同基底。当前 15 轮合计 38 次实发；本轮独立回读新增调用 0，临床正确性 UNKNOWN。下一项为 3–6 例同案 OFF/ON。[私有回读](../output/reflection_real_pair_20261128/planning_real_pair_live_review.json)

2026-11-28。Reflection 正式入口十轮调试勘误。SDK 审计 19 次已生成并返回，Agent 13、Form Fill 3、额外事实核查 3，Reflection 0。应用计数漏计了 Agent 请求。单工具见证与多工具返回不匹配，原卡裁定使用 runner 内最小多工具适配，沿相同 T3 取证协议和白名单继续。历史 21/26 另列。[独立回读](../output/reflection_real_pair_20261128/planning_interceptor_blocker_review.json)

2026-11-28。探索阶段顺序调为方法设计、基础检查、真实运行、结果归因与调整、扩大样本、工程可靠性。Reflection 原卡合并正式入口必要修复和 T3-001 单例。旧 60 分钟来自原卡 30 分钟及本地`9a0566d` 登记的追加方案，62/60 已作为当时偏差存档；26 次是旧 C2a 单例账本上限，对应 14 次历史和当时 12 次新增的安排；10 次为随后 A/B 卡按阶段估算的新增请求数。上述调度数字不进入当前探索硬门。患者输入权限、取证限制、原始结果及对照合同仍按各自依据执行。[探索规则](LINE_TASK_RULES.md#研究探索与交付顺序) · [旧单例配置](../../CHIMERA-agent-refl/output/c2a_20261128_000247/run_config.json) · [真实单例原卡](tasks/20261128_REFLECTION_REAL_PAIR.md)

2026-11-28。Reflection `--wired` 第二轮核对。共享 J0、Guard 正文摘要、匹配的 SDK 请求和两臂输出可回读，12 项机读检查通过。桩 A 保留 10.0、桩 B 接受预设候选为 6.0。正式运行与绑定函数仍未接入。记录 62/60 分钟及停止，真实模型请求 0。[规划回执](../output/reflection_real_pair_20261128/planning_wired_gate_v2_review.json)

2026-11-28。Reflection `--wired` 新绑定与宿主 SDK 请求正文指纹核对一致，外层 8 项检查复核。外层两臂导入桩 J0、拼接另写的工具文本并用 ScriptedModel。正式 `real()` 和绑定函数与冻结基底结构相同。验收范围为宿主复用冒烟，真实段 HOLD，接续同卡共用正式入口做合成闭环。[规划回执](../output/reflection_real_pair_20261128/planning_wired_gate_review.json)

2026-11-28。Reflection 宿主复查回执核对。冻结封装 16.1 秒通过，8 个 Mock HTTP、1 次共享 J0、1 次 Guard 工具调用、2 个 stdio 子会话，挂载漂移诊断撤回。原卡保留已验结果，剩余任务为隔离候选的同入口合成集成，建议累计上限由 30 增至 60 分钟，新增额度未生效。[复查回执](../output/reflection_real_pair_20261128/handoff_runner_v6.json)

2026-11-28。Reflection 基底恢复回执通过。Git blob 与隔离候选一致，修正原卡 `run_pair.py` SHA 转录。SDK gate 专项 7/7，合成正例 7 个响应，同载荷负例 1 发 1 拒。宿主失败调用绕过冻结封装，独立复核确认封装会设置直接启动缺少的 4 GiB `RLIMIT_AS`。按冻结方式复查后接入当前入口。真实账本 21/26。[规划回执](../output/reflection_real_pair_20261128/planning_runner_v6_recheck.json)

2026-11-28。Reflection 接续合同补全。原卡指定 `94cef57` 和两份入口 SHA，逐步冻结 MCP 拦截注册、Guard 结算与 SDK 请求关联、共享 J0、两臂输出和预留对账。下一交付为正式入口合成端到端回执，沿用原预算和独立验收。[手动接续](tasks/20261128_REFLECTION_REAL_PAIR.md#手动接续--绑定实际送达的工具证据)

2026-11-28。Reflection `33a75fcb…` 核查。10 项桩断言中换 ID 拒绝成立。正式入口只消费 `sdk_binding.json`，没有同次写入接线。独立探针仅在 trace 转述工具正文即可通过所谓 SDK 校验。继续按原卡复用宿主拦截器及已验 SDK 请求见证，真实段未运行。[规划回执](../output/reflection_real_pair_20261128/planning_entry_v8_review.json)

2026-11-28。Reflection `6f83156d…` 独立核对。恢复 3 次工具尝试及 B 臂摘要读取。同位置替换调用 ID 在生产 Guard 的合成探针中仍可放行。已有宿主回执证实可在 MCP 边界关联 Agent 调用、Guard 结算和 SDK 送达。裁定在实验 runner 内复用接线，真实段仍 HOLD。[规划回执](../output/reflection_real_pair_20261128/planning_entry_v7_review.json)

2026-11-28。Reflection `e4152bb7…` 独立核对。13 项现有桩断言通过，生产 Guard 配置校验通过，两臂重新进入计量作用域。工具尝试上限变为 6。同位置同正文的无关调用依然放行，构造 B 臂触发 `KeyError 'observation_digest'`。保持 `94cef57` 接续基底，下一交付为同入口合成端到端回执。[规划回执](../output/reflection_real_pair_20261128/planning_guard_binding_v6_review.json)

2026-11-28。Reflection `4ca33e58…` 独立核对。11 项现有断言通过，实际 Guard 的合成结算可绑定，重复消费拒绝。同工具、同正文、无关调用 ID 仍可独立认领结算。正式 Guard 配置仍因 `budget_units` 为空拒绝启动。保持 `94cef57` 接续基底，下一交付为同入口合成端到端回执。[规划回执](../output/reflection_real_pair_20261128/planning_guard_binding_v5_review.json)

2026-11-28。Reflection `ae4e9b6d…` 独立核对。10 项自建断言通过。正式配置报 `Guarded run_id required`。实际 Guard 的合成结算因摘要序列化差异被拒，仅替换测试摘要后同一结算可被两个工具调用借用。仍按原卡以 `94cef57` 恢复已验基底。未读取真实病例，未调用模型。[规划回执](../output/reflection_real_pair_20261128/planning_guard_binding_v4_review.json)

2026-11-28。Reflection `198d7b4a…` 独立核查。自建事件的 8 项断言通过。实际 Guard 用合成输入产生的 `returned` 与缓存回执在新入口无法绑定，缺调用 ID 的自建事件可通过。候选还倒退了 V6 的 Guard 开启、trace 格式、计量作用域和输入白名单。原卡以 `94cef57` 为接续基底，复用已验的宿主送达链。[规划回执](../output/reflection_real_pair_20261128/planning_guard_binding_v3_review.json)

2026-11-28。Reflection V6 回读。21 项合成断言，正例 7 次 HTTP 核验及返回，同载荷负例 1 发 1 拒。取证 Guard 已配置，正式入口尚未验证同次结算与送达。独立合成探针发现仅 SDK 预算受理与相同调用 ID 不同工具正文均会被接受。沿原卡复用已验宿主送达见证，真实段未运行。历史账本 21/26。[规划回执](../output/reflection_real_pair_20261128/planning_v6_entry_review.json)

2026-11-28。Reflection V5 接续回读。17 项合成断言与回执一致，正例 3 次 HTTP 核验、负例 0 次，历史账本 21/26。真实入口仍关闭取证 Guard，后续助手消息可替代正式送达见证，且重复摘要合并了逐次结算。原卡保留已有成果，接续只补同入口合成闭环。0 病例、0 模型、0 GPU。[规划回执](../output/reflection_real_pair_20261128/planning_v5_entry_review.json)

2026-11-28。Reflection V4 零生成独立核对。入口 `1046a830…` 修复合成投影、reveal 形状与分臂来源。位置绑定对重复工具和错栏样本仍放行。真实两臂在原生计量作用域外，账本目前在共享段结束时写入。保持真实段阻断，复用既有宿主送达见证与正式计量，原卡内补一正一负。零真实读取和模型发送。[规划回执](../output/reflection_real_pair_20261128/planning_v4_entry_review.json)

2026-11-28。Reflection V3 新入口独立核对。普通拒绝和六项合成仲裁回读通过。实际合成分支在用桩前复制真实输入，未复制 GT。实际 reveal 写入格式在现有绑定上用合成值复现失败，真实段 HOLD，改复用已验宿主 adapter。[规划回执](../output/reflection_real_pair_20261128/planning_v3_entry_review.json)

2026-11-28。Reflection V2 实跑候选核对：标准 GT 免读取、独立桩元件 9/9；规划合成复核 dry 会哈希白名单外文件、未授权非 dry 仍会暂存文件。trace 摘要自匹配未证明原工具实际送达，真实配对仍 HOLD。保持无单独凭证，下一次实际入口只复用已验宿主接线做一正一负。[V2 规划回执](../output/reflection_real_pair_20261128/planning_v2_entry_review.json)

2026-11-28。Reflection 新入口 dry 回执复核：未创建投影，但在门判定前遍历并哈希 GT；零生成。trace 首条 ToolMessage 未绑定已验实际送达，直接 review 无 resolve 或写回。开发机制对照取消独立保管方文件和逐病例时点凭证。保留一次明确用户启动、读取前白名单和已验宿主 adapter 的执行链。[原卡接续](tasks/20261128_REFLECTION_REAL_PAIR.md)

2026-11-28。Reflection 真实配对预检独立回读。旧 runner 指纹相符，三项 Predictor 关闭仅解析证据，dry 前 copytree 在 16:25 推理根写入 T3 标签，目录限权封存。旧 21/26 账本不变，该目录无模型调用日志。旧 runner 仅单臂，不能直接运行共享 J0 A/B。原卡零生成入口接续可手动交接，真实病例投影、运行器与预算仍有门。[同一卡](tasks/20261128_REFLECTION_REAL_PAIR.md)

2026-11-28。Reflection 宿主接线独立验收。派发 `d20261128110501-bbaa49` 已完成，47 项交付摘要核对，通过同一次 Guard/MCP→Graph→SDK/HTTP、共享 J0 和有效 Predictor OFF。合成模型 HTTP 8 次，真实为 0。用户撤销后续自动交接，真实配对卡 HOLD，保留病例投影、运行器和预算门。[唯一真实配对卡](tasks/20261128_REFLECTION_REAL_PAIR.md)

2026-11-28。Reflection 自动派发首轮 `d20261128104142-65f4d0` 完成且 Goal 回执齐。VIEW0 独立核对 41 项交付、69 项候选，30/30 合成检查，31 次 MockTransport，真实运行 0。只验证合成证据视图与消费。下一项真实宿主工具进程接线仍以合成输入运行，真病例预算门单列。[宿主接线卡](tasks/20261128_REFLECTION_HOST_ADAPTER.md)

2026-11-28。Reflection 单例实际发出及返回 7 个请求，累计 21/26，Critique/Refine 已执行，候选未被采纳，最终时间 10→1 由运行审计定位在 `predictor_override`，后续 `t3_time_calibration` 无改动。标称 Predictor 关闭与实效冲突。运行根含官方目标文件，已限权封存，进入模型未证。旧例不进入效果分母。转交零生成隔离和合法工具证据配对准备。[下一卡](tasks/20261128_REFLECTION_EVIDENCE_VIEW0.md)

2026-11-27。Reflection 最新服务器分支及 C2a 审计独立回读。旧单例末轮 6 次、累计 14/20、真实 Reflection 0、最终预测 0。J0 工程修复已归档且三份回放通过。原生 35B token 接口只做零生成探测。研究优先推进真单例、代表性冒烟与冻结队列评估，P01 容器独立。[真实评估任务卡](tasks/20261127_REFLECTION_LIVE_EVAL.md)

2026-11-27。补记 P01 镜像阶段的两项阻断。实验室执行侧 Docker Hub 直接探测超时，规划复测区分默认代理与直连。远端摘要保留为规划侧独立核实，执行侧登记 `REPORTED_BY_PLANNING`，本机未导入。可用 CPU 构建/运行环境和站点内网基底或获准离线归档并行准备，两门齐后接原卡，不重复宿主验收。[接续入口](tasks/20261127_P01_SERVER_OFFLINE_IMAGE.md#2026-11-27-手动接续入口)

2026-11-27。P01 服务器离线物料、宿主 stdio 独立验收 PASS。151 个 wheel 重算匹配，49 项源码无差，入口 2/2、G1T 47/47、两负例和干净对照。注册表回读基底平台 manifest `28fb5491…` 与 config `14379722…`，本地未导入。原生容器 NOT_RUN，账号缺原生构建与运行环境。运行时具备后沿原卡第 3 步接续，不重做已验阶段。[接续入口](tasks/20261127_P01_SERVER_OFFLINE_IMAGE.md#2026-11-27-手动接续入口)

2026-11-27。P01 服务器候选栈独立验收 PASS。新旧各 48 项与绑定回读一致，矩阵摘要与 3317 向量全量写入回执对应，六样本 6/6，两个工作流各一轮真实指南召回加缓存。回执更正为解码载荷相等，外层 trace 内容不等。镜像/GPU NOT_RUN。接续仅在服务器完成包锁、宿主回归，原生镜像待运行时。[新任务卡](tasks/20261127_P01_SERVER_OFFLINE_IMAGE.md)

2026-11-27。P01 原生参考独立回读 48 项源资源与 8 项冻结语料副本指纹，原绑定及日志一致，六项几何 6/6。32 条已验吞吐，参考外推 54.5 分钟，目标闭包与原生镜像未运行。按用户要求仅用服务器。原生宿主目标栈先行，无容器运行时仅阻断同镜像验收。[服务器任务卡](tasks/20261127_P01_SERVER_TARGET_KB.md)

2026-11-27。P01 ST 5.7.0 单版本对照终报 BLOCKED，0/6 达 0.999，六项余弦据报逐位相同。首轮 Chroma 写入冻结 staging 并触发摘要拒绝，隔离保留。后续隔离/复原链待核，数字仅作诊断。Colima amd64 模拟，原生吞吐待测；服务器已核存在 S2/v4 版本组。延后 Transformers/Hub 联动测试。[原生复验卡](tasks/20261127_P01_NATIVE_KB_RECOVERY.md)

2026-11-27。P01 目标镜像知识绑定终报 BLOCKED，旧向量筛查 0/6 达 0.999，范围 0.9559–0.9870；Colima 短测超过全量编码预算，未开重建，stdio 和召回未执行。上轮约 39 分钟、5 次启动，原始回执待独立回读。先做 ST 5.7.0 单变量闭环。[复验任务卡](tasks/20261127_P01_ST57_KNOWLEDGE_AB.md)

2026-11-27。P01 SDK 对齐回报五项版本、入口 5/5、合成 6/6、G1T 47 项、源码 49/49。S2/v4 固定的 Torch、NumPy、Transformers、sentence-transformers 与镜像不匹配，stdio 两项 BLOCKED。测试启动 4/3，超额证据仅诊断，Mac 回执待独立回读。下一阶段先筛查现有向量，再按需离线重建，回归须覆盖实际指南召回。[新任务卡](tasks/20261127_P01_KNOWLEDGE_ENV_REBIND.md)

2026-11-27。P01 MCP 1.x 重锁回报导入通过、六项合成契约 6/6，stdio 正反例被请求计量 SDK 版本守卫拦截。接续对齐 G1T 已验版本，保留 guard、源码和两版镜像。[SDK 依赖对齐卡](tasks/20261127_P01_SDK_LOCK_ALIGNMENT.md)

2026-11-27。Colima 原镜像零生成回报 5/6。包元数据与 pip check 通过，真实入口导入失败。P01 采用保持适配器 0.2.2 的 MCP 1.x 重锁，首测 1.30.0；重建以实际入口、stdio、六项合成测试及 49 份源码指纹为验收。原镜像及旧 manifest 状态保留。[新任务卡](tasks/20261127_P01_MCP_V1_LOCK_AND_REBUILD.md)

2026-11-27。收到 P01 宿主零生成回报（44 通过、5 失败、27 收集错误），以依赖缺失的环境诊断登记。规划独立重算冻结 staging 49/49，工作区 48/49，仅 graph.py 失配。待按原镜像执行 Mac 隔离合成验收。Apptainer 待获准软件来源。[Mac 唯一任务卡](tasks/20261127_P01_COLIMA_ZERO_GEN_ACCEPTANCE.md)

2026-11-26。P01 通用执行合同补充回报已登记。既有 exec 兼容，batch 需 invoke；实际目标配置与节点可用性待证。以 exec 为暂定本地分支，32 GiB A10G 为首测规格，10 GB 仅为参考。无平台操作或模型生成。[补充回执](../reports/ROUND2_P01_OFFICIAL_PHASE_SUPPLEMENT_20261126.md)

2026-11-26。Predictor 研究线结项验收 PASS，正式标记 `CLOSED_NEGATIVE`。四阶段：训练集内优势（T2 0.8611）、折外否定（T2 0.3889）、失败归因（伪标签来源/特征冗余/缺失编码/权限四类缺陷）、七臂控制变量消融（维度降至 7/8、缺失改 NaN、加账本约束后 T3 仍在 0.4955–0.5199、区间全跨 0.5）。历史 C-index 22 项追溯、21 项可重算；`np.ones` 事件指示缺陷仅 `pred_eval_02.py:237` 一处，in-sample 0.9538 不可溯源已撤销。跨折风险汇总方式差异（0.0449）大于臂间差异（0.0244），该项纳入[项目公共评价口径](../AGENTS.md#公共评价口径注意事项2026-11-26)。T2 同病例配对四前提 PASS（LLM 42/72、Predictor 28/72、上限 48/72、McNemar p=0.0094），输入信息等价性未通过。T3 患者级隔离与伪标签正式训练验证均 BLOCKED。决策覆盖、融合、伪标签训练冻结，模型优化停止。[结项报告](../output/predictor_close_01/predictor_research_summary.md) · [修订登记](../output/predictor_close_01/REVISION_LOG.md) · [状态清单](../output/predictor_close_01/final_gate_status.json)

2026-11-26。回读 A/C 原卡合成补测、C 线 11-25 开发配对、Reflection 历史纯度与 Predictor 折外回报。毕设聚焦 T1 的规则缺损与患者事实缺失。30 对同判 22/30 属已有开发证据，真实阶段、生产和外部验证各按原门槛。[进展与计划](ROADMAP.md#2026-11-26-项目进展与本科毕设计划)

2026-11-23。复核 A/C 里程碑停点，两个 PARTIAL 均有独立合成余项。原卡增补手动接续入口，保留实际数据与模型权限，既有测试未复跑。[A 接续](tasks/20261123_A_T1_REVIEW_EVIDENCE_MILESTONE.md#手动接续入口) · [C 接续](tasks/20261123_C04_1_P2_OFFLINE_MILESTONE.md#手动接续入口)

2026-11-23。A/C 里程碑均 PARTIAL。A 合成投影通过，真实证据 0/30。C 有限合成覆盖通过，P0 字段级访问偏差和 G3 授权缺证已登记，当前封存消费 NOT_RUN。[私有独立验收](../output/planning_ac_milestone_review_20261123/review.md)

2026-11-23。调整未来派发粒度。A 独立适用性协议与 C P0 封存回执已收件待独立验收，移出未派发队列。后续以 A 盲审证据包、C 离线消费者复验为两个独立里程碑；卡内步骤、正常失败修复及必要复验共用总预算，数据、角色和模型授权门分开。B/D 复核无待合并的可执行卡，本轮无新增实验结论。[分线规则](LINE_TASK_RULES.md) · [A 里程碑卡](tasks/20261123_A_T1_REVIEW_EVIDENCE_MILESTONE.md) · [C 里程碑卡](tasks/20261123_C04_1_P2_OFFLINE_MILESTONE.md)

2026-11-23。A S1/S2 静态合同与 C 制包前见证已独立回读。A 50 字段静态核对通过，选独立适用性预注册，历史标签复核 HOLD。C 保留整包/字段见证区别，H6 优先，H7 另列真实源权限，L-B 仅自洽，G3/P2 未启动。[A 新卡](tasks/20261123_A_T1_APPLICABILITY_PROTOCOL.md) · [C 新卡](tasks/20261123_C04_1_P0_SEALED_PROJECTION.md)

2026-11-23。A 放行准备与 C 投影设计独立回读，均部分通过。A 补动态决策页可见性与裁定视图；C 补整包摘要和字段级见证的区别及最小白名单。两项静态任务就绪，实际盲审、病例制包、原六查询与生产沿原门槛。[A 卡](tasks/20261123_A_T1_VISIBILITY_CONTRACT.md) · [C 卡](tasks/20261123_C04_1_PROJECTION_WITNESS_PREFLIGHT.md)

2026-11-22。C04-1-SCOPE-VERIFY 完工回执复核。最终技术子项 PASS，11 负例、4 正例与环回消费者记录闭合。两次失败分别止于计账及 overlay 装载，三次启动均留档，未见失败后再启动的授权回执，执行验收 PARTIAL。原六查询/生产继续 HOLD。[私有合成回执](../output/c04_1_scope_verify_20261122/handoff.json)

2026-11-22。下一批为 A 盲审放行前文档核查与 C 投影合同设计，两卡就绪，无实际审阅、新数据或查询复跑。[A 卡](tasks/20261122_A_T1_BLIND_RELEASE_PREFLIGHT.md) · [C 卡](tasks/20261122_C04_1_PROJECTION_DESIGN.md)

2026-11-22。C04-1-INPUT-SCOPE 独立验收 PARTIAL。最终存档 10 个合成材料摘要、738 条访问和一个环回消费者回执可核；负例 N2/N4 实际均走文本入口，逐文件白名单及越权即停门未通过。首轮越权后另跑两轮，完整访问核对限于最终存档。原六查询输入仍 HOLD，生产 HOLD。后续只准备隔离合成复核，未派发。[原回执](../output/c04_1_input_scope_repair_20261122/handoff.json) · [复核卡](tasks/20261122_C04_1_SCOPE_VERIFY.md)

2026-11-22。B-DATA-SEMANTIC-FIX 同槽复跑独立 PASS。18/18，54 对审计与白名单、输入标识闭合；修后 T1 78/85、T2 74/87，四项资格保持 UNKNOWN。0 模型/GPU。[私有复跑回执](../output/b_data_semantic_fix_replay_20261122/handoff.json)

2026-11-22。C04-1 软件送达核对通过，输入边界验收 REJECT。六条旧请求摘要一致，一处合格正文送达，合成探针重复计入。回放读取目标文件生成快照绑定，12 账本绑定相符；S1 存在同类输入路径。0 真实模型，原始目标是否进入序列化请求未证；生产 HOLD。[原回执](../output/c04_1_isolated_mapping_20261122/handoff.json) · [输入边界修复卡](tasks/20261122_C04_1_INPUT_SCOPE_REPAIR.md)

2026-11-22。仅更新派发权限及队列。B-DATA-SEMANTIC-FIX 重新单列原 18 槽局部修复、复跑和独立验收，原差异率无效；C04-1 隔离 CPU 映射与消费者对照资源齐备。两项均 `READY_TO_DISPATCH`，待用户明确启动，未产生新实验结果。[B 卡](tasks/20261122_B_DATA_SEMANTIC_FIX_REPLAY.md) · [C 卡](tasks/20261122_C04_1_ISOLATED_MAPPING.md)

2026-11-22。A-T1-INTENT-ADJUDICATION 制包完成。表单原件确认 T1 问本次活检建议，核对 6 份交付与 30 份盲包 SHA。实际盲审 BLOCKED，尚无独立审阅者或锁定结果，原基准得分保持。0 GPU／模型／新增留出组。[私有回执](../output/a_t1_intent_adjudication_20261122/handoff.json)

2026-11-22。D01 实际来源资格核查完成，3 来源，2 REJECT、1 HOLD_UNKNOWN。TCGA-PRAD 只作可能的 T3 受限对照，时间与输入空间资格未齐；D02 HOLD。0 患者级记录、下载、模型、GPU。[资格报告](../reports/ROUND2_EXTERNAL_DATA_FEASIBILITY_20261117.md)

2026-11-22。A 历史归因验收。报告和 11 工件指纹一致；两臂均 64/91，24 组共同错误、6 组分歧。原短路谓词命中 0/91，预算满后 44 次动作已派发。短路候选 STOP，旧实机预算撤回。仅排除 S4 后有 101 纯 T1 保守组待进一步资格。下一项为独立盲审，未派发。[归因报告](../reports/ROUND2_A_ATTRIBUTION_PROTOCOL_20261122.md) · [人工接续卡](tasks/20261122_A_T1_INTENT_ADJUDICATION.md)

2026-11-22。启用 A/B/C/D 分线交接，统括会话收件和独立验收。B/C 当前阶段收口，D 来源核对尚未执行。P01 M0 与 Docker 保留独立。[队列](CURRENT.md) · [回报格式](README.md#分线交接与回报格式)

2026-11-22。C04-S2 来源资格独立验收。三个位置的 S1 指纹一致，实际为两段正文，含一条合格分级推荐和同一无分级段落的两次命中。后续采用修正口径，一条隔离映射仍是提案。0 检索重跑、0 模型/GPU。[私有报告](../reports/ROUND2_C04_S2_SOURCE_MAPPING_ELIGIBILITY_20261122.md)

2026-11-22。C04-S1 冻结请求层消费基线验收。6 条查询、48 个控制臂位置可见，C02 参考为 0，原三处目标位置在 overlay 层均未送达。完整分级推荐数采用 S2 的校正。重排与 NLI 门均未触发，诊断效果未观测。0 模型/GPU。[私有报告](../reports/ROUND2_C04_S1_C02_CONSUMPTION_BASELINE_20261122.md)

2026-11-22。D 线准备回报已收件，既有规则 PASS。实际资格核查 0 个来源，D01 来源核对 NOT_RUN，外部评估分母 UNKNOWN。[准入规则](../reports/ROUND2_D01_EXTERNAL_ACCEPTANCE_DESIGN_20261121.md) · [D01 合同](tasks/20261117_D01_EXTERNAL_DATA.md)

2026-11-22。B-DATA-SEMANTIC-FIX 语义验收。原 18 槽的 T1/T2 新口径差异对独立重算为 78/85、74/87。执行方报告实际 38 次内容打开，成功轮审计覆盖 36 次，2 次失败轮读无逐项落盘。真实同次冲突、后验信息、纵向资格仍 UNKNOWN。0 模型/GPU。M1 待验，M2 HOLD。[私有报告](../reports/ROUND2_B_DATA_SEMANTIC_FIX_20261122.md)

2026-11-22。B-DATA-APPLICABILITY 实际读取 18 槽，独立选槽、清单、回执通过，配对语义 PARTIAL。M2 HOLD。[私有验收](../reports/ROUND2_B_DATA_APPLICABILITY_CASE_PLANNING_REVIEW_20261122.md) · [C04 规划](C04_EVIDENCE_ROLE_AND_APPLICABILITY_20261122.md)

2026-11-22。B-DATA-APPLICABILITY 只读合同核查独立验收。传输身份可冻结，上游绑定及时间、来源资格仍 BLOCKED，抽样 NOT_RUN。报告使用清单元数据复核，真实发生率保持 UNKNOWN。[规划验收](../reports/ROUND2_B_DATA_APPLICABILITY_PLANNING_REVIEW_20261122.md)

2026-11-22。B 线适用性只读规划登记。Phase 2 v5 官方字段变更已复核，真实时间资格与发生率待证。M0 为基线、M1 待资格、M2 HOLD。无新增病例、工具或模型。[本地统一裁定](../reports/ROUND2_B_APPLICABILITY_PRODUCTION_DECISION_20261122.md)

2026-11-22。R11 T1 Direct ReAct 隔离候选独立验收 27/27。模型请求无迟到正文，合法正文、原账本及同例双 Socket 均保留。全链和真实 35B HOLD。[规划验收](../reports/B12_R11_VIEW_FIX_PLANNING_REVIEW_20261122.md)

2026-11-22。R11 字符串和原生 MCP 旁路定界独立验收通过。仅批准 T1 Direct ReAct 隔离候选，完整数据准入和实机继续 HOLD。[规划验收](../reports/B12_R11_BOUNDARY_PLANNING_REVIEW_20261122.md)

2026-11-22。B12 零生成回归 83/84，正式默认关闭向后兼容 163/163 每臂。独立复现 R11 既有工具正文进入模型视图的时间截止缺口，真实 35B 晋级 HOLD。[规划验收](../reports/B12_REGRESSION_PLANNING_REVIEW_20261122.md)

2026-11-22。B12-SEMANTIC 隔离候选独立验收通过。程序冲突保全与历史模型原答失配分验，两项旧合同问题修正后独立复跑通过。正式接线未启动。[规划验收](../reports/B12_SEMANTIC_PLANNING_REVIEW_20261122.md)

2026-11-22。B12-RCA 独立验收 PASS。67 份冻结输入与 3 项交付核验一致，结构臂首次失配定位到 35B 原始回答的冲突字段。零生成。方案 A 获准进入隔离候选实现，尚未派发。[规划验收](../reports/B12_RCA_PLANNING_REVIEW_20261122.md)

2026-11-22。登记 B12 语义优化逐关计划。逐字段 RCA 接续卡已备，未派发。最小机制、回归、实机和入口验收尚未执行。纵向资格独立登记。[统一计划](B12_EXECUTION_PLAN_20261122.md)

2026-11-22。B12 短格式合成双臂实机完成。2 次真实 35B 请求，格式 2/2、完整语义 0/2。B12 臂正确记录证据组数及趋势未知，但未正确输出已有凭证的同次未裁冲突。未进行真实患者或生产验证。[本地规划验收](../reports/ROUND2_B12_SHORT_OUTPUT_PLANNING_REVIEW_20261122.md)

2026-11-21。B12 合成证据真实双臂实跑，2 次 35B 诊断的输入和输出已独立复核。来源呈现和趋势措辞部分改善，冲突状态仍未明确，处理臂截断。C03 真实病例准入 HOLD，两条冻结候选均未生成。[私有规划验收](../reports/ROUND2_BC_DIAGNOSIS_REPLAY_PLANNING_REVIEW_20261121.md)

2026-11-21。D01 外部验证集准入设计通过规划验收。承接 C03 通用失效规则，登记分组、盲化、缺失及拒绝回执，独立核对 18 个合成案例。实际来源资格与独立验证分母仍为 `UNKNOWN`。[准入设计](../reports/ROUND2_D01_EXTERNAL_ACCEPTANCE_DESIGN_20261121.md)

2026-11-21。B12 隔离候选与 C03 指南溯源完成并独立核对。登记真实 35B 诊断回放，C 最多两个既有合规病例，B 一个合成夹具，分别单因素配对。[交付与回执](CURRENT.md)

2026-11-21。登记 B1/B2 隔离工程候选与 C03 指南语料到模型消费的只读诊断。两条独立任务零新临床生成。正式包和平台操作暂停。[任务入口与回执](CURRENT.md)

2026-11-21。Phase 2 新训练发布独立接收，423 个病例目录、1,666 个文件通过逐文件指纹复核。本条只登记传输和 schema 变更，未运行训练或评测。[接收记录](../reports/ROUND2_PHASE2_SCHEMA_INTAKE_20261121.md)

2026-11-20。P01 Mac Colima 预检镜像构建交付通过书面验收。镜像配置与 manifest digest 已核对回执，AVX2 后端与服务器保存产物 SHA 一致。既有执行会话已回传官网公开取证和无头直读结果。Mac 已登录，当前 Linux 会话无法接入该标签页，二轮 phase 合同、账号权限与额度、以及 Colima 原件仍待 Mac 本机证据。正式 adapter、模型配对、目标 GPU 和同镜像三任务 Socket 仍待验。[本地阶段验收](../reports/ROUND2_P01_PACKAGE_PLANNING_REVIEW_20261120.md) · [官网回执](../output/p01_package_acceptance_20261120/official_phase_receipt.md)

2026-11-20。B 线第一步静态复核已通过有限验收。跨版本登记与互异标记分账，同一临床文件的不同卡片版本按同一份证据计。样例只用于规则检查，第二步时间资格继续 HOLD。[私有规划验收](../reports/ROUND2_B_SOURCE_TIME_STATIC_PLANNING_REVIEW_20261120.md)

2026-11-20。个人 WorkBuddy 5.11.3 界面确认 DeepSeek-V4.1-Flash（1017）。Codex 增加跨设备交接卡和按派发指纹回收结果的入口。个人版真实冒烟卡待返回。[个人桌面版交接](WORKBUDDY_DISPATCH_20261120.md)

2026-11-20。派发工程 WB-SMOKE 支持 Codex 按任务卡显式选择 WorkBuddy 托管智能体，读回 DeepSeek V4.1 Flash 型号后确认完成。本地 HTTP/ACP 冒烟通过，真实执行待 WMA 配置。无医学批次。[实现与复跑](WORKBUDDY_DISPATCH_20261120.md)

2026-11-19。既有三例归因与独立 staging 已验收。T3 的具体点估计起于诊断，表单和 Socket 原样传递。F06 的 60 起于填表。早期抽取结果保留供追溯，以新复盘为准。构建准备由用户转交，当前仅待新 AVX2 后端和实际 builder、base、wheelhouse 及 phase 回执。[最新复盘](../reports/ROUND2_P01_PREBUILD_PLANNING_REVIEW_20261119.md) · [唯一交接提示词](tasks/20261119_P01_DOCKER_BUILD_HANDOFF.md)

2026-11-19。原《主会话》保持完成状态。G2-TRACE-REVIEW 交新独立会话做 GT 盲、零生成归因。P01-OFFLINE-STAGING 交既有独立构建会话做实物准备，Mac/phase 待可核回执。候选为 P01-PROD-CANDIDATE-V1，T3 数值和 B 线晋级暂停。[优先级与派发清单](CURRENT.md) · [公开候选裁定](https://github.com/lancheq/chimera-agent-cloud/blob/9798cadfb9d6224a5aeb1529cb0d04b020081f43/round2/reports/ROUND2_P01_PROFILE_DECISION_20261119.md)

2026-11-19。G2-CASE-PILOT 首批三任务各一例已由原《主会话》完成并独立验收。真实取证、诊断、填表和双 Socket 闭合。T3 预测时域变化列入表单转接归因，观察随访 UNKNOWN。结果和详细证据仅保留本地。[首批规划验收](../reports/ROUND2_G2_CASE_PILOT_BATCH_PLANNING_REVIEW_20261119.md)

2026-11-19。A-F06-RECHECK 经原《主会话》桌面端 SSH 实际执行，预算动作在派发前停止、真实诊断和填表接续、两路 Socket 独立验收。T3 数值是预测，观察随访仍未知，时域依据和措辞单列。已放行 G2-CASE-PILOT 首批。[真实验收](../reports/ROUND2_A_F06_BUDGET_RECHECK_LIVE_PLANNING_REVIEW_20261119.md)

2026-11-19。G2-CASE-PILOT 正式入口和实际 MCP 的三任务零生成隔离门通过，T1 真实链路与两路 Socket 经独立核对。监督器事后回读误读工具名称后保守停止。T2/T3 为同批未执行病例，保持原许可和预算。[私有规划验收](../reports/ROUND2_G2_CASE_PILOT_T1_PLANNING_REVIEW_20261119.md) · [剩余两例接续卡](tasks/20261119_G2_CASE_PILOT_T2_T3_RESUME.md)

2026-11-19。G2-CASE-PILOT 已完成首批私有预注册，实际生成 0。接续按官方训练发布定义逐栏核查允许内容，记录时间 UNKNOWN，并在正式入口和 MCP 中独立验证病例许可及 GT 隔离。仅保留原三任务各一例预算。[唯一接续卡](tasks/20261119_G2_CASE_PILOT_INTAKE_CONTINUATION.md)

2026-11-19。A-F06-RECHECK 的两个自动前置轮均因回环和 GPU 访问受限停止，均未发真实请求。结论是执行环境阻断，随后改用桌面端 SSH。[宿主复核](../reports/ROUND2_A_F06_BUDGET_RECHECK_PLANNING_STATUS_20261119.md)

2026-11-19。A-BUDGET-CLOSE 通过规划零生成验收。原 F06 前五条控制请求与对照逐项一致，收费工具在发送前封存，诊断、填表和双 Socket 通过合成验证。201 项回归通过。[规划验收](../reports/ROUND2_A_BUDGET_CLOSE_PLANNING_REVIEW_20261119.md)

2026-11-19。A-F06 获批单例已执行。5 次实际生成均通过已到达请求的字段准入，余额归零后预算拒绝，诊断、填表和双 Socket 未到达。G2-CASE-PILOT 保持条件队列。[A-F06 规划验收](../reports/ROUND2_A_F06_PLANNING_REVIEW_20261119.md)

2026-11-19。B-DATA 和 P01-UPLOAD-PREP 完成只读调查并经规划复核。真实时间资格仍未知，历史 Mac builder 已定位，现时构建环境和目标 phase 待证。P01-PROFILE 第一版已更新，正式组合待首批病例证据。[当前队列](CURRENT.md)

2026-11-19。A-T3-INPUT 已经规划验收。130 项回归通过，T3 歧义时间字段被隔离，T1/T2 合法同名字段保留。无新增真实生成。修复后的真实模型、生产 profile、builder 及目标 phase 待证。[A-T3-INPUT 规划验收](../reports/ROUND2_A_T3_INPUT_UPLOAD_PLANNING_REVIEW_20261119.md)

2026-11-19。A-G2 的 T1/T2/T3 宿主工程冒烟经规划验收。三例、15 次生成、6 路输出，T2/T3 自然修订剩余计划。T3 合成时间字段经整份 JSON 到达请求并被误释为观察随访，修复前不晋级。上传准备已交，正式镜像、候选 profile 和平台条件待验。[A-G2 规划验收](../reports/ROUND2_A_G2_ADAPTIVE_HOST_SMOKE_PLANNING_REVIEW_20261119.md)

2026-11-18。B-TIME 完成并经规划验收。真实合格纵向对数量未知，生产前仍需可信截止和历史可得证明。接受在数据进入决策状态前建立独立视图的设计。[B-TIME 规划验收](../reports/ROUND2_B_TIME_PLANNING_REVIEW_20261118.md)

2026-11-18。A-SMOKE 由原《主会话》恢复并交付。规划接受前置调查。正式默认 `planned_react`，冻结 Adaptive 处于独立研究入口，35B 未监听。15 项交付、53 项实际源码及 4 个冻结夹具指纹核对一致。[前置调查](../reports/ROUND2_A_SMOKE_READINESS_20261118.md)

2026-11-18。B-MCP-SDK 接续原《主会话》，`d20261118203925-ff11b6` 结束并经规划验收。T1/T2 的真实 stdio 工具回执、计量发送、MockTransport 消费与双输出均匹配，T3 跳过。226 项回归通过，真实模型、服务器模板计数及病例时间资格待核。[规划验收](../reports/ROUND2_B_MCP_SDK_PLANNING_REVIEW_20261118.md) · [已执行接续卡](tasks/20261118_B_MCP_SDK_COMPATIBILITY.md)

2026-11-18。B-EVIDENCE-RECONCILIATION-BUILD 合成工程已验收。T1/T2 的未裁冲突状态经正式入口进入合成消费者，T3 显式跳过。346 项回归通过，其中 B 专项 37 项。真实 stdio 带工具分支在 G1T 请求格式校验处阻断，真实数据覆盖仍未知。[规划验收](../reports/ROUND2_B_EVIDENCE_RECONCILIATION_PLANNING_REVIEW_20261118.md) · [已执行任务卡](tasks/20261118_B_EVIDENCE_RECONCILIATION_BUILD.md)

2026-11-18。C01 召回深度对照通过 `codex-dispatch` 自动接续原会话并完成（`d20261118172600-65caa3`）。6 个配对有效，前 40 补回 1 条但失去 1 条，最终前五覆盖仍为 3/6。规划核验 16 项交付并接受前 40 不晋级结论，保留前 20 基线。[对照报告](../reports/ROUND2_C01_RECALL_DEPTH_COMPARISON_20261118.md) · [已执行接续卡](tasks/20261118_C01_RECALL_DEPTH_COMPARISON.md)

C01 冻结回放已验收。6 条查询的 48 个返回位置复现一致，8 个目标正文机会在召回、RRF 截断、重排结果窗的损失分别为 5、2、1。[回放报告](../reports/ROUND2_C01_FROZEN_RETRIEVAL_REPLAY_20261118.md)

2026-11-18 最新。C01 首轮已交付并获限定验收。6 条旧查询中 3 条命中完整目标正文，3 条的目标正文在冻结索引中但未返回。独立核对 11 项交付和 48 个诊断请求送达位置。下一步待交已有《定位 C01 检索损失》会话，做原样 CPU 回放。[汇总报告](../reports/ROUND2_C01_RETRIEVAL_LOSS_LOCALIZATION_20261118.md) · [唯一接续卡](tasks/20261118_C01_FROZEN_RETRIEVAL_REPLAY.md)

《主会话》交付 P01-G1T 的 SDK 请求计量接续。规划接受固定版本下的合成工程，核对 53 项交付产物和 198 项通过的测试记录。真实计数和服务端 schema 待验。[SDK 接续报告](../reports/ROUND2_P01_G1T_SDK_REQUEST_BOUNDARY_20261118.md)

当前接收会话、唯一入口卡和交付文件见 [CURRENT 顶部的派发清单](CURRENT.md)。下文保留各阶段的历史记录。

2026-11-18。G1T 调查已交付，33 项产物指纹一致，实际精确计数接线 `BLOCKED`。G1R 有限工程已经验收。151 项测试记录、18 条入口事件链及 30 个输出文件核对一致，4 条末端覆写由回执标记为消费合同失败。[G1R 规划验收](../reports/ROUND2_P01_G1R_PLANNING_REVIEW_20261118.md) · [G1T 调查报告](../reports/ROUND2_P01_G1T_EXACT_TOOL_CONTEXT_20261118.md)

## 2026-11-18 G1A/A02规划验收与手动接续

| Task | 当前结论/状态 | 材料 |
|---|---|---|
| G1A | PLANNING_ACCEPTED_LIMITED_ENGINEERING：330产物/69源码身份、81项日志、42事件合成链/两socket核对；无live工具模板或真实端到端通过声明 | [规划验收](../reports/ROUND2_G1A_A02_PLANNING_REVIEW_20261118.md) |
| A02 | PLANNING_ACCEPTED_BOUNDED_AUDIT：11交付身份、25历史绑定、4链12版本核查；未找到医学正确改判未消费的真实正例，18项回归矩阵仍仅设计 | 同上 |
| P01-G1R | MANUAL_HANDOFF_READY，用户转交唯一执行会话；已授权结构候选消费/唯一赋值/最终回执，0真实生成 | [完整任务](tasks/20261118_P01_G1R_REFLECTION_CONSUMPTION.md) |
| P01-G1T | QUEUED_MANUAL_HANDOFF；G1R审查后同一写入者另接，工具/结构模板精确计数及非生成探针，不并发 | [后继任务](tasks/20261118_P01_G1T_EXACT_TOOL_CONTEXT.md) |

本轮仅规划只读审查和任务编制，未自动派发/执行工程；机制整体NOT_READY，生产Reflection未启用、G2/构建/上传/平台仍冻结。下文旧在途状态以本条为准。

2026-11-18 10:31更新：A02 CLI已turn.completed并返回，11声明产物SHA一致，待规划验收；G1A改为用户批准的独立唯一代码写入会话，CLI d20261118103121-783ba8在途、尚无turn.completed，原主会话保持等待。0新临床批次，无工程/医学通过声明。[回执](CLI_DISPATCH_RECEIPTS_20261118.md)。

2026-11-18最新调度回执：G1A CLI请求因原主会话active writer失败；A02 CLI已建立独立thread但尚待turn.completed。不能将thread.started记为派发成功/机制验收。[完整回执](CLI_DISPATCH_RECEIPTS_20261118.md)。本轮无临床实验，旧MCP通道禁用。

## 最新接续（2026-11-17）

| 项 | 实际状态/门槛 | 材料 |
|---|---|---|
| B01 | DELIVERED_AWAIT_PLANNING_REVIEW，22:34:02完成；66标记/59记录/29风险组，认证消解0，无后台 | [报告](../reports/ROUND2_EVIDENCE_RECOVERY_FEASIBILITY_20261117.md) |
| B02-LIT | DELIVERED_AWAIT_PLANNING_REVIEW，22:34:22完成；5论文/3仓库，建议HOLD、真实纵向资格UNKNOWN，无后台 | [报告](../reports/ROUND2_B02_LITERATURE_FEASIBILITY_20261117.md) |
| P01-G1A | 用户已批准；本会话发送旧MCP端点失败，尚无送达回执。仅公共执行基础/0真实生成 | [Goal](tasks/20261117_P01_G1A_COMMON_RUNTIME.md) |
| A02 | 用户已批准；本会话创建旧MCP端点失败，无成功threadId。仅有界只读归因/最小修复契约 | [Goal](tasks/20261117_A02_REFLECTION_PATH.md) |
| P01-G1R | 待G1A接口+A02契约规划审查；由原主会话统一消费链修复，不开并发代码分支 | [调度与转交文本](REFLECTION_DISPATCH_20261117.md) |

当前没有新临床批次/生产Reflection启用/构建/上传/平台操作。下文旧运行状态按最新条目更新，不重复旧审计。

| 当前正式调度（2026-11-17 22:19） | 状态 | 证据/范围 |
|---|---|---|
| P01-MECH-G0 | 正常完成，有限交付规划接受；机制总体NOT_READY，G1/G2未启动 | [规划核查](../reports/ROUND2_P01_G0_PLANNING_REVIEW_20261117.md) |
| B01 | 正式派发并RUNNING，既有会话01a1e9da-451c-7113-8b39-1fbf5c93b801，sol High | [任务](tasks/20261117_B01_EVIDENCE_RECOVERY.md) |
| B02-LIT | 正式派发并RUNNING，新会话01a1e9e0-c5da-7570-9291-b97e8f08670e，sol High | [任务](tasks/20261117_B02_LITERATURE_AND_FEASIBILITY.md) |
| P01-G1A | PROPOSED_NOT_DISPATCHED，拟复用主会话的共用基础修复，0真实生成 | [接续Goal](tasks/20261117_P01_G1A_COMMON_RUNTIME.md) |

| 最新接续（2026-11-17 22:12） | 状态与证据 | 材料 |
|---|---|---|
| Codex通道恢复 | 官方MCP刷新；实际创建/消息回读通过，完整保留历史4消息/2创建错误；非医学实验 | [诊断](../reports/ROUND2_CODEX_SESSION_CHANNEL_REPAIR_20261117.md) |
| B01接收确认 | 已创建01a1e9da-451c-7113-8b39-1fbf5c93b801，sol High；仅读任务卡/回执，66条分析未启动 | [任务卡](tasks/20261117_B01_EVIDENCE_RECOVERY.md) |
| P01-MECH-G0 | 主会话已交付，待规划独立审查，G1/G2未开始；本轮只读确认交付不等于验收 | [完成度报告](../reports/ROUND2_P01_MECHANISM_COMPLETENESS_20261117.md) |


最新调度（2026-11-17）：先P01-MECH机制验收；正式打包/上传/平台准备冻结。规划不承担工程，原有《主会话》执行。仅G0可启动，G1/G2待规划冻结，不是新实验结果。

| Task | 状态与依赖 | 指令 |
|---|---|---|
| P01-MECH | HANDOFF_READY_DISPATCH_FAILED：跨会话HTTP传输失败、未取得送达回执，待用户转交；仅G0具备启动条件→规划审查→G1接线→G2有限真实模型→规划验收→再决定构建 | [完整Goal](tasks/20261117_P01_MECHANISM_WIRING_AND_E2E.md) |


| 工作 | 测量对象与结果 | 报告 |
|---|---|---|
| 数据池登记 | 三来源1275条记录不是独立患者数；来源／版本分账 | [登记](../round2/reports/ROUND2_DATA_POOL_REGISTRATION_20261113.md) |
| 冲突来源审查 | 171条候选，105条可解释、66条未裁；不改原值 | [审查](../round2/reports/ROUND2_CONFLICT_SOURCE_REVIEW_20261113.md) |
| 信息与成本边界 | 75项测试、423条官方输入绑定；不测医学提分 | [验收](../round2/reports/ROUND2_S2_FULL_SCOPE_ACCEPTANCE_20261113.md) |
| 固定／自主候选 | 共同计划、观察、权限，脚本＋真实MCP验收 | [候选](../round2/reports/ROUND2_SHARED_PLAN_CANDIDATE_ACCEPTANCE_20261113.md) |
| 首轮真实配对v1 | 91例，两组均60正确；自主控制失败较多 | [结果与机制](../round2/reports/ROUND2_S4_PAIRED_RESULTS_20261114.md) |
| 控制修复v2 | 接口和有限恢复工程验收，不是提分实验 | [修复](../round2/reports/ROUND2_CONTROL_REPAIR_ACCEPTANCE_20261114.md) |
| v2首次正式尝试 | 源码实际导入v1，私有分析拒绝；760次调用不作v2医学结果 | [失效取证与数据范围](../round2/reports/ROUND2_S4_V2_PROVENANCE_FAILURE_20261115.md) |
| v2-r1有效完整对照 | 182组别全成功；两组64/91，自主信息少10.33%，组内token约2.22倍；无准确率优势证据 | [有效结果与机制](../round2/reports/ROUND2_S4_V2_RESULTS_20261115.md) |
| 原始文献定位修正 | 已有相似实验及负面证据比较；S4降为工程基线，非新生成 | [文献比较](../round2/reports/ROUND2_LITERATURE_POSITIONING_20261115.md) |
| 6例／47次离线机制复盘 | 3例同临床事实但请求不同；23次早停少25单位，24次无患者信息节省；未作因果干预 | [机制复盘](../round2/reports/ROUND2_MECHANISM_REVIEW_20261115.md) |
| 两份任务规则来源／适用性审查 | 69条全覆盖；36窄义相符、17条件不全、13偏差、3未定位／说明；0新调用，资源未改 | [来源台账与单一候选](../round2/reports/ROUND2_EVIDENCE_APPLICABILITY_AUDIT_20261117.md) |
| C02来源／适用条件证据包 | 工程204测试＋真实MCP/CPU检索/stub消费通过；默认关闭，仅2原文载体；医学NO_GO、0新临床生成 | [验收与边界](../round2/reports/ROUND2_EVIDENCE_PACKAGE_ACCEPTANCE_20261117.md) |

更早试验见 reports 下的过程报告。不同患者集合／输入版本／统计环节不能连成一条提分曲线，重复调用不增加独立患者数。

工具试验（非医学实验）：[Codex → DSH 委派](DSH_DELEGATION_20261114.md)，无敏感数据冒烟通过。


## 2026-11-17 规划与任务登记（不是新实验）

| ID | 状态与产出 | 指令／证据 |
|---|---|---|
| INIT-20261117 | 状态恢复完成，0新临床生成，冻结源码与历史产物复核通过 | [规划报告](../round2/docs/ROUND2_PLANNING_INITIALIZATION_20261117.md) |
| MECH-20261115 | 已完成的6例／47次只读复盘，本轮恢复并补入导航 | [机制报告](../round2/reports/ROUND2_MECHANISM_REVIEW_20261115.md) |
| LIT-20261115 | 既有比较性核查，含负面结论与适配限制，不当新机制实验 | [定位报告](../round2/reports/ROUND2_LITERATURE_POSITIONING_20261115.md) |
| A01 | PLANNING_ACCEPTED_WITH_ADDENDUM：69条交付已验收，P60理由更正在C02新补充中落实 | [验收卡](tasks/20261117_A01_SOURCE_APPLICABILITY.md) |
| A02 | 具备条件，待用户确认；Reflection检测／纠正／审核／消费分层 | [任务指令](tasks/20261117_A02_REFLECTION_PATH.md) |
| B01 | 具备条件，待用户确认；66条未裁候选的恢复与合法成本 | [任务指令](tasks/20261117_B01_EVIDENCE_RECOVERY.md) |
| C01 | 可静态准备，规范冻结依赖A01；检索／诊断利用分开评价 | [任务指令](tasks/20261117_C01_RETRIEVAL_CONTRACT.md) |
| D01 | 具备条件，待用户确认；最多3个外部来源的资格与目标映射 | [任务指令](tasks/20261117_D01_EXTERNAL_DATA.md) |

上述READY不表示已派发或已生成结果。正式临床批次、训练、批量下载和平台提交均未启动。


| 新Task | 状态／边界 | 指令 |
|---|---|---|
| A01规划验收 | 接受进入候选准备，P60理由更正为必做项；非专家医学裁定 | 本地output/planning_c02_control_20261117/a01_planning_review.json |
| C02 | PLANNING_ACCEPTED_ENGINEERING_CLINICAL_NO_GO：工程结题，真实覆盖门槛未满足 | [完整目标](tasks/20261117_C02_EVIDENCE_PACKAGE.md) |

C02交付：DELIVERED_AWAIT_PLANNING_REVIEW。工程通过与医学晋级分开；真实合法格式/条件/来源覆盖未完成，临床NO_GO。[未执行验证草案](../round2/docs/ROUND2_EVIDENCE_PACKAGE_VALIDATION_DRAFT_20261117.md)。


| 规划终验 | 已核查证据／状态 | 报告 |
|---|---|---|
| C02终验 | 独立111项通过，与执行204项重叠；271新冻结／3321既有／278旧源码保全；工程通过、医学NO_GO；184公开文件独立回读 | [规划终验](../round2/reports/ROUND2_C02_PLANNING_ACCEPTANCE_20261117.md) |


| 顺序调整 | 状态／口径 | 材料 |
|---|---|---|
| P01提交准备 | READY_AWAIT_USER；先机制触发／消费与实际离线镜像，再一次validation冒烟；0新实验／0提交 | [新计划](../round2/docs/ROUND2_SUBMISSION_SMOKE_FIRST_PLAN_20261117.md) · [任务卡](tasks/20261117_P01_TRIGGER_AND_SUBMISSION_READINESS.md) |


| 接续登记 | 状态与证据 | 材料 |
|---|---|---|
| P01-PACK | 只读报告存在，41控制文件SHA复核一致；NOT_READY，非构建验收 | [审查](../round2/reports/ROUND2_P01_PACKAGING_AUDIT_20261117.md) |
| P01-GIT | 已有仓库public；过程快照与独立构建分开，未新建仓库或上传 | [审查](../round2/reports/ROUND2_P01_PUBLIC_RELEASE_AUDIT_20261117.md) |
| B02 | INVESTIGATE／NOT_DISPATCHED；先文献、作者实现与合法纵向可行性；0实验 | [候选](../round2/docs/ROUND2_LONGITUDINAL_EVIDENCE_CANDIDATE_20261117.md) · [待派发任务](tasks/20261117_B02_LITERATURE_AND_FEASIBILITY.md) |
| 接续总控 | Mac原件未接收，SSH自动审批／消息连接阻断明确记录 | [整合报告](../round2/reports/ROUND2_P01_REVIEW_AND_B02_INTAKE_20261117.md) |
