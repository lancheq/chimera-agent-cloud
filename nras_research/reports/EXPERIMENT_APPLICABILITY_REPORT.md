# NRAS 新数据集实验适用性与准入评估报告

本报告依据 [raw_excel_audit.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/raw_excel_audit.json) 与 [experiment_visibility.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/configs/experiment_visibility.json) 的全量审计与最小适配验证结果，逐项独立评估 9 个研究方向的适用性、准入状态与结论边界。

---

## 1. 总览：各研究方向准入结论表

| 研究方向 | 准入状态 | 有效样本规模 | 参考答案来源 | 核心限制 |
|---|---|---|---|---|
| 1. 传统 Predictor | **CONDITIONAL_PILOT** | 323 名患者（不可用 2400 切片行） | `labels.jsonl`（NRAS/OS/DFS） | 维度低（12–13 离散特征）、样本小、编码未完全确认 |
| 2. NRAS 预测 | **CONDITIONAL_PILOT** | 323 名患者（165 vs 158） | `nras_status_raw` | ~1:1 人工富集队列；缺 WSI 图像；无 `KRAS` 时临床特征信号极弱 |
| 3. 相似病例检索 | **ADMITTED_PILOT** | 323 名患者（折内训练集 ~258 例） | 仅训练集参考标签（可选） | 离散变量重合度高；缺自由文本推理链；禁跨折/自检索 |
| 4. 生存分析（OS/DFS） | **CONDITIONAL_PILOT** | OS: 84 事件/323；DFS: 121 事件/323 | `os_*` / `dfs_*` | `T0` 与删失定义未知；23 例 `DFS=0`；2 例日历异常；NRAS 富集偏移 |
| 5. Reflection（反思纠错） | **ADMITTED_PILOT（仅受控构造）** | 323 名患者（独立实验副本） | 原始已验证结构约束/真实值 | 原始真实数据**不存在**可独立裁决的已证实错误标签 |
| 6. 证据缺失恢复 | **ADMITTED_PILOT（受控掩码）** | 323 名患者（`ObservationLedger`） | 原始表保存的真实特征值 | 现实缺失发生在“字段未采集/无时间线”，需在副本中构造可控掩码 |
| 7. 真实证据冲突 | **BLOCKED（真实冲突）/ ADMITTED_PILOT（受控冲突）** | 真实：0 证实冲突；受控：323 例可构造 | 受控注入真值 | 72 例 `pM` vs `meta` 属时间未明而非已证实同次冲突；10 例 `pN1/LN0` 为 AJCC pN1c |
| 8. 指南条件判断 | **BLOCKED** | 0（条件缺失过多） | 缺失（无医生治疗决策标签） | 缺 `pT`、切缘、LVI、影像、PS、治疗史及决策结局 |
| 9. 多模态 Agent | **BLOCKED** | 0（有索引无图像） | 缺失 | 仅有 `slide_id`/`section_index`，无实际 WSI 图像或嵌入向量 |

---

## 2. 九大研究方向逐项深度评估

### 2.1 传统 Predictor
- **当前可用数据：** 323 名患者去重后的结构化人口学、病理及分期特征（[patients.jsonl](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/processed/patients.jsonl)），以及经 `ObservationLedger` 约束的特征视图（[predictor_bridge.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/predictor_bridge.py)）。
- **可定义的实验任务：**
  1. 完整允许基线 Predictor（上界参考，不含标签、后验 `organ_meta` 与 `patient_id`）；
  2. Agent 受限信息 Predictor（仅读取 MCP 工具已获取字段，显式保留 `None` 与 `observed_mask`）。
- **评价指标及参考答案来源：** AUROC / AUPRC / Macro-F1 / Brier Score（分类），C-index / Integrated Brier Score（生存）；参考答案来自独立的 [labels.jsonl](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/processed/labels.jsonl)。
- **仍缺少的数据或条件：** 连续年龄、连续病理定量指标（如检出淋巴结总数/阳性数）、pT 分期、WSI 图像嵌入，以及未确认字段的官方编码语义。
- **是否可以开展实验：** **可以作为方法学对齐的先导基线（CONDITIONAL_PILOT）**。
- **不能据此得出的结论：** 不能将 323 例低维离散表格上的预测性能外推至“真实多模态病理预测能力”或“自然人群患病率下的校准概率”。

