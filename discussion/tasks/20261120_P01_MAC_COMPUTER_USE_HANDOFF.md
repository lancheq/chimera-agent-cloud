# P01 官网与 Colima 核对 · Mac Computer Use

[公开版省略逐例记录；汇总与机制结论保留。]

## 官网只读核对

从当前 CHIMERA-agent 首页的 Submit 菜单读取实际二轮 validation/test phase。核对页面标题、URL 和 slug/ID、开放状态、窗口及时区、运行模式（exec/invoke/batch）、接口和 Socket/JSON Schema、冷启动和运行时限、CPU/GPU/显存/内存/scratch、实际可选 A10G + 32 GiB 情况。平台通用文档与本 phase 设置分别标明。

读取当前队伍获准访问的 Algorithm、Containers 和 Models 页面。核对角色、可选的镜像/模型配对、允许格式和架构、模型挂载路径、两类文件各自大小限制与单位、容器限制按上传压缩文件还是 OCI 层或其他方式计量，以及 validation/test/Try-out 的可见额度与剩余次数。历史线索为 https://grand-challenge.org/algorithms/chimeraagent-reflectiverag-predictorfusionagent/ 。界面若显示权限申请，只记录其状态。任何未展示或无法证实的字段标 UNKNOWN。回执只保存脱敏摘录、官方地址、页面位置、北京时间及必要的脱敏截图。

只打开查看页面，不提交权限申请、上传、修改设置或版本、不创建 job、不启动 Try-out 或正式提交。账号和凭据、Cookie、令牌、患者资料留在原会话。

## Mac Colima 原件

复用已有 Colima 镜像 `p01-prod-candidate-v1:staging-20261120`。用 `docker --context colima image inspect` 保存未加 `--format` 的原始 JSON，从 `/Users/lancheq/WorkBuddy/2026-11-19-20-22-45/_p01_build` 核对实际构建使用的最终 Dockerfile 和 `requirements.lock`。回报原始文件路径和各自 SHA-256；预期 config digest 为 `sha256:2e791f690d5410dba723abda4118331b7a6b0c80a09ffae5a1ea6212ca8a0f3c`，锁文件 SHA-256 为 `1b8e715a2cf8cdad8950c2c286d3370c52d647af7877f2cdfcb19e583592ed70`。原始文件含敏感内容时保存在 Mac 本机，交付脱敏摘录和原件指纹。4.83 GB 是压缩层合计，实际上传归档大小待正式导出时实测。本轮不导出 tarball，不重建或搬运镜像，也不绑定 adapter/模型或运行 GPU。

交付保存在 `/Users/lancheq/Desktop/项目汇总/CHIMERA-agent-P01-20261120`，包括 `official_phase_receipt.md` 和 `colima_evidence/` 内三份原件或缺项说明。在本会话回报绝对路径、已证、UNKNOWN 和需用户参与的最小步骤。正式候选保持 HOLD。
