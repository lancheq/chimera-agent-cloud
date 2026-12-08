# NRAS 新数据集：已有实验结论整理、数据资格与正式任务定义

> 本文件承接 NRAS-DATA-01 数据治理与 P1.5 试点验收，严格区分**已完成工程/契约测试**与**真实科研模型实验**，并明确后续 Predictor 基线与本地 35B CHIMERA Agent 联调的正式任务边界与暂定开发口径。待数据提供方核实的医学问题继续保留在 [PENDING_CONFIRMATION_QUESTIONS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PENDING_CONFIRMATION_QUESTIONS.md)。

---

## 一、已有实验结论整理（严格区分工程测试与真实模型实验）

依据对 [run_minimal_pilot_eval.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_minimal_pilot_eval.py)、[pilot_metrics.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/pilot_metrics.json)、[PILOT_ADAPTATION_RESULTS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PILOT_ADAPTATION_RESULTS.md) 与 [summary.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/experiments/controlled_recovery_pilot_v1/summary.json) 的复核，既有产出分为两类，**绝不以接口或规则测试代替科研效果**：

### 1.1 仅属于工程验证与机制闭环测试（非科研模型性能）
1. **24 项 `unittest` 自动化测试：** 验证 SHA-256 溯源、2400 行无损往返、异常保留标记、`BLOCKED` 任务拒止、患者级 5 折零交叉与 `ObservationLedger` 边界。
2. **Track C CHIMERA 本地契约审计：** 验证 `nras_pilot`（323 例、1,292 次工具调用、323 条独立标签）与 `os_pilot`（323 例、1,292 次工具调用、242 例 60 月有效标签）的无泄露读取。
3. **Track A 受控恢复试点（`controlled_recovery_pilot_v1`，`n=73` 隔离合成副本）：**
   - A1 仅检验工具掩码覆盖度递增：`30.8%`（0 次）→ `53.8%`（1 次）→ `76.9%`（2 次）→ `100.0%`（3 次）。
   - A2（AJCC N1c 注入，`n=10`）与 A3（TNM/pM 翻转注入，`n=73`）均由**确定性硬编码规则函数**（`n1c_conflict`、`stage_conflict`）检测并触发定向工具恢复（100% 检出/恢复，1 次定向调用 vs 4 次盲读 vs 0% 无工具恢复）。**该结果证明“受控副本与工具恢复管道可用”，但并非真实大语言模型推理表现。**

### 1.2 已运行的最小真实机器学习模型实验（纯 Python 3.9 确定性基线）
- **数据分组：** 暂定 5 折患者级分层交叉验证（[splits_cv5_seed42.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/processed/splits_cv5_seed42.json)，`n=323`，训练/验证折每折 `258/65` 或 `259/64`，患者交集为 `0`，折内拟合 `FoldEncoder`）。
- **已运行模型：** 纯标准库批量梯度下降 L2 逻辑回归（`l2=0.05, lr=0.15, iter=250`）与患者级结构化 `k=5` 相似检索 k-NN（`StructuredSimilarityRetriever`，仅在训练折检索）。
- **已获得的核心实验指标（5 折等权均值，阈值 0.5）：**
  - **NRAS 分类（`n=323`，正类 `nras_status_raw=1` 占 165 例）：**
    - 受限信息 `stage_0_prompt_only`（0 次调用）：LR AUROC `0.457` / Acc `0.474`；
    - `stage_1_plus_staging`（1 次）：AUROC `0.487` / Acc `0.492`；
    - `stage_2_plus_pathology`（无分子完整临床病理，2 次）：LR AUROC **`0.498`** / Acc `0.496`；k-NN AUROC `0.557` / Acc `0.557`；
    - `stage_3_plus_molecular_seq`（序贯假设加入 `KRAS/BRAF/MMR`，3 次）：LR AUROC **`0.712`** / Acc `0.690`；k-NN AUROC `0.703` / Acc `0.678`；
    - 完整合法基线 `full_baseline_reference`（含 `slide_count`）：LR AUROC `0.705` / Acc `0.690`。
  - **OS 60 月地标二分类（排除 60 月前删失：`n=242` 全部合格，`n=240` 排除 2 例日历异常）：**
    - `stage_0_prompt_only`（0 次）：AUROC `0.489`（242 例）/ `0.481`（240 例）；
    - `stage_1_plus_staging`（1 次）：AUROC `0.716` / `0.707`；
    - `stage_2_plus_pathology`（2 次）：AUROC **`0.735`** / **`0.732`**；
    - `stage_3_plus_molecular_seq`（3 次，含授权 `nras_status_raw`）：AUROC `0.726` / `0.723`。
- **尚未完成的科研缺口（本轮立即补齐）：** 尚未与多数类/单变量简单统计参照、缺失感知树模型（`HistGradientBoosting`）、随机森林、内折概率校准及连续时间 CoxPH（C-index）对照；也尚未运行真实的本地 35B LLM Agent ReAct 取证与通用证据恢复。

---

## 二、数据资格、隔离口径与正式任务定义