### 2.2 NRAS 预测
- **当前可用数据：** 323 名患者（`NRASstaus=1`: 165，`0`: 158），基线临床病理特征（`Age50`、`Gender`、`Location`、`EMR`、`Perineuralinvasion`、`TD`、`LymphNode`、`pNstage`、`pMstage`、`TNMstage`）及同源分子检测（`KRASstaus`、`BRAFtest`、`MMRMSItest`）。
- **可定义的实验任务：** 区分两类场景做敏感性对比——(A) **纯临床病理输入**（屏蔽 `KRAS/BRAF/MMR`）；(B) **序贯检测假设输入**（已知 `KRAS/BRAF/MMR` 后预测 NRAS）。
- **评价指标及参考答案来源：** 5 折患者级分层交叉验证（[splits_cv5_seed42.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/processed/splits_cv5_seed42.json)）上的 AUROC、Accuracy、Balanced Accuracy；真值为 `nras_status_raw`。
- **仍缺少的数据或条件：**
  1. **最核心信号缺失：** 本数据集原貌显著面向 WSI 数字病理计算（2400 张切片），脱离 H&E 切片图像后，实测单变量交叉表显示临床病理特征对 `NRASstaus` 几乎无区分度（如 `Age50`: 55.9% vs 50.5%；`Location`: 51.8%/48.4%/51.5%；`TNM`: 48.7%–56.9%），几乎全部强关联均来自 **`KRASstaus` 的生物学近似互斥**（`KRAS=0` 中 `NRAS=1` 占 64.9%，`KRAS=1` 中仅 17.9%）；
  2. 临床实践中 KRAS/NRAS/BRAF 常在同一 NGS/PCR panel 同步检测，若未知检测顺序而使用 `KRASstaus` 预测 `NRASstaus`，临床意义受限。
- **是否可以开展实验：** **受限开展先导实验（CONDITIONAL_PILOT）**，必须显式做“含/不含 `KRASstaus`”消融。
- **不能据此得出的结论：** 不能声称仅凭常规临床病理字段即可在真实临床（自然 NRAS 突变率 ~3–5%）替代基因检测。

### 2.3 相似病例检索
- **当前可用数据：** 323 名去重患者的结构化向量，[similarity.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/similarity.py) 已实现患者级、部分观测（`None` 与 `0` 严格区分）、名义变量（`Location`）精确匹配及跨折防泄露检索。
- **可定义的实验任务：** 严格在训练折内检索 Top-k 相似患者（含/不含训练池标签），评估相似病例检索对 Agent 受限预测或异常检查的辅助增益。
- **评价指标及参考答案来源：** 检索近邻标签一致性（Purity / k-NN AUROC）、检索前后 Agent 预测准确率与工具调用成本变化；参考答案仅取训练集邻居标签与验证集真实标签。
- **仍缺少的数据或条件：** 缺少医生完整诊疗推理过程与自由文本病历（不可用 LLM 批量补写伪思维链冒充真实临床推理）；且因基线字段多为二分类/三分类，18 个基线字段在 323 例中存在 50 组完全相同特征组合（最大同组 11 人），检索粒度较粗。
- **是否可以开展实验：** **可以开展（ADMITTED_PILOT）**。
- **不能据此得出的结论：** 不能将结构化特征的统计共现等同于经过临床验证的诊断逻辑推理。

### 2.4 生存分析（OS / DFS）
- **当前可用数据：** `OS`（84 例事件 / 323 人，26.0%，时长 0.3–261.1 月）与 `DFS`（121 例事件 / 323 人，37.5%，时长 0.0–143.01 月），且 `TNMstage` 对生存事件呈单调梯度（OS 事件率 I→IV 期：15.1% → 19.7% → 24.6% → 43.1%）。
- **可定义的实验任务：** 基于基线特征与分子状态（严格屏蔽 `organ_meta` 与互相的未来结局）的 5 折交叉验证 CoxPH / Survival Forest 风险分层，以及 3 年/5 年二分类生存率辅助预测。
- **评价指标及参考答案来源：** Harrell's C-index、Time-dependent AUC、Log-rank p 值；真值来自 `labels.jsonl`。
- **仍缺少的数据或条件：**
  1. 时间起点 `T0`（确诊日 vs 手术日）与删失规则未确认；
  2. 23 例 `DFS=0 & DFS_event=1`（含 21 例 M1 及 2 例非 M1 `2019-17821`、`2020-17604`）与 29 例 `M1` 却记 `DFS_stat=0` 的编码逻辑需确认；
  3. 2 例日历超限异常值（`2015-32434` 记 261.1 月、`2018-33146` 记 145.1 月）需做敏感性剔除对照；
  4. OS 与 DFS 使用了不同月换算系数（30 vs 30.4375 天/月），联合建模需使用统一天数近似列 `os_days_approx`/`dfs_days_approx`；
  5. 队列经 NRAS ~1:1 富集，绝对生存率/基线风险函数相对自然 CRC 人群有偏。
