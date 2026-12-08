# NRAS 新数据集研究与工程总索引（P0 → P2-Dev 查缺补漏闭环）

- **项目目录（本地）：** `/Users/lancheq/.gemini/antigravity/scratch/nras_data_project`
- **服务器运行目录：** `hedongze-server:/home/hedongze/nras_research`（完全独立于冻结的 `/home/hedongze/CHIMERA-agent`）
- **原始数据（只读保护）：** `/Users/lancheq/Desktop/NRAS使用数据_20261207.xlsx`（SHA-256：`e19db9fd41eb6f94b9f2868b551df0d1ff1864a0b20410773b43cb409086696d`）

---

## 一、全链路文档导航

| 阶段 | 文档 | 核心内容 |
|---|---|---|
| P0 审计与字典 | [DATA_AUDIT_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/DATA_AUDIT_REPORT.md) · [DATA_DICTIONARY.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/DATA_DICTIONARY.md) | 323 患者 / 2400 切片全量核查、AJCC N1c 验证、`organ_meta` 后验泄露、OS/DFS 单位差异与 2 例日历异常 |
| P0 适用性与待确认 | [EXPERIMENT_APPLICABILITY_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/EXPERIMENT_APPLICABILITY_REPORT.md) · [PENDING_CONFIRMATION_QUESTIONS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PENDING_CONFIRMATION_QUESTIONS.md) | 9 大方向准入判定（`guideline_decision` & `multimodal_wsi_agent` 保持 `BLOCKED`）与 10 项提供方核实清单 |
| P1.5 试点与任务定义 | [PILOT_ADAPTATION_RESULTS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PILOT_ADAPTATION_RESULTS.md) · [TASK_DEFINITION_AND_PRIOR_SUMMARY.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/TASK_DEFINITION_AND_PRIOR_SUMMARY.md) | 严格区分工程测试 vs 真实模型实验、暂定开发口径 vs 严格临床评价门禁 |
| P2-Dev Predictor 基线 | [PREDICTOR_BASELINE_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PREDICTOR_BASELINE_REPORT.md) | 5 折患者级 CV（多数类/单变量参照/LR/RF/HGB 内折 Platt 校准 + CoxPH Harrell's C-index + 置换重要性） |
| P2-Dev 35B 联调与恢复 | [LIVE_AGENT_AND_RECOVERY_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/LIVE_AGENT_AND_RECOVERY_REPORT.md) | 本地 `Qwen3.6-35B` 普通 ReAct 联调、自然错误诊断、CHIMERA 通用证据恢复 12 槽迁移 |
| P2-Dev 后续入口 | [NEXT_STAGE_RESEARCH_ENTRYPOINTS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/NEXT_STAGE_RESEARCH_ENTRYPOINTS.md) | 可复用模块清单、依赖关系与单组件推进顺序 |

---

## 二、本轮查缺补漏新增实证结果（v2 修复验证 + 异质前缀缺失感知研究）

### 2.1 本地 35B `v1 → v2` 自然错误修复配对验证（[live_agent_v2_summary.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/live_agent_v2/live_agent_v2_summary.json)）
针对 `v1` 实测暴露的三类自然失败（未确认 `braf_test_raw=1` 先验幻觉、重复工具空转、正类概率方向混淆），实施三项定向治理并复跑同一批 Fold 0 NRAS 病例（`n=8`）及扩展 OS 预算扫描（`n=20 × budget 1,2,3`，共 `203` 次 35B 请求、`247,053` 输入 / `25,429` 输出 tokens、`280.1s`）：

| 指标（`nras_prediction`, `n=8`） | `v1 react_active` | **`v2 react_active`** | `v1 full_legal_ref` | **`v2 full_legal_ref`** |
|---|---:|---:|---:|---:|
| 平均失败 / 重复工具调用 | `2.25` | **`0.00`** | `0.00` | `0.00` |
| 自然 `output_consistency` 告警 | `6/8` | **`0/8`** | `3/8` | **`0/8`** |
| `braf_test_raw=1` 误判“BRAF 突变” | 发生 | **`0/8`** | 发生 | **`0/8`** |
| 正确数 / 弃答数 | `4/8` (`0` 弃答) | `3/8` (`0` 弃答) | `2/8` (`5` 弃答) | **`4/8`** (`0` 弃答) |

- **OS Fold 0 扩展预算扫描（`n=20`，10 阳 / 10 阴）：**
  - `budget=1`：**20/20** 自主首选 `get_staging_info`（与训练折变量重要性 #1 完全对齐）；
  - `budget=2`：**20/20** 自主选择 `get_staging_info + get_pathology_features`（与重要性 #1+#2 对齐）；
  - `budget=3`：19/20 补查 `get_molecular_testing`、1/20 自主早停（平均 `2.95` 次）；
  - 全部 `60` 轮 OS 轨迹中，失败/重复调用为 **`0`**、自然核验告警为 **`0/60`**、BRAF 编码幻觉为 **`0/60`**。

