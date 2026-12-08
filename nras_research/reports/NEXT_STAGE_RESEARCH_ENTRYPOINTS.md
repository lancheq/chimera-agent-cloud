# 下一阶段研究准备、可复用模块与实验入口

- **机器清单：** [next_stage_manifest.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/next_stage_prep/next_stage_manifest.json)
- **准备脚本：** [prepare_next_stage_hooks.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/prepare_next_stage_hooks.py)
- **原则声明：** 在初步 Baseline 和关键编码口径尚未完全确认前，**不同时叠加全部复杂组件**；不构造不存在的医生治疗决策标签、指南依据或诊断思维链（CoT）。

---

## 一、已就绪的可复用模块清单（独立于原 CHIMERA 冻结系统）

| 模块 / 脚本 | 位置 | 复用职责 |
|---|---|---|
| 数据与可见性账本 | [datastore.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/datastore.py) | `NrasDataStore`、`ObservationLedger`、`TaskBlockedError`、`VisibilityViolationError` |
| MCP 工具与成本派发 | [mcp_tools.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/mcp_tools.py) | `NrasMcpToolbox`、`ToolSpec`（逻辑分组工具与成本计数） |
| 受限 Predictor 桥接 | [predictor_bridge.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/predictor_bridge.py) | `build_agent_observed_features`（仅吃 `ObservationLedger`）vs `build_full_baseline_features` |
| 无泄露相似病例检索 | [similarity.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/similarity.py) | `StructuredSimilarityRetriever`（严格训练池限定、部分观测、`None`≠`0`） |
| CHIMERA 本地契约桥 | [chimera_compat.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/chimera_compat.py) | `ChimeraPilotCaseStore`、`ChimeraPilotToolRunner`（覆盖 `nras_pilot` 与 `os_pilot`） |
| 5 折 Predictor 基线 | [run_predictor_baselines.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_predictor_baselines.py) | 多数类 / 单变量统计 / LR / RF / HGB（内 3 折 Platt 校准）+ CoxPH C-index + 置换重要性 |
| 本地 35B ReAct 与恢复 | [run_chimera_live_agent_pilot.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_chimera_live_agent_pilot.py) | 复用 CHIMERA `transport.py` 原生 token 计数、普通 ReAct、通用 `general_audit` 与返回 ReAct 恢复 |

---

## 二、基于实际 ReAct 轨迹的三条下一阶段研究入口

### 入口 1：基于异质 ReAct 取证前缀的 Predictor 缺失感知训练（优先推荐，聚焦 `os_prognosis`）
- **观测依据：** 本轮 `os_prognosis` 10 例实跑中，35B Agent 已自然产生异质工具子集（8 例取 `staging + pathology + molecular`，2 例早停于 `staging + pathology`）；且 Predictor 基线已证实固定统一阶段内 `missing_ind` 方差为 0，缺失感知训练必须在**跨病例异质前缀分布**上才能评估真实价值。
- **最小接入方案：**
  1. 在 5 折交叉验证中，严格在训练折内收集或回放实际 ReAct 取证前缀（`ObservationLedger` 快照），确保同一患者的所有前缀仅落入训练折或验证折之一；
  2. 对比 `lr_median_cal` vs `lr_missing_ind_cal` vs `hgb_native_nan_cal` vs `hgb_native_nan_states_cal`（复用 `run_predictor_baselines.py` 内 3 折 Platt 校准），验证缺失状态特征在可变工具预算（`budget = 0, 1, 2, 3`）下的折外 AUROC、Brier 与 ECE5 变化。
- **前置依赖：** 明确 `os_prognosis` 在低预算（如 `budget=1, 2`）下的 ReAct 轨迹采样，先不混合相似病例检索与反思模块。

### 入口 2：训练折变量重要性引导的预算内取证排序对照
- **观测依据：** 5 折训练折拟合的置换重要性已给出清晰排序（`os_prognosis`：`pn_stage_raw` +0.0760 > `pm_stage_raw` +0.0614 > `perineural_invasion_raw` +0.0312 > `tumor_deposits_count_raw` +0.0212 > `tnm_stage_raw` +0.0134），直接对应工具组优先级：`get_staging_info` → `get_pathology_features` → `get_molecular_testing`。
- **最小接入方案：** 在受限预算（`budget = 1` 与 `budget = 2`）下，比较“普通 ReAct 自主选工具” vs “仅基于训练折变量重要性提示的工具优先级”，仅观测 AUROC/Accuracy 与信息成本（严禁使用测试折标签调权重）。
- **前置依赖：** 修复本轮联调发现的 2 个高价值工程细节后再扩大批次：
  1. 在 LLM 视图中**屏蔽或显式去语义化未确认的 `braf_test_raw`、`mmr_msi_status_raw`**（避免 35B 将 `braf_test_raw=1` 误判为“BRAF 突变”）；
  2. 在 `nras_prediction` 的系统提示与工具返回中明确告知 `nras_status_raw` 为目标字段不可通过工具获取，并在 `DUPLICATE` 达到 1 次后即转向终态决策，消除无意义重试。

### 入口 3：严格训练池内的相似病例检索对照（单组件独立消融）
- **就绪验证：** [prepare_next_stage_hooks.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/prepare_next_stage_hooks.py) 已在 Fold 0 验证集（检索池仅限其余 `258` 名训练患者，零交集）核验部分观测检索可用性：`prompt_only`（4 特征）平均 Top-5 相似度 `1.000`（离散重叠高、区分度弱），补齐 `staging + pathology`（10 特征）后平均相似度 `0.9735`（`os_prognosis`）/ `0.9718`（`nras_prediction`）。
- **最小接入方案：** 在 `os_prognosis` 独立开展四臂极简消融（不叠加反思与 Predictor 融合）：仅 ReAct vs ReAct + 无标签相似病例特征 vs ReAct + 训练池相似病例 60 月结局参考，检验相似检索在离散特征重合度高的队列上是否带来净增益或引入误导。
- **前置依赖：** 必须完成入口 1/2 的单组件基线锁定后再接入；**绝不**用 LLM 为历史病例补写伪诊断思维链（CoT）。

---

## 三、明确阻断项与下一步推荐顺序

1. **立即发出医学核实清单：** 将 [PENDING_CONFIRMATION_QUESTIONS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PENDING_CONFIRMATION_QUESTIONS.md) 交数据提供方确认（重点：`BRAFtest`/`MMRMSItest`/`Location`/`KRASstaus`/`NRASstaus` 编码、KRAS/NRAS 是否同 panel 同步检测、`organ_meta` 时点、OS/DFS 起点 `T0` 与 2 例日历异常）。未确认前，仅作暂定口径开发实验，不进入正式临床发表结论。
2. **保持硬阻断：** `guideline_decision`（缺 `pT`/切缘/LVI/治疗史/医嘱标签）与 `multimodal_wsi_agent`（无 WSI 图像）持续 `BLOCKED`。
3. **合法开发下一步执行顺序：**
   - **Step A：** 修复未确认分子字段对 LLM 的误导提示 + 去重防空转提示后，在 `os_prognosis` 全量 Fold 0（46 例 60 月合格病例）运行 `budget ∈ {0, 1, 2, 3}` 的 ReAct 与 `feedback_react_recovery` 配对实验；
   - **Step B：** 基于 Step A 产出的真实异质前缀，运行入口 1 缺失感知 Predictor 对照与入口 3 独立相似检索消融。
