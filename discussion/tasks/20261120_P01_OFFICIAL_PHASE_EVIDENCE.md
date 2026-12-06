# P01 官网证据核对

[公开版省略逐例记录；汇总与机制结论保留。]

## 浏览方式

先用独立无头浏览器查公开页面，再核对目标 phase 与用户队伍的 Algorithm 页。常规读取全程无头，避免占用用户正在使用的桌面及浏览器。仅因登录、验证码或二次验证受阻时，在对应的真实官方页面停止并将阻断交回派发方。回执给出官方页面地址、时间、需验证的环节和恢复读取所需条件，由派发方接手协调用户自行验证。用户确认后使用同一获准会话恢复无头读取。若运行端无法安全复用登录态，记录阻断和所需的最小脱敏页面证据。登录凭据、令牌、Cookie、浏览器配置和患者资料不得进入交接。[CHIMERA-agent 官网](https://chimera-agent.grand-challenge.org/) · [Grand Challenge 运行环境](https://grand-challenge.org/documentation/runtime-environment/)

## 必查字段

| 栏目 | 验收所需证据 |
|---|---|
| 目标 phase | 官方 URL、slug 或 ID、页面标题、开放状态、开始及截止时间和时区；明确属二轮及 validation/test/Try-out 哪一种。 |
| 实际运行合同 | 允许的 `exec`／`invoke`／`batch` 模式、接口与 Socket/JSON schema 版本、冷启动和执行时限及计时口径、每次调用或批次资源上限。 |
| GPU 与内存 | 实际可选 GPU、显存、主机内存、CPU、scratch、驱动/CUDA 或实例类型。特别核对 A10G + 32 GiB 是否是目标 phase 与团队账号可选组合。 |
| 镜像与模型 | Algorithm 页分开的 Container/Model 槽、当前可选配对状态、模型挂载路径、模型与容器各自大小限制及单位、归档格式和目标体系结构。核清容器的限制按压缩上传文件、OCI 层合计或其他统计口径。仅记录已有版本回执，缺证留 UNKNOWN。 |
| 额度和权限 | 目标 phase 实际可见的 validation/test 限额与剩余次数、Try-out 是否独立计量及可见积分或限制、当前团队账号角色所允许的动作。 |

每项附核对时间、官方链接、页面定位和最小脱敏摘录或截图，标注来自通用文档、目标 phase 或当前账号。通用文档支持的平台选项无法认证本 phase 已启用。只读浏览，不上传、不建 job、不改 active 版本或设置、不点击会启动 Try-out 或正式提交的控件。遇权限、未公布或页面分歧时保留 UNKNOWN 和具体最小缺项。

## 现有 Colima 镜像证据

若执行端已有获准的 Mac 构建目录和 Colima 访问能力，针对 `p01-prod-candidate-v1:staging-20261120` 保存 `docker --context colima image inspect` 原始 JSON、实际构建使用的最终 `Dockerfile` 和 `requirements.lock`。交付保存到 `/home/hedongze/CHIMERA-agent/output/p01_package_acceptance_20261120/colima_evidence/`，登记原始路径、SHA-256，并核对 config digest 和锁文件指纹是否与书面回执一致。若访问不到原件，逐项登记具体阻断和 Mac 端最小补证路径，不以服务器 staging 配方替代。4.83 GB 是压缩层合计，实际上传归档大小留待正式搬运或上传时实测。本轮不导出、重建或上传镜像，不绑定正式 adapter 或模型，不运行 GPU 验收。正式候选保持 HOLD。

## 交付与停止

交付 `/home/hedongze/CHIMERA-agent/output/p01_package_acceptance_20261120/official_phase_receipt.md`，配套可选 `official_phase_receipt.json` 与脱敏截图，截图写入同目录 `official_evidence/`。回报已证、UNKNOWN 和仍需用户参与的登录环节，记录页面及核对时间。任务到官方证据回传结束，交由《研究规划》与候选镜像、模型及离线证据交叉验收。