### 2.2 异质 ReAct 前缀缺失感知 Predictor 与真实 35B 轨迹配对对照（[heterogeneous_prefix_results.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/heterogeneous_prefix_study/heterogeneous_prefix_results.json)）

#### （A）5 折患者级异质前缀总池（`242` 名患者 × 4 种预算前缀 = `968` 患者-前缀，零跨折患者泄露）

| 模型（训练折内 3 折患者分组 Platt 校准） | 汇总 AUROC | 汇总 Brier | 汇总 ECE5 | `b0` (`prompt`) | `b1` (`+staging`) | `b2` (`+path`) | `b3` (`+mol`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `legacy_lr_full_train`（全特征训练，部分前缀评测） | 0.6442 | 0.1936 | 0.0136 | 0.454 | 0.709 | 0.705 | 0.695 |
| `lr_median_cal`（异质前缀中位数填补） | 0.6498 | 0.1943 | **0.0055** | 0.458 | 0.675 | 0.695 | 0.680 |
| **`lr_missing_ind_cal`**（异质前缀 + 缺失指示器） | **0.6638** | 0.1920 | 0.0079 | 0.453 | 0.687 | **0.715** | 0.703 |
| **`hgb_native_nan_cal` / `hgb_native_nan_states_cal`** | **0.6736** | **0.1887** | 0.0187 | 0.458 | 0.659 | 0.714 | **0.725** |

> **关键发现：** 补全异质观测分布后，缺失感知训练清晰超越传统全特征训练基线：`lr_missing_ind_cal` 提升 `+0.0196` AUROC，`hgb_native_nan` 提升 **`+0.0294` AUROC** 且将 Brier 从 `0.1936` 降至 **`0.1887`**。

#### （B）真实 35B Fold 0 轨迹配对对照（`n=20`，Predictor 与 k-NN 严格仅用 Folds 1–4 训练，绝不传入 `patient_id`）

| 预算 | `35B_direct` (AUROC / Acc / Brier) | `lr_missing_ind_cal` (AUROC / Acc / Brier) | `hgb_native_nan_states_cal` (AUROC / Acc / Brier) | `train_pool_knn_k5` (AUROC / Acc / Brier) |
|---|---|---|---|---|
| `budget_1` (`1.00` 工具) | `0.700` / `0.55` / `0.2985` | `0.625` / **`0.65`** / **`0.2526`** | `0.645` / `0.60` / `0.2548` | `0.665` / `0.60` / `0.3240` |
| `budget_2` (`2.00` 工具) | `0.700` / `0.55` / `0.2985` | `0.590` / `0.60` / **`0.2694`** | `0.620` / `0.60` / `0.2720` | **`0.725`** / `0.60` / `0.2720` |
| `budget_3` (`2.95` 工具) | `0.700` / `0.55` / `0.2985` | `0.625` / `0.60` / **`0.2604`** | `0.645` / `0.55` / `0.2707` | `0.640` / **`0.65`** / `0.3020` |

> **互补性结论：** 本地 35B 具备稳定的排序直觉（AUROC `0.700`）且工具选择与变量重要性高度一致，但直接输出概率严重过自信（Brier `0.2985`、阈值 0.5 准确率仅 `0.55`）；而基于同一批 Agent 观测账本的受限 Predictor 显著改善概率校准与分类准确度（Brier 降至 `0.2526–0.2694`，准确率 `0.60–0.65`），验证了“**ReAct 负责主动取证与冲突恢复 + 缺失感知 Predictor 负责校准预测**”的协同合理性。

---

## 三、全量复现与回归验收命令

```sh
# 1. 本地全量回归测试（数据契约 + 试点适配 + 通用核验器 + 零原始患者ID扫描）
cd /Users/lancheq/.gemini/antigravity/scratch/nras_data_project
/usr/bin/python3 -m unittest discover -s tests -p "test_*.py" -v

# 2. 服务器 Predictor 基线 + 异质前缀研究 + 本地 35B 联调
ssh hedongze-server 'cd /home/hedongze/nras_research && \
  /home/hedongze/miniconda3/envs/chimera/bin/python scripts/run_predictor_baselines.py && \
  /home/hedongze/miniconda3/envs/chimera/bin/python scripts/run_chimera_live_agent_pilot.py && \
  /home/hedongze/miniconda3/envs/chimera/bin/python scripts/run_chimera_live_agent_v2.py && \
  /home/hedongze/miniconda3/envs/chimera/bin/python scripts/run_heterogeneous_prefix_study.py'
```
