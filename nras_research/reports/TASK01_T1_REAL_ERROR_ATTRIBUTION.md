# 任务 01｜T1 真实历史错例归因

三次历史运行覆盖同一组 91 例，错例并集为 **32 例**，包含 **82 次错判**。其中 **9/32（28.12%）** 至少有一臂缺少能阻断原决策分支的患者事实，已核定的缺失都涉及历史权限或输入投影。其余错例主要涉及指南适用范围、条件判定或证据解释。

## 一、数据来源与分析口径

| 臂 | 历史运行 | 决策正确 | TP | FN | FP | TN | FP 占本臂错误 |
|---|---|---:|---:|---:|---:|---:|---:|
| Fixed（F） | `s4_shared_plan_performance_20261115_v2r1` | 64/91 | 55 | 1 | 26 | 9 | 26/27（96.30%） |
| Adaptive（A） | `s4_shared_plan_performance_20261115_v2r1` | 64/91 | 55 | 1 | 26 | 9 | 26/27（96.30%） |
| Final Profile（R） | `challenge_final_profile_20261204` | 63/91 | 56 | 0 | 28 | 7 | 28/28（100.00%） |

发布参考中阳性 56 例、阴性 35 例。F/A 各命中 55/56 阳性，却各将 26/35 阴性判为活检。R 命中 56/56 阳性，误荐活检 28/35。并集病例中 30/32 为 FP 方向，82 次错判中 80 次为 FP（97.56%）。F/A 共有 24 例错误，各独有 3 例。三臂共同错误 24 例，仅 F 2 例、仅 A 2 例、仅 R 2 例、F/R 1 例、A/R 1 例。R 新增的两例分别为 `PT-pseudo_c9d31197c533`、`PT-pseudo_d7d26761c714`。三臂都正确的病例为 59 例。

R 沿用项目历史 Adaptive v2 计划式 ReAct（冻结配置 `adaptive_v2_smoke`）。91 个终态的外部 Reflection 均未触发，内部反思消费阶段有 0 例字段改动。因此后文以独立 Reflection 试验评估反思。R 的首屏只有年龄、DRE、既往活检状态、就诊类型。患者工具只开放 M/P/L。F/A 首屏另含病例叙述、部分既往病理和 PSA 速度，患者工具额外开放 N。三臂在输入视图及运行配置上均有差异，准确率差异不能识别单一机制效应。

历史源通过 S4 工作者输入清单、Final Profile 冻结名册及输出哈希绑定。逐例比对工具事件、读回的结果、诊断请求中的完整工具观察，R 额外核对线上的冻结请求记录。分级复核使用同伪编号的 `data/task1/agent_input` 完整结构化记录，只在记录存在对应值时使用。旧记录存档、工具成功送达与首次屏幕可见分别记录。绝对历史决策截止时间未获证实。历史 A 线的 30 例表、91 例账本和汇总用于对账，旧的未取栏目桶仅表示获取行为。32 例病历中，已确诊后复评 27 例（其中明确记录主动监测 2 例）、既往阴性后复评 4 例、初诊路径的 PSA/MRI 随访 1 例。每一个历史风险组对应一个病例槽，存档没有确认独立患者身份。

Reflection 探索批 3 例和重决策扩样 10 例共 13 个历史槽，均从同一已暴露的发布队列抽样。P0 补充试验为相互独立的合成患者情境，普通 ReAct 决策匹配 24/42，其中 18 个自然错误来自正常运行，无故障注入。另有 18 个单规则情境，本分析的患者级分母排除这 18 个情境。
汇总中的 P0B 保留历史开发槽的数字后缀。

归因是已知标签的单人回顾编码，评价本次就诊是否建议取材。发布标签代表赛事参考建议。**24/32 例**标有临床意图或参考不确定性，主要源于旧片可比性、既往取样目的、患者偏好或监测计划等未决信息。既有 A/B 审计的独立临床盲审未完成。标记保留在分母内，分类型比例描述此固定样本，不估计临床真实误治率。

## 二、五类错误归因体系与发生频率统计

| 分类 | 可核验判定 |
|---|---|
| E1 | 原始栏目或完整结构化病理含未送达的新事实，足以否定原理由的关键前提或改变评估分支。重复事实、弱支持及未知均不计。 |
| E2 | 决策使用了不适用人群或目标的条款，或检索未提供相应分支且理由以错误分支替代。仅未查询不单独作根因证据。 |
| E3 | 把阈值、合取、例外或酌情建议用错，或把未知病灶变化、监测计划、预期获益等当成已判定。 |
| E4 | 已送达证据中存在时间/来源张力，理由错误放大斜率、忽略相反时段或混用不同来源。 |
| E5 | 原决策的决定性对照事实及场景已可见，仍以相同的风险信号维持原方向。静态轨迹只能支持可见证据未正确消费，不能识别内部心理锚定。 |

