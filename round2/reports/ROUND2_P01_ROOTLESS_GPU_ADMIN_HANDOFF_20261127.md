# P01 3090 主机配置与验收交接单

2026-11-27，北京时间。请为现有项目账号配置可长期使用的 rootless Podman 与 NVIDIA CDI，供冻结的 CHIMERA P01 镜像做离线验收。管理员阶段只需交付运行时、用户映射和获准的 GPU。项目方随后负责镜像搬运及一轮零生成探针。

## 已知现状

- 当前主机实际是 Ubuntu 22.04.5，内核 6.8，`/home` 所在文件系统为 ext4。现有 APT 候选是 `3.4.4+ds1-1ubuntu1.22.04.3`，缺少本单所需的 CDI 设备名与 `keep-id:uid=…,gid=…` 子参数。NVIDIA 文档记载 Podman 从 4.1.0 支持 CDI 设备名，Podman 4.9.3 手册已明确支持所需映射子参数。本次选型采用 Podman **4.9 系列或更新**作为基线，以安装版本和两项实际功能验收为准。 [Podman 3.4.4 手册](https://docs.podman.io/en/v3.4.4/markdown/podman-run.1.html) · [Podman 4.9.3 手册](https://docs.podman.io/en/v4.9.3/markdown/podman-run.1.html) · [NVIDIA CDI 版本说明](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html)
- 项目账号 `hedongze` 的 UID/GID 为 1001/1001，`subuid` 和 `subgid` 均已配置 `165536:65536`，用户命名空间可用。缺少 `newuidmap`、`newgidmap` 和 GPU 容器运行时。已有 GPU 设备节点及驱动库，容器内实际访问待验。

## 管理员配置与回执

1. 由管理员选用站点批准的 Podman 软件源或构建。安装前回读实际候选版本和来源，例如 `apt-cache policy podman nvidia-container-toolkit`。本次收到的 OBS 仓库清单尚未证明有合格的 Jammy Podman 包。当前主机的软件源未给出 Toolkit 候选，可选用站点批准的 NVIDIA 官方源或镜像。交付 Podman、Toolkit、`uidmap` 及版本，回读 `newuidmap` 和 `newgidmap` 可用性。已有 UID/GID 范围无需重配。若站点暂无符合条件的 Podman，登记管理员已有的等价 GPU 容器路径，再匹配其挂载和身份验收。
2. 交付有效的 CDI 规格，并用 `nvidia-ctk cdi list` 确认项目账号能看到分配给本次验收的 GPU 名称或索引。手动维护时使用持久路径 `/etc/cdi/nvidia.yaml`，并在驱动或设备配置变化后刷新。启用了 `nvidia-cdi-refresh` 的站点可继续使用服务生成的 `/var/run/cdi/nvidia.yaml`，服务会在重启及文档所列事件后重建。管理员选择一处有效定义，确认项目账号可读并核查同一设备无重复定义。验收只暴露本次获准 GPU。
3. 在项目账号的正常登录会话运行 `podman info`，记录 rootless 状态、cgroup manager 和存储驱动。执行端已在用户命名空间验证原生 OverlayFS 挂载和写入。先回读 Podman 实际采用的存储驱动。仅在原生路径无法满足时按需配置 `fuse-overlayfs`。仅在任务需要在登出后仍保留用户服务且符合站点策略时启用 linger。单次前台验收先在正常会话中运行。

参考：[Podman rootless 与存储](https://docs.podman.io/en/stable/markdown/podman.1.html#rootless-mode) · [NVIDIA CDI](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html) · [systemd 用户服务常驻](https://www.freedesktop.org/software/systemd/man/255/loginctl.html)。

## 项目方搬运及验收

**1. 归档与身份。** 管理员条件确认后，获准搬运方将 Mac Colima 的 `p01-prod-candidate-v1:staging-20261120` 导出一次。传输前后计算归档实际字节数和 SHA-256，吻合后由运行探针的同一普通账号执行 `podman load -i <归档>`。避免在 root 的独立镜像存储中导入。

```bash
podman image inspect --format '{{.Id}} {{.Digest}} {{.Os}}/{{.Architecture}} {{.Config.User}}' \
  "$P01_LOCAL_GPU_PROBE"
```

`.Id` 去掉可选的 `sha256:` 前缀后应匹配 config digest `2e791f690d5410dba723abda4118331b7a6b0c80a09ffae5a1ea6212ca8a0f3c`。同时核对 `linux/amd64` 和 `10001:10001`。归档 SHA-256、config ID 与 `.Digest` 分列。旧 Colima manifest digest 继续标 UNVERIFIED。[Podman 镜像检查](https://docs.podman.io/en/latest/markdown/podman-image-inspect.1.html)

**2. 容器设备探针。** 在获准节点或 GPU 作业内设置 `P01_LOCAL_GPU_PROBE` 为回读通过的本地标签，`P01_CDI_DEVICE` 为登记的单卡 CDI 名称，`P01_PROBE_PY` 复用现有探针的 Python 代码。宿主端和容器端的输出取自同一分配。默认沿用站点安全标签。NVIDIA 示例中的 `--security-opt=label=disable` 会关闭 SELinux 标签隔离。仅在已确认 SELinux 标签导致拒绝，且管理员认可该单容器例外时使用。这一选项与 AppArmor 排错分开。 [Podman 安全选项](https://docs.podman.io/en/v4.9.3/markdown/podman-run.1.html)

```bash
podman run --pull=never --rm --network none \
  --device "${P01_CDI_DEVICE:?请设置批准的 CDI 设备名}" \
  --userns=keep-id:uid=10001,gid=10001 --user 10001:10001 \
  --entrypoint python3 "${P01_LOCAL_GPU_PROBE:?请设置已核对的本地镜像标签}" \
  -c "${P01_PROBE_PY:?请加载既有 Python 探针}"
```

成功回执应有获准卡的设备节点、`libcuda_load=ok`、对应设备的 `compute_cap=8.6`、显存实际字节数和退出码 0。单卡验收不要求同时出现两张卡或固定编号。 [既有 Python 探针](ROUND2_P01_OFFICIAL_PHASE_SUPPLEMENT_20261126.md#候选镜像设备探针)

**3. 模型只读挂载。** 在已获准接触模型的阶段，用同一账号和 UID/GID 映射单独测试只读挂载。设置 `P01_MODEL_FILE` 为获准的 GGUF 绝对路径。单文件挂到既有运行契约的目标路径，保留宿主目录 0750 和文件 0600。容器里的实际身份以 `os.getuid()`、`os.getgid()` 回读为准。

```bash
podman run --pull=never --rm --network none \
  --userns=keep-id:uid=10001,gid=10001 --user 10001:10001 \
  --mount "type=bind,src=${P01_MODEL_FILE:?请设置获准的 GGUF 绝对路径},target=/opt/ml/model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf,ro" \
  --entrypoint python3 "${P01_LOCAL_GPU_PROBE:?请设置已核对的本地镜像标签}" \
  -c '
import os

path = "/opt/ml/model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"
with open(path, "rb") as model:
    size = os.fstat(model.fileno()).st_size
    readonly = bool(os.fstatvfs(model.fileno()).f_flag & os.ST_RDONLY)
identity = os.getuid(), os.getgid()
print(f"uid={identity[0]} gid={identity[1]} bytes={size} readonly={readonly}")
if identity != (10001, 10001) or size != 22134528992 or not readonly:
    raise SystemExit(3)
'
```

验收要求查看容器内 UID/GID 为 `10001:10001`、只读打开成功、挂载标志为 `readonly=True`、字节数为 `22134528992`，且探针退出码为 0。该探针仅打开文件并查询元数据。 [Podman UID/GID 映射选项](https://docs.podman.io/en/latest/markdown/podman-run.1.html)

**交付。** 一次性汇总软件版本、CDI 设备、归档字节数及摘要、导入 ID、两项探针输出和退出码。遇到配置缺口，保留原始错误并在已经授权的范围内排查。环境关通过后再安排正式入口、模型冷启动、资源峰值及三任务输出验收。

本单为本地交接，待管理员及搬运授权。编写期间未安装软件、未变更主机配置、未导出或导入镜像、未启动 GPU 容器。
