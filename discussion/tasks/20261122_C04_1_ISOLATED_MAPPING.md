# C04-1 · 隔离来源映射与软件消费者对照

[公开版省略逐例记录；汇总与机制结论保留。]

## 冻结输入与允许范围

- 只读 C01 六条冻结查询及阶段回执 `output/planning_C01_frozen_retrieval_replay_20261118/`、C04-S1 `output/c04_s1_c02_baseline_20261122/` 中的 `frozen_inputs.json`、`query_consumption_matrix.jsonl`、`wire_readback.json` 及回放器，以及 S2 `output/c04_s2_source_mapping_20261122/` 的 `eligibility_matrix.json` 和 `source_binding_evidence.json`。用 S1 已授权的序列化消费证据和条件状态作输入，不打开病例正文或新病例。
- 只读 `output/evidence_package_candidate_20261117/frozen/` 内已验 C02 消费器与 `resources/overlay.json`、知识快照 `output/s2_knowledge_snapshot_20261113_v4/manifest.json`、S2 核验的 EAU 2025 原文 `output/evidence_applicability_audit_20261117/sources/eau_2025_official.txt`。若回放需重建正文，只可按已登记的位置通过只读方式取 `resources/guidelines_db/chroma.sqlite3` 的同指纹文本。原运行时代码、源码快照、配置与索引不写，模型权重不加载。
- 只写 `/home/hedongze/CHIMERA-agent/output/c04_1_isolated_mapping_20261122/`。复制 overlay，按字节身份和原文引用为 Q02 的唯一合格有分级正文增加一条来源映射。其余位置、顺序、召回、重排、来源裁定、适用性字段、消费者与请求序列化参数冻结。Q03/Q04 保留两处 `NO_GRADED_RECOMMENDATION_IN_SOURCE`。正文与 QA 共同命中风险另做合成探针并报告，不增大作用域。

## 对照、验收和停止

用六条原查询的 48 个冻结有序位置，对照原 C02 overlay 与只新增一条映射的副本。共 12 次离线软件请求，沿既有证据包和消费者捕获实际序列化载荷；捕获仅限进程内替身或本机环回，禁止发送到真实模型或外部地址。先校验旧臂 0 条参考与历史回执一致。

独立验收要求 Q02 的请求恰多一条合格正文参考，原文/出处/评级/条件/例外均可回查；缺证条件仍 UNKNOWN，自动行动保持禁用。其他 5 条查询不增加参考，Q03/Q04 缺证原因能追溯，目录或摘要未升格，48 位置原次序、版本和指纹不动。记录同一条款在 QA 与正文同时出现时是否重复计入；确证重复时保留结果并 HOLD 进入生产的任何建议。输出仅证明软件送达，不宣称模型采纳。

原资源身份漂移、原文身份不一致、未经认证的条件被写成满足、漏送、误升格、预算越界或任何模型外发即停并保全证据。完成一次冻结配对即停。后续 **C04-2** 只在发生可证池内排序或返回窗丢失时审固定池重排。**C04-3** 只在已送达证据被模型误判支持性或适用性时审轻量 NLI。两项不从 C04-1 自动启动。

单进程最多 4 CPU 线程、4 GiB、5 分钟墙钟；0 检索重跑、0 生成、0 GPU、0 临床取证。交 `report.md`、`handoff.json`、`input_manifest.json`、隔离 `overlay_candidate.json` 与最小差分、`consumer_diff.jsonl`、`wire_readback.json`、`resources.json` 与复跑说明。记录有效/失败的请求和运行成本。[分线回报规则](../LINE_TASK_RULES.md)