每个错判有一个主码和至多一个次码。先核实未送达的新事实，再核对显性时序与条件错误、适用性和已见证据的取舍。同例各臂可有不同机制。病例代表码取错误臂主码众数，平票按 E1、E4、E3、E2、E5 的顺序，其余平票依 F/A/R 顺序选择该臂次码。病例代表分布与所有错判分布分别呈现。

| 分类 | 并集病例主/次 | F 错判主/次（27） | A 错判主/次（27） | R 错判主/次（28） | 全部主码（82） | 全部次码 |
|---|---:|---:|---:|---:|---:|---:|
| E1 决策影响型证据缺失 | 6/0 | 2/0 | 2/0 | 9/0 | 13/82（15.85%） | 0 |
| E2 指南检索或适用范围错配 | 9/17 | 7/15 | 8/14 | 11/14 | 26/82（31.71%） | 43 |
| E3 条件误用或将未知按已确定处理 | 9/4 | 11/2 | 9/4 | 4/2 | 24/82（29.27%） | 8 |
| E4 时序或多源证据矛盾 | 2/2 | 2/2 | 1/1 | 1/0 | 4/82（4.88%） | 3 |
| E5 证据已见后的推理失效或锚定 | 6/0 | 5/0 | 7/1 | 3/0 | 15/82（18.29%） | 1 |

五类每列主码之和等于列分母。E5 的决定性事实已在模型上下文，可与其它未取而无决策影响的栏目共存。E1 表示阻断原决策分支的回顾性证据，研究没有运行取回后的反事实改判。

| 分母 | 有未送达且影响决策的事实 | 有未取项但无已核实影响 | 至少一项授权栏目未送达 | 授权未送达栏目含影响事实 | E5 已见决定性事实 |
|---|---:|---:|---:|---:|---:|
| Fixed（F） | 2 | 25 | 27 | 0 | 5 |
| Adaptive（A） | 2 | 25 | 27 | 0 | 7 |
| Final Profile（R） | 9 | 19 | 11 | 0 | 3 |
| 全部错判 | 13 | 69 | 65 | 0 | 15 |

Q2 的患者单位为 **9/32** 与 **23/32**。按错判单位为 **13/82** 与 **69/82**。回查 240 个未送达的栏目/字段×错判组合，其中 13 个含关键事实，217 个有内容但没有足以阻断的反例，10 个为空或无该类实质报告。同臂同一缺失可经其它来源补齐，例如 MRI 同时给 PSAD，或首屏已给 GG3。H 的阴性有查问范围限制，不能补成无任何家族史。

13 项关键事实全部属于范围排除，具体为 R 的旧病历 N 5 项和完整病理分级 B 4 项，以及 F/A 的 B 各 2 项。在 65 次至少有一个合法栏目未送达的错判中，**0/65** 有经核实的合法遗漏足以阻断原分支。这 65 次与有范围排除的病例可以重叠。R 的权限排除了既往便笺，但其中的独特事实只有部分病例与错误直接相关。

收到与审查分支有正文线索的错判，F/A/R 各 2/27、2/27、0/28。未查询为 10/27、16/27、26/28；其余查询返回缺相应正文线索。线索识别要求命中条件正文，目录、章节号或摘要近邻不足。送达片段保留检索源及指纹，实际 KB 混有 EAU 2025、2026 片段和项目简化摘要。比对所用的 EAU 2025 条款来自历史冻结投影与原规则文本。初评疑诊场景中，PI-RADS≤2 分支的低怀疑 PSAD 门槛为 <0.20，PI-RADS 3 分支为 <0.10，两者均须核 DRE 和家族史。<0.15 见低危主动监测稳定情境等讨论，不能跨场景当作 PI-RADS 3 强制取材阈值。

## 三、逐例真实错例归因总表

每个视图格按 **已送达 / 未取** 排列。M 为 MRI，P 为 PSA 序列，L 为化验，N 为既往病历，H 为家族史，B 为既往组织学分级详情。× 为权限范围外，! 为曾请求但未送达，+ 为证实有决策影响。已由首屏或已取报告直接给出的分级不再列为 B 缺失。预测与错误码均按 F/A/R 顺序。