### 2.1 严格评价门禁 vs 暂定口径开发实验

| 维度 | 暂定口径开发实验（当前合法可执行） | 严格正式评价（需提供方确认后解锁） |
|---|---|---|
| **字段语义** | 保留原始编码整数值，引用 `UNVERIFIED` 原始码（如 `NRAS_CODE_1`），不臆断临床文本含义 | 需确认 `NRASstaus`/`KRASstaus`/`BRAFtest`/`MMRMSItest`/`Location`/`Gender`/`Age50`/`EMR` 书面编码字典 |
| **预测时点与检测顺序** | 显式区分 `no_molecular`（不含 KRAS/BRAF/MMR）与 `with_molecular_seq`（假设序贯可得）两套消融 | 需确认 `KRAS`/`NRAS`/`BRAF` 是否同 panel 同步送检（若同步，则 KRAS 不可作 NRAS 预测输入） |
| **OS/DFS 时间起点与删失** | OS 60 月地标排除 `event=0 & months<60`；连续 CoxPH 保留全部右删失；同步汇报含/不含 2 例日历异常敏感性 | 需确认 `T0` 起点（确诊日 vs 手术日）、死因口径、23 例 `DFS=0` 及 `2015-32434`/`2018-33146` 日历异常 |
| **人群外推与概率校准** | 仅用于受控患者级 5 折交叉验证的方法学对比与 Agent 取证机制研究 | 队列呈 ~1:1 NRAS 富集采样（自然人群 ~3–5%），不可直接外推为自然人群无偏风险概率 |
| **明确阻断任务** | `guideline_decision`（缺 `pT`/切缘/LVI/治疗史/医嘱标签）、`multimodal_wsi_agent`（无 WSI 图像）保持 `BLOCKED` | 补齐真实 WSI 与治疗决策记录前持续 `BLOCKED` |

### 2.2 两个合法开发任务的严格定义

#### 任务 1：`nras_prediction`（NRAS 原始编码二分类）
- **目标标签：** `nras_status_raw`（`{0, 1}`，323 例中 `1` 占 165 例 / `51.1%`，独立存放于 `labels.jsonl`）。
- **预测时点（暂定）：** 手术病理/基线评估后、获取 NRAS 结果前。
- **特征可得性分级：**
  - **初始可见（Prompt）：** `age_ge_50_flag_raw`、`gender_raw`、`tumor_location_code_raw`、`emr_flag_raw`；
  - **MCP 工具按需揭示：** `get_staging_info`（`pn_stage_raw`/`pm_stage_raw`/`tnm_stage_raw`）、`get_pathology_features`（`perineural_invasion_raw`/`tumor_deposits_count_raw`/`lymph_node_positive_raw`）、`get_molecular_testing`（仅序贯消融：`kras_status_raw`/`braf_test_raw`/`mmr_msi_status_raw`）、`get_slide_index`（`slide_count`/`section_indices`，`image_available=false`）；
  - **绝对禁止暴露：** `nras_status_raw`、任何 `os_*`/`dfs_*`、`liver_meta_raw`/`lung_meta_raw`/`bone_meta_raw`/`brain_meta_raw`（100% 伴随 `DFS=1` 的高风险后验字段）、`patient_id`/`slide_id`。

#### 任务 2：`os_prognosis`（总生存预后预测：60 月地标二分类 + 连续 CoxPH）
- **目标标签：**
  - **60 月二分类地标：** `y = 1` 若 `os_event_raw == 1 and os_months_raw <= 60`；`y = 0` 若 `os_months_raw > 60`（或 `os_event_raw == 0 and os_months_raw == 60`）；`os_event_raw == 0 and os_months_raw < 60` 标记为删失未知并排除出二分类评价（有效样本 `n=242`，阳性 `69` 例 / `28.5%`；排除 2 例日历异常后 `n=240`，阳性 `68` 例 / `28.3%`）。
  - **连续生存模型（CoxPH）：** 全量 `n=323`（84 事件）与排除 2 例日历异常 `n=321`（83 事件），输入 `(os_months_raw, os_event_raw)`，指标为折外 Harrell's C-index。
- **预测时点（暂定）：** 基线手术病理及分子检测完成后、任何术后随访复发或生存结局发生之前。
- **特征可得性分级：**
  - **初始可见与工具揭示：** 同上，且 `get_molecular_testing` 额外合法包含 `nras_status_raw`；
  - **绝对禁止暴露：** `os_event_raw`、`os_months_raw`、`dfs_event_raw`、`dfs_months_raw`、`liver_meta_raw`/`lung_meta_raw`/`bone_meta_raw`/`brain_meta_raw`、`patient_id`/`slide_id`。

### 2.3 患者级零泄露硬约束
- 所有数据划分、特征编码（`OneHotEncoder`、`SimpleImputer`、`StandardScaler`）、模型训练、内折 Platt 校准、相似病例检索库与 Agent 取证快照均严格绑定 `patient_id`；同一患者的多张切片、报告衍生变体及取证前缀绝不跨训练折与测试折。
