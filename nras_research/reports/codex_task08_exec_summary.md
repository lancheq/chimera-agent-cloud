Task 08 已完成。**成本归一化 VoI 早停降低了部分病历的取证成本，但在两种预测器和两种非对称成本下，未建立相对固定顺序的一致 Pareto 优势。**

- **冷启动。** 主队列中，HGB 的 q75 在两种非对称成本下均以平均 **2.558** 单位、**零分子送检**达到完整信息 AUROC 改善的 95%。去冗余便宜优先需要 **3.826** 单位。q75 未达到对应的 Brier 改善目标。
- **部分病历。** 五折中，q50 相对去冗余便宜优先平均节省 **1.39–1.56** 单位/例，分子送检率下降约 **17.8 个百分点**。配对 AUROC 和 Brier 差值的区间均含零，尚未建立等效性。
- **现场模型。** 两个 Qwen 模型各 **46/46** 例均在初始病历停止，未追加任何字段。直接概率的 AUROC 分别为 **0.614 / 0.599**，Brier 为 **0.225 / 0.196**。这些轨迹无法区分两模型的选择性送检能力。

[中文报告](/home/hedongze/nras_research/reports/TASK08_NRAS_COST_SENSITIVE_ACQUISITION_REPORT.md) · [1,996 行成本曲线](/home/hedongze/nras_research/experiments/task08_nras_cost_pareto/task08_cost_curves.csv) · [配对 Bootstrap 与折隔离审计](/home/hedongze/nras_research/experiments/task08_nras_cost_pareto/task08_summary.json) · [92 条匿名现场轨迹](/home/hedongze/nras_research/experiments/task08_nras_cost_pareto/task08_live_traces.jsonl)

**验证。** Task 08 的 **8/8** 项测试通过，含 Python 3.9 标准库 `--dry-run`、预算约束、折隔离和原始 ID 扫描。另有两项既有数据验收测试因当前环境缺少其硬编码路径下的原始 Excel 而失败。