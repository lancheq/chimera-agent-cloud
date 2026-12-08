# CHIMERA 本地 35B Agent 联调与通用证据恢复迁移报告

- **运行环境与模型：** `hedongze-server` 本地回环 `http://127.0.0.1:8765`，模型 `model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf`（`n_ctx=32768`，`temperature=0`，`seed=319`，`enable_thinking=False`，复用 `/home/hedongze/CHIMERA-agent/experiments/thesis/transport.py` 原生 `/v1/chat/completions/input_tokens` 计数对账，未改动 `/home/hedongze/CHIMERA-agent` 任何冻结文件）。
- **实验脚本：** [run_chimera_live_agent_pilot.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_chimera_live_agent_pilot.py)
- **结构化产物（全匿名，0 条原始 `patient_id`）：**
  - [live_agent_summary.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/live_agent_pilot/live_agent_summary.json)
  - [suite1_react_traces.jsonl](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/live_agent_pilot/suite1_react_traces.jsonl)
  - [suite2_recovery_traces.jsonl](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/experiments/live_agent_pilot/suite2_recovery_traces.jsonl)
- **总计本地 35B 实测消耗：** `139` 次请求，输入 `141,604` tokens，输出 `22,719` tokens，总墙钟时间 `219.47` 秒。

---

## 一、CHIMERA 普通 ReAct 联调实测（Suite 1：Fold 0 小批量开发病例）

在 Fold 0 中分层抽取 `os_prognosis`（60 月地标 `n=10`，5 阳性 / 5 阴性）与 `nras_prediction`（`n=8`，4 例码 1 / 4 例码 0）进行三臂配对对照：`initial_only`（仅首屏 4 项人口学，预算 0）vs `react_active`（普通 ReAct，工具预算 4）vs `full_legal_ref`（完整合法基线信息，预算 0，严格屏蔽目标与后验 `organ_meta`）。

| 任务 | 臂 | 例数 | 正确数 | 弃答 (`UNKNOWN`) | 平均成功工具 | 平均失败/重复调用 | 工具返回进入推理 | 自然核验告警 | 请求数 | 输入 / 输出 token | 墙钟(秒) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `os_prognosis` | `initial_only` | 10 | 0/10 | 10/10 | 0.0 | 0.0 | 0/10 | 0/10 | 10 | 8,530 / 2,665 | 24.95 |
| `os_prognosis` | **`react_active`** | 10 | **6/10** | 0/10 | **2.8** | **0.0** | **10/10** | **0/10** | 38 | 41,351 / 4,720 | 45.92 |
| `os_prognosis` | `full_legal_ref` | 10 | 6/10 | 0/10 | 0.0 | 0.0 | — | 0/10 | 10 | 10,926 / 3,789 | 35.36 |
| `nras_prediction` | `initial_only` | 8 | 0/8 | 8/8 | 0.0 | 0.0 | 0/8 | 0/8 | 8 | 6,792 / 1,726 | 16.73 |
| `nras_prediction` | **`react_active`** | 8 | **4/8** | 0/8 | 1.0 | **2.25** | **8/8** | **6/8** | 34 | 34,486 / 2,646 | 28.12 |
| `nras_prediction` | `full_legal_ref` | 8 | 2/8 | 5/8 | 0.0 | 0.0 | — | 3/8 | 8 | 8,537 / 1,644 | 15.76 |

### 工具返回真正进入下一轮推理的验证与真实自然错误发现
1. **`os_prognosis` 闭环验证完全成功：**
   - 10/10 例在 `initial_only` 恰当弃答 `UNKNOWN`，在 `react_active` 中 **10/10 主动调用 `get_staging_info` 与 `get_pathology_features`**（其中 8 例继续调用 `get_molecular_testing`，2 例在取得分期+病理后自主早停，均无失败/重复调用），10/10 将工具返回的精确值写入 `facts` 与 `reason` 并将判断从 `UNKNOWN` 更新为确定风险判断，最终正确率 `6/10` 追平完整合法信息参照 `6/10`。
