# B12-REGRESSION · 零生成正反例

[公开版省略逐例记录；汇总与机制结论保留。]

[规划验收](../../reports/B12_SEMANTIC_PLANNING_REVIEW_20261122.md)已通过。以 `/home/hedongze/CHIMERA-agent/output/b12_semantic_planning_review_20261122/accepted_candidate.json` 及其指向的执行回执作为冻结基线。B12 候选和全部正式源码只读，只写本卡报告及交付目录，新增合成测试可留该目录。三任务既有正式入口回归和隔离候选按各自范围记录，合成测量可用私有胶水绑定，正式接线仍待 AGENT 阶段。

1. 冻结[总计划的 R01–R16](../B12_EXECUTION_PLAN_20261122.md#零生成验收矩阵)与逐项 expected。复用旧合成夹具，确保前十四条全部保留。参数化覆盖所有语义分支和有效状态组合，错误或互斥组合由负例证明不会通过。
2. 校验 Source、Observation、Result 的不变量和每层 round-trip。覆盖缺值、无效数字、坏日期、重复/断裂/错绑回执、越权、迟到正文、出现默认值及解释失配。所有负例保留期望、实际、首个失配和日志指纹。
3. 用旧 frozen 基线及候选分别运行 B-MCP-SDK、InformationAccess、预算停止与三任务入口双 Socket 回归，显式核对候选默认关闭及回退。有既有测试就复用，如 `tests/test_b_mcp_sdk_compatibility.py`、`tests/test_information_access.py`、`tests/test_adaptive_budget_close.py` 与真实入口相关套件。额外入口覆盖只用合成输入和 SDK 替身。以实际覆盖记录补足未测项。
4. 给出可独立复跑的 `--check` 或等价命令。核对冻结原件、配置和旧 trace 前后均无变。格式、确定性状态和原始解释各自验收。全数通过且负例中无误升级/补值方可申请 PASS。部分通过记录 PARTIAL，阻断继续。任何未覆盖或 schema 不可表达须写入 HOLD 回执。

交付 `/home/hedongze/CHIMERA-agent/reports/B12_REGRESSION_MATRIX.md` 与 `/home/hedongze/CHIMERA-agent/output/b12_regression_20261122/` 中测试源码或路径、`expected_actual.jsonl`、`baseline_delta.json`、`handoff.json`。范围只含回归与审定的测试路径。单 CPU 进程，0 真实模型生成、GPU 与临床工具。遇失败保留，不改被测机制或条件以获得通过，依规划裁定；本卡不自动触发 LIVE。


回传到本卡登记的《研究规划》 `01a1e862-66be-7991-b3bf-cc6fcb387119`。提交任务 ID、状态、绝对报告/回执路径及复跑命令。规划跟踪时由该轮直接收取；规划空闲且尚未收取时用项目派发通道向它发送一次结果卡。
