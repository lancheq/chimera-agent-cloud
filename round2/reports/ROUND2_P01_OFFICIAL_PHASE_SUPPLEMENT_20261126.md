# P01 · 目标 phase 合同与 GPU 宿主准入补充

2026-11-26，北京时间。根据执行端提供的 7 月及 11 月周期报告、公开构建文档和赛事页核查回报，对照 11-20 公开口径归档。目标 phase 与 Algorithm 的实际设置未取得。规划未登录平台或超算。

## Phase 合同裁定

| 项 | 本轮收件 | P01 采用口径 |
| --- | --- | --- |
| 执行方式 | 7 月公告说明既有 exec 算法向后兼容，并建议新算法使用 invoke。11 月公告记载 batch 需 invoke，且仅可在日志关闭的 phase 启用。当前构建教程针对 invoke，并要求对应镜像标签。 | 优先以 exec 做本地零生成工程方案，条件为既有 Algorithm 注册形态允许且目标 phase 接受 exec。只验证实际需要的分支。目标方要求 invoke 或确定启用 batch 后，才冻结 HTTP 外壳与服务生命周期。 |
| 目标确认 | CHIMERA 公开 Submission 页未给目标 phase 的入口方式。 | 账号持有人先读目标 phase 和 Algorithm 的实际设置，字段不可见时由其询问组织方。Try-out 可验证选定镜像的调用和日志，目标 phase 的提交资格、额度及计时仍以目标设置或组织方凭证为准。 |
| 实例 | 执行回报列出 A10G 的 16 GiB 与 32 GiB 档。加载 22.1 GB GGUF 时的主存、共享内存与显存峰值须实测。 | 以 A10G / `ml.g5.2xlarge` / 32 GiB 为本候选的首测规格，16 GiB 档排除出当前验收矩阵。32 GiB 档在目标 phase 及队伍当前权限下是否可选仍 UNKNOWN。T4 仍与现有 sm_86 后端不兼容。 |
| 上传体积 | runtime-environment 与 building-and-testing 的复核回报未发现硬上限。旧回执另引 Submission Tips 的 10 GB 建议。 | 10 GB 仅作经验参考，目标上限与计量口径 UNKNOWN。4.83 GB 为原回执的压缩层合计，实际上传归档的字节数、SHA-256 与合规性待验证。 |
| 运行环境 | 执行端确认公共文档的驱动 570、CUDA 12.8、非 root、断网、临时目录清空、输入只读和共享内存比例。 | 作为平台模拟条件。目标作业的驱动、内存、时限、挂载和资源选项独立记录。 |

本地共通零生成检查覆盖 M0 可信 profile、三任务输入输出、模型挂载、错误退出与清理。exec 路径将现有入口与受信 profile 接合；若必须 invoke，按平台合同实现健康检查、请求入口、标签及可复用的主模型和检索服务生命周期。两条路径均不使用现有合成测试注入作为生产配置。此处为规划，未派发实现。

## 超算的最小回执

由有权限的使用者在已经登录的环境内操作。第一段只查元数据。优先在站点已分配的 GPU 作业内核对 GPU 和驱动，登录节点缺 GPU 单列。无获准 GPU 测试镜像时记录 `NO_LOCAL_PROBE_IMAGE`，无需下载。命令仅供获准节点环境手动执行。

```bash
for runtime in docker podman apptainer singularity; do
  if command -v "$runtime" >/dev/null 2>&1; then
    "$runtime" --version
  fi
done
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,compute_cap --format=csv
free -h
df -h "$HOME" /tmp /dev/shm
if test -r /sys/fs/cgroup/memory.max; then
  cat /sys/fs/cgroup/memory.max
fi
```

### 候选镜像设备探针

11-26 执行回报复现两处独立的工具缺陷。候选镜像的预检 ENTRYPOINT 会收到追加的 `nvidia-smi` 参数并拒绝，且镜像自带环境未找到 `nvidia-smi`。原命令的失败归类为探针入口或工具错误，不能用于判定设备透传。镜像中未注入宿主驱动时缺少 `libcuda.so.1` 属预期。执行端在 Mac 核到镜像可导入 `torch 2.9.1+cu126`，该环境不提供 CUDA 设备。实际 GPU 宿主尚未运行新探针。

在已分配的 GPU 作业内，确认站点允许运行容器及本地候选镜像已可用后执行。设 `P01_LOCAL_GPU_PROBE` 为已批准、已对齐身份的本地镜像标签。`--pull=never` 阻止拉取，`--entrypoint python3` 显式绕开预检入口。`--gpus all` 仅适用于站点允许暴露作业范围内全部 GPU 的环境，否则用站点指定的设备选择参数。宿主的 `nvidia-smi` 不支持 `compute_cap` 字段时，可去掉该字段，算力用容器输出核对。

