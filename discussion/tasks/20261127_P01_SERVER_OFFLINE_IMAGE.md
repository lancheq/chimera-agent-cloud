# P01-SERVER-OFFLINE-IMAGE · 服务器离线物料与原生容器验收

[公开版省略逐例记录；汇总与机制结论保留。]

## 原证据与有效范围

- [服务器目标知识栈交付](../../output/p01_server_target_kb_20261127/handoff.json)已独立验收为 `SERVER_CANDIDATE_STACK`。原及新资源各 48 项、交付清单与报告、资源绑定、向量矩阵摘要及全量写入回执相符。清单 `d172077f…`、报告 `23a971d8…`、绑定 `e89f82f8…`。原生闭包六项抽查通过，3317 向量重建 1615.2 秒。从本卡开始直接复用此配对，不重复重编码。
- 两工作流最终日志都绑定交付清单。各出现 1 次实际召回和 1 次缓存返回，8 个有来源的命中，指南工具新增病例信息单位 0。独立复查为解码后的缓存载荷相等。两条 trace 的外层消息文本有差异，无原始传输字节相等证据。原生宿主零生成知识路径通过。
- 交付 `requirements.lock` 是 151 个版本 pin，`wheel_hashes.txt` 仅覆盖 14 个 wheel，仍需形成可离线安装的完整产物。主机未发现 OCI/容器运行时及账号可用 socket。原生镜像标 `NOT_RUN`，CPU 容器回归无需 NVIDIA Container Toolkit；CDI 留在 GPU 阶段。Mac、旧镜像和旧报告不作构建来源。

## 卡内连续执行

1. **服务器可执行。** 核对候选 151 个发行包、原始 wheel 及服务器缓存，补齐同版本的 CPython 3.11 / linux amd64 实际 wheelhouse 与完整 SHA-256 锁。只向授权的服务器独立目录写入；离线解析后 `pip check`，锁定运行依赖与测试工具并避免测试工具改变运行包。对仅有 sdist 的包先以官方归档校验和验证来源，再在独立受控构建环境制作确切版本 wheel，记录源、构建工具版本、来源及新哈希。缺少材料或需要改已验发行版本时记录精确缺口并停在该分支。复用已验冻结的 49 项运行源码、[现有 staging Dockerfile](../../output/p01_offline_staging_20261119/context/Dockerfile)和服务器 AVX2 `llama-server`（回读完整摘要 `90eae07a64a015f252637aa1ec99dcb077ac03c6280bfe3058a5db3408764799`），核 native 依赖文件、目录挂载表、知识配对及可复原输入清单。基底的正式来源和 linux/amd64 manifest、config 分列登记；[旧基底回执](../../reports/ROUND2_P01_IMAGE_BUILD_20261120.md)仅作查阅。新包选定后完整记录来源和落地摘要，不将旧望值当实际本地镜像。
2. **服务器可执行。** 用完整锁及原有候选清单在隔离宿主工作区先闭合 [冻结 stdio 入口](../../output/p01_offline_staging_20261119/verification/tests/test_adaptive_host_smoke.py) `[1-good]`、`[1-wire_budget]` 与 [G1T](../../tests/test_p01_g1t_sdk_request_boundary.py)。允许修改合成 fixture 封装、绝对路径和 profile 绑定，保留真实 MCP stdio 与 MockTransport、SDK 版本及 49 源码。核双输出及预算被拒请求未送达。增加清单身份错误和资源篡改负例，断言守卫拒绝且无检索。既有宿主指南召回已通过，除非配置或包闭包漂移不重复跑。宿主结果标 `HOST_STDIO`，与镜像状态分开。宿主发现不相干缺件时完成其余合法物料验收，不升级生产配置或覆盖现有快照。
3. **原生容器两道门通过后才进入。** 只用站点已交付、项目账号实证可用且支持本卡动作的原生容器构建、运行环境。开工前记录实际运行时和版本、非特权身份、amd64 CPU 执行、只读挂载及无网能力。系统安装由管理员承担，本卡禁止 sudo 或改变主机安全设置。先验证获准基底来源并完成本地导入和身份回读，再用服务器材料离线构建新标签。部署知识清单副本时按实际容器路径重新绑定 corpus、encoder、reranker 和几何报告，分列父/子 manifest SHA-256 与预期不变的资源绑定。encoder、reranker 使用既有授权资源的只读挂载，GGUF 不挂载。保持业务源码和守卫。验证镜像内 `pip check`、包锁与 49 项哈希、实际入口导入、G1T、六样本几何、stdio 正反例及真实指南召回和缓存，确认命中携带新清单身份。用合成夹具验收，零生成。镜像项目保持 staging 范围，正式 Phase 入口绑定留给既定阶段。
4. **一次性交付。** 服务器私有目录 `output/p01_server_offline_image_20261127/`，交付 `report.md`、`handoff.json`、完整锁和物料摘要、构建上下文／挂载布局绑定、实际运行日志及两阶段判定。状态分 `OFFLINE_INPUTS`、`HOST_STDIO`、`TARGET_IMAGE_NATIVE`。环境缺失时将后一项标 `NOT_RUN` 并列具体阻断，不用宿主回执替代。生成镜像时登记 linux/amd64 manifest、config、外层索引及证明清单，并回读实际镜像身份。