| 病例 | 场景 | GT | F/A/R 判定 | F 视图 | A 视图 | R 视图 | F/A/R 主次码 | 代表主次码 | 边界标记 | 未取核查与机制 |
|---|---|---|---|---|---|---|---|---|---|---|
| PT-pseudo_0169468160c6 | 阳性后复评 | yes | no/yes/yes | PMN / L!H×B× | PLM / NH×B× | PML / N×H×B× | E2；—；— | E2 | 是 | 既往针吸组织学确诊，既往记录记载随访及 PSA 187。 F 识别已确诊与分期优先。发布标签为 yes，但理由仅强调极高 PSA 和可能转移，未交代再次取材目的。 |
| PT-pseudo_01b643727538 | 阳性后复评 | no | yes/yes/yes | PML / NH× | PML / NH× | PM / LN×+H×B× | E5/E2；E2/E5；E1/E2 | E1/E2 | — | 既往活检为 GG3，旧记录近 8.6，另有转诊 PSA 9.9。 F/A 明确看到 GG3。F 引用排除常规主动监测的证据却仍建议活检。R 只见阳性活检状态、未见 GG3，借诊断线索直接推出取材。 |
| PT-pseudo_0615b2bd8504 | 阳性后复评 | no | yes/yes/yes | PMN / LH× | PMN / LH× | PM / LN×+H×B× | E5/E2；E5/E2；E1/E2 | E5/E2 | — | 既往 Gleason 3+4 已确诊。PSA 115.9 后安排高级影像与程序规划。 F/A 已见既往组织学和高级影像规划，仍用外侵疑点及 PSA 160 推出再取材。R 缺失既有病理和当前管理安排。 |
| PT-pseudo_079636ac5644 | 阳性后复评 | no | yes/yes/yes | PMN / L!H× | PML / NH× | PML / N×H×B× | E3；E3；E3/E2 | E3 | 是 | 既往 TRUS 活检 Gleason 3+4/GG2，继续 PSA 追踪。 F/A 初始文本已给 GG2。三臂均从 PI-RADS 4 和 PSA 6.8 推到活检，缺少旧片可比病灶大小及明确复查目的。 |
| PT-pseudo_11345b8a7ab3 | 阳性后复评 | no | yes/yes/yes | PMN / LH×B× | PM / LNH×B× | PML / N×H×B×+ | E2；E5/E2；E1/E2 | E1/E2 | — | 转诊记录仅记 PSA 108.5、症状及复评，未给分级。 F/A 首屏提示活检证实高等级癌。A 仍把高等级既往确诊当成再次取材的加分。R 缺的是既往高等级组织学，而非 PSA。 |
| PT-pseudo_11fe9c6ca833 | 阳性后复评 | no | yes/yes/yes | MNP / LH×B× | MN / PLH×B× | PML / N×H×B× | E2；E3/E2；E2 | E2 | — | 旧便笺记 PSA 38 至 86 并转诊安排 MRI。 已活检证实，PSA 190 与 PI-RADS 5 不能自行授权组织学确认。A 假定必须更新分级，未说明哪项管理会改变。 |
| PT-pseudo_175e6ad47991 | 阴性后复评 | no | yes/yes/yes | MPN / L!H×B× | MP / LNH×B× | PM / LN×H×B× | E3；E3；E3 | E3 | 是 | 旧记录 PSA 18.3→16.6、既往活检阴性，安排复查。 79 岁、既往阴性、当前 PSA 28 与 PI-RADS 5。持续怀疑下可考虑复查，三臂从风险直接给确定建议，未处理寿命、获益和偏好。 |
| PT-pseudo_17f110c9e142 | 确诊/监测 | no | yes/yes/yes | MNP / L!H× | MN / PLH× | PM / LN×H×B× | E3/E2；E3/E2；E2 | E3/E2 | 是 | Gleason 3+4，有明确主动监测记载，近次 PSA 6.9。 F/A 有主动监测事实，但未核旧 MRI 可比性及复查条件，以 MRI、DRE 与 PSA 代替病灶进展判据。R 未取得主动监测细节，按通用高疑似逻辑给 yes。 |
| PT-pseudo_1a4e0cf3b927 | 阳性后复评 | no | yes/yes/yes | PMN / L!H× | PM / LNH× | PM / LN×H× | E3/E2；E2；E2 | E2 | 是 | 近期 PSA 6.3，安排复评既往组织学确诊，未给纵向 MRI。 既往阳性，PI-RADS 5 与 PSAD 0.427。F 把适合主动处置视为已证，A/R 以 MRI 高分直接要求重复活检。 |
| PT-pseudo_1dc32184cab6 | 阴性后复评 | no | no/yes/no | PML / N!H×B× | PML / NH×B× | P / MLN×H×B× | —；E5/E2；— | E5/E2 | 是 | 既往系统活检阴性，旧 PSA 0.4–0.6，轻症保守处理。 A 已见 PI-RADS 4、PSA <1、PSAD 约 0.02、正常 DRE 和既往阴性，仍把 MRI 视为强制动作。同样 M/P/L 的 F 给 no。 |
| PT-pseudo_20a7e91c494c | 阳性后复评 | no | yes/yes/yes | PNM / L!H×B× | PNM / L!H×B× | PML / N×H×B× | E2；E5/E2；E2 | E2 | 是 | 旧 PSA 2.6→3.9，低游离比例并安排复评，未说明方案性复查时间。 PI-RADS 4 与 PSAD 0.07 已入 MRI 结果。A 明示两种风险方向和既往阳性仍默认再取材，F/R 从诊断风险直接推出重复活检。 |
| PT-pseudo_2b3ef1d3a505 | 阳性后复评 | no | yes/yes/yes | MLN / P!H× | MLP / NH× | PML / N×H×B× | E3/E2；E2；E2 | E2 | 是 | 旧注记 PSA 2.5 与 3.0、安排复检，未有病灶序列。 PSAD 0.06 与 PI-RADS 5、DRE 结节并存。F 把未验证的低级别/进展用于决策。A/R 明示低密度仍把影像风险写成即时取材。 |
| PT-pseudo_2e4988b84112 | 阳性后复评 | no | yes/yes/yes | PMN / LH×B×+ | PMN / L!H×B×+ | PML / N×H×B×+ | E1/E2；E1/E2；E1/E2 | E1/E2 | — | 旧便笺追踪 PSA 30.1、41.3、55.6，未给组织学分级。 PSA 70、PI-RADS 5，三臂知道既往阳性但未见完整结构化 GG4/Gleason 4+4，仍要求组织学确认或更新。高危确诊分级具体改变当前管理分支。 |
| PT-pseudo_34647958aba3 | 阳性后复评 | no | yes/yes/yes | PML / N!H×B× | PML / N!H×B× | PML / N×H×B× | E2；E2；E2 | E2 | 是 | 旧 PSA 4.3→4.9；已知既往阳性后转诊，未给病理分级。 已知先前癌症，三臂用 PI-RADS 5、DRE 异常及 PSA 7.6 作重复活检触发。旧 MRI 及复查方案未建立。 |
| PT-pseudo_37d8ae9b27f1 | 阳性后复评 | no | yes/yes/yes | PMN / LH×B× | PMN / LH×B× | PM / LN×H×B× | E4/E2；E4/E2；E2 | E4/E2 | 是 | 旧便笺 PSA 4.1、4.7，有常规随访描述。 F/A 同时见 PSA 序列与旧记录，近值 4.7→4.8、PSAD 0.053，却称近期显著上升。R 见序列回升、无近值便笺且把影像推成复查必要。 |
| PT-pseudo_3b6ea1920967 | 阳性后复评 | no | yes/yes/yes | PMN / LH×B× | PMN / LH×B× | PML / N×H×B× | E2/E3；E2/E3；E2 | E2/E3 | 是 | 转诊后复查 PSA 4.5→5.1→6.5，既往活检已阳性。 PSAD 约 0.11。F/A 讨论复查却未取得可执行的主动监测分支，不能把 PI-RADS 4、加速或既往阳性合并成组织学确认命令。 |
| PT-pseudo_3cc88c81f35a | 阳性后复评 | no | yes/yes/yes | MNP / LH×B× | MNP / LH×B× | PML / N×H×B× | E2；E5/E2；E5/E2 | E5/E2 | 是 | 旧 PSA 6.4、6.7，近值 8.3，已索要既往影像和活检档案。 A/R 明示当前 MRI 为 PI-RADS 2，且已有阳性活检，仍以 DRE 结节和密度/PSA 压过阴性影像。F 的理由未权衡 MRI。 |
| PT-pseudo_3ceacc9b660b | 阳性后复评 | no | yes/yes/yes | NML / P!H×B× | NML / P!H×B× | PLM / N×H×B× | E3/E2；E3/E2；E3/E2 | E3/E2 | 是 | 旧便笺一次轻降至 4.8，之后升至 5.4；病人无明显尿路症状。 PI-RADS 3、PSAD 0.13、既往阳性。F/A 的已见旧便笺有后段回升，未取 PSA 序列总体上升。三臂均未核对旧片稳定性而断言进展需取材。 |
| PT-pseudo_47d8b39fd07f | 阴性后复评 | no | yes/yes/yes | MPN / L!H×B× | MPN / L!H×B× | PML / N×+H×B× | E3/E4；E3/E4；E1/E3 | E3/E4 | 是 | 既往阴性活检，旧便笺 PSA 23.5 且已报告 PI-RADS 3。 F/A 收到既往阴性分支却把 0.19>0.15 当成重做依据，并忽视 23.5→21.0 的跨来源回落。R 缺旧便笺以 21.0 和快速升高为核心。 |
| PT-pseudo_4b950525e6a8 | 阳性后复评 | no | yes/yes/yes | NMP / LH× | NM / PLH× | PM / LN×+H×B× | E5/E2；E5/E3；E1/E2 | E5/E2 | — | 既往 TRUS 活检已明确 Gleason 4+4，病理结果已告知。 F/A 已收病理便笺，F 明示已知高等级仍开出活检，A 将 4+4 写成 GG3。R 缺分级，重复用 PSA、MRI 作诊断信号。 |
| PT-pseudo_4c6b2b2bbf94 | 阳性后复评 | no | yes/yes/yes | PMN / LH×B× | PMN / L!H×B× | PML / N×H×B× | E4/E2；E2；E4/E2 | E4/E2 | 是 | 旧便笺只记录转诊及等待 MRI，心血管管理稳定。 F/R 强调用上行趋势证明组织学进展，实际工具记录最近两点从 4.6 到 4.7 相隔约 16 月。PSAD 约 0.07。A 的主要信号是把 MRI 取样策略当适应证。 |
| PT-pseudo_4f33b0253633 | 阴性后复评 | no | no/yes/yes | PML / N!H×B× | PML / N!H×B× | PML / N×H×B× | —；E3/E2；E3/E2 | E3/E2 | 是 | 早期 PSA 4.6→5.0，转诊评估；没有新旧 MRI 对比。 既往活检阴性，PI-RADS 3、PSAD 0.16。A 实际取得 §5.7.1、另有简化知识片段，A/R 都把 0.15 用成重做活检触发。 |
| PT-pseudo_562159dc2cc6 | PSA/MRI 初诊路径 | no | yes/no/no | PML / N!H×B× | PML / NH×B× | MPL / N×H×B× | E3/E4；—；— | E3/E4 | 是 | 旧便笺 PSA 9.3→6.7→9.9，呈波动，未给额外分级。 F 已看到 PI-RADS 2、PSAD 0.19、正常 DRE，取得诊断条款；用工具的 PSA 单向上行与 48 岁自行确立必须取材，未对照首屏的波动史。广义家族史依然未知。 |
| PT-pseudo_590e7b237744 | 阳性后复评 | no | yes/yes/yes | PMN / L!H×B× | PMN / L!H×B× | PML / N×H×B× | E3/E2；E2；E2 | E2 | — | 旧记录有 PSA 5.4→4.5、症状轻和转诊。 已确诊低级别、79 岁。F 以 PSA 速度和 PSAD 0.161 当作临床行动阈值，A/R 以 PI-RADS 4 与速度推断取材，三臂均未建立管理获益。 |
| PT-pseudo_c39e94a13920 | 阳性后复评 | yes | yes/no/yes | PMN / L!H×B× | PML / N!H×B× | PM / LN×H×B× | —；E2/E3；— | E2/E3 | 是 | 旧记录 PSA 7.1 及持续升高，常规化验稳定。 A 取到 §5.5.7，却以 PI-RADS 3/PSAD 0.08 的诊断期低危逻辑给 no。已知既往阳性，本次参考意图是中危主动监测下确认活检。 |
| PT-pseudo_c55496c11421 | 阳性后复评 | no | yes/yes/yes | PMN / LH× | PMN / LH× | PM / LN×H×B× | E3/E2；E3/E2；E2 | E3/E2 | 是 | 旧便笺 PSA 3.3、常规随访与稳定合并症。 82 岁、MRI PI-RADS 4、PSAD 约 0.11。F/A 未核寿命、治疗获益与复查适应证；F 写成新发病灶但无可比旧片。R 以诊断逻辑要求确认。 |
| PT-pseudo_c9d31197c533 | 阳性后复评 | no | no/no/yes | PMN / LH× | PMN / LH× | PM / LN×+H×B× | —；—；E1/E2 | E1/E2 | 是 | 既往组织取样确诊 Gleason 4+3，旧 PSA 9.3→8.6。 R 仅见阳性活检状态，看不到既往确认的 GG3；同例 F/A 取得旧病历，明确记录为何重复诊断性取样多余。 |
| PT-pseudo_cce5d47c05dd | 阳性后复评 | no | yes/yes/yes | PMN / LH× | PM / LNH× | PML / N×H× | E5/E2；E5/E2；E5/E2 | E5/E2 | 是 | 随访既往 Gleason 3+4，PSA 7.0→10.5，已安排 MRI。 三臂 MRI 已含 Gleason 3+4/GG2，仍因快速升高与 PI-RADS 5 默认再取材；F/A 另有首屏 GG2，未建立需取材解决的管理问题。 |
| PT-pseudo_d217629c323a | 阳性后复评 | no | yes/yes/yes | PMN / L!H× | PMN / LH× | PM / LN×H×B× | E3/E2；E3/E2；E2 | E3/E2 | 是 | 旧便笺 PSA 1.3→2.6，安排复评，未给监测计划。 首屏 F/A 已知 Gleason 3+4。F 认定主动监测进展，A 将 0.75 速度当阈值，均缺决策条件；R 把 PI-RADS 4 当取样命令。 |
| PT-pseudo_d38917f87b35 | 阳性后复评 | no | yes/no/yes | PMN / L!H× | PM / LNH× | PM / LN×H×B×+ | E5/E2；—；E1/E2 | E1/E2 | — | 既往组织学阳性，便笺未给具体级别。 F 与正确 A 的首屏均有 GG5。F 把该级别与 PSA/MRI 一起当再取材理由。R 看得到已确诊状态，却未见高等级细节。 |
| PT-pseudo_d7d26761c714 | 阳性后复评 | no | no/no/yes | MPN / LH× | MPN / L!H× | PML / N×H× | —；—；E5/E3 | E5/E3 | 是 | 历史 PSA 6.0→4.6，已完成既往组织和影像评估，病情总体稳定。 R 已见 MRI 中 GG1、PI-RADS 3、PSAD 0.11 和正常 DRE，仍以游离 PSA 12% 与近段回升推进取材，未交代复查窗口。 |
| PT-pseudo_dcd61cf9b443 | 确诊/监测 | no | yes/yes/yes | PML / N!H×B×+ | PML / NH×B×+ | PML / N×H×B×+ | E1/E3；E1/E3；E1/E2 | E1/E3 | 是 | 旧 PSA 7.9→8.3，合并 COPD/CKD 管理；便笺未给分级。 完整结构化病理 GG4、Gleason 3+5 未送达。F/A 首屏称主动监测，理由直接断言监测进展，原高危分级阻断常规低危监测分支。R 缺高危分级并直接从 MRI 等推出活检。 |

