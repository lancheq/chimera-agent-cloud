# A-F06-RECHECK · 预算停止接线后的真实 F06 单例复验

**宿主准入阻断，获批单例未启动。** 北京时间 2026-11-19 当前会话在创建 AF_INET 套接字时收到 EPERM，回环连接和模型 HTTP 预检均未发生。ss 的 netlink 查询也收到权限错误，表头无法证明登记端口空闲。nvidia-smi 返回 9，无法访问驱动，当前会话未见 /dev/nvidia0 或 /dev/nvidiactl。宿主是否已有可复用实例、是否有空闲 RTX 3090 均无法认证。 [宿主探针](../output/a_f06_budget_recheck_20261119/host_preflight.json)

## 已核对

- 当前 72 个运行源码指纹与原 F06 身份加规划接受的两处预算接线变更吻合。核对了根入口及 Guard、InformationAccess、控制器的实际导入路径。冻结 F06 的三个输入文件与已批准哈希吻合。旧受控 T3 配置经根入口重新加载，有效值与上次批准配置一致，运行标志以及冻结知识和 G1T 依赖版本一致。
- 复核了 llama-server、35B GGUF 的完整 SHA-256，以及登记过的服务源码、启动参数与 GGUF 模板历史摘要。活实例的 PID、模板、slot 和显存仍须在可访问宿主实核。
- 旧 F06 失败、A-G2 宿主成功证据、T3 输入修复和 A-BUDGET-CLOSE 合成对照按原清单复核。未修改生产源码、配置、冻结输入和既有工件。预算修复已通过历史 201 项零生成回归，本次仅回读其验收证据。 [离线身份](../output/a_f06_budget_recheck_20261119/offline_identity.json) · [资产指纹](../output/a_f06_budget_recheck_20261119/assets.sha256) · [合成规划验收](ROUND2_A_BUDGET_CLOSE_PLANNING_REVIEW_20261119.md)

## 实验状态

| 项目 | 本轮状态 |
|---|---|
| 服务启动、复用和单例尝试 | 各 0 |
| 非生成模型预检、运行期原生查询和真实模型请求 | 各 0 |
| 工具申请、受理、信息单位 | 各 0 |
| 输入、输出、预留 token 与 GPU 墙时 | 各 0 |
| 真实请求字段、结算与停止回执 | 未到达 |
| 诊断、填表、双 Socket 与随访事实校对 | 未到达 |
| 本轮后台任务 | 无 |

没有启动或停止现有服务，也未产生本轮私有病例或模型 trace。单例授权未耗用。最小解除条件是同一获批主会话的运行环境可访问本机可信回环和 GPU，再按原卡核对已登记的进程、模板和精确计数，执行原冻结 F06 一例。G2-CASE-PILOT 仍等待完整真实 F06 核验。 [字段核验状态](../output/a_f06_budget_recheck_20261119/request_field_audit.json) · [停止回执状态](../output/a_f06_budget_recheck_20261119/closure_receipt.json) · [双 Socket 状态](../output/a_f06_budget_recheck_20261119/socket_readback.json) · [交接与指纹](../output/a_f06_budget_recheck_20261119/handoff.json)