## 总预算及边界

服务器一处、4 CPU / 8 GiB，180 分钟墙钟（含下载/构建/测试/修复），额外磁盘 45 GiB，最多新下载 12 GiB（官方 wheel、确需的基础镜像，缓存优先），最多 2 次镜像构建及 5 次启动，失败计入。先确定磁盘与构建余量再开始。无运行时可完成前两阶段，运行时和基底供给均具备后，在本卡剩余额度下由用户手动续接。零 Mac、零 GPU、零 GGUF、零患者/GT、零真实模型生成、零上传与平台。源数据和已冻结物料只读，Chroma 只在临时运行副本打开。改变依赖主要版本、运行时权限、写生产源码、动守卫或越限时，停止对应分支并交付证据。

## 2026-11-27 手动接续入口

已验收轮次 `p01-server-offline-20261127-2235`。151 个本地 wheel 全部独立重算并与锁、清单和离线安装日志对齐，合计 3,716,489,156 B；首次安装使用空 venv，宿主 stdio 使用服务器候选 venv，两者分列。49 项源码与 Dockerfile、AVX2 二进制摘要一致；宿主入口 2/2、G1T 47/47、清单身份和资源篡改两个拒绝及干净对照通过。保留宿主日志的 1 条 Pydantic 序列化警告，未观察到本批用例失败。[已验交付](../../output/p01_server_offline_image_20261127/handoff.json) · [宿主入口日志](../../output/p01_server_offline_image_20261127/logs/host_stdio_entry.log) · [ANTLR 源归档](https://pypi.org/project/antlr4-python3-runtime/4.9.3/#files)

规划会话通过自身已配置的代理，从 Docker Hub Registry API 回读该标签的 manifest 原始字节并重算摘要，再按 config 引用读取和重算 config。确认单平台，config 为 linux/amd64。旧构建报告列为 config 的 `28fb5491…` 现核实为远端平台 manifest。原报告保留供追溯。注册表元数据为规划侧已核，执行侧登记为 `REPORTED_BY_PLANNING`，服务器实际基础镜像仍未导入。记录如下。

| 字段 | 核验结果 |
| --- | --- |
| 标签 | `pytorch/pytorch:2.9.1-cuda12.6-cudnn9-runtime` |
| linux/amd64 manifest | `sha256:28fb54912f51b59d80f696da9e551ac1da601ce761195f5ff8dd59dccdcd1516` |
| config | `sha256:1437972217282063b9950633fb286d64f9c57fd06790bf8897011b2bec6a983a` |
| 容器层登记字节 | 3,908,563,000 B（约 3.64 GiB） |
| 外层 index | 返回单清单，无单独 index |
| 服务器镜像 | NOT_LOADED |

[PyTorch 基底标签](https://hub.docker.com/r/pytorch/pytorch/tags?name=2.9.1-cuda12.6-cudnn9-runtime)

**执行侧链路复核。** 执行回报中 Docker Hub 三个域名直连均超时。规划侧在同一主机分别复测，默认代理下 auth、registry 和 hub 收到 HTTP 404、401 和 403，禁用代理做直连探测时三者均超时。元数据可经规划链路回读，执行账号和待安装运行时的取件能力尚无证据。该探测未改变网络配置，也未下载镜像层。[执行侧网络补记](../../output/p01_server_offline_image_20261127/amendment.md)

**并行解除两项阻断。**

1. 由服务器维护方提供项目账号可用的原生 amd64 CPU 容器构建和运行通道。实测构建支持现有 Dockerfile 的 `wheelhouse` 和 `native_runtime` 命名上下文，核非特权运行和只读挂载。无需 NVIDIA Toolkit、CDI 或 GPU。
2. 由同一维护交接提供站点内网镜像源及项目账号可用的读取方式，或提供经过授权的离线归档。优先能按完整平台 manifest 摘要取件的镜像源。离线优先保留平台 manifest、config 和层摘要的 OCI 归档，记录来源、归档大小及前后 SHA-256。仅在用户单独授权后从可联网的非 Mac 主机向服务器传输。入库前核 linux/amd64、原平台 manifest 和 config 摘要及对应 blob。镜像源另有外层 index 时区分其摘要。若转换无法提供原 manifest 或层的可核映射，保留差异并停止配对，不能用相同标签或相同文件名代替核验。

**续接方式。** 运行时可用且基底在执行账号下实际导入、指纹核对后，由用户向原执行会话手动续派本卡，仅由第 3 步进入构建。直接复用本轮已验 wheelhouse、源码和知识配对。复验镜像内完整项目并交付第 4 步，不重跑已验宿主、物料和向量重建。接续前承接 100/180 分钟、3.46/12 GiB 下载、0/2 构建、0/5 启动的已用配额，新建接续证据目录。继续仅服务器、仅 CPU、零模型生成，预计越限即停。
