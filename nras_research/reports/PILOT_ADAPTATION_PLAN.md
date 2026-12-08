# NRAS-DATA-01 小范围适配与先导试验执行规划

- **规划阶段：** P1.5 最小适配与受控先导验证（不进入大规模正式模型训练，不修改现有 CHIMERA 核心代码）
- **工程根目录：** `/Users/lancheq/.gemini/antigravity/scratch/nras_data_project`
- **协同执行方式：** 通过 Codex CLI（`gpt-6.2-sol`，`model_reasoning_effort="medium"`，`-s workspace-write`）在独立工程目录内实施代码开发、小范围试点运行与自动化验收。

---

## 一、硬性边界与安全护栏

1. **禁止修改原 CHIMERA 主仓库与原始 Excel：** 不改动 `/Users/lancheq/Desktop/项目汇总/Chimera-agent/` 内任何文件，不修改 `/Users/lancheq/Desktop/NRAS使用数据_20261207.xlsx`。
2. **禁止泄露原始病例明细到外部文本/日志：** Codex 仅编写和运行本地 Python 脚本，输出聚合统计指标、代码与测试结果，不在日志或摘要中批量打印患者明细或原始标签表。
3. **严格执行准入状态：**
   - `guideline_decision` 与 `multimodal_wsi_agent` 保持 `BLOCKED`，禁止绕过；
   - `livermeta`/`lungmeta`/`bonemeta`/`brainmeta` 保持后验禁用，禁止进入任何基线输入；
   - `patient_id`/`slide_id` 严禁作为预测特征；
   - 未确认编码字段保留原始整数值与 `UNVERIFIED` 标记，绝不静默改写或将未知转阴性。
4. **合成与真实严格分离：** 所有受控掩码与矛盾注入样本写入 `data/experiments/controlled_recovery_pilot_v1/`，显式标注 `synthetic_injected=true`，绝不覆盖 `data/processed/`。

---

## 二、小范围适配三大试点轨道（Pilot Tracks）

### Track A：受控证据恢复与 Reflection 最小试点（`ADMITTED_PILOT`）
- **目标：** 验证在 CHIMERA 的 `ObservationLedger` + `NrasMcpToolbox` 框架下，针对可控缺失与结构矛盾的“检测 → 定向调用工具恢复 → 重新裁决”闭环。
- **样本范围：** 从 Fold 0 验证集（或分层抽取 `n=30` 名患者，含全部 10 例 AJCC N1c 样本中的折内病例及 M1/M0 病例）构建独立隔离副本 `data/experiments/controlled_recovery_pilot_v1/pilot_cases.jsonl`。
- **构造场景（均具确定性原始真值）：**
  1. **场景 A1（受控掩码 / Active Feature Acquisition）：** 初始仅可见 `prompt_visible_fields`（4 项），通过按需调用 `get_staging_info`、`get_pathology_features`、`get_molecular_testing` 逐步恢复特征，记录工具调用次数与观测覆盖率。
  2. **场景 A2（AJCC N1c 结构矛盾）：** 在初始误报摘要中注入 `pn_stage_raw=1, lymph_node_positive_raw=0, tumor_deposits_count_raw=0`（与真实 `TD>=1` 矛盾），验证规则检测器能否发现冲突、定向调用 `get_pathology_features` 恢复真实 `TD` 并修正状态。
  3. **场景 A3（Stage IV / pM1 结构矛盾）：** 在初始误报摘要中注入 `tnm_stage_raw=4` 与 `pm_stage_raw=0` 矛盾（或 `tnm_stage_raw in {1,2,3}` 与 `pm_stage_raw=1` 矛盾），验证冲突检出与 `get_staging_info` 定向恢复闭环。
- **验收指标：** 冲突检出率（目标 100%）、定向工具恢复率（目标 100%）、恢复后字段一致率（目标 100%）、平均定向工具调用数（优于盲目全量读取）。

### Track B：受限 Predictor 与相似病例检索小范围基线联调（`CONDITIONAL_PILOT` / `ADMITTED_PILOT`）
- **目标：** 在纯 Python 3.9 标准库环境下（零额外重型依赖，可完全复现），按 5 折患者级分层交叉验证（[splits_cv5_seed42.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/processed/splits_cv5_seed42.json)）跑通“全允许基线 vs Agent 受限观测递进阶段 vs 相似病例 k-NN”的最小量化对比，验证证据获取成本与特征信号边界。
- **实验对照（仅使用逻辑回归/朴素贝叶斯/加权 k-NN 等轻量确定性模型，严禁在测试折调参）：**
  1. **NRAS 预测双消融：**
     - `nras_no_molecular`（仅基线+病理+分期，不含 `KRAS/BRAF/MMR`）——验证缺失 WSI 图像时纯临床病理特征对 NRAS 的弱可预测性假设；
     - `nras_with_molecular_seq`（序贯假设加入 `get_molecular_testing`）——量化 `KRASstaus` 带来的 AUROC/Accuracy 变化，并按 `ObservationLedger` 阶段（`prompt_only` → `+staging` → `+pathology` → `+molecular`）绘制性能-成本阶梯表。
  2. **OS 预后敏感性试点（3 年 / 5 年二分类生存或事件风险排序，排除删失早于阈值病例）：**
     - 严格隔离 `dfs_*` 与 `organ_meta`；
     - 输出含/不含 2 例日历异常值（`2015-32434`, `2018-33146`）的 5 折敏感性对照。
  3. **相似病例检索（`StructuredSimilarityRetriever`）：**
     - 严格在折内训练集（~258 例）检索，验证 `k=5` 近邻标签一致性与零跨折/零自检索泄露。

### Track C：CHIMERA 契约兼容层验证（`src/nras_adapter/chimera_compat.py`）
- **目标：** 提供无需修改 CHIMERA 核心模块的最小只读桥接器，验证 `data/chimera_adapter/nras_pilot/` 下的 `prompt.json`、`clinical.json`、`ground_truth.json` 可被与 `CaseDataStore` / `ToolSpec` 同构的接口无损读取，同时阻断 `BLOCKED` 任务与后验字段访问。

---

## 三、交付产物与验收标准

| 产物 | 路径 | 验收标准 |
|---|---|---|
| 受控恢复构造与评估脚本 | `scripts/run_controlled_recovery_pilot.py` | 生成独立隔离副本，A1/A2/A3 闭环运行并输出聚合 JSON/MD 报告 |
| Predictor 与相似检索联调脚本 | `scripts/run_minimal_pilot_eval.py` | 5 折患者级零泄露，输出分阶段性能-成本对比与 NRAS/OS 消融结果 |
| CHIMERA 兼容适配模块 | `src/nras_adapter/chimera_compat.py` | 支持 `prompt.json`/`clinical.json` 只读加载与 `ToolSpec` 派发 |
| 扩展验收测试 | `tests/test_pilot_adaptation.py` | 与现有 12 项测试一并全量通过，零泄露、零修改原数据 |
| 先导运行汇总报告 | `reports/PILOT_ADAPTATION_RESULTS.md` + `reports/pilot_metrics.json` | 含精确复现命令、聚合指标与方法学局限声明 |

---

## 四、Codex CLI 指挥执行命令规范

- **执行二进制：** `/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex`
- **模型配置：** `-m gpt-6.2-sol -c model_reasoning_effort="medium"`
- **沙箱与目录：** `-C /Users/lancheq/.gemini/antigravity/scratch/nras_data_project --skip-git-repo-check -s workspace-write`
- **输出落盘：** `-o /Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/codex_exec_summary.md`
