# NRAS 与 OS 预后 Predictor 基线实验报告（5 折患者级交叉验证）

- **实验脚本：** [run_predictor_baselines.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_predictor_baselines.py)
- **原始结果：** [predictor_baselines_results.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/predictor_baselines/predictor_baselines_results.json)
- **运行环境：** 服务器 `/home/hedongze/miniconda3/envs/chimera/bin/python`（`sklearn 1.9.0`、`lifelines 0.30.3`、`numpy 2.4.6`，固定种子 `319`）
- **方法学对齐：** 复用 CHIMERA `experiments/predictor_missing/t1_v2_models.py` 折外评估范式——全部 `OneHotEncoder`（名义变量 `tumor_location_code_raw`）、中位数填补、标准化、模型拟合与内 3 折 Platt 概率校准严格在训练折内部完成；全程隔离 `patient_id`、`slide_id`、后验 `organ_meta` 及目标结局。

---

## 一、NRAS 分类基线（`n=323`，正类 `nras_status_raw=1` 占 165 例 / 51.1%）

### 1.1 折外校准 AUROC 随信息获取阶段变化

| 信息阶段（与工具成本） | `dummy_prior` | `simple_1d_kras` | `lr_median_cal` | `lr_missing_ind_cal` | `rf_shallow_cal` | `hgb_native_nan_cal` | `hgb_native_nan_states_cal` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `stage_0_prompt_only`（0 次） | 0.4962 | — | 0.5252 | 0.5252 | 0.4618 | 0.4706 | 0.4706 |
| `stage_1_plus_staging`（1 次） | 0.4962 | — | 0.4981 | 0.4981 | 0.5078 | 0.5289 | 0.5289 |
| `stage_2_no_molecular`（2 次，无分子完整基线） | 0.4962 | — | 0.5096 | 0.5096 | 0.4973 | 0.5297 | 0.5297 |
| `stage_3_plus_molecular_seq`（3 次，序贯分子假设） | 0.4962 | **0.6847** | **0.7073** | 0.7073 | 0.7009 | 0.6829 | 0.6829 |
| `full_legal_baseline`（含 `slide_count`） | 0.4962 | 0.6847 | 0.6979 | 0.6979 | **0.7091** | 0.6824 | 0.6824 |

### 1.2 `stage_3_plus_molecular_seq` 多指标对比（不预设复杂模型优于简单模型）

| 模型 | AUROC | AUPRC | Accuracy | Balanced Acc | Macro-F1 | Brier | ECE5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `dummy_prior`（多数类/先验） | 0.4962 | 0.5089 | 0.5108 | 0.5000 | 0.3381 | 0.2499 | 0.0000 |
| **`simple_univariate_kras_status_raw`**（单变量统计参照） | 0.6847 | 0.6289 | **0.6997** | **0.6953** | **0.6849** | **0.2041** | **0.0032** |
| `lr_median_cal` | **0.7073** | 0.6724 | 0.6935 | 0.6895 | 0.6810 | 0.2092 | 0.0566 |
| `rf_shallow_cal` | 0.7009 | **0.6792** | 0.6935 | 0.6895 | 0.6810 | 0.2101 | 0.0782 |
| `hgb_native_nan_cal` | 0.6829 | 0.6476 | 0.6718 | 0.6680 | 0.6597 | 0.2185 | 0.0494 |

- **核心结论：**
  1. **缺 WSI 图像且不含分子检测时，所有模型族（LR/RF/HGB）AUROC 均在 0.497–0.530（近似随机）**；置换重要性最高字段仅 `+0.0186`。
  2. **引入分子面板后，单变量 `kras_status_raw` 即可达到 Accuracy `0.6997`、Brier `0.2041`、ECE5 `0.0032`，在分类精度与校准上反而优于 HGB 与 RF**；置换重要性显示 `kras_status_raw` 贡献了 **`+0.1919` AUROC 降幅**，其余所有特征均 `<= 0.013`。因此 NRAS 预测任务高度依赖提供方确认 KRAS/NRAS 检测时序（若为同 panel 同步检测，则不构成独立临床预测任务）。

---

## 二、OS 总生存预后基线（60 月地标二分类 + 连续 CoxPH）

### 2.1 OS 60 月二分类地标（全部合格 `n=242`，阳性 69 例 / 28.5%；排除 2 例日历异常 `n=240`，阳性 68 例 / 28.3%）

