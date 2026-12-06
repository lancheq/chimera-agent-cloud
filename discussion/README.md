# CHIMERA：Chat 讨论入口

这里保存第二轮执行过程、代码版本与可公开的 Markdown 报告。

**每次讨论先读 [当前状态](CURRENT.md)、[最新存档](LATEST.md) 和 [实验索引](EXPERIMENT_INDEX.md)。** 注意当前状态日期与提交 SHA，旧报告不是实时运行状态。

- [路线与优先级](ROADMAP.md)
- [A/B/C/D 分线任务规则](LINE_TASK_RULES.md)
- [第二轮代码与文档](../round2/README.md)
- [过程报告目录](../round2/reports/)
- [存档目录](checkpoints/)
- [更新流程](SYNC_WORKFLOW.md)

可用于 Chat 的请求：

> 请读取公开仓库 lancheq/chimera-agent-cloud 的 discussion/CURRENT.md、discussion/LATEST.md、discussion/EXPERIMENT_INDEX.md，然后解释当前结果、未解决问题和下一步。注明你实际读取的提交或更新时间，不将工程测试当成诊断准确率。

原始病历、标签、逐例日志、模型权重与运行账本保存在执行服务器，未发布。公开报告省略逐例患者记录，保留汇总、机制分析、局限和来源定位。报告中的 output/ 路径指服务器证据，不是公开下载链接。


## 分线交接与回报格式

《研究规划》统括 A/B/C/D。优先复用各线长期会话，任务由用户手动交接。必要实现、基础检查和卡内获准的真实实验连续完成，规划按最终结果独立验收。墙钟和模型用量默认作为成本记录，权限、研究角色及实际硬限制由任务卡标明。[研究探索与交付顺序](LINE_TASK_RULES.md#研究探索与交付顺序) · [当前队列](CURRENT.md) · [统括审核格式](LINE_TASK_RULES.md#chimera统括审核)

目标开始后在原卡内自主处理常规问题。阶段检查点和重试只写日志，完成后汇总报告与机器回执。仅在对执行安全或结果可信度有实质影响、需改变授权或实际无法推进时即时回报。

每条任务回报只覆盖一条线和一个任务，汇总该交付范围内的所有尝试。开头固定顺序如下。

```text
LINE=<A/B/C/D> | TASK=<编号> | RUN=<本次标识> | EXEC=<DELIVERED/BLOCKED/NOT_RUN> | STAGE=<CHECKPOINT/PAUSED/FINAL>
1. 一句话结论与范围：做了什么，哪些阶段实际未跑。
2. 验收读数：指标＝分子/分母、计量单位、基线或对照、UNKNOWN 数量。
3. 证据与版本：任务卡、报告、handoff.json 的服务器绝对路径，关键日志位置与 SHA-256。
4. 偏差与失败：与承诺的差异、全部失败/重试、访问审计缺口及影响。
5. 实耗：墙钟、CPU/内存、GPU、模型调用与 token、工具/数据访问量，包含失败轮。
6. 停点与续跑：阶段状态、停因、剩余合法步骤、外部阻断及责任方、原卡有效性、累计实耗和适用硬限制、原会话和可直接复制的手动接续入口。
```

`EXEC` 描述执行状态。`DELIVERED` 表示该项产物已提交；`BLOCKED` 表示执行受阻并有可核原因；`NOT_RUN` 表示所述阶段没有执行。规划另记 `PASS`、`PARTIAL`、`HOLD` 或 `REJECT` 及适用范围。计划、有界提案及材料预筛均可单独交付，其状态与实际运行状态分开。`CHECKPOINT` 是卡内进度记录，应继续执行。`PAUSED` 是未交齐时的必要退出，须列真实停因和接续。`FINAL` 用于完整交付或合同规定必须终止的最终记录。规划的 `PARTIAL` 不结束任务。缺失或无法认证的计数写 `null`（UNKNOWN）；实测为零才写 `0`。计数说明单位和分母，缺证与例外都留存。

以后随私有报告交一份机器可读 `handoff.json`。文件路径使用绝对路径，`artifacts` 带内容摘要；正文按需引用日志位置。以下字段必填，列表可为空；回执自身无需自签摘要。

```json
{
  "line": "C",
  "task_id": "EXAMPLE",
  "run_id": "EXAMPLE-R01",
  "execution_status": "NOT_RUN",
  "stage": "PAUSED",
  "scope": {"completed": [], "not_run": ["冻结对照"]},
  "continuation": {"stop_reason": "输入许可门未通过", "remaining_allowed": [], "blockers": [{"step": "冻结对照", "condition": "输入许可凭证", "owner": "授权保管方"}], "original_card_valid": true, "card": null, "session": null, "remaining_budget": {}, "entry": null},
  "metrics": [{"name": "合格条目", "numerator": null, "denominator": null, "unit": "条目", "basis": "未执行"}],
  "artifacts": [],
  "input_versions": [],
  "deviations": [],
  "resources": {"wall_seconds": null, "cpu_seconds": null, "peak_rss_mib": null, "gpu_seconds": 0, "model_requests": 0, "input_tokens": null, "output_tokens": null, "tool_calls": 0, "content_reads": 0},
  "next": {"action": "核实输入许可凭证", "owner_line": "C", "blocking_evidence": []}
}
```

`artifacts` 每项包含 `role`、`path`、`sha256`。`input_versions` 用来记录卡、数据、代码、配置和对照的版本或摘要。`deviations` 按尝试记偏差、证据和影响。规划按可复核证据登记验收结论，收齐回报可单独登记。执行会话的原报告和原回执保留，独立验收写入队列或实验索引。病例原文、标签、逐例日志及凭据留在私有工件。

旧队列与派发回执保存在服务器私有归档。归档内容按 `discussion/CURRENT.md` 的原位置解释相对链接。[当前执行入口](CURRENT.md) · [服务器私有旧队列](../output/planning_line_handoff_20261122/CURRENT_HISTORY_20261122.md)

路径说明：本页原链接面向公开快照；服务器工作区没有round2/前缀，round2/docs、round2/reports分别对应本地docs、reports。本地LATEST仅为归档导航，不是运行日志。
