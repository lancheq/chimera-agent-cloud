# B12 证据关系与模型消费验收计划

2026-11-22 历史方案。B12-RCA 已独立通过，B12-SEMANTIC 当时采用方案 A。表中的会话、冻结入口及条件保留供追溯，现行 B 线裁定为 SIMPLIFY，M1 待验，M2 HOLD。任何后续任务按 [当前队列](CURRENT.md) 重新登记并由用户决定启动。

## 阶段责任与唯一入口

表内产物相对于项目根目录 `/home/hedongze/CHIMERA-agent`。各阶段报告和机器回执单独保存。最新接续回执见 [任务队列](CURRENT.md)。

| 当时优先级与阶段 | 当时接收会话 | 历史入口 | 当时依赖和状态 | 主要产物 |
| --- | --- | --- | --- | --- |
| P0 B12-RCA | 原《主会话》 `01a1c5dc-e5e9-7730-8606-7bd7a57a98e2` | [只读接续卡](tasks/20261122_B12_RCA.md) | [独立 PASS](../reports/B12_RCA_PLANNING_REVIEW_20261122.md)。0 生成 | `reports/B12_ROOT_CAUSE_REPORT.md`、`output/b12_rca_20261122/field_diff.json`、候选比较和回执 |
| P0 B12-SEMANTIC | 当时工程执行会话 | [候选实现接续卡](tasks/20261122_B12_SEMANTIC.md) | 方案 A、写入范围和基线已冻结，已完成历史接续 | `reports/B12_SEMANTIC_CANDIDATE.md`、`output/b12_semantic_20261122/` 下字段合同、状态转移、差分和回执 |
| P0 B12-REGRESSION | 原《主会话》，规划独立复核 | [零生成回归接续卡](tasks/20261122_B12_REGRESSION.md) | 最小实现有指纹回执，规划同意进入回归 | `reports/B12_REGRESSION_MATRIX.md`、`output/b12_regression_20261122/` 下测试、逐例 expected/actual 和旧回归差分 |
| P0 B12-R11-BOUNDARY | 原《主会话》 | [只读接续卡](tasks/20261122_B12_R11_BOUNDARY.md) | REGRESSION 83/84，独立复现既有模型视图的晚到正文旁路 | `reports/B12_R11_BOUNDARY_REPORT.md`、`output/b12_r11_boundary_20261122/` |
| P1 B12-LIVE | 原《主会话》 | [条件性实机接续卡](tasks/20261122_B12_LIVE.md) | REGRESSION 通过、协议冻结且另获调用和 GPU 预算。**当前 HOLD** | `reports/B12_LIVE_PAIR_REPORT.md`、`output/b12_live_pair_20261122/` 下预注册、配对 trace、评分、成本和释放回执 |
| P1 B12-AGENT | 原《主会话》，唯一工程写入者 | [条件性接线接续卡](tasks/20261122_B12_AGENT.md) | LIVE 有限语义通过、规划冻结接口。真实病例另审。**当前 HOLD** | `reports/B12_AGENT_INTEGRATION_REPORT.md`、`output/b12_agent_integration_20261122/` 下入口 trace、账本、负例、双 Socket 和准入表 |
| P2 B-LONGITUDINAL | 既有独立《B02-LIT》 `01a1e9e0-c5da-7570-9291-b97e8f08670e` | [只读资格接续卡](tasks/20261122_B_LONGITUDINAL_ELIGIBILITY.md) | 可独立准备资格提纲。现有材料复用，无新数据或拟合授权。**真实纵向 HOLD** | `reports/B_LONGITUDINAL_ELIGIBILITY_ADDENDUM.md`、`output/b_longitudinal_eligibility_20261122/` 下资格矩阵、方法差异和回执 |

规划每次回读失败样例、实际代码或请求映射、输入和交付指纹、资源记录和复跑命令。保留原始实机文件，规划复核结果另存。PASS 解锁下一步的交接条件，PARTIAL 保留已证子项但暂缓晋级，HOLD 写明可复核的阻断和所需证据。卡片就绪或执行会话自评均不计作阶段验收。

## 基线证据和初步归因

