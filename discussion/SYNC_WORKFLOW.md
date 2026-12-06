# 每阶段提交与公开存档

分线执行会话完成一个可复核步骤后，将报告与回执交给统括会话。规划独立验收并更新 `discussion/CURRENT.md` 和 `discussion/EXPERIMENT_INDEX.md`。登记的发布会话再保存公开检查点和推送，按既有公开同步授权及范围执行。

## 生成本地归档

运行 `python tools/public_checkpoint.py --step <英文步骤名> --summary '<本步结果与限制>'`。

工具使用独立的本地裸仓库归档并打时间标签，不触碰执行仓库的暂存区或分支。`output/public_sync/pending.json` 指向待上传bundle；原始数据／模型／日志不在允许清单。报告生成公开衍生副本，省略逐例记录，源文件不改。

## 真值目录拦截（2026-11-30）

`evaluation/ground_truth/` 下的文件不进发布件。规则按**路径**判定，不看正文：公开源码里作为配置值出现该路径（例如 `mapping_path`）属于引用，不构成导出；把该目录下的文件本身打进包才是泄漏。

两条判据，生成端与上传端共用 `tools/public_scope_guard.py` 一份实现：

1. **路径中出现 `..` 段即拒绝**，不解析、不看落点，且判定先于任何路径解析。`evaluation/subdir/../ground_truth/example.json` 没有相邻的 `evaluation/ground_truth`，解析后才指向真值目录；只比相邻段会被它绕过。绝对路径同理：`/…/round2/../round2/src/a.py` 经 `Path.resolve()` 折叠后看不出 `..`，解析后再查就漏了。
2. 归一后出现相邻 `evaluation/ground_truth` 段即拒绝。形态覆盖 `./` 前缀、`CHIMERA-agent/` 嵌套前缀、绝对路径，以及反斜杠写法。

- 生成入口：`tools/public_checkpoint.py` 写 bundle 前调用 `check_paths()`，命中抛错，不产生 bundle，也不写 `pending.json`。
- 正文读取前：`collect()` 与 `discussion` 扫描在 `read_bytes()`/`read_text()` 之前调用 `assert_readable_source()`，同时判原路径与解析后路径。父目录是软链、真实落点跑到仓库外或真值目录时拒绝读取——文件自身不是软链，`p.is_symlink()` 查不出这种情形。
- 上传入口：`tools/public_checkpoint_publish.js` 在切 chunk 前执行 `python3 tools/public_scope_guard.py --bundle <path>`，非零即中止；创建 tree 前把全部 element 路径以 `--paths-json` 交给同一 CLI 复核，上传端不再单独维护正则。旧待发布包因同一预检被拒，不需要逐个清理。脚本内三处解释器调用统一为 `python3`，只有 `python3` 的环境不会再退 127。
- 审计：`python tools/public_scope_guard.py --sweep output/public_sync` 列出历史暂存目录里的命中项。历史包只拒绝上传，不自动删除。
- 合成验证：`python3 tests/test_public_scope_guard.py`，覆盖四类前缀命中、`..` 反例（`evaluation/subdir/../ground_truth/example.json` 及其变体）、无真值落点的 `..` 同样拒绝、正常路径放行、bundle 键级拦截、独立索引扫描。

## 使用已连接 GitHub 完成推送

本服务器未配置命令行 GitHub 写入凭证，发布由本次登记的发布会话使用 GitHub 连接工具完成。凭据留在受控连接中。

可直接读取 `tools/public_checkpoint_publish.js` 的源码并作为 `functions.exec` 调用执行：该脚本会完成以下全部步骤，并核对每个公开文件的 Git blob 指纹后写回执。不是在 Node 或 shell 中直接运行。

1. 从pending读取bundle；先过真值目录预检（见上节），再检查清单、排除项和报告公开版本。若代码含患者特定内容被排除，先解决范围，不假装完整代码已发布。
2. GitHub fetch读取 `lancheq/chimera-agent-cloud` 的 `branches/main`，记录head和tree。
3. 以当前树为基底写入 `bundle.files`。普通上传器把 `round2/` 作为完整托管快照，会删除该目录下本次包未包含的旧路径。小范围移除或文档更新用独立树差分。当前 B01 止损见[恢复任务卡](tasks/20261130_PUBLIC_SCOPE_RECOVERY.md)。
4. create_commit以刚读取的head为parent，再update_ref更新main；使用expected_sha，force=false。head变化就重读并构建新提交，不强推。
5. 再fetch核对远端head和discussion/LATEST.md。将远端commit、URL、本地archive commit和checkpoint写入 `output/public_sync/<checkpoint>/published_receipt.json`，仅成功后清除对应pending。上传失败保留pending，不报告成功。

首次发布的历史回执见存档。后续按阶段登记发布会话，Chat 主动读取已核对的 GitHub 版本。

## 快照含义

本地标签归档的是经筛选的公开文本快照；服务器原始临床证据和模型不在Git存档内，仍按实验冻结目录保存。公开提交中的过程报告、源码和指纹相互对应，但不证明该工作区最新代码已跑完全部历史实验。每批按其冻结源码核对。