```bash
P01_PROBE_PY=$(cat <<'PY_PROBE'
import ctypes
import glob
import os
import re
import sys

dev_nodes = sorted(glob.glob("/dev/nvidia*"))
gpu_nodes = [path for path in dev_nodes if re.fullmatch(r"/dev/nvidia[0-9]+", path)]
print(f"dev_nodes={dev_nodes!r} gpu_nodes={gpu_nodes!r}", flush=True)
print(f"proc_driver_visible={os.path.exists('/proc/driver/nvidia/version')}", flush=True)
try:
    ctypes.CDLL("libcuda.so.1")
except OSError as exc:
    print(f"LIBCUDA_LOAD_FAILED: {exc}", file=sys.stderr, flush=True)
else:
    print("libcuda_load=ok", flush=True)

try:
    import torch
except ImportError as exc:
    print(f"TORCH_IMPORT_FAILED: {exc}", file=sys.stderr, flush=True)
    sys.exit(2)

print(f"torch={torch.__version__} torch_cuda_build={torch.version.cuda}", flush=True)
try:
    torch.cuda.init()
    count = torch.cuda.device_count()
    if count < 1:
        raise RuntimeError("no visible CUDA device")
    for i in range(count):
        p = torch.cuda.get_device_properties(i)
        print(f"cuda:{i} name={p.name} compute_cap={p.major}.{p.minor} "
              f"memory_bytes={p.total_memory} memory_gib={p.total_memory / 2**30:.2f}",
              flush=True)
except Exception as exc:
    print(f"CUDA_INIT_OR_QUERY_FAILED: {exc}", file=sys.stderr, flush=True)
    sys.exit(3)
PY_PROBE
)
docker run --pull=never --rm --network none --gpus all \
  --entrypoint python3 "${P01_LOCAL_GPU_PROBE:?请先设置已批准的本地镜像标签}" \
  -c "$P01_PROBE_PY"
```

Apptainer 使用站点获准且已对齐候选镜像身份的本地 SIF。在同一个 shell 中复用上面定义的 `P01_PROBE_PY`，执行 `apptainer exec --nv "$P01_LOCAL_GPU_PROBE_SIF" python3 -c "$P01_PROBE_PY"`。无本地镜像时记 `NO_LOCAL_PROBE_IMAGE`，本节点不下载或转换镜像。

保留同一 GPU 作业里的宿主输出、容器标准输出、原始标准错误和退出码。分别登记容器未启动、镜像缺失、Torch 导入失败、CUDA 初始化或设备查询失败，以及成功列出设备。

- 宿主在作业内能看到获准 GPU，容器却缺少编号设备节点且 CUDA 失败时，优先查 GPU 分配和设备透传。仅存在 `nvidiactl` 或 `nvidia-uvm` 属控制节点可见。宿主本身查不到 GPU 时，先核对作业分配。
- 编号设备节点可见，同时 `LIBCUDA_LOAD_FAILED` 时，检查驱动库是否注入、动态链接路径及依赖。设备可见与驱动库可加载分开登记。
- 编号设备节点和驱动库均可见，但 CUDA 初始化或枚举失败时，依据原始错误排查权限、设备掩码、驱动兼容性及其他运行时问题。节点路径、`proc_driver_visible` 和库加载结果都只是诊断线索。Torch 单句报错无法独立确认根因。

算力 8.6 和可见显存用于筛选 sm_86 试机节点。Torch 输出的 CUDA 版本是构建版本。GGUF 文件大小和显存总量不能推算实际余量。实际 llama-server 启动、只读模型挂载、峰值内存和三任务输出沿原同镜像冒烟验收。超算能提供相应作业条件后再配公钥，否则走实验室管理员提供获准运行时的路径。

Colima 已停机且镜像持久化由执行端回报确认，保留原对象。未上传、未 Try-out、未请求 GPU 作业、未启动模型、无病例读取。正式 P01 仍 HOLD。

来源：[上次目标证据回执](../output/p01_package_acceptance_20261120/official_phase_receipt.md) · [本机前置核查](ROUND2_P01_PRECHECK_RECEIPT_20261126.md) · [7 月公告](https://grand-challenge.org/blogs/july-2026-cycle-report/) · [11 月公告](https://grand-challenge.org/blogs/november-2026-cycle-report/) · [构建文档](https://grand-challenge.org/documentation/building-and-testing-the-container/) · [比赛提交说明](https://chimera-agent.grand-challenge.org/submission/) · [NVIDIA 驱动兼容说明](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html) · [NVIDIA 容器设备与驱动库配置](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html) · [Docker 拉取策略](https://docs.docker.com/reference/cli/docker/container/run/)。
