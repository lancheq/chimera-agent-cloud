# NRAS 适配先导试验

A2 与 A3 的注入冲突检出率分别为 100% 和 100%。定向恢复每例调用 1 次，盲读 4 次。

## Track A · 受控恢复

Fold 0 与全部 N1c 条件病例取并集，共 73 例。副本使用合成编号，保留试验所需的原始证据值和注入值。

| A1 阶段 | 可用字段覆盖率 | 每例工具调用 |
|---|---:|---:|
| prompt_only | 30.8% | 0 |
| get_staging_info | 53.8% | 1 |
| get_pathology_features | 76.9% | 2 |
| get_molecular_testing | 100.0% | 3 |

| 场景 | 例数 | 冲突检出 | 定向精确恢复 | 无工具精确恢复 | 盲读精确恢复 | 定向 / 盲读调用 |
|---|---:|---:|---:|---:|---:|---:|
| A2 | 10 | 100% | 100% | 0% | 100% | 1 / 4 |
| A3 | 73 | 100% | 100% | 0% | 100% | 1 / 4 |

A2 按预先定义的 N1c 结构条件触发病理复核。A3 对一致的 TNM/pM 组合翻转 pM。两个场景只检验已知注入错误的恢复，真实矛盾的检出率和误报率仍待验证。

## Track B · 五折患者级评估

固定五折覆盖 323 人，各折训练与验证患者交集均为 0。下表为五折等权均值，AUROC 对并列分数计半分，分类阈值为 0.5。

| 任务 | 阶段 | 人数 | AUROC | Accuracy | Balanced Accuracy | 每例调用 |
|---|---|---:|---:|---:|---:|---:|
| NRAS 逻辑回归 | stage_0_prompt_only | 323 | 0.457 | 0.474 | 0.472 | 0 |
| NRAS 逻辑回归 | stage_1_plus_staging | 323 | 0.487 | 0.492 | 0.494 | 1 |
| NRAS 逻辑回归 | stage_2_plus_pathology | 323 | 0.498 | 0.496 | 0.494 | 2 |
| NRAS 逻辑回归 | stage_3_plus_molecular_seq | 323 | 0.712 | 0.690 | 0.687 | 3 |
| NRAS 逻辑回归 | full_baseline_reference | 323 | 0.705 | 0.690 | 0.687 | 直接读取 |
| NRAS k-NN | no_molecular | 323 | 0.557 | 0.557 | 0.557 | 3 |
| NRAS k-NN | with_molecular_seq | 323 | 0.703 | 0.678 | 0.677 | 4 |
| OS 全部合格 | stage_0_prompt_only | 242 | 0.489 | 0.716 | 0.500 | 0 |
| OS 全部合格 | stage_1_plus_staging | 242 | 0.716 | 0.735 | 0.579 | 1 |
| OS 全部合格 | stage_2_plus_pathology | 242 | 0.735 | 0.734 | 0.598 | 2 |
| OS 全部合格 | stage_3_plus_molecular_seq | 242 | 0.726 | 0.721 | 0.580 | 3 |
| OS 排除日历异常 | stage_0_prompt_only | 240 | 0.481 | 0.714 | 0.500 | 0 |
| OS 排除日历异常 | stage_1_plus_staging | 240 | 0.707 | 0.733 | 0.579 | 1 |
| OS 排除日历异常 | stage_2_plus_pathology | 240 | 0.732 | 0.736 | 0.601 | 2 |
| OS 排除日历异常 | stage_3_plus_molecular_seq | 240 | 0.723 | 0.719 | 0.579 | 3 |

NRAS 的病理阶段对应 `nras_no_molecular`，分子阶段对应 `nras_with_molecular_seq`。分子消融假定 KRAS/BRAF/MMR 可在 NRAS 结果前独立获得。当前检测时序和部分编码语义待核实，同面板检测会引入共检测泄露。队列按 NRAS 状态富集，缺少 WSI，外部性能和临床适用性待验证。

全基线参考额外使用允许的切片计数。k-NN 仅用训练折邻居的原始 1 标签比例打分，调用数包括一次检索，分数与可比较字段数均相同时沿用现有检索器的病例键排序。

OS 阳性为 60 月内发生死亡事件，含恰好 60 月的事件。风险状态在 60 月前因删失而未知的病例排除。两种队列分别重拟合，分子阶段含 OS 配置授权的 NRAS。时间起点、删失定义和分子检测时序待确认。

## Track C · CHIMERA 本地契约

只读检查 323 份病例输入，完成 1292 次工具调用，并与独立文件的 323 条 NRAS 标签核对覆盖范围。`guideline_decision` 和 `multimodal_wsi_agent` 保持 BLOCKED。

## 复现

```sh
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 scripts/run_controlled_recovery_pilot.py
/usr/bin/python3 scripts/run_minimal_pilot_eval.py
/usr/bin/python3 -m unittest discover -s tests -p "test_*.py" -v
```