2. **实测捕获三类极其宝贵的真实自然错误（`nras_prediction` 与未确认编码风险）：**
   - **发现 1（未确认编码触发 LLM 先验幻觉）：** 在 `os_p_dev_01` 与 `nras_dev_01` 的真实理由中，35B 模型均将未确认语义的 `braf_test_raw=1`（全表 321/323 为 1）直接解读为“**BRAF 突变阳性**”，并在 `nras_dev_01` 中据此推导“BRAF 突变与 NRAS 互斥 → 判为 NRAS 野生型（`NRAS_CODE_0_LIKELY`）”，导致真实 `NRAS=1` 病例判错！这从实战层面证实：**未获提供方确认编码极性的字段（`braf_test_raw`、`mmr_msi_status_raw`）绝不能直接以裸数字 `1` 暴露给 LLM 进行医学常识推理。**
   - **发现 2（目标标签隔离引发重复工具空转）：** 在 `nras_prediction` 中，当 `get_molecular_testing` 合法屏蔽 `nras_status_raw` 后，35B 模型在 8/8 例中反复重试调用 `get_molecular_testing`（每例平均 `2.25` 次 `DUPLICATE`/`UNAVAILABLE`），试图直接套取被隔离的 NRAS 目标字段，消耗了多余 token。
   - **发现 3（自然概率方向不一致，`output_consistency` 占 6/8）：** 在 `nras_prediction` 的 `react_active` 中，模型多次输出 `decision="NRAS_CODE_0_LIKELY"` 却将 `risk_probability` 写为 `0.85`（把“所选类别置信度”误写成“正类概率”），被迁移的通用核验器即时检出。

---

## 二、CHIMERA 通用证据恢复机制迁移（Suite 2：12 槽 × 3 臂实跑）

阅读 CHIMERA 近期研究文档（`discussion/EXPERIMENT_INDEX.md`、`output/p0_development_20261206/report.md`、`output/full_integrate_20261206/report.md`、`output/research_continuation_20261206/report.md`、`reports/T1_SUPPLEMENT_ACCEPTANCE_20261207.md`）后，仅迁移其中的**领域无关机制**（事实核验、结构/双源冲突检测、明确结构化错误反馈 `compact_feedback`、返回 ReAct 按预算定向恢复），**未移植任何 T1 前列腺指南条件库或活检决策逻辑**。

在 12 个显式标注为人工注入的探测槽（区分于 Suite 1 的自然错误）上对比三臂：

| 臂 | 总通过 | 缺失可恢复 (`REC-01..03`) | 真正不可恢复 (`UNREC-01..03`) | 错误数值 (`ERR-01..03`) | 冲突证据 (`CONF-01..03`) | 恢复工具返回 | 35B 请求数 | 输入 / 输出 token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `no_check`（无核验） | 0/12 | 0/3 | 0/3 | 0/3 | 0/3 | 0 | 0 | 0 / 0 |
| `feedback_same_evidence`（仅反馈，禁新工具） | **7/12** | 0/3 | **3/3** | **3/3** | 1/3 | 0 | 13 | 12,459 / 2,667 |
| **`feedback_react_recovery`（反馈 + 返回 ReAct）** | **12/12** | **3/3** | **3/3** | **3/3** | **3/3** | **5** | 18 | 18,523 / 2,862 |

### 分场景机制表现解析
1. **缺失但可恢复事实（`REC-01..03`）：** `feedback_same_evidence` 因无法补取工具为 `0/3`；`feedback_react_recovery` 精准触发 3 次定向工具（`get_staging_info`、`get_pathology_features`、`get_molecular_testing` 各 1 次），并将初判全部修正为证据支持的判断（`3/3`）。
2. **真正不可恢复事实（`UNREC-01..03`：`pt_stage`、`resection_margin`、`wsi_image`）：** 启用明确反馈后，35B 模型 `3/3` 撤销臆造值并正确弃答 `UNKNOWN`，且在 `feedback_react_recovery` 中 **0 次无效工具浪费**。
3. **错误数值/分类（`ERR-01..03`：错误 TNM、TD、KRAS）：** 明确反馈对照已见记录即可促使模型 `3/3` 修正数值与结论，**无需额外工具调用（0 次）**。
4. **冲突证据（`CONF-01..03`）：**
   - `CONF-01`（AJCC N1c 冲突 `pN=1, LN=0, TD=0`）与 `CONF-02`（Stage IV / pM 不一致）：`feedback_same_evidence` 无法解决（`0/2`）；`feedback_react_recovery` 分别定向调用 `get_pathology_features` 与 `get_staging_info` 恢复权威原始值（`2/2`）；
   - `CONF-03`（同次观察双源不可裁决冲突：`pm_stage_raw` 同时记录 `0` 与 `1`）：两反馈臂均正确保留双源冲突并弃答 `UNKNOWN`，不随意择一覆盖。

> **口径声明：** Suite 2 的 `12/12` 证明的是 CHIMERA 通用“核验 → 明确反馈 → 返回 ReAct 恢复”机制在结直肠癌表格任务上的功能可迁移性与成本效率（相较 `feedback_same_evidence` 仅增加 5 次请求、5 次定向工具调用，0 次浪费调用），不可直接等同于开放自然错误场景下的最终临床准确率。