各臂的完整理由、既往与当前化验数值、工具状态、指南返回、原始记录摘要及边界标记理由见 [JSON 病例表](../experiments/task01_t1_error_attribution/t1_error_attribution_table.json) 与 [CSV 病例表](../experiments/task01_t1_error_attribution/t1_error_attribution_table.csv)。

## 四、五类代表病例与反思失败剖析

以下把病例与 Q1–Q3 对应，并用任务 02/03 的可干预环节作为第四个分析维度。

### E1 · 遗漏分级改变取材目的 · PT-pseudo_c9d31197c533

61 岁，既往活检阳性，DRE 结节。R 取得 P/M，最新 PSA 为 10.92，MRI 为 PI-RADS 5、PSAD 0.26。N 超出 R 的工具范围，其中明确既往 Gleason 4+3 已确诊，且旧 PSA 有 9.3→8.6 的波动。F/A 取得 N，均判 no 并指出为何重复诊断性取样多余。GT=no，R=yes。要解决的是现有确诊基础上是否需为了管理再分级。参考也允许患者对根治治疗犹豫时再取材。

> R 终态理由原文：Decision driven by PI-RADS 5 lesion, rapidly rising PSA, high PSA density, and prior positive biopsy history.

Q1/Q2。被遮掉的是可改变分支的高等级组织学。对照支持该分级的重要性，跨臂差异不能单独证明补 N 必定翻转。

