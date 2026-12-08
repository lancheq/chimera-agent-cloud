任务 06 已完成。35B 和 4B 均跑完 **75 例补证消融**和 **91 例真实 T1 回顾性反事实验证**，共记录 1,721 次正式模型调用。

| 模型 | R4 冻结标签命中，零改写 | R4 自主证明收敛 | R5 安全回退率 |
|---|---:|---:|---:|
| 35B | 25/75 | 27/75（36.0%） | 48/75（64.0%） |
| 4B | 26/75 | 24/75（32.0%） | 51/75（68.0%） |

**先证后判单独使冻结标签命中从 16 降至 11（35B），从 13 降至 12（4B）。** 两轮反例反馈随后提高了命中和证明收敛。相对任务 03 的 92.0%，安全回退率下降，但仍覆盖多数病例。两模型的 R5 冻结标签命中均为 59/75，研究动作力度对齐为 74/75，EAU 2025 字面强度对齐为 63/75。三种口径分别计分，因为 EAU 2025 将 PI-RADS ≥4 的靶向联合病灶周边取材条目标为 Weak。 [EAU 2025 指南](https://d56bochluxqnz.cloudfront.net/documents/full-guideline/EAU-EANM-ESTRO-ESUR-ISUP-SIOG-Guidelines-on-Prostate-Cancer-2025.pdf)

**真实 T1 的定向取证少解锁了 38.9% 的非空栏目，最终支持的动作与全量解锁一致。** 原有 28 个假阳性全部转为未定案，其中包括 9 个 E1 病例，确定反转为 0 例。56 个原真阳性中确定保留 19 个，另有 2 个原真阴性转为假阳性。将未定案视为延后取材时为 52/91，沿用历史判断时为 61/91，历史基线为 63/91。

**验证通过 7/7。** Python 3.9 标准库离线验证覆盖两组病例，网络请求为零。七项交付文件均通过标识符扫描。

[中文报告及配对统计](/home/hedongze/nras_research/reports/TASK06_PROOF_SELF_CORRECTION_AND_REAL_T1_COUNTERFACTUAL_REPORT.md) · [机器汇总](/home/hedongze/nras_research/experiments/task06_proof_and_t1_counterfactual/task06_summary.json) · [运行入口](/home/hedongze/nras_research/scripts/run_task06_proof_loop_and_t1_counterfactual.py)