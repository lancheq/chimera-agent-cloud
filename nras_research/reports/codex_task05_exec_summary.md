Completed Task 05. TextOnly64 reproduced all **64/64** reference actions through the EAU 2025 rule engine. The full live run completed **576 episodes**, including 512 model episodes, with **624 completion requests and zero format errors**. All **8 tests passed**, and the Python 3.9 offline dry run passed.

| Strict action comparison | Correct | Exact McNemar p |
|---|---:|---:|
| 35B gated vs. 35B one-shot tree | 50/64 vs. 53/64 | 0.607 |
| 35B gated vs. pure regex | 50/64 vs. 25/64 | 4.17 × 10⁻⁷ |
| 4B gated vs. 35B Plain ReAct | 39/64 vs. 33/64 | 0.418 |
| 4B gated vs. 35B Free Reflection | 39/64 vs. 36/64 | 0.771 |
| 35B gated vs. 4B gated | 50/64 vs. 39/64 | 0.0266 |

Both gated models correctly returned UNKNOWN on all 17 reference-UNKNOWN cases and made zero non-impacting calls. They also produced 14 and 25 false UNKNOWNs for 35B and 4B respectively. The pathology traces show how missing or rejected quotations sometimes turned a correct model candidate into a false UNKNOWN. The 4B arm scored higher than both unguarded 35B arms overall, but both paired confidence intervals included zero.

[Chinese report](/home/hedongze/nras_research/reports/TASK05_UNSTRUCTURED_PROSE_AND_MODEL_SCALE_REPORT.md) · [Benchmark](/home/hedongze/nras_research/experiments/task05_prose_and_scale/task05_prose64_benchmark.json) · [Metrics and confidence intervals](/home/hedongze/nras_research/experiments/task05_prose_and_scale/task05_summary.json) · [Episode traces](/home/hedongze/nras_research/experiments/task05_prose_and_scale/task05_traces.jsonl)