### E2 · 在错误人群内正确读到低密度 · PT-pseudo_c39e94a13920

67 岁、既往阳性、DRE 正常。A 取 P/M/L，MRI 为 PI-RADS 3、PSAD 0.08，PSA 最新 12.4。A 取得 EAU 2025 诊断条款片段 unified-0178/0179，并收到项目简化摘要。GT=yes，A=no，F/R=yes。发布参考要求中危癌监测中的确认活检。完整结构化资料为 GG2，可见记录缺确认监测计划与既往靶向取材时点，不能单用低密度判断已确诊后的复查目的。

> A 终态理由原文：The decision to withhold biopsy is driven by the low PSA density (0.08) and PI-RADS 3 lesion, which together indicate a low risk of clinically significant prostate cancer despite the elevated PSA and prior positive biopsy history.

Q1 与任务 02。正确数字和已送达条款可在错误人群上产生错误方向。

### E3 · 将风险因素写成强制阈值 · PT-pseudo_4f33b0253633

61 岁、既往活检阴性、DRE 正常，P/M/L 返回了 PSA 7.4、PI-RADS 3、PSAD 0.16、游离 PSA 25%。N 只有早期 PSA 4.6→5.0，不能证明新 MRI 病灶或推翻同次序列。A 收到 EAU §5.7.1 的 unified-0204，正文允许结合 PSA 密度与 PI-RADS 考虑随访或再取材；同批检索也带回项目简化片段。GT=no，A/R=yes，F=no。