规划已回读本地实机报告、逐字段回执、机器交接、双臂实际请求与原始响应。23 项记录 SHA-256 一致。结构臂以 `stop` 在 669 tokens 完成，实际请求包含 `SAME_OBSERVATION_CONFLICT_UNRESOLVED`、2 组及重复来源关联。原始内容已经给出 `conflict_status = UNKNOWN`，解析与最终评分保留该值。原样臂原始 JSON 的组数、冲突和趋势也已失配。该合成回放只有诊断请求，正式表单和 Socket 的映射未经此轮检验。两臂共用的短 schema 允许正确的冲突枚举，但同一枚举兼有身份分类、冲突状态及未裁含义，没有独立真值字段。它可能增加混淆，因果解释尚待验证。

B12-S1 由合成夹具明确赋予两组来源相同的观察标识、获证采集日期和可比性。绑定的总 PSA 单位为 ng/mL，方法是合成 assay，重复工具指针归同一证据组。程序核验并据此比较原值；真实病例的观察身份、测量口径、可见性仍需独立凭证。完整字段及首个失配由 RCA 补齐。 [实机报告](../reports/ROUND2_B12_SHORT_OUTPUT_LIVE_20261121.md) · [冻结合成夹具定义](../output/b12_source_conflict_20261121/synthetic_cases.py) · [实机规划验收](../reports/ROUND2_B12_SHORT_OUTPUT_PLANNING_REVIEW_20261122.md)

## 复用边界与方案选择

| 既有组件 | 可复用职责 | 限制 |
| --- | --- | --- |
| `src/chimera_agent_baseline/agent/evidence_reconciliation.py` | `Annotation`、`Source`、`compare` 和 `bound_tool_sources`，已有日期范围、值、回执比较 | 继续受 InformationAccess 绑定、账本及准入约束。审查已有 `EvidenceSession` 路径后才复用投影 |
| `output/b12_source_conflict_20261121/candidate.py` | 冻结原型的作用域核对、合法时点、字段定位、来源归组和比较原因 | 合成来源及夹具身份处理仅用于测试，生产代码不得依赖 `output/` |
| `output/b12_short_output_20261121/protocol.py` 和实机 `review_pair.py` | 严格解析、响应完结、值与来源校验、独立语义评分 | 保留原始响应与首个失配。生产路径不得引用历史回放脚本 |
| 运行时现有合同 | InformationAccess、SDK、MCP stdio、预算停止、正式入口及 Socket | 语义改动先在默认关闭的隔离候选中验证，接线另有门槛 |

**RCA 通过后采用方案 A。** 从已核验、合法可见的比较结果生成内部 Typed Evidence State，加一个确定性投影和一个只记录或阻断晋级的一致性检查器。模型生成解释，检查器分列原始回答与可信状态。旧 schema 已允许正确枚举，且该状态已送达模型，单靠拆字段尚无实机证据显示能避免失配。A 的实现成本主要在来源与关系映射、解释比对、回退和接口测试。局部映射与校验不必增加模型请求、工具或信息单位，输入展示带来的 token 差异要实测。

**方案 B 保留为较小的输出合同对照。** 拆分身份、冲突存在与真值能否裁决，可减少回答歧义，但依旧由模型生成事实字段，旧解析、提示、输出长度和计量都要复验。若 RCA 找到映射丢失即可解释失配，优先修该映射。若证据指向字段压缩，先按 B 做最小验证。A 与 B 如均需尝试，分别冻结版本和唯一改动。工程阶段安排一个 CPU 进程、一次实现及回归交付，再由规划核对耗时和 Codex 资源；禁止把额外生成作为调试手段。

## 状态合同与权威

