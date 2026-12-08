# NRAS-DATA-01: NRAS 数据集结构化、实验准入与 CHIMERA 最小适配工程

独立于现有 CHIMERA-Agent 主代码库与正式测试集的数据治理、隔离适配与先导验证工程。原始 Excel 文件只读保留于 `/Users/lancheq/Desktop/NRAS使用数据_20261207.xlsx`（SHA256：`e19db9fd41eb6f94b9f2868b551df0d1ff1864a0b20410773b43cb409086696d`）。

## 目录结构

- `configs/`
  - `data_dictionary.json` — 25 个原始字段的标准化映射、患者级分布、泄露风险与确认状态
  - `experiment_visibility.json` — 任务准入状态（`ADMITTED_PILOT` / `CONDITIONAL_PILOT` / `BLOCKED`）、输入白名单、MCP 工具分组及后验/标签隔离规则
- `data/`
  - `raw_manifest.json` — 原始 Excel 只读指纹与转换清单
  - `processed/` — 标准化患者表 `patients.{jsonl,csv}`（323 行）、切片索引表 `slides.{jsonl,csv}`（2400 行）、独立标签表 `labels.{jsonl,csv}`（323 行）、暂定 5 折患者级划分 `splits_cv5_seed42.json`
  - `chimera_adapter/`
    - `nras_pilot/` — `nras_prediction` 的 CHIMERA 风格隔离试验视图（`prompt.json` / `clinical.json` / `ground_truth.json`）
    - `os_pilot/` — `os_prognosis`（60 月地标）的 CHIMERA 风格隔离试验视图（含 `nras_status_raw` 工具揭示，严格隔离 `os_*` / `dfs_*` / `organ_meta`）
  - `experiments/controlled_recovery_pilot_v1/` — 独立隔离的受控合成试验副本（`pilot_cases.jsonl` 与 `summary.json`，全匿名合成编号，零原始 `patient_id`）
- `scripts/`
  - `audit_raw_excel.py` — 原始 Excel 全量 XML/结构审计
  - `deep_clinical_checks.py` & `extra_audit_checks.py` — 临床交叉校验与异常侦测
  - `convert_nras_data.py` — 无损可复现转换脚本
  - `export_os_chimera_pilot.py` — 导出 `os_prognosis` CHIMERA 隔离试点视图
  - `run_controlled_recovery_pilot.py` — Track A 受控掩码与矛盾恢复先导脚本
  - `run_minimal_pilot_eval.py` — Track B/C 5 折患者级评估与契约审计脚本
- `src/nras_adapter/`
  - `datastore.py` — `NrasDataStore` 与 `ObservationLedger`（严格任务隔离与证据溯源）
  - `mcp_tools.py` — CHIMERA 风格 `ToolSpec` 与 `NrasMcpToolbox`
  - `predictor_bridge.py` — 区分全特征基线参考与 Agent 受限观测 Predictor 接口
  - `similarity.py` — 患者级无泄露结构化相似病例检索
  - `chimera_compat.py` — `ChimeraPilotCaseStore`、`ChimeraPilotToolRunner` 与 `audit_chimera_contract`（支持 `nras_prediction` 与 `os_prognosis`）
- `tests/`
  - `test_nras_data_acceptance.py` — 数据完整性、无损往返、异常保留、可见性及泄露验收测试（12 项）
  - `test_pilot_adaptation.py` — Track A/B/C 试点隔离、恢复、编码、OS/NRAS CHIMERA 契约测试（12 项）
- `reports/`
  - [RESEARCH_SUMMARY_INDEX.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/RESEARCH_SUMMARY_INDEX.md) — **全阶段研究与工程总索引（推荐入口）**
  - [DATA_AUDIT_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/DATA_AUDIT_REPORT.md) & [DATA_DICTIONARY.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/DATA_DICTIONARY.md) — 原始审计与标准化数据字典
  - [EXPERIMENT_APPLICABILITY_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/EXPERIMENT_APPLICABILITY_REPORT.md) & [PENDING_CONFIRMATION_QUESTIONS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PENDING_CONFIRMATION_QUESTIONS.md) — 九方向实验适用性与提供方待确认清单
  - [TASK_DEFINITION_AND_PRIOR_SUMMARY.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/TASK_DEFINITION_AND_PRIOR_SUMMARY.md) — 已有结论区分与正式任务定义
  - [PREDICTOR_BASELINE_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PREDICTOR_BASELINE_REPORT.md) — 5 折 Predictor 基线（LR/RF/HGB + CoxPH + 置换重要性）
  - [LIVE_AGENT_AND_RECOVERY_REPORT.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/LIVE_AGENT_AND_RECOVERY_REPORT.md) — 本地 35B CHIMERA ReAct 联调与 12 槽通用证据恢复迁移
  - [NEXT_STAGE_RESEARCH_ENTRYPOINTS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/NEXT_STAGE_RESEARCH_ENTRYPOINTS.md) — 下一阶段可复用模块与研究入口
  - [PILOT_ADAPTATION_PLAN.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PILOT_ADAPTATION_PLAN.md) & [PILOT_ADAPTATION_RESULTS.md](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PILOT_ADAPTATION_RESULTS.md) — P1.5 先导试点规划与结果

## 全流程复现与验收

```sh
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 scripts/audit_raw_excel.py
/usr/bin/python3 scripts/convert_nras_data.py
/usr/bin/python3 scripts/export_os_chimera_pilot.py
/usr/bin/python3 scripts/run_controlled_recovery_pilot.py
/usr/bin/python3 scripts/run_minimal_pilot_eval.py
/usr/bin/python3 -m unittest discover -s tests -p "test_*.py" -v
```