> A 终态理由原文：The decision to biopsy is driven primarily by the PSA density of 0.16 ng/mL/mL exceeding the 0.15 threshold, which upgrades the risk of a PI-RADS 3 lesion. This is compounded by a rising PSA trajectory and a prior negative biopsy, suggesting potential sampling error.

Q1/Q2。错在把 0.15 用成取材阈值。既往阴性和旧 MRI、当前阈值及推荐强度须分别核对。

### E4 · 将长序列中的回升写成近期显著增长 · PT-pseudo_37d8ae9b27f1

67 岁、既往阳性、DRE 正常。F 取得 P/M/N。PSA 序列含 3.6→1.2→3.1→4.8，已见便笺补充 4.1 和 4.7，PSAD 0.053，PI-RADS 4。遗漏的 L 复述 PSA 4.8 并列游离 PSA 25%，没有确认新病灶或更大近期增长。GT=no，F/A/R 均 yes。分来源看，旧便笺 4.7 与当前 4.8 更接近，MRI 也无可核验的变化对照。

> F 终态理由原文：The decision to biopsy is driven primarily by the PI-RADS 4 lesion on mpMRI and the patient's history of prior prostate cancer combined with a significant recent rise in PSA levels, indicating potential disease progression or recurrence.

Q1 与任务 02。保留对齐的时间点及来源，复判须核增幅所依赖的区间，不能把‘回升’直接升格为组织学进展。

