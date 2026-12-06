# P01-SDK-LOCK-ALIGNMENT · 对齐请求计量 SDK 与镜像回归

[公开版省略逐例记录；汇总与机制结论保留。]

## 已交付与版本裁定

`p01-mcp1-rebuild-20261127-1122` 已交付。回报确认 MCP 1.30.0 重锁、五项入口导入、六项合成契约和 49/49 源码通过。两项正式入口合成回归在版本守卫终止。保留 `p01-prod-candidate-v1:mcp1-20261127` 及其独立锁和日志，接续按回执中的完整指纹选择该物料。原 `staging-20261120` 继续保留。此轮不再修 MCP。

对齐 `openai==2.48.0`、`langchain-openai==1.4.1`、`langchain-core==1.5.1`、`pydantic==2.13.4`，保留 `httpx==0.28.1`、`mcp==1.30.0`、`langchain-mcp-adapters==0.2.2`、`httpx-sse==0.4.3`。这四个版本及 httpx 已用于 G1T 请求字节和计量验证。11-19 宿主资产回执同时记录适配器 0.2.2 和 Core 1.5.1。上游适配器声明的 Core 版本范围包含 1.5.1，LangChain OpenAI 1.4.1 的 Core 和 OpenAI 要求也允许上述配对。新镜像的完整依赖闭包仍须以目标环境解析和实测为准。

依据：[G1T 版本与请求契约](../../reports/ROUND2_P01_G1T_SDK_REQUEST_BOUNDARY_20261118.md) · [冻结版本守卫](../../output/p01_offline_staging_20261119/context/src/chimera_agent_baseline/models/request_meter.py#L16) · [宿主资产回执](../../output/p01_offline_staging_20261119/host_asset_receipt.json) · [适配器 0.2.2 依赖](https://raw.githubusercontent.com/langchain-ai/langchain-mcp-adapters/langchain-mcp-adapters==0.2.2/pyproject.toml) · [LangChain OpenAI 1.4.1 依赖](https://raw.githubusercontent.com/langchain-ai/langchain/langchain-openai==1.4.1/libs/partners/openai/pyproject.toml) · [MCP 1.30.0 依赖](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/pyproject.toml)。[上一轮卡](20261127_P01_MCP_V1_LOCK_AND_REBUILD.md)只供查阅。

## 卡内连续执行

1. 用 `linux/amd64`、CPython 3.11 的目标环境对当前依赖锁预解析。目标四项以精确版本写入实际构建解析输入。其他包保持原锁，唯一例外是解析器证明必须一起更换的传递依赖，例如与 Pydantic 精确绑定的 `pydantic-core`。逐项记录旧值、新值、依据、wheel 平台、来源及 SHA-256。闭包无解时保留冲突链；不放宽版本守卫、不热装旧镜像。
2. 从冻结 staging 构建独立新标签，保持 base、49 份运行源码、M0、模型和资源。限定改动为新构建目录内的约束/依赖锁、必要 wheelhouse 与镜像内的构建验收。将实用锁副本存入新镜像。复制源码后用正式解释器验证入口导入和 SDK 五项版本。保留旧镜像及源码快照。
3. 在无网络、无外部模型环境里复测入口导入、六项合成契约与 P01 的 `[1-good]`、`[1-wire_budget]`。正例须经真实 stdio 子进程、权限账本和 MockTransport 形成合成双输出。拒绝用例应明确达到预算守卫，预期被拒请求未提交，记录此前合法发送。再运行 G1T 的冻结 SDK 计量专项，覆盖同步/异步、结构请求、计量有效 JSON 与 MockTransport 字节关联、禁止隐式重试及预算预拒。以版本与临床守卫真实生效为准，测试只挂获准合成夹具和测试工具。复用 [冻结入口回归](../../output/p01_offline_staging_20261119/verification/tests/test_adaptive_host_smoke.py)、[G1T 计量专项](../../tests/test_p01_g1t_sdk_request_boundary.py)及其[固定夹具](../../tests/fixtures/p01_g1t_sdk_shapes.json)。
4. 新建配对回执，独立登记依赖锁 SHA-256、config ID、`linux/amd64` 平台 manifest digest、外层 index digest 和 attestation 项，无法回读标 UNVERIFIED。原旧单清单和 mcp1 镜像回执互不替代。后续实际获准搬运时，若 Docker API 支持则选择 `docker image save --platform=linux/amd64`，并实际回读归档对象、配置与内容。搬运归档大小及 SHA-256 在实际导出时另记。本卡不安排归档导出或平台操作。 [Docker 单平台导出](https://docs.docker.com/reference/cli/docker/image/save/)

## 预算、验收和交付

用户手动启动后，可在 Mac 获取目标四项所需 wheel 和证明必要的传递依赖，总新增下载不超过 30 MB。复用本地 base，构建与试运行无网络。最多两次构建、三次测试启动，含有限修复及复验。4 CPU、8 GiB，累计构建与测试墙钟上限 45 分钟。0 GPU、0 GGUF、0 患者或 GT、0 真实模型调用。保留失败日志。若必须改 SDK 守卫或业务源码，另立并重新验证序列化合同，当前卡停在该门。

在 Mac 私有目录 `/Users/lancheq/Desktop/项目汇总/CHIMERA-agent-P01-20261127/sdk-lock-alignment/` 一次交付报告、机器回执、解析和锁差分、构建日志、实际入口和 SDK/stdio 回归、49 项 SHA 与新配对回执。只有目标五项、49/49、六项合成契约、stdio 正反例及 G1T 计量回归均有证据，才验收本阶段。正式 phase adapter、同镜像 GPU 与平台仍按原门槛。
