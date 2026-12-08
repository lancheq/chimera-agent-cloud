Track A、B、C 已实施并验收。两个试验脚本均在 `/usr/bin/python3` 3.9.6 下运行成功，**23 项 unittest 全部通过，0 失败**。`data/processed/` 的 7 个文件前后 SHA-256 逐一一致。日志和报告未输出患者明细，生成产物中未检出原始患者 ID。

| 轨道 | 验证结果 |
|---|---|
| A · 受控恢复 | 73 例。A1 特征覆盖率从 30.8% 升至 100%，每例调用 3 次。A2（10 例）和 A3（73 例）的冲突检出率与精确恢复率均为 100%。定向恢复每例调用 1 次，盲读 4 次，无工具基线恢复率为 0%。 |
| B · 五折评估 | 各折训练与验证患者交集均为 0。加入序贯分子特征后，NRAS 逻辑回归 AUROC 从 0.498 升至 0.712，k-NN 从 0.557 升至 0.703。60 月 OS 的病理阶段 AUROC 为 0.735（242 例），排除两例日历异常后为 0.732（240 例）。 |
| C · CHIMERA 兼容 | 核验 323 份病例输入、1,292 次工具调用及 323 条独立标签。两个 `BLOCKED` 任务均被拒绝。 |

NRAS 分子阶段假定 KRAS/BRAF/MMR 可先于 NRAS 结果获得，实际检测时序仍待核实。A2、A3 的恢复率仅适用于预设注入场景。

已新增 8 个文件。实现与验收见 [CHIMERA 适配器](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/nras_adapter/chimera_compat.py)、[恢复脚本](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_controlled_recovery_pilot.py)、[评估脚本](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_minimal_pilot_eval.py) 和 [新增测试](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/tests/test_pilot_adaptation.py)。产物见 [结果报告](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/PILOT_ADAPTATION_RESULTS.md)、[指标 JSON](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/pilot_metrics.json)、[恢复汇总](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/experiments/controlled_recovery_pilot_v1/summary.json) 和 [隔离试验副本](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/data/experiments/controlled_recovery_pilot_v1/pilot_cases.jsonl)。

```sh
/usr/bin/python3 scripts/run_controlled_recovery_pilot.py
/usr/bin/python3 scripts/run_minimal_pilot_eval.py
/usr/bin/python3 -m unittest discover -s tests -p "test_*.py" -v
```