- **是否可以开展实验：** **受限开展先导验证（CONDITIONAL_PILOT）**，须明确做 `DFS=0` 与异常值敏感性分析。
- **不能据此得出的结论：** 不能直接报告无偏人群生存曲线或绝对风险校准曲线。

### 2.5 Reflection（自主反思与纠错）
- **当前可用数据：** 具备完整患者表、分期内部结构约束（AJCC `pN1c`: `pNstage=1 & LymphNode=0 => TD>=1`；`TNMstage=4 <=> pMstage=1`）及可隔离的 MCP 工具接口（[mcp_tools.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/mcp_tools.py)）。
- **可定义的实验任务：** 仅可在**独立受控实验副本**中构造错误初始上下文或掩码/矛盾条件，测试 Agent 是否能发现条件冲突/证据不足、调用工具核查并修正原始判断（见第 3 节方案）。
- **评价指标及参考答案来源：** 错误/冲突检出率、工具定向恢复率、修正后准确率、修正增益（Post-reflection Delta）、Token/工具成本；真值来自未污染的原始记录。
- **仍缺少的数据或条件：** 原始真实表格中缺乏医生初始误诊记录与自然发生的双源冲突文本。
- **是否可以开展实验：** **可以开展受控合成实验（ADMITTED_PILOT）**，禁止将合成错误混作真实数据缺陷。
- **不能据此得出的结论：** 不能将受控规则纠错能力直接等同于复杂非结构化自然语言病历下的临床反思能力。

### 2.6 证据缺失恢复（Active Feature Acquisition / Evidence Recovery）
- **当前可用数据：** 323 名完整患者表格 + CHIMERA 风格的 `prompt.json`（仅暴露基础人口学）与 `clinical.json`（工具按组揭示病理、分期、分子检测与切片索引），以及 `ObservationLedger` 成本账本。
- **可定义的实验任务：** 给定初始局部观测（或额外随机掩码），Agent 按需选择工具（`get_pathology_features` / `get_staging_info` / `get_molecular_testing` / `search_similar_cases`）恢复缺失证据，并交给受限 Predictor 进行增量预测。
- **评价指标及参考答案来源：** 任务准确率/C-index vs 工具调用次数曲线（Accuracy-Cost Pareto）、目标条件恢复召回率；真值来自原始完整允许特征及 `labels.jsonl`。
- **仍缺少的数据或条件：** 真实临床中各检查的实际经济/时间代价未量化，目前以工具调用次数与揭示字段数作为代理成本。
- **是否可以开展实验：** **可以开展（ADMITTED_PILOT）**，是当前结构化数据最适配 CHIMERA 核心机制的方向之一。
- **不能据此得出的结论：** 不能认为工具恢复顺序在真实临床检验中具备同等的现实可执行顺序（例如 `KRAS` 与 `NRAS` 可能同步送检）。

### 2.7 真实证据冲突处理
- **当前可用数据：** 原始数据中的三类线索经核查后：
  - `pNstage=1 & LymphNode=0`（10 例）：100% 伴随 `TD>=1`，属合法 AJCC pN1c，**不是冲突**；
  - `pMstage=0 & organ_meta=1`（22 例，100% `DFS_stat=1`）：高度疑似基线分期与随访期复发转移的时间错位，但缺乏时间戳无法在当前表内独立裁决；
  - `KRAS=1 & NRAS=1`（17 例）：既可能是真实罕见双突变，也可能是检测/编码特殊情况，缺乏测序原始报告作为独立裁决依据。
- **可定义的实验任务：** 真实自然冲突实验当前无法独立裁决；仅可在受控副本中构造具有明确裁决依据的冲突（例如篡改局部摘要中的 `pNstage` 与真实 `get_staging_info`/`get_pathology_features` 冲突）。
- **评价指标及参考答案来源：** 真实冲突方向无独立裁决金标准；受控冲突以未篡改原始字段为准。
- **仍缺少的数据或条件：** 缺少原始检验报告、病理全文、影像报告与时间戳，无法对 `pM` vs `organ_meta` 或 `KRAS+NRAS` 给出独立裁决。
- **是否可以开展实验：** **真实证据冲突为 BLOCKED；受控构造冲突为 ADMITTED_PILOT**。
- **不能据此得出的结论：** 不能将 `pMstage=0 & organ_meta=1` 直接贴标签为“已证实的临床错误”用来训练或评测冲突检测器。

