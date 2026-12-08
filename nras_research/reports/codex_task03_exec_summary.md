已完成 Task 03 的六臂 Qwen3.6-35B 实验。共评估 120 例、生成 720 条臂级轨迹，691 次模型请求均与原生 token 计数对账一致。

| 队列 | 原始 J0 | 直接规则执行 | 完整方法 |
|---|---:|---:|---:|
| Natural68 | 34/68 | 53/68 | 53/68 |
| 封存与多分支 36 例 | 10/36 | 27/36 | 32/36 |
| 主实验合计 | 44/104 | 80/104 | 85/104 |

完整方法恢复了全部 20 个授权可得的关键字段，浪费调用为 0。主实验中错转对 56 例、对转错 15 例，净增益为 41。75 个同取证复判病例中，原判可见的原始候选正确 8 例，屏蔽原判后正确 3 例，加入三值门禁后正确 59 例。本实验的主要增益来自门禁。

历史 T1 的 13 例全程零取证。直接规则执行与完整方法均给出 12 个合理 `UNKNOWN`。原发布标签的 8 个错例中，证据支持的确定改判为 **0/8**。

[中文报告](/home/hedongze/nras_research/reports/TASK03_RECOVERY_AND_REDECISION_REPORT.md) · [实验汇总](/home/hedongze/nras_research/experiments/task03_recovery_redecision/task03_summary.json) · [逐例轨迹](/home/hedongze/nras_research/experiments/task03_recovery_redecision/task03_case_traces.jsonl) · [F1–F3 分表](/home/hedongze/nras_research/experiments/task03_recovery_redecision/task03_failure_stage_breakdown.csv)

Python 3.9 离线运行和 10 项 Task 03 测试均通过。完整测试套件 80 项中通过 78 项，另两项因配置路径缺少原始 NRAS Excel 工作簿而报错。交付文件通过标识扫描。排查该依赖时，一次工具日志回显了遗留测试源码中的原始标识。