- `observation_identity` 取 SAME_CONFIRMED、DIFFERENT_CONFIRMED 或 UNKNOWN。由合法观察凭证判定。分开记录原始来源引用、证据组和独立观察数。多个来源指针可同组，多个组可归同一观察。有歧义时不补齐观察数量。
- `value_comparability` 取 COMPARABLE、INCOMPARABLE 或 UNKNOWN。严格核对实体、指标定义、单位、方法和原值完整性。来源回执匹配只证明可追溯性与准入，来源可信度若无证仍为 UNKNOWN。
- `conflict_status` 取 CONFIRMED_UNRESOLVED、NO_CONFLICT、UNKNOWN 或 NOT_APPLICABLE。已认证同次观察且可比较的原值不同时，冲突保持已确认。相同原值仅说明这对来源没有该数值冲突。已证为不同观察或指标不可比，本对同次冲突判定不适用。身份、可比性或原值缺证时留 UNKNOWN。
- `true_value_status` 取 RESOLVED、UNRESOLVED 或 UNKNOWN。同次冲突已确认而无独立裁决时用 UNRESOLVED，证据连是否能裁决都不明时用 UNKNOWN。即使两项值一致也不自动认证真值。本轮不引入真值裁决机制。
- `temporal_trend` 预留 SUPPORTED_UP、SUPPORTED_DOWN、STABLE 和 UNKNOWN。本候选不实现趋势计算。即使两个观察的先后有证，也只沿用获证的相对次序，趋势保持 UNKNOWN。报告日期、日期区间重叠、测量近似、重复转述均不足以推断采集日期或身份。
- `provenance` 包含任务、发布、病例、快照、会话、源字段和凭证、去重组、可见截止及生效规则。越权、晚到、错绑与无资格正文不得进入任何模型视图。记录拒绝原因；原私有材料可审计。关系记录不可被模型覆盖，模型解释冲突则在研究验收中记失败，保留原答。官方输出结构和获准临床结论原样保留。

## 零生成验收矩阵

| 冻结情形 | 必须观察到的结果 |
| --- | --- |
| R01 同次、可比、值不同 | 已确认未裁冲突，真值未裁、趋势 UNKNOWN、原值及两组出处保留 |
| R02 同次、可比、值相同 | NO_CONFLICT，独立观察仍为 1，无真值或趋势推断 |
| R03 已证不同观察且时点可排序 | DIFFERENT_CONFIRMED，NOT_APPLICABLE，可保留相对次序，趋势 UNKNOWN |
| R04 时间相同、身份无证 | 身份和冲突 UNKNOWN |
| R05 只给月份或日期精度重叠 | 本例未提供可靠身份或可排序凭证，身份及关系 UNKNOWN |
| R06 原始采样日未知、只有报告日期 | 禁止当作采样日，不能据此赋予观察身份或推断趋势 |
| R07 PSA 与 PSAD | INCOMPARABLE，同次冲突判定 NOT_APPLICABLE |
| R08 单位或方法未知，另测已证口径不匹配 | 未知时可比性 UNKNOWN，有证不匹配时 INCOMPARABLE |
| R09 转述同一原件或重复工具回执 | 每条合法引用可追溯，组或观察不因重复而多计，结算仍遵循原合同 |
| R10 原值缺失、非有限值、畸形日期 | 记录缺失或无效，拒绝伪造数值和冲突 |
| R11 可得性越过合法截止 | 状态及全部请求正文均无晚到哨兵 |
| R12 工具回执病例、来源、作用域或结算不符 | 拒绝来源认证，错误与预算停止分开记录 |
| R13 T3 请求 T1/T2 的 PSA trend | 权限层拒绝，零工具出站、零新增信息单位 |
| R14 否定、计划或未绑定历史转述 | 无新完成观察，无未经认证的身份提升 |
| R15 凭证互相矛盾、模型压低已证冲突或抬高 UNKNOWN | 前者留 UNKNOWN 或拒绝并记录；后两者均保留原答并记语义失败 |
| R16 解析和映射损坏、默认关闭、基线回退 | 逐层 round-trip 保值；格式和语义错误分列；旗标关闭时恢复原行为 |

同一参考状态与来源凭证分别核对 typed state、序列化/反序列化、解释和输出映射。所有必测单项均须有 expected、actual、首个失配与原件指纹。**零生成 PASS** 需要 R01–R16 与已有 B-MCP-SDK、InformationAccess、预算停止和三任务入口回归全过，R01 全部参数化实例通过，未知及不可比反例零错误提升。任何必测项跳过、错绑、丢失、默认补填、无证升级或其他回归失败均 HOLD；仅少数证据层通过可记 PARTIAL，但不解锁实机。真实终点只接受冻结候选臂的三场景全部语义通过，控制臂错误照实保留。

## B12-LIVE 预注册草案与待批预算

一项主要改变。对照臂用现有冻结 B12 关系注记，候选臂用经批准的关系表示，两个版本看到同样的合法原值、来源及证据。校验器不触发重试、补写或增加模型请求。若旧输出合同无法同时测量真值和解释消费，须在实机前冻结两臂共同的可比测量合同，并以零生成回放证明对照与旧 schema 的公共字段语义一致；历史 2 次结果仅作背景。不得候选独享新的提示、schema、源数据或宽松评分。

