# A-REFLECTION-HOST-ADAPTER · 合成输入的真实宿主接线

[公开版省略逐例记录；汇总与机制结论保留。]

## 冻结起点

[VIEW0 已验回执](../../output/reflection_evidence_view0_20261128/handoff.json)。30 项合成通过，31 个 MockTransport 请求。共享 J0，首屏 A 无工具证据的引用被拒，B 的授权引用获得合成审核并写入理由。未有正式 Graph 与真实 stdio 进程证据。本卡直接复用它的代码、测试结果及负例，无需重新设计或重复跑这一整套。旧真实单例仅作开发诊断。真实审计显示 `predictor_override` 将月份 10→1，报告标称 Predictor 关与实际冲突，`t3_time_calibration` 前后均为 1。T3 目标文件曾进入旧推理根，禁止为此打开历史病例、标签或原请求。复用 [规划核对](../../output/reflection_dispatch_20261128/single_case_review.json) 的结构和摘要。

## 里程碑

1. 校验上轮候选和卡内原材料，从独立副本运行。唯一写入范围 `/home/hedongze/CHIMERA-agent/output/reflection_host_adapter_20261128/`。VIEW0 候选、原 Reflection worktree、主仓源码、旧病例、冻结配置与账本只读。仅 T3 自制合成病例及合成证据，任何真实输入或目标正文不得作为 fixture。
2. 在小型隔离启动器沿实际 Guard/MCP stdio → Agent → Form Fill 路径打通一次合成正例。MCP 工具进程从已授权的合成目录读取，调用按原权限账本记录。Agent 走实际 SDK 序列化、请求计量与 MockTransport，禁止访问真实端点。将成功回执、同次 case/ledger/call ID、结果和实际 Agent 请求中的工具内容绑定到 B 视图。在同一首个合法 J0 路径做 A/B 合成对照，J0 文档摘要一致。两臂只改证据视图。保留双 Socket 回读与各阶段归因。若平台入口在可用宿主无法直接复用，可复用实际运行图的对应节点和真实 stdio，明确哪些是隔离启动器，未覆盖哪些依赖。不得将人工构造的 tool 成功回执冒充实际 stdio 证据。
3. 仅加必要的正反检查。目标侧的合成文件在任何 open/hash/copy 前拒绝，实际工具进程的根只含获准文件。无匹配真实结算或未证 Agent 可见时停止 B。以有效配置与运行事件验证 Predictor 注入和 override 都关闭（`enabled=false`、`decision_override=false`、`decision_override_tasks=[]`，并观察实际运行），开启任一未批准的 Predictor 路径必须在发送前拒绝。保持模型阶段的空输入和输出清单隔离，校准策略不调参，明确共同阶段、两臂提议、审核、实际字段赋值与末端策略的各自贡献。
4. 交付最小实际 runner、完整可运行命令、`report.md`、`handoff.json`、输入访问及 MCP/SDK 事件的可核证据、工件摘要。若仍不通，报告第一个实际失败、代码位置、最小修复及能证明的范围。准备真实配对建议，清楚区分仍需的实际病例输入合同与用户授权。初始建议 1 例、共享 J0，最多 12 次真实发送（3 Agent + 1 Form Fill + 两臂各最多 3 次反思/审核与 1 次既有事实核查），单请求 16,256、总预留 195,072，现有登记 35B 服务顺序运行，GPU 窗口不超 30 分钟。实测若有更少阶段可提出更低上限，禁止自行复用旧 5 次或打开真实端点。当前真实批次状态 HOLD。

## 限额

最多 30 分钟，4 CPU / 4 GiB，仅服务器。临床数据、真实模型、GPU、其他会话发送、生产/平台、批量下载均为 0。可在卡内完成局部修复复验，不将阶段状态作为结束。运行条件或依赖缺失时停止受影响路径并保全日志，其余授权步骤继续。最终只在执行会话回报短摘要和私有回执位置，规划读取并验收，避免重复传输，禁止向外发送患者信息。