| 信息阶段（全部合格 `n=242`） | `dummy_prior` | `simple_1d_tnm` | `lr_median_cal` | `rf_shallow_cal` | `hgb_native_nan_cal` |
|---|---:|---:|---:|---:|---:|
| `stage_0_prompt_only`（0 次） | 0.4316 | — | 0.4468 | 0.4461 | 0.4426 |
| `stage_1_plus_staging`（1 次） | 0.4316 | **0.6720** | 0.6834 | 0.6818 | 0.6610 |
| `stage_2_plus_pathology`（2 次） | 0.4316 | 0.6720 | **0.7123** | **0.7310** | 0.6996 |
| `stage_3_plus_molecular`（3 次，含 NRAS） | 0.4316 | 0.6720 | 0.6998 | **0.7423** | 0.7031 |
| `full_legal_baseline`（含 `slide_count`） | 0.4316 | 0.6720 | 0.7024 | 0.7308 | 0.7104 |

**`stage_2_plus_pathology` 多指标与日历异常敏感性对照：**

| 队列与模型 | AUROC | AUPRC | Accuracy | Balanced Acc | Macro-F1 | Brier | ECE5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 全部合格 (`n=242`) · `dummy_prior` | 0.4316 | 0.2551 | 0.7149 | 0.5000 | 0.4169 | 0.2053 | 0.0006 |
| 全部合格 (`n=242`) · `simple_1d_tnm` | 0.6720 | 0.4090 | 0.6983 | 0.5494 | 0.5433 | 0.1862 | 0.0218 |
| 全部合格 (`n=242`) · `lr_median_cal` | 0.7123 | 0.4888 | **0.7355** | 0.5580 | 0.5390 | 0.1829 | 0.0709 |
| 全部合格 (`n=242`) · **`rf_shallow_cal`** | **0.7310** | **0.5323** | 0.7314 | **0.5813** | **0.5810** | **0.1759** | 0.0688 |
| 全部合格 (`n=242`) · `hgb_native_nan_cal` | 0.6996 | 0.4941 | 0.7273 | 0.5566 | 0.5417 | 0.1835 | **0.0113** |
| 排除异常 (`n=240`) · `rf_shallow_cal` | **0.7217** | **0.5162** | **0.7333** | **0.5795** | **0.5767** | **0.1787** | 0.0424 |
| 排除异常 (`n=240`) · `lr_median_cal` | 0.7080 | 0.4932 | 0.7333 | 0.5535 | 0.5294 | 0.1844 | 0.0491 |

### 2.2 OS 连续时间 CoxPH 生存模型（折外 Harrell's C-index）

| 信息阶段 | 全部患者 (`n=323`, 84 事件) | 排除 2 例日历异常 (`n=321`, 83 事件) |
|---|---:|---:|
| `simple_univariate_tnm_stage_raw`（单变量统计参照） | 0.6346 | 0.6336 |
| `stage_0_prompt_only`（0 次） | 0.5094 | 0.5014 |
| `stage_1_plus_staging`（1 次） | 0.6750 | 0.6689 |
| **`stage_2_plus_pathology`（2 次）** | **0.7124** | **0.7099** |
| `stage_3_plus_molecular`（3 次） | 0.6982 | 0.6961 |
| `full_legal_baseline`（含 `slide_count`） | 0.6990 | 0.6966 |

### 2.3 OS 60 月置换变量重要性排序（训练折拟合模型，折外 AUROC 降幅）
- `stage_2_plus_pathology` 前五：`pn_stage_raw` (`+0.0760`) > `pm_stage_raw` (`+0.0614`) > `perineural_invasion_raw` (`+0.0312`) > `tumor_deposits_count_raw` (`+0.0212`) > `tnm_stage_raw` (`+0.0134`)。
- `stage_3_plus_molecular` 前六：`pn_stage_raw` (`+0.0489`) > `pm_stage_raw` (`+0.0424`) > `tumor_deposits_count_raw` (`+0.0277`) > `nras_status_raw` (`+0.0258`) > `kras_status_raw` (`+0.0255`) > `perineural_invasion_raw` (`+0.0228`)。

---

## 三、对 Agent 取证与缺失感知训练的关键启示

1. **OS 预后是当前表格数据上最清晰的“取证增益”任务：** `get_staging_info`（`pN`/`pM`/`TNM`）和 `get_pathology_features`（`PNI`/`TD`）两步工具将 60 月 AUROC 从 `0.447` 拉升至 `0.712–0.731`、将连续 CoxPH C-index 从 `0.5094` 拉升至 `0.7124`，且稳健超越单变量 TNM 参照（`0.6720` / `0.6346`），排除 2 例日历异常后结论完全不变。
2. **固定统一阶段内 `missing_ind` 无差异的原因：** 在统一阶段（例如全体样本均缺失病理）中，缺失指示列方差为 0，因此 `lr_missing_ind_cal == lr_median_cal`、`hgb_native_nan_states_cal == hgb_native_nan_cal`。**缺失感知训练的价值将在后续基于真实异质 ReAct 取证前缀（不同病例调用不同工具子集）的混合观测分布上显现。**
