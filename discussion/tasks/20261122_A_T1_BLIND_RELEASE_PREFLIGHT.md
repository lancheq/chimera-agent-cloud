# A-T1-BLIND-RELEASE-PREFLIGHT · T1 盲审放行前核查

[公开版省略逐例记录；汇总与机制结论保留。]

## 输入与范围

复用 `output/a_t1_intent_adjudication_20261122/` 的 `task_target.md`、`reviewer_instructions.md`、`adjudication_template.json`、`blind_packet_manifest.json` 的字段白名单与摘要结构，以及 [A 线源任务卡](20261122_A_T1_INTENT_ADJUDICATION.md) 和 T1 表单中任务措辞与输出定义。只读取经授权的文档、模板及结构信息。原 30 槽文件、原病例、GT、预测、参考推理、完整轨迹和对账键不打开。原说明和盲包保持只读。任何文件传递、真实访问授权及审阅者指派由另行批准覆盖。

## 执行与验收

1. 从原审阅说明提炼中立版，用从零构造的字段示例。逐段核对任务目标、三态选择、依据、适用条件及输出锁定方式；去掉取自原材料的值、选样线索、方向暗示、真实路径和身份。保留索引时点、可见证据不足时的 UNKNOWN，以及「推迟本次」的任务语义。
2. 写出放行清单，具体区分制包、临床审阅和锁后对账的访问权限与凭证。登记最小可见文件及访问/拒绝证明的验收位置。说明如何确认审阅者的资格、未暴露和签收版本；用规则检查而非连接实际审阅账户。标记暂缺的审批和角色凭证。
3. 依据现有白名单结构列出字段排除的证据要求和可能的信息损失。对不能在文档阶段核实的逐字段可见性或排除理由保留 UNKNOWN，列最小待补清单。不得根据字段与标签的相关性决定其去留。

交付需要能独立核对中立性、角色隔离检查点和字段资格；真实材料发布状态单列为 `BLOCKED`，直到审阅角色、访问隔离及字段资格有证据。发现所需材料只能从原病例或目标侧获取时，停止相关项并登记缺证，完成一轮文档核查即停。

机器上限 1 CPU 线程、1 GiB、5 分钟，核查工时约 20–40 分钟。0 病例／标签读取、0 临床裁定、0 真实模型／GPU、0 文件外发。私有交付 `/home/hedongze/CHIMERA-agent/output/a_t1_blind_release_preflight_20261122/` 下 `reviewer_instructions_neutral.md`、`release_checklist.md`、`field_evidence_gaps.json`、`handoff.json`。原盲包不重建。[分线回报规则](../LINE_TASK_RULES.md)
