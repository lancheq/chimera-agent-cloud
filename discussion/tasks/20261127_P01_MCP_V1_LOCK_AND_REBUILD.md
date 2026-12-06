# P01-MCP-V1-REBUILD · MCP 依赖重锁与镜像回归

[公开版省略逐例记录；汇总与机制结论保留。]

## 判定与固定项

原 Colima 验收运行 `p01-zerogen-20261127-1105` 已结束，回报 49/49 源码一致、六项知识依赖元数据齐全、`pip check` 退出 0、六项合成测试 5/6。第一次启动漏 `/opt/app` 路径，第二次到达实际入口并在导入适配器时失败。两次日志保留。原镜像在入口层 BLOCKED，旧 manifest digest 继续 UNVERIFIED。

规划独立核到项目 `pyproject.toml` 已限定 `mcp>=1.27,<2`，前次 staging 宿主为 `mcp==1.28.1` 与 `langchain-mcp-adapters==0.2.2`。实际镜像锁进了 2.3.0，需在实际构建的解析入口显式应用约束。按 1.x 修复，保留适配器 0.2.2。首测 **`mcp==1.30.0`**。该版保留 `RequestContext`，同时包含维护线已公布的修复，故 1.28.1 只作历史兼容参照。1.30.0 在此镜像的完整兼容性仍以实测为准。

- 官方候选 wheel `mcp-1.30.0-py3-none-any.whl`，SHA-256 `666edb5009503e1047c9d60346a756f94b261f05cc2625f23d41c728ffc484d0`。在获准 Mac 环境核官方来源及实际文件指纹。
- 参考：[MCP 官方 wheel 与发布历史](https://pypi.org/project/mcp/1.30.0/#files) · [v1.30.0 RequestContext 源码](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/shared/context.py) · [上游导入问题记录](https://github.com/langchain-ai/langchain-mcp-adapters/issues/578) · [MCP 维护线修复公告](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-rwrf-2pqf-9j8j) · [宿主资产回执](../../output/p01_offline_staging_20261119/host_asset_receipt.json)。
- 复用原镜像和原锁作为回归输入。基座、49 份运行源码（含冻结 `graph.py`）、M0、模型与现有资源指纹固定。新构建使用独立上下文和标签，原 Colima 对象、原构建目录和工作区原样保全。查阅材料为[原零生成卡](20261127_P01_COLIMA_ZERO_GEN_ACCEPTANCE.md)及[原构建报告](../../reports/ROUND2_P01_IMAGE_BUILD_20261120.md)。

## 一次交付的执行范围

1. 先复核原镜像的失败导入日志、原镜像与旧锁指纹、构建所用的实际解析输入。对正式构建路径明确 1.x 上界，产物锁精确到经验证的版本和 wheel 哈希。保持其他包版本及哈希，只有解析器能说明是更换 MCP 所必需的传递依赖才可调整。差分逐项列因。用离线 wheel 验证输入锁，禁止在旧镜像上热装、改写适配器或新增 shim。
2. 从原基础镜像和冻结 staging 创建单独候选，只改必要的依赖锁、wheelhouse 与构建期入口检查。构建网络关闭。完成文件复制后，使用镜像内正式解释器核验 `MultiServerMCPClient`、项目 `FastMCP` 服务入口、`chimera_agent_baseline.run` 及 `inference` 的实际导入，回报绝对模块路径。元数据、`pip check` 和真实导入分别验收。
3. 对新镜像重跑原六项合成契约，保留同一测试、合法解释器和无宿主覆盖。另复用冻结 P01 的一个正例与一个拒绝用例（优先 `test_formal_adaptive_entry[1-good]` 和 `[1-wire_budget]`），用实际 stdout/stdin 工具子进程、合成输入及 MockTransport 回读权限、返回、写出或停止。复核测试进入镜像内 runtime，保全必要的合成夹具、锁定测试文件和配置来源。不得挂载宿主源码、患者、GT、GGUF 或 GPU。
4. 核对 49/49 源码及镜像配置身份，记录新建镜像的 config ID、依赖锁 SHA-256、构建输入指纹和构建工具能核验的 manifest 来源。保留原镜像及旧回执。正式 phase adapter 和同镜像 GPU 验收各按原门槛，旧镜像证据不自动继承给新配对。

## 预算、停止与交付

获准后仅在 Mac 构建环境获取一个 MCP wheel 和解析器明确要求的必要传递依赖，总新增下载不超过 20 MB，复用本地 base。只允许两次构建、两次测试启动，含失败和有限复验。最多 4 CPU、8 GiB，累计构建和测试上限 45 分钟。0 GPU、0 GGUF、0 病例、0 模型生成、0 平台操作或公开上传。普通路径、计账或构建工具错误可自行修复。新增实现迁移、提高预算、运行中接入外部资源或版本超出 1.x 需暂停相应路径。

交付 Mac 私有目录 `/Users/lancheq/Desktop/项目汇总/CHIMERA-agent-P01-20261127/mcp-v1-rebuild/`。集中交 `handoff.json`、`report.md`、最小依赖差分、带哈希的 `requirements.lock`、构建与测试日志和新镜像配对回执。只有新镜像的入口导入、六项合成检查、stdio 正反例和 49 份源码身份均有证据，才结束本轮工程验收。候选不通过时保留失败镜像与停因，避免覆盖既有产物。
