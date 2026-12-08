已新增[双线研究路线图](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports/THESIS_AND_NRAS_NEXT_ROADMAP.md)、[四臂实验脚本](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/scripts/run_os_fold0_four_arm_study.py)和[回归测试](/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/tests/test_four_arm_study.py)。两个临床任务继续保持 `BLOCKED`。

- **分母核实**：锁定分折的 Fold 0 有 46 例合格病例。两例日历异常均在 Folds 1–4，因此排除评估集异常后仍为 46 例。
- **本机验证**：Python 3.9 模拟全量生成 230 条轨迹，产物中原始患者标识命中为零。`data/processed` 的 7 个文件 SHA-256 全部一致。GPU 实跑尚未验证。
- **测试结果**：新增 12 项全过。最终回归 40 项通过、0 失败，跳过两项硬编码桌面 Excel 路径的旧测试。初次基线运行在发现该依赖前只读访问了桌面 Excel，当时 30 项旧测试全过。早期工具回显也带出了既有材料中的原始标识。