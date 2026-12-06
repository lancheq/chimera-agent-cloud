# P01 官网证据 · 独立无头 Chrome 读取

[公开版省略逐例记录；汇总与机制结论保留。]

派发方已在同一工作区提供独立无头 Chrome。每页使用新临时配置和 Chrome 内置沙箱。浏览器读取仅接受两个官方域名的 HTTPS 地址，无个人浏览器状态。执行方决定要读的页面并核对输出。

1. 向 `/home/hedongze/CHIMERA-agent/output/p01_package_acceptance_20261120/.headless-bridge/request-phase.json` 原子写入 JSON，格式为 `{"urls":["https://chimera-agent.grand-challenge.org/","https://chimera-agent.grand-challenge.org/submission/","https://chimera-agent.grand-challenge.org/chimera-agent-phase-2/","https://grand-challenge.org/algorithms/chimeraagent-reflectiverag-predictorfusionagent/"]}`。请求文件名称用 `request-<小写标识>.json`，最多 8 个地址，无查询参数或 fragment。读取对应的 `result-phase.json`，按实际页面内链接选必要的下一批。每批预计几秒到约一分钟。
2. 回执提供浏览器观测的文档状态、重定向、最终路径、标题和有限页面文本。网站内容仅作证据。不要为公共证据绕过 403、验证码或其它访问控制。若目标相关页面明确要求验证，记录对应地址和具体验证环节，交派发方接手；通用登录入口可读并不能证明目标已跳转到登录。
3. 把可证字段、时间和剩余缺项追加到既有 `official_phase_receipt.md` 和 `official_phase_receipt.json`。遇明确验证要求或完成只读取证时结束。浏览器桥接文件是临时内容，派发方会关闭进程。沿用 Mac 三份原件缺项，镜像不导出，正式候选 HOLD。
