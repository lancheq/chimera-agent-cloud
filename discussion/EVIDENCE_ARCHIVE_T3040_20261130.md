[公开版省略逐例记录；汇总与机制结论保留。]

对应任务卡：`discussion/tasks/20261128_REFLECTION_REAL_PAIR.md`
审核记录：`planning_t3040_live_offon_review.json`，状态 `LIVE_REASON_WRITEBACK_PASS_SCOPE_CONTRACT_PARTIAL`

**本文件只放可公开的验收摘要与哈希指纹。** 病理正文、影像字段等私有工件只存在归档案里，不进主线。

## 归档位置

- 根目录：`/home/hedongze/private/evidence_archive/20261128_reflection_real_pair_t3040`
- 权限：目录 0700，文件 0600（`/home/hedongze` 为 0750）
- 文件数：7（审核 JSON 1 份 + 底层工件 6 份）
- **MANIFEST.json 自身 SHA-256**：`1554f2d34d07332d0d9e05dda82f30736ee9713431cfbc9378f28b794cfebd47`

## 指纹（路径相对归档根目录）

| 相对路径 | 字节 | SHA-256 |
|---|---:|---|
| `review/planning_t3040_live_offon_review.json` | 2750 | `1de5576d76e6d9ffe3266fd622e86d5c1e5fa9fa0cac0be3abcd642f5a53569b` |
| `evidence/pair_cand_94cef57/output/real_pair_pair_20261128_220219/receipt.json` | 6540 | `439399ef66d4e90c87fedff58b5beef6b3fb005f1b23cfcf9f48695553da7097` |
| `evidence/chimera_agent/output/reflection_real_pair_20261128/t3040_offon_final_20261128/handoff.json` | 3217 | `41082749583960e1f2709fc0faad7a5aac07e3409e897374952adc08d9e54440` |
| `evidence/pair_cand_94cef57/output/real_pair_pair_20261128_220219/audit/e70d629940f74b24872c7a39c3c81940/events.jsonl` | 288537 | `d112f326ba61a15d6fe889e23807ff378fad68b980423dfb61f321c10f0c0928` |
[公开版省略逐例记录；汇总与机制结论保留。]
| `evidence/pair_cand_94cef57/output/real_pair_pair_20261128_220219/arms/OFF/prediction.json` | 639 | `0183d4afd54c2f4700618f98c390459ed385a5b4d5e096388ce9a9ed41c6feef` |
| `evidence/pair_cand_94cef57/output/real_pair_pair_20261128_220219/arms/ON/prediction.json` | 547 | `69eb2a7539d49befc242957bebc959c364e681398139572f2439234a3e8b7d50` |

前六份的校验值取自审核 JSON 的 `evidence_inputs`；审核 JSON 自身不在该字段内，用其源文件哈希作基线登记。归档后**从归档副本重新计算**一遍，7/7 与登记值一致。

## 恢复映射

`evidence/pair_cand_94cef57/...` → `/home/hedongze/pair_cand_94cef57/...`
`evidence/chimera_agent/...` → `/home/hedongze/CHIMERA-agent/...`
`review/planning_t3040_live_offon_review.json` → `/home/hedongze/CHIMERA-agent/output/reflection_real_pair_20261128/planning_t3040_live_offon_review.json`

原始位置在 `.gitignore` 的 `output*/` 之下，且 `pair_cand_94cef57` 位于仓库之外，因此原件不随仓库存续。校验靠哈希清单，恢复靠这份归档副本。

## 验收摘要

- ON 提案经审核与仲裁后写回，OFF 保留共享 J0、反思 0 次。两份 `prediction.json` 实际回读仅 `/free_text` 不同，理由是删除了取证预算自述。
- `event=[0,0,0]`、`months=[60.0,60.0,60.0]`，`numeric_change=false`；修正后的引文可在实际送达的病理正文中逐字找到。
- 7 次真实请求（共享 4、ON 3），最大预留 11,600 tokens；`source_body_or_gold_accessed=false`、`new_model_calls=0`。
- 整卡 PARTIAL：`independent_socket_outputs=false`，MCP 与 Guard 未绑定同一份工具名单，执行范围约束未达原卡验收。
- 临床收益与数值纠错效果均 `UNKNOWN`。本归档只证明理由修正能真实写回。

## 边界

- 公开推送仍暂停；本文件不含私有正文，但归档目录本身不得随仓库分发。
- 哈希清单可校验文件，恢复文件依赖归档副本，两者不能互相替代。