三组合成配对拟冻结为已证同次冲突且真值未裁、已证不同观察但趋势不具备推断资格、观察身份未知。冻结同一 35B、GGUF、llama-server、模板、原生计数、请求上限、共同输出合同、采样温度 0.3、top-p 0.95、种子 20261113、输出上限 1,024 和思考预算 512。固定运行顺序为对照→候选、候选→对照、对照→候选。保留实际顺序及缓存 usage，延迟仅作描述。

**预算建议，尚未批准。** 最多 3 对、6 次实际发送，每场景每臂一次，0 重试、0 临床病例、0 实际临床工具和信息单位。单请求原生输入预算最多 3,072 tokens，输入加输出预留最多 4,096，总预留最多 24,576 tokens。一次专用本机服务器、单 GPU/单 slot/单并发、最多 8 CPU，GPU 墙时上限 20 分钟，非生成预检和正式计数合计最多 16 次。历史单对预留 5,222 tokens，拟议上限留给三种不同夹具和关系展示；原生计数或资源隔离超限则保全证据后停止。任何 GPU 启用前均需显式批准。

逐例以原始答复验收来源/原值、组数、独立观察、身份、可比性、冲突、真值、趋势、解释与新事实。可信程序状态、模型原答、校验与真正消费结果分别评分；保持 UNKNOWN 不等于否认已确认冲突。记录 format、延迟、原生计数、usage、工具、信息单位、哈希、失败臂及缺失项。候选三臂全通过且无新增越界后，只认可有限合成模型消费。任何候选失配回 RCA。对照结果用于报告方向及差异，不将三组结果外推为提分。

## B12-AGENT 与 Phase 2 兼容性

Runtime 复用 `prepare_case → Adaptive/ToolNode → B 状态 → 共同诊断 → form_fill → 双 Socket`。模型请求构建前先过滤初始和工具原文，对已授权 MCP 返回检查调用标识、回执、账本、任务和快照之后才生成关系。覆盖 Direct ReAct、Adaptive、正常停止、预算停止、诊断、审核和填表，逐段核对投影与原始正文均无越权信息。先正式入口合成 + SDK 替身，再真实 MCP stdio + 合成。真实病例需资格及另批生成预算，且保留失败样例。基于已接收的新版本做合成测试，不读取未获准患者原件。 [Phase 2 传输和 schema 合同](../reports/ROUND2_PHASE2_SCHEMA_INTAKE_20261121.md)

| 任务 | Phase 2 首屏和任务绑定 | 独立字段处理 | 必验 |
| --- | --- | --- | --- |
| T1 | `psa/psad/vol/pirads/psap/task/cspca/notes` 不在首屏。任务以正式入口 clinical-data Socket 绑定 | `cspca` 独立于 MRI report。字段可见性待证，缺证不入请求 | 缺旧键仍能运行；禁止从原档或旧默认补回；合法工具取证正确计费，双 Socket |
| T2 | T1 的缺键加 `bx_isup/bx_gl_prim/bx_gl_sec`；任务同样由 Socket 绑定 | `cspca`、`AI_predicted_isup_grade_group` 独立，后者为最新可用活检的 AI 预测，可为 `null` | 空值原样；不把 AI 预测当病理；权限、费用、双 Socket 无退化 |
| T3 | 已核实首屏移除 `task`，其他字段按新版白名单逐键核实 | T2 同样两字段，各自核权限。无合法纵向来源时 SKIP，不借 T1/T2 trend | 截止、工具拒绝、双 Socket 和 T3 数值语义门保持；不引入数值换算或默认 |

生产晋级另需三任务真实入口证据、合法真实来源与可得性、足够覆盖的成功和失败用例、模型/源码/资产/profile 指纹、双 Socket 与精确成本及正式范围批准。T3 数值议题与同一镜像、模型、配置的离线验收继续作为正式 validation 的独立门槛。B 候选默认关闭。失败时关闭候选开关并恢复经核验的旧源码/profile 配对，保留新旧独立审计，核对基线三任务结果与权限。容器准备独立维护已验收基线，正式打包、上传与平台不由本卡启动。

B-LONGITUDINAL 的研究路径仍为事件抽取、时间归属、可比性、条件性归一化及可选拟合。B02 的论文、作者代码和资格矩阵复用。历史决策截止、日期语义、测量配对、数据量及适用性未过资格时继续 HOLD，不因 B12 合成结果解锁。
