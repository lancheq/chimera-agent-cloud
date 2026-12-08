任务 07 已完成。两种模型在冻结的 TextOnly64 上完成了五种条件的对照，共 640 条逐例记录，其中 256 条来自正式在线实验，合计 423 次新模型请求。G0 和 G1 直接复用 Task 05 轨迹，G2a 回放新增请求为零。

| 指标 | 35B | 4B |
|---|---:|---:|
| 严格准确，G1 → G2a → G2b / G3 | 50/64 → 53/64 → 53/64 | 39/64 → 46/64 → 47/64 |
| 假 `UNKNOWN`，G1 → 在线 | 14/47 → 9/47 | 25/47 → 17/47 |
| 合理 `UNKNOWN`，G1 → 在线 | 17/17 → 15/17 | 17/17 → 17/17 |
| P3 关键报告召回，G1 → 在线 | 5/11 → 11/11 | 6/11 → 7/11 |
| 在线总体槽位幻觉率 | 2.50% | 2.48%–2.51% |

- **冻结回放**挽回了 35B 的 3/14 例和 4B 的 7/25 例原有假 `UNKNOWN`。在线后，两种模型的 P3 严格准确均由 6/16 升至 10/16。与此同时，35B 对两例 P4 冲突给出了本应弃答的确定动作，P3 槽位幻觉率也仍高于 5%。
- **在线配对结果**中，4B G3 相对 G1 的严格准确提高 12.5 个百分点（95% CI [+4.7, +20.3]，精确 McNemar *p*=0.00781）。35B 提高 4.7 个百分点，区间包含零。相对各自的一次闭树，G3 的“安全且准确”由 0/64 分别升至 45/64 和 40/64。
- **靶向补抽取**增加了 49 次请求。两种模型的 G3 与 G2b 在逐例终态动作和工具路径上完全一致，4B 槽位 F1 由 0.869 升至 0.876。

任务 07 的 **16/16 项测试通过**。Python 3.9.23 标准库 `--dry-run`、冻结哈希核对和六项交付物的隐私扫描均通过。定型前试跑已从正式统计中排除。

[中文研究报告](/home/hedongze/nras_research/reports/TASK07_SEMANTIC_SPAN_GROUNDING_ABLATION_REPORT.md) · [指标与配对检验](/home/hedongze/nras_research/experiments/task07_span_grounding/task07_summary.json) · [逐例轨迹](/home/hedongze/nras_research/experiments/task07_span_grounding/task07_traces.jsonl) · [运行入口](/home/hedongze/nras_research/scripts/run_task07_span_grounding_ablation.py)