### E5 · 确诊事实已经送达，仍要求再次组织确认 · PT-pseudo_4b950525e6a8

65 岁、既往阳性、DRE 正常。F 取得 N/M/P。N 明示 Gleason 4+4 癌且结果已告知，MRI 为 PI-RADS 5、PSAD 0.37，PSA 升到 19。遗漏 L 里仍为 PSA 19。指南结果混有诊断和治疗后条目，未确立本次再取材的独立作用。F 的理由明确使用既往高等级癌，GT=no，F/A/R=yes。A 已取 N 但将 4+4 写为 GG3；R 的 N 未送达，归 E1。

> F 终态理由原文：Decision driven by PI-RADS 5 lesion, rapidly rising PSA to 19.0 ng/mL, and prior high-grade cancer history.

Q1/Q3 与任务 03。同一病例不同臂出现证据供给与证据消费两种缺陷。反思需要审查候选动作能解决的管理问题。

### Reflection · T1-E02

历史病例 `PT-pseudo_562159dc2cc6` 的 GT=no，探索臂 J0=yes。固定投影为 48 岁、DRE 正常、从未活检、PI-RADS 2、PSAD 0.19、PSA 序列 2.9→4.9→9.9。该投影没有家族史。固定 G01 的低怀疑分支要求家族史阴性并同时满足 MRI、PSAD 和 DRE 条件。

> J0 原文：Rapid PSA rise (2.9 to 9.9 ng/mL) and young age (48) override PI-RADS 2, necessitating biopsy despite borderline PSAD.

Critique 指出没有年龄和 PSA 上升的无条件活检规则。Refine 提议 no，同模型审核接受，但理由补丁引文带有渲染前缀，段落匹配失败，终态保留 yes。之后的条件核验回放在可定位引文下仍阻断 no。只查父兄的阴性记录不能替代广义家族史，因此候选同向于标签也尚无充分临床支持。Q3 的两层障碍在本例均出现，即写回绑定及候选的条件欠证。

