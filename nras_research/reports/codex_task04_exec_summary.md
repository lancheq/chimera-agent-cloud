**Task 04 已完成。NRAS 队列适合作为第二癌种的 OS 受控补证边界验证，现有结果不足以支持把它纳入毕设主线作为自适应取证有效性的正证据。** `guideline_decision` 和 `multimodal_wsi_agent` 均保持 `BLOCKED`。

- **OS 冷启动与部分病历补证。** 冷启动时，两种预测器的 VoI 相对全局固定顺序的 AUAC 差值区间均包含 0。部分病历的两查询预算下，VoI 将冗余查询降至 0，但 HGB 的 AUROC 比全局固定低 0.038（95% CI −0.070 至 −0.005）。LR 早停平均用 0.71 次查询，AUROC 差值区间包含 0。
- **NRAS 预测。** 无分子字段时，全部策略和预算中的最高观测 AUROC 为 0.528。公开 KRAS 后，两种模型的 AUROC 分别提高 0.222 和 0.211。继续加入其他字段的配对差值区间均包含 0。
- **Fold 0 本地 35B。** 46 例完成 184 个实测试次。两查询预算下平均使用 1.33 次，17/61 次查询属于逻辑冗余。同一取证账本经校准预测器重评分后，Brier 从 0.291 降至 0.162–0.164。相对随机和全局固定顺序的 AUROC 差值区间均包含 0。

排除两例日历异常后，锁定数据仍有 **240 例、69 例 60 月内死亡**，因为两例排除病例在该地标下均为阴性。完整实验已运行，12 项单元测试全部通过。读取既有报告时，工具回显包含原文中的病例标识。Task 04 的生成产物均通过原始标识扫描。

[中文报告](/home/hedongze/nras_research/reports/TASK04_NRAS_SELECTIVE_ACQUISITION_REPORT.md) · [汇总 JSON](/home/hedongze/nras_research/experiments/task04_nras_applicability/task04_summary.json) · [曲线 CSV](/home/hedongze/nras_research/experiments/task04_nras_applicability/task04_curves.csv) · [35B 匿名轨迹](/home/hedongze/nras_research/experiments/task04_nras_applicability/task04_live35b_traces.jsonl) · [实验脚本](/home/hedongze/nras_research/scripts/run_task04_nras_selective_acquisition.py) · [测试](/home/hedongze/nras_research/tests/test_task04_selective_acquisition.py)