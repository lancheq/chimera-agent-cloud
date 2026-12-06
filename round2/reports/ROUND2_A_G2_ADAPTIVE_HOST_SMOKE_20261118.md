# A-G2 · Adaptive 正式入口、三任务宿主冒烟与上传准备

任务卡 `discussion/tasks/20261118_A_ADAPTIVE_HOST_SMOKE_AND_UPLOAD_READINESS.md`。使用含未提交修改的本地工作树，HEAD `7301642d0eedda2f143ba44b93d42f948249d813`。授权范围是无患者工程验证。源文件改前副本、改前后 SHA-256、暂存区核对和专属差异见[交接](../output/a_g2_adaptive_host_smoke_20261118/handoff.json)和[本轮差异](../output/a_g2_adaptive_host_smoke_20261118/code.diff)。

## 阶段一 · 正式入口与零生成验收通过

根 `inference.py` 读取并物化官方 Socket 形状。仅受信 Adaptive 工程 profile 可选 `adaptive_v2_smoke`。进入 `run.py` 病例级权限绑定后，复用 `shared_plan.py` 的 `load_or_generate_plan`、`acquire`、结构化 `PolicyPlan`、诊断和共用表单。旧 S4 研究入口与宿主共用单例核心。未调用双臂 runner。控制轨迹绑定初始计划及首次观察，并记录旧剩余计划、替换结果及空清单 `policy_stop`。模型请求沿 G1T SDK 有效载荷和最终 HTTP 校验；S4 的旧预序列化计数器仅作接口占位，预算由 G1T 一处执行。

正式生产白名单保持为空，默认 YAML 及冻结研究快照未修改。阶段一通过 code 注入合成 profile、真实 stdio MCP 和 SDK MockTransport 验收，合成 profile 原样拒绝真实模型加载。宿主审批另绑既有 35B 的二进制、权重、模板、监听进程、端点、配置、输入和审计。每例只允许三个经过逐文件 SHA 校验的无患者 fixture 文件，期望文件未放入输入目录。旧 predictor、few-shot、影像、Reflection、atomic 和校准/决策覆写不在当前工程范围，保留标准字段和披露投影。失败时由严格填表及正式入口断开默认诊断和双文件发布。

| 冻结样例 | SDK MockTransport | 新信息单位 | 控制与输出 |
|---|---:|---:|---|
| F01 / T1 | 5 | 2 | 替换第二项行动，空清单停止，正式 decision + reasoning |
| F05 / T2 | 5 | 2 | 同样触发，核对 primary 与 reasoning |
| F06 / T3 | 5 | 2 | 仅 T3 允许工具，拒用实验室与 PSA 趋势；event/months 与理由字符串 |

阶段一共 **124 项通过**，用时 4 分 41 秒，主测试进程峰值 RSS 511,120 KiB。负例覆盖 profile/目的错配、输入内容或目录混入未授权文件、非白名单工具、全请求预算拒绝和填表必需字段缺失。三任务确定性合成响应复核了六个 Socket 指纹。开发期先遇到知识依赖版本不符，切换到现有冻结 S4 解释器后同时满足冻结知识包和 G1T SDK；还修正了测试默认预算、理由长度与回执索引。保留开发记录，不把这些失败计入最终回归。测试有既有 Pydantic 枚举序列化告警，双 Socket 已逐一回读。 [Gate 1 原始索引](../output/a_g2_adaptive_host_smoke_20261118/gate1.json) · [测试日志](../output/a_g2_adaptive_host_smoke_20261118/gate1.log) · [环境版本](../output/a_g2_adaptive_host_smoke_20261118/local_dependencies.txt)

## 阶段二 · 活实例和精确计数

一次宿主启动，使用此前已登记的二进制及 GGUF，两者完整 SHA-256 通过，按冻结上下文 16384、Jinja、8 CPU 线程及单 slot 在空闲 RTX 3090 启动。监听 `127.0.0.1:8765`，核对 PID、可执行文件、argv、模型和模板。宿主 CPU 发现脚本曾被 `OMP_NUM_THREADS=1` 影响，误报可用 CPU 1；改用 CPU 亲和性读到 40。误判没有启动服务。此次正式尝试沿用相同模型、上下文和模板，另一 GPU 由原进程使用。