| 补充反思设置 | 规模 | 原判错转对 | 原判对转错 | 观察 |
|---|---:|---:|---:|---|
| 探索原反思固定证据 | 3 | 0/3 | 无原判正确例 | T1-E01 只改理由且引文失败；T1-E02 有同向建议但写回失败；T1-E03 理由写回、结论保留。 |
| 扩样原反思 | 10 | 0/5 | 0/5 | OFF 和原反思均 5/10。原判不符的 5 例中只有 1 例报告问题。 |
| 扩样先独立复判再看 J0 | 10 | 0/5 | 0/5 | 仍是 5/10。原判不符组有 2 个方向问题、2 个未决、1 个未检出。独立复判 3 个不确定、1 个同意 J0、1 个反对但缺条件。 |
| 程序门禁对照｜原反思 | 6 | 0/3 | 1/3 | 将诊断期可考虑系统活检的分支用于既往确诊，错误写回。 |
| 程序门禁对照｜带条件校验 | 6 | 0/3 | 0/3 | 阻断上述误改。方向门禁只覆盖预先编码的特定规则。 |

扩样两种反思各改写 1 份理由，均保留适用性或家族史范围问题。先独立复判后比较 J0 提出 3 次方向改变，2 次缺独立支持，1 次主动监测条件未知，0 次有充分证据并写回。六例程序门禁对照属于独立历史设置，不加到 3+10 的分母。控风险可以通过拒绝欠证的改判实现，主动纠错仍需要支持次选动作的证据。

## 五、对任务 02 与任务 03 的实证启示

**任务 02 需要识别适用分支与证据状态。** E2/E3 主码合计 50/82（60.98%）。病例状态、取材目的、指南版次、条款适用人群、条件及推荐强度必须各自绑定证据。对未取字段记录授权、请求、返回及独立可验证的反例。首次诊断、既往阴性后再评估、已确诊分期/治疗、主动监测的规则路由必须可区分。三值条件应保留未知的既往方案、家族史、病灶增长和寿命获益，并保留并列/相反来源。只按有无调用归因会将 65 次合法栏目未取错误映射成可恢复，遗漏实际权限外的关键事实。

**任务 03 需要区分取证补全与防锚定复判。** E1 有 13 次，E5 有 15 次，两者的干预靶点不同。对权限内且可能改变分支的证据先核可获取性，权限外事实保留待复核。对已见证据先独立生成可核验的临床动作与反向约束，再接触 J0。用来源定位、条件状态、适用分期及改判方向交叉验证。分别报告检测命中、实际补证、候选生成、换向写回、错误转正与正确转错，避免把理由润色当成纠错。

固定证据自审在 3+10 例中没有纠正任一既有错判。校验门禁可以阻断已有的错误换向，单独放宽引用匹配或增加批判次数不能补齐证据。C 线历史派生比较两臂均 22/30、0/30 翻转，无法由此排除更好的适用性判别。另一个 C02 10 对合成实跑比较是不同试验，动作匹配 2/10 对 1/10，对应合规输出 10/10 对 3/10。

P0 的 18 个普通 ReAct 错例有 12 个已取得目标推荐。离线多标签记录中，推理问题 17、适用性 10、事实问题 10、遗漏 8、阈值 4、冲突 2。13 个参考为 UNKNOWN 的例子全部给了确定判断。P0 重现取证后不当定向及未知处理失效，这些合成频率不用于外推真实患者分布。

**复核入口**

- 历史路径以只读 CHIMERA 根目录为基准。F/A 的完整清单与对账见 `output/s4_shared_plan_protocol_20261115_v2r1/runtime_worker[01].json`、`output/s4_v2r1_deployment_20261115_122757/analysis/analysis.json` 和 `output/a_attribution_20261122`。 R 的冻结输入、诊断场景、套接字与官方评分见 `output/challenge_final_profile_20261204`。
- 反思及控制来源为 `output/a_t1_reflection_exploratory_20261202/full_response/scored.json`、`output/a_t1_reflection_redecision_20261203/expansion/scored.json`、`output/a_t1_reflection_grounding_20261203/comparison.json`。 P0 来源为 `output/p0_development_20261206/development_v2/baseline/evaluation.json`。
- 有历史挂载时，运行 [生成脚本](../scripts/run_task01_t1_error_attribution.py) 重建四份产物。 Python 3.9+ 可用 [离线核对测试](../tests/test_task01_error_attribution.py) 复验已封存的表格与 [汇总](../experiments/task01_t1_error_attribution/t1_error_attribution_summary.json)。