### 2.8 指南条件判断（医学指南 RAG 衔接）
- **当前可用数据：** 仅有部位（未确认 1/2/3 含义）、神经周侵犯、TD、pN、pM、TNM 总分期，以及含义未确认的 `BRAFtest`/`KRASstaus`/`MMRMSItest`。
- **可定义的实验任务：** 无法定义可靠的结直肠癌诊疗决策（如辅助化疗、抗 EGFR 靶向、免疫检查点抑制剂、新辅助放化疗）任务。
- **评价指标及参考答案来源：** **无真实治疗决策标签**（不得用 `NRASstaus` 或生存结局反推医生决策）。
- **仍缺少的数据或条件：** 依据 NCCN / ESMO 结直肠癌指南，临床决策必需的核心条件在本数据中大面积缺失，包括：`pT` 分期（如 Stage II 高危 vs 低危）、切缘状态（R0/R1/R2）、脉管癌栓（LVI）、MSI/MMR 与 BRAF V600E 的明确阴阳性字典、原发灶左/右半结肠或直肠位置字典、可切除性评估、体能状态（ECOG）、既往治疗史及真实医嘱记录。
- **是否可以开展实验：** **BLOCKED（明确阻断）**。
- **不能据此得出的结论：** 不能将 NRAS 突变状态当作治疗选择标签，也不能用残缺变量强行声称完成了指南依从性评估。

### 2.9 多模态 Agent
- **当前可用数据：** 仅 2400 条 `slide_id` 与 `section_index` 文本索引，`image_path` 全部为 `null`，`image_available` 全部为 `false`。
- **可定义的实验任务：** 无（仅可在单模态任务中将 `slide_count` 作为元数据）。
- **评价指标及参考答案来源：** 若未来获得真实 WSI，最终必须进行**患者级（323 人）**聚合评测，严禁仅以切片级（2400 张）准确率替代。
- **仍缺少的数据或条件：** 实际 H&E 全视野数字病理切片（WSI）图像文件或基础模型提取的特征向量（`features.json`）。
- **是否可以开展实验：** **BLOCKED（明确阻断）**。
- **不能据此得出的结论：** 在未获得真实切片图像前，不能声称验证了任何多模态推理或病理视觉融合机制。

---

## 3. 受控证据恢复与 Reflection 先导实验设计（文献依据与工程边界）

结合临床智能体前沿方法（Active Feature Acquisition [AFA]、EHR Conflict Detection 与 Self-Reflection，如 *Hippocrates-o1*、*Atomic Fact Checking*、*MedAgent-Pro* 及临床主动采样框架），在**不修改原始真实数据、不新增未经论证的高成本机制**前提下，建议 P2 阶段仅在确认编码语义后于**独立受控副本**开展以下低成本、高可控实验：

1. **实验隔离原则：** 所有人为掩码与错误注入写入 `data/experiments/controlled_corruption_v1/`，每条样本必须显式携带 `corruption_manifest`（明确区分 `synthetic_injected` 与 `raw_audit_flag`）。
2. **受控情景 A — 增量主动特征获取（对应 2.6）：**
   - 初始仅暴露 `prompt_visible_fields`（人口学 4 项）；
   - Agent 根据当前不确定性与任务需求（如 OS/DFS 预后或 NRAS 序贯假设预测），自适应调用 `get_staging_info` / `get_pathology_features` / `get_molecular_testing` / `search_similar_cases`；
   - 对比“全特征基线 Predictor”、“随机工具读取 + Predictor”与“Agent 自适应恢复 + 受限 Predictor”的性能与平均工具调用成本（严格经由 `ObservationLedger` 限制 Predictor 输入）。
3. **受控情景 B — 规则一致的矛盾检测与 Reflection（对应 2.5 & 2.7）：**
   - 利用本数据集已交叉验证通过的 **2 条无歧义硬结构约束**构造可控矛盾：
     - 规则 1（AJCC N1c）：在初始上下文中将某患者 `pNstage=1, LymphNode=0` 保留，但恶意篡改/隐藏 `TD=0`（或将 `pNstage` 误标为 `0`），检验 Agent 是否发现矛盾并调用 `get_pathology_features`/`get_staging_info` 恢复真实 `TD>=1` 与 `pNstage=1`；
     - 规则 2（M1 与 IV 期一致性）：在初始摘要中注入与 `TNMstage=4 <=> pMstage=1` 矛盾的误报分期，检验 Agent 是否触发核查工具并修正最终结构化输出。
4. **明确不强行开展的实验：** 在未获得医生治疗决策记录和编码字典前，不强行以 NRAS 数据集开展临床指南治疗决策对齐实验；在未获得 WSI 图像前，不开展多模态实验。