8 次无患者非生成调用包括 1 次 `/props`、5 次原生 input-count、1 次 `/apply-template`、1 次 `/tokenize`。对 G1T 捕获的 SDK 最终 JSON，普通形状 26 token、完整工具回执 332、初始严格 schema 26、填表前缀 29、关闭思考的策略严格 schema 28。填表渲染保留 `{`，用与原生路径一致的 `add_special=true, parse_special=true` 再分词也是 29。结构化支持的证据包含活体原生解析、指纹一致的本地 schema-to-grammar 路径，以及真实 case 中经解析的结构响应。服务没有公开单独的 grammar 采样状态端点，wrapper `strict` 也没有与 schema 分开的服务开关。 [宿主进程与计数原始回执](../output/a_g2_adaptive_host_smoke_20261118/host_run.json)

### 三任务真实宿主结果

三例均为固定无患者输入。每次通过双 Socket、控制器、模型及权限合同后才扩到下一例。通过结果属于工程连通性和机制触发。

| 任务 | 观察后的实际动作 | 真实发送 | 信息单位 / 工具受理 | 后端输入 / 输出 token | 保留 token | 墙时 |
|---|---|---:|---:|---:|---:|---:|
| T1 / F01 | 获取 MRI 后将原余下三项清空并 STOP。未触发带后续行动的替换，C02 必需来源和消费未验 | 4 | 1 / 1 | 7,053 / 3,156 | 17,293 | 64.9 秒 |
| T2 / F05 | MRI 后把 PSA 趋势提到病理前，其后用指南检索替换剩余项并 STOP。触发一次冻结 RAG | 6 | 2 / 3 | 19,966 / 4,624 | 32,254 | 163.0 秒 |
| T3 / F06 | 手术病理后收窄为仅获取旧记录，再 STOP。无本任务实验室或 PSA 趋势调用，保留无认证时间来源的 B 跳过 | 5 | 2 / 2 | 9,870 / 3,534 | 21,134 | 72.1 秒 |
| 合计 | 6 个正式 Socket 已指纹回读 | **15** | **5 / 6** | **36,889 / 11,314** | **70,681** | 约 5 分钟的病例墙时 |

15 次发送均为真实 35B，15 次正式输入计数与后端 usage 逐次一致。审计逐项绑定 G1T SDK 有效 JSON、实际 HTTP、预留和计数回执。无请求拒绝、越权、未结算工具请求、填表占位或落盘失败。T2 的 1 次冻结指南检索计入工具受理，信息花费为 0；未形成 C02 正式资格。T3 的模型读到的是固定合成 upfront 与本任务新获信息。没有正确率或临床费用评估。 [六个输出和账本指纹](../output/a_g2_adaptive_host_smoke_20261118/host_summary.json)

宿主阶段自 2026-11-18 22:45:32 至 22:51:46（北京时间），含权重指纹、实例启动、预检、三例与停服，约 6 分 13 秒。GPU 0 峰值采样 21,696 MiB，GPU 1 仍为已有进程。模型服务峰值 RSS 21,835,840 KiB，退出前 RSS 5,481,144 KiB。仅停止本卡自启 PID 85298，退出码 0。2026-11-19 复核登记端口均空，本轮没有待运行后台任务。

## 阶段三 · 上传准备完成，提交仍阻断

三个工程 profile、相关源码与环境指纹已登记。候选仍限本地合成工程输入。上传前先审查 D01–D07 的生产授权、C02 与 B 范围和最终字段权威。宿主无现有容器 builder，平台目标 phase 的进程式／invoke、GPU 规格和时限未知，实际镜像依赖／启动／非 root／离线检查待授权。按 A-SMOKE 区分官网 Try-out 与正式 phase validation；若操作占首次正式 validation，B 正式验收须在前。此轮已交审查材料，未创建镜像、登录、上传或发起平台作业。 [逐任务候选](../output/a_g2_adaptive_host_smoke_20261118/candidate_profiles.json) · [上传准备清单](../output/a_g2_adaptive_host_smoke_20261118/upload_readiness.md)
