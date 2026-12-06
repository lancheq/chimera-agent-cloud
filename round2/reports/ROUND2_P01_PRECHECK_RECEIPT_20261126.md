# P01 前置核查回执与规划裁定

2026-11-26，北京时间。预检镜像身份和 GGUF 指纹通过本阶段核查。正式入口维持 HOLD。同镜像 GPU 运行受宿主运行时阻断，三任务离线冒烟尚未执行。

## 本轮证据和更正

| 项目 | 结论 | 核查范围 |
| --- | --- | --- |
| 预检镜像身份 | PASS | Mac 执行回报以 `p01-prod-candidate-v1:staging-20261120` 定位 Colima 对象。config digest 为 `sha256:2e791f690d5410dba723abda4118331b7a6b0c80a09ffae5a1ea6212ca8a0f3c`。镜像内 49/49 个源码指纹匹配候选锁，镜像内 llama-server 与服务器产物相同。规划对照 11-20 回执并独立重算服务器 ELF 的 216,436,864 B 和 SHA-256 `90eae07a64a015f252637aa1ec99dcb077ac03c6280bfe3058a5db3408764799`，未直连 Colima。 |
| 旧 manifest digest | UNVERIFIED | `sha256:ee6629be6a10fb7517881b48c47e343a71371c2edaf624738feff72da0585921` 保留为 11-20 记录值，本轮未找到可复核 manifest 或构建元数据。config ID 与 manifest digest 分开登记。下一正式产物须保存 manifest 或构建元数据，并为实际搬运归档另记 SHA-256 和字节数。 |
| 构建文件及依赖 | 主机回报已对齐 | Mac 回报有效文件为 `context/Dockerfile`，与 `Dockerfile.plain` 同一内容，摘要前缀 `26dc15ba`。`requirements.lock` 摘要前缀 `1b8e715a`，118 包，wheelhouse 约 194 MB。锁只留在构建主机，正式构建将锁纳入镜像并随构建元数据固化。Mac 首次挂载 /tmp 出现错误 MISSING，改由 stdin 输入清单后对齐。 |
| GGUF 身份 | PASS | 执行端本轮重算 22,134,528,992 B，SHA-256 `ac0e2c1189e055faa36eff361580e79c5bd6f8e76bffb4ce547f167d53e31a61`，约 2m20s，与配对清单和宿主探针一致。规划核对清单和回报，本轮未再完整读取 GGUF。 |
| 正式入口 | HOLD | 入口仍为 `offline_preflight.py`。冻结 staging 的可信 profile 注册表为空，合成注入分支仍仅为合成。先取得目标 phase 的 exec/invoke 约束，再实现实际采用的入口、M0 受信 profile 和模型生命周期。若确认采用 invoke，才按目标要求落实 HTTP 端点及镜像标签。staging 的嵌入服务启动是资源生命周期核查项，不能据此推定主 GGUF 每个请求重载。 |
| GPU 宿主 | BLOCKED | 规划在当前服务器复核四个容器运行时均无可用命令（Docker、Podman、Apptainer、Singularity）。超算的 SSH 接入和 GPU 作业所需的容器运行时、挂载及配额尚无执行凭证。无 GPU 接口冒烟可单列，无法取得同镜像 GPU 验收所需证据。 |

规划用服务器 `cuobjdump` 独立核查同指纹 ELF。cubin 与 PTX 列表各有 143 项 `sm_86`，未列其他架构。当前二进制排除 T4（`sm_75`），以 A10G 为候选并另核目标 phase 的实际可用性。3090 可作同计算能力的先验代理，最终驱动、挂载、可用显存与内存峰值仍需目标环境回执。GGUF 文件字节数无法直接换算运行显存余量。

## 接续顺序

1. 优先请获准的超算使用者用现有登录方式确认 GPU 作业可用的运行时、镜像导入及挂载、驱动、节点 RAM 和磁盘。确认可运行后再按站点流程配 SSH 公钥。否则请实验室 3090 主机管理员提供获准的 GPU 容器运行时。SSH 公钥只解决登录。
2. 并行取得目标 phase 的入口和资源合同。继续用受保护 M0，先针对确定的接口做无 GPU 的零生成校验，核对三任务输入输出契约、模型挂载、错误退出和受信配置。正式镜像重建后封存它与 GGUF 的配对，再安排授权范围内的三任务离线验收。
3. Reflection 衔接独立保留。使用既有契约补确定性候选构造、独立绑定审核与 S12 仲裁，零生成回归通过后才评估原 G0 实机门。P01 的 M0 验收不搭载该未验机制。
4. Colima 在确认无并行构建或校验后可正常停止。保留同一 profile 和镜像对象，后续按需启动。规划未变更任何 Mac 或服务器服务状态。

参考：[11-20 打包验收](ROUND2_P01_PACKAGE_PLANNING_REVIEW_20261120.md) · [构建回执](../output/p01_image_build_20261120/handoff.json) · [配对清单](../output/p01_offline_staging_20261119/pairing_manifest.json) · [阶段合同回执](../output/p01_package_acceptance_20261120/official_phase_receipt.md) · [Reflection G0 限定范围](../discussion/tasks/20261125_T_REF_G0_TASK_CARD.md) · [NVIDIA 架构兼容性](https://docs.nvidia.com/cuda/ampere-compatibility-guide/) · [CUDA 计算能力](https://developer.nvidia.com/cuda/gpus) · [Docker 构建元数据](https://docs.docker.com/reference/cli/docker/buildx/build/)。

本轮仅收件、核对既有物料、静态检查 ELF 和落盘本回执。真实生成、GPU 推理、平台提交均为 0。原回执保留，公开同步沿既有范围暂停记录。
