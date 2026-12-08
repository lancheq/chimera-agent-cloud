已完成任务 01。三臂准确率复核为 Fixed **64/91**、Adaptive **64/91**、Final Profile **63/91**。Final Profile 新增 2 例独有假阳性，三臂错例并集为 **32 例**，共 **82 次错判**，其中 **80 次是假阳性**。

- **9/32 例**至少有一臂缺少足以阻断原决策分支的事实，共涉及 **13/82 次错判**。这 13 次均涉及历史权限或输入投影。另有 65 次错判至少一项授权栏目未送达，逐项核查均未发现其中含有足以阻断原分支的事实。
- 五类主归因按错判计依次为 **E1 13、E2 26、E3 24、E4 4、E5 15**。指南适用范围错配与条件误用合计 **50/82（60.98%）**。
- 固定证据 Reflection 的纠错率为 **0/3**，重决策扩样为 **0/5**。程序化条件核验拦截了对照中的 1 次正确转错。P0 合成患者级 ReAct 为 **24/42**，18 个自然错例已纳入补充分析。

归因采用已知发布标签的单人回顾编码。**24/32 例**保留临床意图或标签边界标记，未进行独立临床裁定，也未重跑验证补证后是否会改判。

[中文报告](/home/hedongze/nras_research/reports/TASK01_T1_REAL_ERROR_ATTRIBUTION.md) · [JSON 病例表](/home/hedongze/nras_research/experiments/task01_t1_error_attribution/t1_error_attribution_table.json) · [CSV 病例表](/home/hedongze/nras_research/experiments/task01_t1_error_attribution/t1_error_attribution_table.csv) · [统计汇总](/home/hedongze/nras_research/experiments/task01_t1_error_attribution/t1_error_attribution_summary.json) · [生成脚本](/home/hedongze/nras_research/scripts/run_task01_t1_error_attribution.py) · [离线测试](/home/hedongze/nras_research/tests/test_task01_error_attribution.py)

指定环境中 **6/6 项测试通过**，四份生成产物重复运行后逐字节一致。全程只读历史目录，未调用 LLM 或 GPU 推理。