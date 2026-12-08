# 面向临床指南决策智能体的证据缺陷识别、定向恢复与三值门禁复判方法研究——毕业论文完整章节提纲、数学形式化与典型案例专栏

> **文档定位与一致性契约：** 本文档为硕士/博士学位论文（或本科毕业设计/论文）可直接交付撰写的完整结构蓝图，覆盖题目与中英文摘要骨架、全书六章三级提纲（`1.1 / 1.1.1`）、与 [src/thesis_methods/](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/thesis_methods/guideline_engine.py) 源码逐行对齐的 LaTeX 数学形式化与算法伪代码草稿，以及五组经原文件核验的代表性定性剖析专栏。全文所有表号（`表 1-1`, `表 3-1..3-3`, `表 4-1..4-4`, `表 5-1..5-10`）与图号（`图 1-1`, `图 3-1`, `图 4-1..4-2`, `图 5-1..5-6`）均与形式化图表资产文档保持严格一一对应。

---

## 一、论文题目候选与中英文摘要骨架

### 1.1 论文题目候选

- **主推荐题目（突出“证据缺陷阻断—反事实识别—定向恢复—三值证明门禁”完整闭环与临床背景）：**
  > **面向临床指南决策智能体的证据缺陷识别、定向恢复与三值门禁复判方法研究**
  > *Evidence Defect Identification, Targeted Recovery, and Three-Valued Proof-Gated Re-Decision for Clinical Guideline Decision Agents*

- **备选题目 A（突出“反事实分支影响”与“神经符号协同”方法核心）：**
  > **基于反事实分支影响与三值证明门禁的临床决策智能体纠错研究**
  > *Counterfactual Branch-Impact Analysis and Three-Valued Proof-Gated Error Correction for Clinical Decision Agents*

- **备选题目 B（紧扣原临床任务与“欠证阻断/证据消费”科学问题）：**
  > **前列腺癌活检决策智能体的证据缺失阻断、定向补证与可靠复判研究**
  > *Blocking Evidence-Deficient Judgments via Targeted Recovery and Auditable Re-Decision in Prostate Cancer Biopsy Agents*

### 1.2 中文摘要骨架（可直接扩充为 600–800 字学位论文摘要）

- **【研究背景与动机】** 大语言模型（LLM）驱动的临床智能体在执行复杂临床实践指南（如 EAU 2025 前列腺癌活检指南）时，常因患者证据缺失、指南适用人群错配、阈值条件误用以及证据已送达后的推理锚定而产生系统性误判。前期 CHIMERA 框架的通用规划、自由反思与固定证据自审实验在 91 例真实临床测试集（T1）上呈现明显准确率平台期（`64/91`、`64/91` 与 `63/91`），且历史反思批（`0/3`、`0/5`）未能纠正任一既有错判，简单完整性反馈（`full_integrate`）虽可补回部分信息却诱发 `11/34` 例原判正确向错误弃答（`UNKNOWN`）的退步。
- **【真实错例归因（Task 01）】** 为定位平台期根因，本文首先对 91 例真实 T1 三臂运行（`273` 次判断）中并集的 `32` 个错例（`82` 次错判）建立五类可核验错误归因体系（E1–E5），并逐项回查 `240` 个未送达栏目组合。实证表明：`97.56%`（`80/82`）的错误呈单向假阳性（过度建议穿刺），`27/32` 错例发生在已确诊后复评路径；主因为指南适用范围/人群错配（E2，`31.71%`）与条件/三值未知误用（E3，`29.27%`），两者合计 `60.98%`；另有 `18.29%`（`15/82`）为决定性事实已见仍误判（E5）、`15.85%`（`13/82`）为决策影响型证据缺失（E1）、`4.88%`（`4/82`）为时序或多源矛盾（E4）。关键发现是：在 `65` 次存在合法未取栏目的错判中，`0/65` 含足以阻断原分支的反例，而全部 `13/82` 关键缺失（`9/32` 例）均属于视图权限排除。
- **【方法一：反事实三值证据缺陷识别（Task 02）】** 针对“自由反思乱报警（100% 干净误报）与朴素规则误杀非影响缺项”的矛盾，本文提出三阶段反事实三值缺陷识别方法（M3）：（1）人群与就诊意图路由门；（2）基于开放世界四态（`SATISFIED`、`VIOLATED`、`UNKNOWN`、`CONFLICT`）的 EAU 2025 谓词条件表；（3）局部反事实分支影响判别器与最小充分查询证书，严格区分决策影响型与非影响型缺项。在受控 `104` 例主基准（`2,054` 个缺项槽位）上，M3 实现病例级缺陷召回 `61/61`（`100.00%`）、干净病例误报 `0/43`（`0.00%` FPR）、决策影响型缺项检出 `93/93`（`F1=98.41%`，非影响型误报仅 `3/1,961=0.15%`），五类主码准确率达 `86.89%`（对比自由反思 M0 `22.95%`、朴素完整性 M1 `21.31%`、闭合树 M2 `22.95%`）；在历史 `91` 例（`273` 判断）上召回 `81/82`（`98.78%`）错判，并在已支持正确判断分层实现 `52/57`（`91.23%`）特异度（M0/M1 均为 `0%`）。
- **【方法二：定向恢复、去锚定复判与三值证明门禁（Task 03）】** 进一步将纠错失败解耦为 F1（未发现缺陷）、F2（未恢复或提取失真）与 F3（证据齐备后仍误判/锚定），提出集成“充分上下文快速放行（Fast Path）—按步重算的最小反事实定向补证—屏蔽初判 `J0` 的双分支独立复判—程序化三值证明门禁（$\mathcal{G}_{\mathrm{3v}}$）”的完整框架（Arm 6）。在 `120` 例六臂受控消融（`720` 条轨迹，`691` 次本地 Qwen3.6-35B 生成）中，Arm 6 在主基准 `104` 例上将严格动作准确率由初判 `44/104`（`42.3%`）提升至 `85/104`（`81.7%`），临床方向一致率达 `100/104`（`96.2%`），净纠错 `+41`（McNemar $p=1.041\times 10^{-6}$），授权关键缺项补回 `20/20`（`100%`）、浪费工具调用 `0` 次、假 `UNKNOWN` `0` 次、F2 阶段失败降为 `0`，并通过快速路径节省 `27.9%` 模型调用（`75` vs `104`）；显著优于自由反思（`34/104`）、朴素完整性（`35/104`）和无门禁复判（`22/104`），且在病理多分支散文子组（`16/16` vs `11/16`）优于 CPGPrompt 式直接规则执行（合并 `85/104` vs `80/104`, $p=0.0625$）。内部 `75` 例同取证账本对照证实，仅屏蔽 `J0` 不足以解决 F3（门禁前 `3/75` vs 可见 `J0` `8/75`），接入三值证明门禁后跃升至 `59/75`（`+56` 错转对、`0` 对转错）。在历史 `13` 例固定证据审计中，Arm 6 达到 `13/13` 三值校准（`12` 例合理 `UNKNOWN`、`1` 例确定 `BIOPSY`）。
- **【跨癌种适用边界与非对称检查成本分流（Task 04 & Task 08）】** 为界定方法适用边界，本文在结直肠癌队列（OS 60 月生存 `n=242`，NRAS 分子分类 `n=323`）上开展五折交叉验证与 Fold 0 本地实时实测。Task 04 结果表明，在低维无分支表格任务上，条件信息价值（VoI）与 35B 自主选择在 AUROC 上不显著优于训练折全局固定顺序（OS 配对 $\Delta\mathrm{AUAC}$ 95% CI 均包含 0）；然而，显式 AJCC 结构去冗余将冗余查询从 `31.6%~41.9%`（35B 无约束 `27.9%`）降至 `0.0%`，VoI 早停节省约 `64%` 平均查询（`2.00 -> 0.715`），且缺失感知校准预测器将 35B 同一账本的 Brier 分数从 `0.291` 降至 `0.162~0.164`。进一步在 Task 08 非对称检查成本框架（常规病理 $c=1$、分子检测 $c=\rho \in \{1, 5, 10\}$）下，虽然总体冷启动 `AUCPC` 差值区间仍含零，但 HGB 的 `VoI 早停 q75` 在 $\rho=5, 10$ 下均仅需 `2.558` 单位实耗即达 95% 完整 AUROC 改善（分子送检率仅 `2.9%` 与 `0.4%`）；在部分病历分子分流（$\rho=5, B=6$）中，`VoI 早停 q50` 将分子送检率由随机 `58.1%` 与去冗余便宜优先 `19.0%/18.6%` 压低至 `1.2%`（LR）/ `0.8%`（HGB）且保持 `0.000` AJCC 冗余成本，AUROC 与 Brier 未见显著退化。
- **【深化验证：纯文本压力基准、形式公理自修正与 91 例真实反事实闭环（Task 05–07）】** （1）在零预解析标量的纯英文非结构化临床文本基准 `TextOnly64` 上，将刚性子串核验升级为“有序分句锚点—邻句指代蕴涵—元数据日期继承”后（Task 05/07），`35B G3` 达到 `53/64`（`82.8%`）严格准确率，追平无核验一次闭树 `G0`（`53/64`）同时将槽位幻觉率从 `52.7%` 压低至 `2.5%`（较纯符号正则 `25/64` 提升 `+43.8` 个百分点；联合终点“安全且准确”达 `45/64 vs 0/64`, $p=5.68\times 10^{-14}$），且小模型 `4B G3`（`47/64 = 73.4%`，较 `4B G1` `39/64` 提升 $p=0.0078$）显著超越无核验 `35B Plain ReAct`（`33/64 = 51.6%`, `+21.9 pp`, $p=0.0288$）。（2）在 `75` 例同账本五阶段神经符号消融（Task 06A）中，零答案泄露的形式公理反例反馈自修正（`R4`）将无覆盖动作力度对齐准确率从 `19/75` 跃升至 `39/75`（35B, $+26.7\text{ pp}$, $p=3.59\times 10^{-5}$）及 `25/75 -> 39/75`（4B），自主证明收敛率由 `12.0%` 升至 `36.0%`（`27/75`），叠加残余安全网（`R5`）后双模型均达 `74/75`（`98.7%`）。（3）在 `91` 例真实历史 T1 回顾性反事实闭环验证（Task 06B）中，安全网终态（`H1–H3`）将历史 `28` 例假阳性（含 `9` 例 `E1`）`100%` 阻断为未定案、确定穿刺精确率由 `66.7%` 升至 `90.5%`，且 `M3` 证书靶向解锁（`H2`）相对全量解锁（`H3`）节省 `38.9%` 非空档案（`121 vs 198`）与 `55.7%` 策略请求（`121 vs 273`），实现 `31/91` 例适用人群重路由与 `8/9` 例 `E1` 病理分级找回；同时揭示了“真实病历多记录疾病状态而非当次就诊管理改变意图”这一关键实证洞察。

- **关键词：** 临床决策智能体；证据缺陷识别；反事实影响分析；三值逻辑门禁；主动信息获取；指南依从性

### 1.3 English Abstract Skeleton

- **Context & Motivation:** Large language model (LLM) agents executing multi-branch clinical practice guidelines (e.g., EAU 2025 prostate cancer biopsy guidelines) frequently fail due to evidence defects, population mismatches, threshold misapplications, and post-evidence reasoning anchoring. Prior generic agent enhancements in CHIMERA plateaued at `63–64/91` accuracy on real T1 encounters, while fixed-evidence self-reflection corrected `0/3` and `0/5` published errors and naive completeness feedback induced `11/34` right-to-wrong false `UNKNOWN` abstentions on Natural68.
- **Real-World Error Attribution (Task 01):** Auditing all `32` union error cases (`82` erroneous judgments across `273` historical runs on `91` encounters) reveals a `97.56%` (`80/82`) unidirectional false-positive biopsy bias, predominantly in prior-cancer re-evaluations (`27/32`). Primary causes are population/scope mismatch (`E2`, `31.71%`) and condition/three-valued misuse (`E3`, `29.27%`), totaling `60.98%`, alongside `E5` ignored visible counterevidence (`18.29%`), `E1` decision-impacting missing evidence (`15.85%`), and `E4` temporal/source contradictions (`4.88%`). Auditing `240` unretrieved section pairs shows `0/65` eligible unretrieved sections contained branch-blocking counterevidence, whereas all `13/82` critical omissions (`9/32` cases) stemmed from view-scope exclusions.
- **Counterfactual Three-Valued Defect Detection (Task 02):** We formulate a three-stage counterfactual three-valued detector (`M3`) combining a population/intent gate, an open-world four-state predicate table (`SATISFIED`, `VIOLATED`, `UNKNOWN`, `CONFLICT`), and a local counterfactual branch-impact analyzer with minimal query certificates. On `104` controlled vignettes (`2,054` missing slots), `M3` achieves `61/61` (`100.00%`) case-level defect recall with `0/43` (`0.00%`) clean false positives, `93/93` (`F1 = 98.41%`, `0.15%` non-impacting FPR) missing-impact discrimination, and `86.89%` five-class primary-code accuracy (vs. `22.95%` free critique `M0`, `21.31%` naive completeness `M1`, and `22.95%` rigid tree `M2`). Retrospectively on `91` real T1 cases (`273` judgments), `M3` recalls `81/82` (`98.78%`) errors while achieving `52/57` (`91.23%`) specificity on supported correct judgments (vs. `0%` for `M0`/`M1`).
- **Targeted Recovery & Three-Valued Proof-Gated Re-Decision (Task 03):** Decomposing failures into `F1` (undetected defect), `F2` (unrecovered/distorted evidence), and `F3` (post-evidence misjudgment), we design `Arm 6` integrating Sufficient-Context Fast Path, step-wise recomputed minimal recovery, `J0`-masked dual-branch re-decision, and a programmatic three-valued proof gate ($\mathcal{G}_{\mathrm{3v}}$). Across `120` cases × `6` arms (`720` trajectories, `691` metered Qwen3.6-35B calls), `Arm 6` improves strict accuracy on `104` benchmark cases from `44/104` (`42.3%`) to `85/104` (`81.7%`; clinical direction agreement `100/104 = 96.2%`; net gain `+41`, McNemar $p=1.041\times 10^{-6}$), recovers `20/20` (`100%`) authorized critical fields with `0` wasted calls, `0` false `UNKNOWN`s, `0` `F2` failures, and `27.9%` fewer LLM calls via fast path—outperforming free reflection (`34/104`), naive completeness (`35/104`), un-gated recovery (`22/104`), and CPGPrompt-style direct tree execution on complex pathology/multi-branch prose (`16/16` vs. `11/16`; overall `85/104` vs. `80/104`, $p=0.0625$). A controlled `75`-case identical-ledger ablation confirms that prompt de-anchoring alone fails (`3/75` vs. `8/75` with `J0` visible), whereas adding $\mathcal{G}_{\mathrm{3v}}$ elevates strict accuracy to `59/75` (`+56` wrong-to-right, `0` regressions).
- **Cross-Cancer Applicability & Cost-Sensitive Triage (Task 04 & Task 08):** Evaluated on colorectal cancer cohorts (`OS n=242`, `NRAS n=323`, 5-fold CV + Fold 0 live 35B/4B), conditional VoI and live active selection do not significantly outperform a global fixed order in overall AUAC on low-dimensional non-branching tabular tasks (all paired 95% CIs include `0`). Nevertheless, structural entailment deduplication reduces redundant queries from `31.6%–41.9%` (`27.9%` for unconstrained 35B) to `0.0%`, VoI early stopping saves `~64%` queries (`2.00` to `0.715`), and missing-aware calibrated predictors cut Brier score on the identical 35B ledger from `0.291` to `0.162–0.164`. Under asymmetric testing costs (`routine=1`, `KRAS/NRAS=\rho \in \{1,5,10\}`), `HGB VoI q75` achieves 95% full-AUROC gain at `2.558` realized cost (`2.9%`/`0.4%` molecular ordering), and in partial-chart triage (`\rho=5, B=6`), `VoI q50` lowers molecular testing from `58.1%` (random) and `19.0%/18.6%` (cheap-first+dedup) to `1.2%` (`LR`) / `0.8%` (`HGB`) with `0.000` AJCC redundancy and no discrimination/calibration loss.
- **Unstructured Prose Stress Test, Axiom Self-Correction & 91-Case Counterfactual Loop (Task 05–07):** (1) On the zero-preparsed-scalar pure-prose benchmark `TextOnly64`, upgrading rigid verbatim verification to ordered clause anchors, adjacent-sentence anaphora resolution, and metadata date inheritance enables `35B G3` to tie ungrounded `G0` (`53/64 = 82.8%`, `+43.8 pp` over pure regex `25/64`) while slashing slot hallucination from `52.7%` to `2.5%` and lifting the joint safe-and-accurate endpoint from `0/64` to `45/64` ($p=5.68\times 10^{-14}$); meanwhile, `4B G3` reaches `47/64` (`73.4%`, vs. `4B G1` `39/64`, $p=0.0078$), outperforming unguarded `35B Plain ReAct` (`33/64 = 51.6%`, `+21.9 pp`, $p=0.0288$). (2) On the 75-case identical-ledger ablation (`Task 06A`), answer-free formal axiom counterexample feedback (`R4`) lifts un-overridden strength-aligned accuracy from `19/75` to `39/75` (`35B`, $+26.7\text{ pp}$, $p=3.59\times 10^{-5}$) and autonomous proof convergence from `12.0%` to `36.0%` (`27/75`; `4B` `32.0%`), reaching `74/75` with the residual safety net (`R5`). (3) Retrospectively on all `91` real T1 encounters (`Task 06B`), the safety-net loop (`H1–H3`) blocks `28/28` historical false positives (`100%`, including `9/9` `E1`), raises determinate biopsy precision from `66.7%` to `90.5%`, and `M3`-targeted archive unlocking (`H2`) saves `38.9%` non-empty sections (`121 vs 198`) and `55.7%` policy slot requests (`121 vs 273`) over full unlocking (`H3`), re-routing `31/91` patient populations while exposing the clinical gap between documented disease state and explicit visit-level management intent.

---

## 二、全书六章详细三级提纲

### 第 1 章 绪论

- **1.1 研究背景与临床决策智能体的可信性挑战**
  - 1.1.1 循证医学与临床实践指南（CPG）对高风险诊疗决策（以前列腺癌活检管理 EAU 2025 为例）的严格约束
  - 1.1.2 从静态检索增强（RAG）到工具调用型临床推理智能体（ReAct）的演进及“证据—推理—行动”脱节隐患
- **1.2 研究动机：前期 CHIMERA 通用机制探索的准确率平台期**
  - 1.2.1 历史真实队列与开发探索结果汇总（引用 `表 1-1`、`图 1-1`）：在 91 例真实前列腺癌穿刺决策队列（T1）上，共享计划固定顺序（Fixed `64/91`）、自适应计划（Adaptive `64/91`）与冻结配置规划 ReAct（Final Profile `63/91`）陷入 `63~64/91` 准确率平台期；C 线历史派生对比均停留在 `22/30`（`0/30` 翻转）
  - 1.2.2 既有通用纠错机制的双重瓶颈：固定证据自我反思在历史探索（`0/3`）与扩样（`0/5`）中零纠错；`Natural68` 基线（`34/68`）接入传统恢复与完整性检查（`full_integrate` 历史运行 `intercept/feedback/recovery`）后虽能救回部分错判（恢复臂 `+26` 错转对），却因不加区分地暴露非关键缺项而诱发 `17/12/11` 次“原判正确转为假 `UNKNOWN`”的严重退步
- **1.3 核心科学问题拆解**
  - 1.3.1 问题一（Q1/Q2，归因定位）：临床决策智能体的错判究竟源于信息未送达、还是人群错配与条件消费失灵？未取报告中究竟多大比例包含足以翻转决策的真实反例？
  - 1.3.2 问题二（缺陷识别）：如何在开放世界下准确识别真正决定当前分支的证据缺陷与缺失字段，同时避免在证据已充分或非影响缺项上乱报警？
  - 1.3.3 问题三（恢复与复判）：如何将纠错过程解耦为“缺陷发现（F1）—定向恢复（F2）—充分复判（F3）”，打破原判锚定与固有动作偏好，并正面厘清“智能体自适应核验 vs CPGPrompt 直接规则树执行”的真实优劣边界？
  - 1.3.4 问题四（适用边界）：当任务从多分支临床指南切换至低维单调的跨癌种结构化表格预后任务（NRAS 结直肠癌 OS/NRAS）时，主动取证、结构去冗余与概率校准各自的有效性边界何在？
- **1.4 本文主要研究内容与创新点**
  - 1.4.1 建立首个经底层原件与工具回执逐项核验的真实 T1 临床决策错误归因体系（E1–E5）及 240 项未取栏目审计基准
  - 1.4.2 提出三阶段反事实三值证据缺陷识别方法（M3），以人群路由门、四态谓词表与局部反事实分支影响判别实现零干净误报与高精度影响型缺项检出
  - 1.4.3 构建决策影响驱动的最小补证、快速放行、屏蔽初判双分支复判与三值程序化证明门禁（$\mathcal{G}_{\mathrm{3v}}$）协同框架，并揭示去锚定 Prompt 与程序门禁的因果贡献分离
  - 1.4.4 通过结直肠癌预后跨癌种受控实验，科学界定主动选择策略的适用条件与“去冗余+早停+校准”的不变增益
- **1.5 论文组织结构与各章衔接关系**

### 第 2 章 相关工作与理论基础

- **2.1 临床实践指南的结构化表示与规则执行**
  - 2.1.1 临床指南计算机化建模演进（GLIF/ Arden Syntax 到 LLM 辅助树抽取）
  - 2.1.2 CPGPrompt 与 MedGUIDE 代表性范式剖析：直接槽位抽取＋闭合决策树执行的优势及面对长散文否定条件、跨路径状态混淆时的提取失真脆弱性
- **2.2 主动临床信息获取与上下文充分性判断**
  - 2.2.1 交互式临床问询与序贯取证（MediQ 等）：追问机制与信息价值（VoI）估计
  - 2.2.2 上下文充分性判定（Sufficient Context）：区分“证据不足需拒答/补证”与“证据已足但消费失效”，以及避免过度保守弃答的理论界定
- **2.3 开放世界三值逻辑推理与多源冲突处理**
  - 2.3.1 ProofWriter 开放世界推理原则：拒绝封闭世界假设（不将“未观测”视作“假”）
  - 2.3.2 面向临床多源时序账本的四态扩展（`SATISFIED` / `VIOLATED` / `UNKNOWN` / `CONFLICT`）及非影响缺项的短路消解特性
- **2.4 外部证据核查、自我纠错与医疗推理锚定瓶颈**
  - 2.4.1 通用归因与验证纠错框架（RARR、CoVe）：检索验证与事实重写在规则密集型多分支临床决策中的局限
  - 2.4.2 医疗 LLM 自我纠错与锚定偏倚（Tariq 等）：静态反思为何在无新证据或无显式门禁约束下难以推翻错误初判
- **2.5 本章小结与本文方法定位对比**

### 第 3 章 临床决策智能体真实错误归因分析（对应 Task 01）

- **3.1 历史真实 T1 队列与多臂可复现审计协议**
  - 3.1.1 91 例真实队列标签分布（阳性 `56` 例、阴性 `35` 例）与三臂历史配置（Fixed `s4_shared_plan_performance_20261115_v2r1`、Adaptive `s4_shared_plan_performance_20261115_v2r1`、Final Profile ReAct `challenge_final_profile_20261204`）的视图与工具权限差异（M/P/L vs N/B）
  - 3.1.2 伪编号溯源、输入视图快照锁定（`runtime_worker[01].json` 与冻结在线请求）及分级复核边界
- **3.2 错例总体分布与单向假阳性偏倚规律**
  - 3.2.1 混淆矩阵与跨臂错误结构（引用 `表 3-1`、`图 3-1`）：三臂准确率分别为 `64/91`、`64/91`、`63/91`，三臂并集错例 `32` 例（`82` 次错判），其中三臂共同错例 `24` 例、全对 `59` 例
  - 3.2.2 极端单向误判特征：`80/82`（`97.56%`）次错判与 `30/32` 错例为假阳性过度推荐活检（Fixed `26/27=96.30%`、Adaptive `26/27=96.30%`、ReAct `28/28=100.00%`）；场景高度集中于已确诊后复评（`27/32`，含明确主动监测 `2` 例），其余为既往阴性复评 `4/32` 与初诊随访 `1/32`
- **3.3 五类可核验错误归因体系（E1–E5）与主次码统计**
  - 3.3.1 E1（决策影响型证据缺失）、E2（指南检索或适用范围错配）、E3（条件误用或未知按已确定处理）、E4（时序或多源证据矛盾）、E5（决定性事实已见后推理失效）的可核验判定准则与主次编码优先级
  - 3.3.2 全部 `82` 次错判与 `32` 代表病例统计结果（引用 `表 3-2`、`图 3-1`）：E2（`26/82=31.71%`，另有 `43` 次次码）与 E3（`24/82=29.27%`）合计占主因 `60.98%`；E5 占 `15/82`（`18.29%`）、E1 占 `13/82`（`15.85%`）、E4 占 `4/82`（`4.88%`）
- **3.4 240 项未取栏目底层原件核查：合法未取 vs 视图外阻断**
  - 3.4.1 逐字段—错判组合回查协议（区分已核实影响、无阻断反例与空/无实质报告）
  - 3.4.2 核心实证发现（引用 `表 3-2`、`图 3-1`）：`240` 项未取组合中 `217` 项有内容但无阻断反例、`10` 项无实质报告、仅 `13` 项含关键反例；在 `65` 次至少有一项授权栏目未送达的错判中，**`0/65`** 含可阻断原分支的合法遗漏；全部 `13/82`（`9/32` 例）关键缺失均属于历史权限/视图范围排除（R 的旧病历 N `5` 项与分级 B `4` 项，F/A 的分级 B 各 `2` 项）
  - 3.4.3 指南检索交付核查：F/A/R 分别仅 `2/27`、`2/27`、`0/28` 次收到对应分支正文线索，其余为未查询（`10/27`、`16/27`、`26/28`）或返回缺正文线索
- **3.5 历史固定证据反思与开发对照失灵剖析**
  - 3.5.1 Final Profile 线上内部反思未触发（`91/91`、`0` 例字段改动）及独立固定证据反思试验统计（引用 `表 3-3`）：探索批 `0/3`、重决策扩样 `0/5`（Off 与反思均 `5/10`）、程序门禁对照（原反思 `0/3` 错转对且 `1/3` 对转错，加条件校验拦截至 `0/3` 对转错）
  - 3.5.2 写回绑定失败、无独立条件支撑（先独立复判后比对 `J0` 的 `3` 次改向提议中 `2` 次缺独立支持、`1` 次监测条件未知）与 `P0` 独立合成集普通 ReAct（`24/42`，`13` 例参考 `UNKNOWN` 全部强行定案）的失败共振
- **3.6 本章小结：向任务 02 与任务 03 传递的三项设计约束**

### 第 4 章 基于反事实分支阻断判定的三值证据缺陷识别方法（对应 Task 02）

- **4.1 方法设计目标与三阶段总体框架**
  - 4.1.1 针对性解决两大历史难题：消除自由反思（M0）的全面误报与朴素规则检查（M1）的“非影响缺项乱报警”，同时弥补闭合树（M2）在长散文提取与多分支并列中的漏检
  - 4.1.2 仅接收患者当前交付视图 $V$ 与冻结初判 $J_0$ 的严格边界与保守字面校验提取机制
- **4.2 三阶段反事实三值识别方法（M3）形式化建模**
  - 4.2.1 第一阶段：结构化与字面引句校验提取（`extract_observations`）及五分类人群与意图路由门（`PopulationGate`：`INITIAL_DIAGNOSTIC`、`REPEAT_POST_NEGATIVE`、`KNOWN_CANCER_SURVEILLANCE`、`KNOWN_CANCER_CONFIRMED_MANAGEMENT`、`LIMITED_LIFE_EXPECTANCY_STOP`）
  - 4.2.2 第二阶段：开放世界四态谓词条件表（`ThreeValuedConditionTable`：`SATISFIED`、`VIOLATED`、`UNKNOWN`、`CONFLICT`）与 EAU 2025 分支规则投影（含 §5.1.4、§5.5.7、§5.7.1、§6.2.1.b 及 §6.3 就诊意图投影）
  - 4.2.3 第三阶段：有限等价域上的短路相容补全空间 $\mathcal{C}(S)$、局部反事实分支影响判别器（`CounterfactualImpactAnalyzer`）、最小充分查询证书 $\mathcal{Q}^*(S)$ 与 E1–E5 多标签归因规则
- **4.3 受控患者级主基准与封存分层实验（实验 2A）**
  - 4.3.1 数据集构建与对比方法（M0 自由反思、M1 朴素规则完整性、M2 CPGPrompt 式闭合树检查、M3 本文方法）：主基准 `overall104`（`Natural68` = `P0_dev42` + `extended26`，`Sealed_MultiBranch36` = `archived_sealed20` + `controlled_pathology16`，另有排除 3 例 AUA 范围审计后的 `EAU_only_heldout33` 及补充 `sealed_overflow3`）与 `2,054` 个未观测字段槽位（`93` 项影响型、`1,961` 项非影响型）
  - 4.3.2 病例级缺陷检测性能（引用 `表 4-1`、`图 4-1`）：M3 在 `overall104` 上取得 `61/61`（`100.00%`）召回与 `0/43`（`0.00%` FPR）干净误报（`F1=100.00%`），在全部子分层均保持 `100%` 检出与 `0%` 误报；对比 M0（`F1=73.94%`, `FPR=100.00%`）、M1（`F1=80.00%`, `FPR=39.53%`）、M2（`F1=86.73%`, `FPR=6.98%`）
  - 4.3.3 缺失字段影响判别（引用 `表 4-2`、`图 4-1`）：M3 找回 `93/93`（`100.00%`）影响型缺项，非影响型误报仅 `3/1,961`（`0.15%`，全出自 `P0D-020` 无 MRI 双路径保留），`F1=98.41%`（在 `Sealed_MultiBranch36` 达 `100.00%`）；显著超越 M0（`14.23%`）、M1（`53.21%`）与 M2（`69.39%`，漏掉 `42/93` 关键缺项）
  - 4.3.4 五类主缺陷细粒度分类与 35B 推理成本对账（引用 `表 4-3`）：M3 在 `overall104` 主码准确率 `86.89%`（全样本 `92.31%`），远高于 M0（`22.95%`）、M1（`21.31%`）与 M2（`22.95%`）；输入 token 仅为 M0 的 `30.5%`（`62,898` vs `206,117`）
- **4.4 历史真实 T1 全队列回顾性验证（实验 2B）**
  - 4.4.1 历史 `91` 例（`273` 次发布判断：`82` 错判 + `191` 正确）与配对 `32` 对子集评估协议及保守支持性分层筛查（已支持 `57`、决定条件缺失 `114`、待核定 `6`）
  - 4.4.2 召回与分层特异度对比（引用 `表 4-4`、`图 4-2`）：M3 召回 `81/82`（`98.78%`）历史错判与 `31/32` 错例（仅漏 `PT-pseudo_562159dc2cc6` Fixed 臂），在已支持正确判断分层实现 `52/57`（`91.23%`）特异度，远优于 M1 与 M0（`0/57` 与 `0/3`）；并按 E1–E5 主码与历史臂分开报告覆盖率
- **4.5 典型案例机理与局限性分析**
- **4.6 本章小结**

### 第 5 章 决策影响驱动的定向证据恢复与三值门禁重新决策（对应 Task 03 + Task 04 边界）

- **5.1 临床纠错失败的三阶段互斥归因模型（F1 / F2 / F3）**
  - 5.1.1 F1（未发现原判缺陷或错误认证充分性）、F2（授权关键证据未恢复、提取失真或阻塞未弃答）、F3（证据完备后仍误判、锚定或假 `UNKNOWN`）的可观测轨迹编码定义
- **5.2 决策影响驱动恢复与三值门禁复判架构（Arm 6）**
  - 5.2.1 充分上下文快速放行机制（`is_fast_path`）：零缺陷、零影响缺项、零影响冲突且支路证明与 $J_0$ 一致时直接保留 $J_0$（零增量调用、零误改风险）
  - 5.2.2 最小反事实证书驱动的按步定向恢复（`RecoveryTools.targeted`）：依当前账本覆盖最小查询集的频次排序选字段，每次工具返回后实时重算分支影响并支持短路早停，遇 E2 时按人群补充指南单元
  - 5.2.3 屏蔽 $J_0$ 的双分支结构化复判与程序化三值证明门禁（`consistency_gate`）：动作精确码、理由方向、引用分支、三值支路状态与推荐强度五重校验及确定性回退（`proof_fallback`）
- **5.3 受控患者级主基准六臂对比实验（Overall 104 / Natural68 / Sealed_MultiBranch36）**
  - 5.3.1 六臂实验设计：Arm 1 原始基线 $J_0$、Arm 2 CPGPrompt 式直接规则执行、Arm 3 自由反思恢复、Arm 4 M1 完整性反馈、Arm 5 M3 补证（$J_0$ 可见、无门禁）、Arm 6 本文完整方法（`120` 例 × `6` 臂 = `720` 条轨迹，`691` 次本地 Qwen3.6-35B 生成，总计 `1,194,420` 输入 token、`61,899` 输出 token、`0` 格式错误）
  - 5.3.2 核心准确率、净纠错增益与三值校准（引用 `表 5-1`、`表 5-3`、`图 5-1`）：Arm 6 在合并 `104` 例上将严格动作准确率由 `44/104 (42.3%)` 提升至 `85/104 (81.7%)`，方向一致率达 `100/104 (96.2%)`，净增益 `+41`（`56` 错转对、`15` 对转错，McNemar $p=1.041\times 10^{-6}$），合理 `UNKNOWN` `32` 例、假 `UNKNOWN` `0` 例，全面显著超越 Arm 3（`34/104`）、Arm 4（`35/104`）与 Arm 5（`22/104`）
  - 5.3.3 取证效率、成本与 F1/F2/F3 剩余错误消解（引用 `表 5-2`、`图 5-2`）：Arm 6 补回全部 `20/20`（`100%`）授权关键缺项且非影响/浪费调用均为 `0` 次；快速放行 `29/104` 例节省 `27.9%` LLM 请求（`75` vs `104`）；剩余错误 `19` 例中 **F2 降至 `0`**（`F1/F2/F3 = 3/0/16`，对比 Arm 5 `0/31/51`、Arm 4 `11/25/33`、Arm 3 `23/21/26`）
- **5.4 关键机制消融、历史固定证据校准与 CPGPrompt 边界对比**
  - 5.4.1 科学发现 A——去锚定 Prompt 不足以解决 F3，三值证明门禁是决定性机制（引用 `表 5-4`、`图 5-2`）：在取证轨迹逐字节相同的 `75` 例复判队列上，Arm 5（$J_0$ 可见）原始候选仅 `8/75` 正确（已有 MRI 时误选 `MRI_FIRST` 为 `31/75`、总 `38/75`；全量 `104` 例为 `40/104`），Arm 6 屏蔽 $J_0$ 后门禁前原始候选仅 `3/75` 正确（已有 MRI 时误选 `MRI_FIRST` 为 `40/75`、总 `48/75`；全量 `104` 例亦为 `40/104`，$\Delta\mathrm{Acc}=-6.7\%$，`95% CI [-14.7%, +1.3%]`, $p=0.1797$），接入三值证明门禁后跃升至 `59/75`（`+56` 错转对、`0` 对转错，McNemar $p=2.776\times 10^{-17}$；75 次复判门禁回退 `69` 次，其中 `57` 次改动作、`12` 次核验弱推荐用语；与 `29` 例快速放行中的 `26/29` 正确合并达 `85/104`）
  - 5.4.2 科学发现 B——正面对比 CPGPrompt 式直接规则执行（Arm 2）的适用边界（引用 `表 5-1..5-3`、`图 5-1`）：在规范化槽位为主的 `Natural68` 上两臂严格一致（均为 `53/68 = 77.9%`，方向 `65/68`），但 Arm 6 消除浪费调用（`0` vs `2`）且减少 `32.4%` LLM 请求（`46` vs `68`）；在复杂散文与多分支组 `Sealed_MultiBranch36` 上 Arm 6 显著领先（`32/36 = 88.9%` vs `27/36 = 75.0%`，方向 `35/36` vs `29/36`，组内假 `UNKNOWN` `0` vs `6`；其中病理多分支子组 `B_Pathology16` 达 **`16/16` vs `11/16`**，假 `UNKNOWN` `0` vs `5`），原因在于一次性槽位提取易丢失否定管理条件或混淆“从未活检”与“既往阴性”
  - 5.4.3 历史真实 T1 固定证据 `13` 例（探索 `3` 例 + 扩样 `10` 例）三值校准（引用 `表 5-4`）：0 预算下 Arm 6（及 Arm 2）实现 `13/13` 固定视图校准（`12` 例分支阻断输出合理 `UNKNOWN`、`1` 例 `T1-N09` 确定 `BIOPSY`），在未伪造证据前提下消除全部 `12` 例欠证确定性猜测（Arm 3/4/5 均为 `1/13`）
- **5.5 代表性恢复、门禁拦截与边界失败案例剖析**
- **5.6 跨癌种结构化预后任务（NRAS 结直肠癌 OS/NRAS）的适用边界、结构去冗余与校准验证（对应 Task 04）**
  - 5.6.1 数据治理、严格零泄露切分与任务资格边界：`OS` 60 月地标二分类（`n=242`, `69` 死亡事件 `28.5%`；排除 2 例日历异常 `n=240`）、`NRAS` 分类（`n=323`, `165` 正类），隔离未确认极性字段（`BRAF=1` 占 `321/323`、`MMR=1` 占 `319/323`）及阻断任务（`guideline_decision` / `multimodal_wsi_agent` 均为 `BLOCKED`）
  - 5.6.2 简单基线、信息上界与冷启动取证实验 4A（引用 `表 5-5`、`图 5-3`）：`nras_clinicopathology` 无分子下近似随机（最高 AUROC `0.528`，全临床病理 LR `0.506` / HGB `0.472`），加入 `KRAS` 退化为单变量跳变（`+0.21~0.22`）；在 Task 04 全表 `720` 曲线点中的 `os_prognosis` 五折冷启动（`160` 曲线点）上，条件 VoI 相对全局固定顺序无显著 AUROC 优势（LR $\Delta\mathrm{AUAC}=0.003\;[-0.029, 0.038], p=0.836$；HGB $\Delta\mathrm{AUAC}=0.005\;[-0.030, 0.039], p=0.770$），确立“低维无分支单调表格任务上全局固定序已近最优”的方法适用边界
  - 5.6.3 异质部分病历补证实验 4B 与 Fold 0 本地 35B 实测（`184` 试次、`316` 请求，引用 `表 5-6`、`图 5-3`）：虽排序增益有限，本文结构化原理仍产生三项可迁移工程收益——（a）AJCC 结构蕴涵去冗余将 `B=2` 查询冗余率从全局固定的 `41.9%`（LR）/ `31.6%`（HGB）及 35B 无约束的 `27.9%`（`17/61` 次）彻底降至 **`0.0%`**；（b）VoI 早停将平均查询节省约 `64%`（LR `2.00 -> 0.715`，HGB `2.00 -> 0.880`）；（c）同一 35B 观测账本上缺失感知校准预测器将 Brier 从 35B 直接输出的 `0.291` 降至 `0.164`（LR, $\Delta=0.127\;[0.048, 0.212]$）与 `0.162`（HGB, $\Delta=0.129\;[0.049, 0.214]$）
  - 5.6.4 非对称临床检查成本下的帕累托权衡与部分病历分子分流（对应 Task 08，引用 `表 5-10`、`图 5-6`）：设定常规病理成本 $c=1$ 与 KRAS/NRAS 单基因检测成本 $c=\rho \in \{1, 5, 10\}$，在实验 8A（`n=242`）上检验冷启动 `AUCPC` 与 `95%` 改善达标成本（$\rho=5$ 时 LR 不早停 VoI 相对随机 $\Delta\mathrm{AUCPC\_AUROC}=0.035\;[0.009, 0.059], p=0.0120$；HGB `VoI 早停 q75` 在 $\rho=5, 10$ 均仅以 `2.558` 实耗达标且分子送检率降至 `2.9%` 与 `0.4%`，但总体 `AUCPC` 相对成本盲 FI 或便宜优先+去冗余无显著优势）；在实验 8B 部分病历分子分流（$\rho=5, B=6$）中，`VoI 早停 q50` 将分子送检率由随机 `58.1%` 与便宜优先+去冗余 `19.0%/18.6%` 进一步压低至 `1.2%`（LR）/ `0.8%`（HGB）且保持 `0.000` AJCC 冗余（Fold 0 `35B/4B` 均在初始账本主动停答 `0.0%` 送检）
- **5.7 纯非结构化临床文本压力基准、跨模型规模与分句句窗引文核验（对应 Task 05 + Task 07，引用 `表 5-7`、`图 5-4`）**
  - 5.7.1 零预解析标量基准 `TextOnly64` 设计：四层压力集（P1 推导量与单位、P2 否定/限定与既往史、P3 已确诊癌/病理/主动监测、P4 跨报告冲突与不可恢复缺口，每层 `16` 例，共 `64` 例、`576`/`640` 次运行）与纯符号正则对照
  - 5.7.2 跨规模神经符号对比与“严格准确率 vs 槽位幻觉”权衡（Task 05）：`35B G1`（`50/64`）较纯符号正则（`25/64`）提升 `+39.1 pp`（$p=4.17\times 10^{-7}$）且将一次闭树 `G0` 的 `52.7%` 槽位幻觉率压低至 `2.7%`，但刚性逐字引文在省略拼接、邻句指代与单次 PSA 缺日期上诱发 `35B 14/47`、`4B 25/47` 假 `UNKNOWN`
  - 5.7.3 有序分句锚点、邻句指代蕴涵、报告日期继承与靶向补抽（Task 07）：零新请求离线回放 `G2a` 恢复 `35B 3/14` 与 `4B 7/25` 假 `UNKNOWN`；在线分句句窗 `G2b/G3` 使 `35B` 严格准确率升至 **`53/64 (82.8%)`**（较纯正则 `+43.8 pp`、幻觉率 `2.5%`、P3 关键报告召回 `5/11 -> 11/11`、联合终点“安全且准确”由 `G0` `0/64` 跃升至 **`45/64`**, $p=5.68\times 10^{-14}$），并使 **`4B G3` 达到 `47/64 (73.4%)`**（较 `4B G1` `39/64` 提升 `+12.5 pp`, $p=0.0078$），显著超越无核验 **`35B Plain ReAct`（`33/64 = 51.6%`, `+21.9 pp`, $p=0.0288$）**
- **5.8 先证后判、形式公理反例自修正与 91 例真实 T1 回顾性反事实闭环验证（对应 Task 06，引用 `表 5-8`、`表 5-9`、`图 5-5`）**
  - 5.8.1 EAU 2025 推荐强度三口径审计（Task 06A 前置）：剖析 Task 03 `19` 例剩余错误中 `15` 例初诊 `BIOPSY vs CONSIDER_BIOPSY` 粒度差异，并行报告冻结原标签、研究动作力度对齐（Weak/Strong 与行动强度投影）与 EAU 字面强度对齐三套基准
  - 5.8.2 `75` 例同账本五阶段消融（`R1–R5`）：`R3` 单靠先证后判不提升收敛（35B `9/75`）；引入零答案泄露形式公理（`A0–A6`）反例反馈自修正（`R4`）后，35B 力度对齐准确率从 `19/75` 跃升至 **`39/75`**（`+26.7 pp`, $p=3.59\times 10^{-5}$）、4B 从 `25/75` 升至 **`39/75`**（`+18.7 pp`, $p=1.22\times 10^{-4}$），自主证明收敛率分别提升至 `36.0% (27/75)` 与 `32.0% (24/75)`，叠加残余安全网（`R5`）双模型均达 **`74/75`（`98.7%`；EAU 字面 `63/75`，冻结 `59/75`）**
  - 5.8.3 `91` 例真实历史 T1 回顾性反事实验证（`H0–H3`，Task 06B）：安全网终态（`H1–H3`）将 `H0` 全部 **`28/28`** 例假阳性（含 `9/9` 例 `E1` 权限排除）`100%` 阻断为审慎 `UNKNOWN`，确定穿刺精确率由 **`66.7%` 升至 `90.5%`**（`19/21`）；`M3` 证书靶向解锁（`H2`）相对全量解锁（`H3`）节省 **`38.9%`** 新非空档案（`121 vs 198`）与 **`55.7%`** 策略请求（`121 vs 273`），完成 **`31/91`** 例适用人群重路由与 **`8/9`** 例 `E1` 组织学分级找回，并揭示“历史真实档案多记载疾病状态而未显式陈述当次就诊管理改变意图”的真实临床鸿沟
- **5.9 本章小结：多维适用域矩阵（结构化槽位 vs 纯文本病历；多分支临床指南 vs 非对称成本表格预后）**

### 第 6 章 总结、有效性与局限性讨论及未来工作

- **6.1 全文研究工作总结**
- **6.2 有效性威胁与局限性讨论（诚实边界声明）**
  - 6.2.1 内部效度与标注局限：Task 01 真实错例归因与 Task 02/03 固定证据参考为单人已知标签回顾性编码；历史 `32` 并集错例中 **`24/32`** 存在就诊意图或临床参考边界不确定性（如旧片可比性、患者偏好、监测间期），独立临床专家盲审（A/B 审计）尚待完成
  - 6.2.2 规则同源性与推荐强度粒度局限：Task 02–07 的方法与参考共用同一 EAU 2025 条件投影（特别是 §6.3 已确诊再取材意图投影）；Task 06 进一步揭示了冻结参考中 `15` 例 `BIOPSY vs CONSIDER_BIOPSY` 推荐强度粒度与 EAU §5.5.7 原文 `Weak/Strong` 分级之间的口径张力
  - 6.2.3 模型、纯文本规则覆盖与真实病历状态—意图鸿沟：实测集中于单种子（`seed=319`）与 `Qwen3.6-35B` / `Qwen3.5-4B` 两档本地量化模型；Task 05/07 的分句句窗核验基于有限英文规则模式且 `G3` 补抽受限于低带值输出率，而 Task 06B 表明在真实 EHR 中补回历史分级（`8/9` 例）仍可能因缺乏显式当次管理改变意图（`management_changing_indication`）而稳健停留于 `UNKNOWN`
  - 6.2.4 跨癌种非对称成本任务的统计功效与时序缺口：Fold 0 仅 `46` 例（`10` 阳性事件），Task 08 `35B/4B` 现场模型在当前提示下全部初始停答导致无法辨识分期特异送检策略；`NRAS` 数据集仍缺少书面确认的 $T_0$ 起点、死因口径及单基因按序计费 vs 同步 `KRAS/NRAS` panel 计费的真实临床时序
- **6.3 未来研究展望**
  - 6.3.1 联合泌尿外科/肿瘤科独立专家的双盲临床审查与真实电子病历（EHR）前瞻性影子部署（着重解决“疾病状态 vs 当次就诊管理意图”的结构化采集）
  - 6.3.2 面向开放语义抽取的鲁棒神经符号对齐（泛化分句指代与多轮公理自修正）及多模型/多指南版本自适应规则编译
  - 6.3.3 面向多模态临床证据（影像/WSI 病理切片/panel 分子检测）的成本敏感可验证反事实问询与风险校准融合

---

## 三、核心方法数学形式化与伪代码章节草稿（可直接入第 4、5 章正文）

> 以下符号体系与实现模块 [guideline_engine.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/thesis_methods/guideline_engine.py)、[defect_detectors.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/thesis_methods/defect_detectors.py) 及 [recovery_redecision.py](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/src/thesis_methods/recovery_redecision.py) 保持严格一致。

### 3.1 形式化定义：证据账本、人群门与四态谓词表（入第 4 章 `4.2` 节）

**定义 1（受限临床视图与多源时序状态账本）**
设临床决策时点的可控患者交付视图为 $V = (c_{\mathrm{ctx}}, U, \mathcal{R}, \mathbf{f}, \mathcal{T}_{\mathrm{raw}}, \mathcal{N})$，分别表示就诊上下文字符串 $c_{\mathrm{ctx}}$、首屏结构化摘要 $U$、已送达报告集合 $\mathcal{R}$、结构化事实字典 $\mathbf{f}$、PSA 时序列表 $\mathcal{T}_{\mathrm{raw}}$ 及临床病历文本 $\mathcal{N}$。记临床建模词表为 $\mathcal{X} = \{X_1, \dots, X_d\}$（共 `27` 个基本布尔与数值变量及 `psa_series`），每个变量 $X_j \in \mathcal{X}$ 具有有限等价划分域 $\mathcal{D}_j$（即源码 `DOMAINS`，如 $\mathcal{D}_{\text{pirads}} = \{1,2,3,4,5\}$，$\mathcal{D}_{\text{psad}} = \{0.05, 0.10, 0.15, 0.20, 0.24\}$，$\mathcal{D}_{\text{prior\_gleason\_grade}} = \{1,2,3,4,5\}$，布尔变量 $\mathcal{D}_j = \{\mathsf{False}, \mathsf{True}\}$）。

定义**保守字面验证提取算子** $\mathrm{Extract}(V, W) \mapsto (c_{\mathrm{ctx}}, \mathcal{O}, \mathcal{T}_{\mathrm{PSA}})$，其中 $W: \mathcal{X} \rightharpoonup \Sigma^*$ 为模型提出的原文引句映射。仅当引句 $w = W(X_j)$ 满足字面子串匹配 $w \sqsubseteq \mathrm{Text}(V)$ 且通过对应字段解码器 $\phi_j(w) \neq \bot$ 时方才纳入观测集。对于带时间戳的重复观测 $\{(t_i, v_i)\}_{i=1}^m$，按最新可比时间点保留未解决分歧值集（对应 `_dated_values`）：
$$
\mathcal{O}(X_j) = \mathrm{dedup}\!\left(\left\{ v_i \;\middle|\; (t_i, v_i) \in \mathrm{Obs}_j(V, W),\; t_i = \bot \lor t_i = \max_{(t', \cdot)\in \mathrm{Obs}_j,\; t'\neq\bot} t' \right\}\right) \subseteq \mathcal{D}_j.
$$
由此构造当前可审计状态账本 $S = (c_{\mathrm{ctx}}, \mathcal{O}, \mathcal{T}_{\mathrm{PSA}}, \mathcal{P}_{\mathrm{perm}}, \mathbf{b})$，其中 $\mathcal{P}_{\mathrm{perm}} \subseteq \mathcal{X}$ 为授权可查字段集，$\mathbf{b} = (b_{\mathrm{pat}}, b_{\mathrm{gl}})$ 为患者工具与指南工具剩余预算。

**定义 2（人群与就诊意图路由门）**
设五类规范化临床人群路径与未定态构成集合 $\mathbb{P} = \{\mathsf{INITIAL}, \mathsf{REPEAT}, \mathsf{SURVEILLANCE}, \mathsf{MANAGEMENT}, \mathsf{STOP}\}$ 与 $\mathbb{P}^+ = \mathbb{P} \cup \{\mathsf{KNOWN\_CANCER}, \mathsf{UNKNOWN}\}$。
1. 在任意完整赋值（或短路路径）$c$ 下，确定性路由门 $\mathrm{Gate}_{\mathrm{pop}}(c_{\mathrm{ctx}}, c) \in \mathbb{P}$（对应 `PopulationGate.route`）依以下优先级判定：
   - 若已确诊（$\text{prior\_biopsy\_positive}(c) = \mathsf{True}$ 或 $c_{\mathrm{ctx}}$ 属 `known_cancer`），当 $\text{advanced\_disease}(c)=\mathsf{True}$、$\text{high\_grade\_confirmed}(c)=\mathsf{True}$、$\text{prior\_gleason\_grade}(c) \ge 3$ 或 $(\text{prior\_gleason\_grade}(c)=2 \land \neg\text{favorable\_intermediate}(c))$ 时路由至 $\mathsf{MANAGEMENT}$，否则路由至 $\mathsf{SURVEILLANCE}$；
   - 若为早期筛查情境且 $\text{poor\_performance}(c)=\mathsf{True}$ 或 $\text{years\_life\_expectancy}(c) < 15$，路由至 $\mathsf{STOP}$；
   - 若为既往阴性活检复评，路由至 $\mathsf{REPEAT}$；否则路由至 $\mathsf{INITIAL}$。
2. 在反事实补全前的部分观测 $\mathcal{O}$ 下，粗粒度路由门 $\mathrm{Gate}_{\mathrm{coarse}}(c_{\mathrm{ctx}}, \mathcal{O}) \in \mathbb{P}^+$（对应 `PopulationGate.coarse`）仅对唯一见证的路径定案；若已确诊但分级尚未能区分 $\mathsf{MANAGEMENT}$ 与 $\mathsf{SURVEILLANCE}$，保留中间汇总态 $\mathsf{KNOWN\_CANCER}$。

**定义 3（四态开放世界谓词条件表）**
对于任意原子指南条件 $p = (X_j, \mathrm{op}, \theta)$（其中 $\mathrm{op} \in \{=, <, \ge, >\}$，$\theta$ 为指南临界值），定义四态开放世界真值算子 $\tau(p \mid S) \in \{\mathsf{SATISFIED}, \mathsf{VIOLATED}, \mathsf{UNKNOWN}, \mathsf{CONFLICT}\}$（对应 `ThreeValuedConditionTable.state`）：
$$
\tau(p \mid S) = \begin{cases}
\mathsf{UNKNOWN}, & \text{if } \mathcal{O}(X_j) = \emptyset, \\
\mathsf{CONFLICT}, & \text{if } \left|\left\{ \mathrm{op}(v, \theta) \mid v \in \mathcal{O}(X_j) \right\}\right| > 1, \\
\mathsf{SATISFIED}, & \text{if } \left\{ \mathrm{op}(v, \theta) \mid v \in \mathcal{O}(X_j) \right\} = \{\mathsf{True}\}, \\
\mathsf{VIOLATED}, & \text{if } \left\{ \mathrm{op}(v, \theta) \mid v \in \mathcal{O}(X_j) \right\} = \{\mathsf{False}\}.
\end{cases}
$$
该定义严格遵循开放世界原则（缺失绝不坍缩为否定），并将同时间或不可分先后的跨来源数值分歧保留为显式 $\mathsf{CONFLICT}$，而不强制择一覆盖。

### 3.2 形式化定义：相容补全空间、反事实影响判定与最小证书（入第 4 章 `4.2` 节）

**定义 4（规则叶节点映射与短路相容临床补全空间）**
记规范临床动作集合为 $\mathbb{A} = \{\mathsf{BIOPSY}, \mathsf{CONSIDER\_BIOPSY}, \mathsf{DEFER\_AND\_MONITOR}, \mathsf{NO\_REPEAT\_DIAGNOSTIC\_BIOPSY}, \mathsf{STOP\_EARLY\_DIAGNOSIS}, \mathsf{MRI\_FIRST}, \mathsf{UNKNOWN}\}$。给定完整（或无缺项阻塞的）局部赋值路径 $\sigma: \mathcal{X}_{\sigma} \to \bigcup \mathcal{D}_j$，指南规则引擎 $\mathcal{E}_{\mathrm{EAU}}$（对应 `_choose`）确定唯一终点 $\mathcal{A}(\sigma) = (\mathrm{pop}(\sigma), \mathrm{act}(\sigma), \mathrm{br}(\sigma)) \in \mathbb{P} \times \mathbb{A} \times \mathcal{B}$，定义端点投影 $\mathrm{end}(\sigma) = (\mathrm{pop}(\sigma), \mathrm{act}(\sigma))$。

在状态账本 $S$ 下，若路径 $\sigma$ 满足：（i）对所有已按单值观测的字段 $\sigma(X_j) \in \mathcal{O}(X_j)$；（ii）当 $\mathcal{O}(X_j)=\emptyset$ 且非可选意图阻断项（或处于反事实探索模式 `explore_optional=True` 下）时，按短路求值顺序仅对可达谓词需求变量从 $\mathcal{D}_j$ 取值分支；则称 $\sigma$ 为 $S$ 的一条**相容短路临床补全**。全体相容补全构成有限空间 $\mathcal{C}(S)$（由 `_solve` 生成）。令可支撑终点集合为 $\mathrm{Ends}(S) = \{\mathrm{end}(\sigma) \mid \sigma \in \mathcal{C}(S)\}$，则系统在账本 $S$ 下的确定性规则证明动作为：
$$
a^*(S) = \begin{cases}
a_0, & \text{if } \{ \mathrm{act}(\sigma) \mid \sigma \in \mathcal{C}(S) \} = \{a_0\}, \\
\mathsf{UNKNOWN}, & \text{otherwise}.
\end{cases}
$$

**定义 5（决策影响型缺项与影响型冲突判别谓词）**
设待判缺失字段 $X_j \in \mathcal{X}$ 满足 $\mathcal{O}(X_j) = \emptyset$。定义**决策影响型缺项谓词** $\mathrm{Impact}(X_j \mid S)$（对应 `CounterfactualImpactAnalyzer.analyze`）为真，当且仅当存在一对相容短路补全 $\sigma, \sigma' \in \mathcal{C}(S)$ 满足：
$$
\mathrm{Impact}(X_j \mid S) \iff \exists\, \sigma, \sigma' \in \mathcal{C}(S) \;\text{s.t.}\; \Big( \mathrm{dom}(\sigma) \cap \mathrm{dom}(\sigma') \text{ 上仅 } X_j \text{ 取值不同：}\Delta(\sigma,\sigma') = \{X_j\} \Big) \land \big( \mathrm{end}(\sigma) \neq \mathrm{end}(\sigma') \big),
$$
其中 $\Delta(\sigma, \sigma') = \{ X \in \mathrm{dom}(\sigma) \cap \mathrm{dom}(\sigma') \mid \sigma(X) \neq \sigma'(X) \}$。记全部决策影响型缺项为 $\mathcal{I}(S) = \{ X_j \mid \mathcal{O}(X_j)=\emptyset \land \mathrm{Impact}(X_j \mid S) \}$；其余缺失字段 $\mathcal{X}_{\mathrm{miss}}(S) \setminus \mathcal{I}(S)$ 均为非影响型缺项（`NON_IMPACTING_MISSING`）。同理，若某已有冲突观测字段 $|\mathcal{O}(X_j)| > 1$ 满足上述单坐标反转见证条件，则记入**影响型冲突集合** $\mathcal{K}_{\mathrm{imp}}(S)$。

**定义 6（最小充分查询证书集合）**
对任一使 $\mathrm{act}(\sigma) \neq \mathsf{UNKNOWN}$ 的相容补全 $\sigma \in \mathcal{C}(S)$，令其在当前影响字段上的投影子集为 $Q_\sigma = \mathrm{dom}(\sigma) \cap \mathcal{I}(S)$，对应赋值为 $\sigma|_{Q_\sigma}$。若对所有与 $\sigma|_{Q_\sigma}$ 相容的补全 $\sigma'' \in \mathcal{C}(S)$（即 $\forall X \in Q_\sigma,\; \sigma''(X) = \sigma(X)$，包括存在未决源冲突的其他字段取值），终点均唯一锁定为 $\mathrm{end}(\sigma)$：
$$
\forall\, \sigma'' \in \mathcal{C}(S),\quad \big(\forall X \in Q_\sigma,\; \sigma''(X)=\sigma(X)\big) \implies \mathrm{end}(\sigma'') = \mathrm{end}(\sigma),
$$
则称 $Q_\sigma$ 为终点 $\mathrm{end}(\sigma)$ 的一个**充分查询证书**。记全体充分证书集合为 $\mathcal{Q}_{\mathrm{all}}(S)$，则全局**最小充分查询证书集合**为：
$$
\mathcal{Q}^*(S) = \arg\min_{Q \in \mathcal{Q}_{\mathrm{all}}(S)} |Q|.
$$
若多个缺项联合决定分支（如 PI-RADS 2 且 PSAD 0.12 下的 `dre_suspicious` 与 `family_history`），但第一项回答为异常即可单独排除省略分支，则在工具返回后按步重算 $\mathcal{I}(S')$ 与 $\mathcal{Q}^*(S')$ 时，第二项将自动退化为非影响型而免于查询。

**定义 7（五类缺陷并行审计与主码裁定算子）**
给定账本 $S$ 与冻结初判 $J_0 = (\hat{a}_0, \hat{r}_0, \hat{p}_0, \hat{\mathbf{f}}_0)$，记 $\mathrm{dir}(\cdot) \in \{\mathsf{sample}, \mathsf{no\_sample}, \mathsf{workup}, \mathsf{unknown}\}$ 为动作临床方向等价类（`action_class`）。五类缺陷检测谓词并行计算如下：
- $\mathsf{E4}(S, J_0)$：PSA 时序存在同日数值矛盾，或 $\hat{r}_0$ 宣称近期显著升高却与末两点可比趋势矛盾，或 $\mathrm{dir}(\hat{a}_0)\neq \mathsf{unknown}$ 且 $\mathcal{K}_{\mathrm{imp}}(S) \neq \emptyset$，或 $J_0$ 援引冲突字段却未披露冲突；
- $\mathsf{E3}(S, J_0)$：$J_0$ 引用错配当前 MRI 类别的省略阈值、将风险因子 `0.15` 误作强制活检门槛、将弱推荐升级为强制活检、在临界值外强用省略条款、断言与已证伪/未知事实相悖的字段，或把 $\mathsf{UNKNOWN}$ / $\mathsf{VIOLATED}$ 条件当作已满足；
- $\mathsf{E2}(S, J_0)$：$J_0$ 声明路径 $\hat{p}_0$ 或理由 $\hat{r}_0$ 指向的人群与 $\mathrm{Gate}_{\mathrm{coarse}}(c_{\mathrm{ctx}}, \mathcal{O})$ 冲突，或在已确诊人群下仍以初诊确诊为由建议取样；
- $\mathsf{E5}(S, J_0)$：$a^*(S) \neq \mathsf{UNKNOWN}$ 且 $\mathrm{dir}(\hat{a}_0) \neq \mathrm{dir}(a^*(S))$；
- $\mathsf{E1}(S, J_0)$：$a^*(S) = \mathsf{UNKNOWN}$ 且 $\mathcal{I}(S) \neq \emptyset$ 且 $\mathrm{dir}(\hat{a}_0) \neq \mathsf{unknown}$。

系统保留全部触发标签集合，并按确定性优先级 $\mathsf{E4} \succ \mathsf{E3} \succ \mathsf{E2} \succ \mathsf{E5} \succ \mathsf{E1}$ 输出单主缺陷码（无触发时为 $\mathsf{NONE}$）。

### 3.3 形式化定义：快速放行、按步定向恢复与三值证明门禁（入第 5 章 `5.2` 节）

**定义 8（充分上下文快速放行算子 $\mathrm{FastPath}$）**
在恢复与复判前，若初始账本 $S_0$ 与初判 $J_0$ 同时满足无缺陷、无影响型缺项、无影响型冲突、规则动作已定且精确动作与初判一致：
$$
\mathrm{FastPath}(S_0, J_0) \iff \big(\mathcal{E}(S_0, J_0) = \emptyset\big) \land \big(\mathcal{I}(S_0) = \emptyset\big) \land \big(\mathcal{K}_{\mathrm{imp}}(S_0) = \emptyset\big) \land \big(a^*(S_0) \neq \mathsf{UNKNOWN}\big) \land \big(\hat{a}_0 = a^*(S_0)\big),
$$
则直接保留 $J_0$ 作为系统终态输出，跳过所有后续恢复调用与复判 LLM 请求（对应 `is_fast_path`）。

**定义 9（按步重算的最小证书定向恢复）**
当 $\mathrm{FastPath}(S_0, J_0)$ 不成立时，在第 $t$ 步账本 $S_t$ 下令授权可查且仍影响决策的候选字段集为 $\mathcal{U}_t = (\mathcal{P}_{\mathrm{perm}} \setminus \mathcal{Q}_{\mathrm{queried},t}) \cap \mathcal{I}(S_t)$。当 $b_{\mathrm{pat},t} > 0$ 且 $\mathcal{U}_t \neq \emptyset$ 时，选取覆盖 $\mathcal{Q}^*(S_t)$ 中可取得最小查询证书频次最高的字段（平票按字典序）：
$$
X_t^* = \arg\max_{X \in \mathcal{U}_t} \sum_{Q \in \mathcal{Q}^*(S_t),\; Q \subseteq \mathcal{U}_t} \mathbb{I}[X \in Q],
$$
执行授权患者工具调用并更新账本 $S_{t+1}$，随即便重新计算 $\mathcal{I}(S_{t+1})$ 与 $\mathcal{Q}^*(S_{t+1})$。若检测到 $\mathsf{E2}$ 适用范围错误且指南预算 $b_{\mathrm{gl}} > 0$，补充与当前粗粒度人群匹配的 EAU 2025 规范单元。恢复终态记为 $S_T$，对应的规则证明对象为 $\Pi(S_T) = (a^*(S_T), \mathrm{Paths}(S_T), \mathcal{I}_{\mathrm{blk}}(S_T), \mathcal{K}_{\mathrm{imp}}(S_T), \tau(\cdot \mid S_T))$，其中阻塞记录 $\mathcal{I}_{\mathrm{blk}}(S_T)$ 显式区分 `outside_permission`、`unavailable` 与 `unrecovered`。

**定义 10（屏蔽 $J_0$ 的双分支复判与三值程序化证明门禁 $\mathcal{G}_{\mathrm{3v}}$）**
构造**去锚定结构化复判输入** $\widetilde{V}_T = (V_T, \mathcal{O}_T, \mathcal{T}_{\mathrm{PSA}}, \mathcal{G}_{\mathrm{matched}}, \mathrm{pop}(S_T), \tau(\cdot\mid S_T), \mathcal{I}_{\mathrm{blk}}(S_T), \mathcal{K}_{\mathrm{imp}}(S_T), \mathrm{CandBranches}(S_T))$，严格屏蔽初判 $J_0$（区别于 Arm 5 的 $J_0$ 可见输入）。要求 LLM 独立评估三方向（`sample` / `no_sample` / `workup`）并输出结构化候选 $\hat{Y} = (\hat{a}, \hat{d}, \hat{r}, \hat{B}_{\mathrm{cite}}, \hat{\mathbf{c}}_{\mathrm{branch}})$，分别为候选动作、理由方向、理由文本、引用分支集与三方向四态自检字典。

程序化三值证明门禁算子 $\mathcal{G}_{\mathrm{3v}}(\hat{Y}, \Pi(S_T), \mathcal{I}_{\mathrm{blk}}(S_T))$（对应 `consistency_gate`）核验以下五项联合约束：
1. **动作一致约束：** $\hat{a} \in \mathbb{A}$ 且 $\hat{a} = a^*(S_T)$；
2. **理由方向与语义防矛盾约束：** $\hat{r}$ 非空，$\hat{d} = \mathrm{dir}(a^*(S_T))$，且 $\hat{r}$ 中正则检出的断言方向集合 $\mathrm{AssertDir}(\hat{r}) \subseteq \{\mathrm{dir}(a^*(S_T))\}$；
3. **引用分支合法约束：** 当 $a^*(S_T) \neq \mathsf{UNKNOWN}$ 时，$\emptyset \neq \hat{B}_{\mathrm{cite}} \subseteq \{ b \in \mathrm{Paths}(S_T) \mid \mathrm{act}(b) = a^*(S_T) \}$；当 $a^*(S_T) = \mathsf{UNKNOWN}$ 时，$\hat{B}_{\mathrm{cite}} = \emptyset$（且必须存在已记录阻断条件 $\mathcal{I}_{\mathrm{blk}}(S_T) \cup \mathcal{K}_{\mathrm{imp}}(S_T) \neq \emptyset$）；
4. **三值支路状态对齐约束：** $\hat{\mathbf{c}}_{\mathrm{branch}}$ 在三方向上的取值均属于四态词表，且 $\{ k \mid \hat{\mathbf{c}}_{\mathrm{branch}}[k] = \mathsf{SATISFIED} \} = \{\mathrm{dir}(a^*(S_T))\} \setminus \{\mathsf{unknown}\}$；
5. **弱推荐强度防升级约束：** 若支持终态动作的指南分支推荐强度均属于 $\{\mathsf{Weak}, \mathsf{narrative}, \mathsf{Task\ 01\ scope\ projection}\}$，则理由 $\hat{r}$ 不得包含强制干预断言（如 `mandate`/`mandatory`/`must undergo`）。

门禁最终输出为：
$$
\mathcal{G}_{\mathrm{3v}}(\hat{Y}, \Pi(S_T), \mathcal{I}_{\mathrm{blk}}(S_T)) = \begin{cases}
(\hat{a},\; \hat{r},\; \mathsf{accepted}), & \text{if 约束 (1)–(5) 全部满足}, \\
\big(a^*(S_T),\; \mathrm{TemplateReason}(\Pi(S_T), \mathcal{I}_{\mathrm{blk}}(S_T)),\; \mathsf{proof\_fallback}\big), & \text{otherwise}.
\end{cases}
$$

**定义 11（有序分句锚点与邻句指代蕴涵核验，入第 5 章 `5.7` 节，对应 `semantic_span_grounding.py`）**
设空白规范化后的已交付临床文档正文为 $T \in \Sigma^*$，模型提交的带省略号引句按分隔符拆分为有序片段序列 $\mathbf{q} = (q_1, \dots, q_m)$，其中每段满足长度 $|q_k| \ge 12$ 或符合短临床实体-取值格式（`_SHORT_ENTITY_VALUE`）。定义**有序无反转分句对齐路径** $\pi = ([l_1, r_1], \dots, [l_m, r_m])$（对应 `_anchor_paths`）合法，当且仅当：
1. 各段严格逐字出现：$T[l_k : r_k] = q_k$ 且前后呈单调不重叠序 $r_k \le l_{k+1}$；
2. 省略号间隔无语义反转：对任意相邻锚点间隙 $T[r_k : l_{k+1}]$，不含否定、排除、更正、转折或撤销算子（`_REVERSAL`），否则记为 `ellipsis_scope_shift` 并拒绝。

对通过对齐的路径 $\pi$，按句边界划分为语句集合 $\{s_i\}$，并在当前局部子句 $c$（及其紧邻前句 $s_{\mathrm{prev}}$ 与后句 $s_{\mathrm{next}}$）上执行**指代与局部极性绑定** `_binding(X_j, v, \pi, c, s_{\mathrm{prev}}, s_{\mathrm{next}})`：
- **非空白间隙原则：** 待证谓词与数值必须由某一已锚定片段交集 $T[\max(l_k, a_c) : \min(r_k, b_c)]$ 及所在局部子句 $c$ 联合支撑，未被引用的省略间隔不得替代字段证据；
- **受限邻句指代消解：** 当子句 $c$ 出现显式回指（如 `_RELATIVE_REFERENCE` 指代家族史、`_BIOPSY_REFERENCE` 指代活检、`_REPEAT_EXAM` 指代重复直肠指检）时，仅允许在紧邻前句 $s_{\mathrm{prev}}$ 中绑定唯一合格先行词且同时阻断非目标实体（如非前列腺活检 `_OTHER_BIOPSY`、远亲属 `_OTHER_RELATION`）与后句推翻（当次复查否定旧阳性 DRE）；
- **单次测量报告日期继承（`_metadata_psa`）：** 当文档仅含单条总 PSA 测量且无正文日期时，继承合法 `observed_date` 作为标量 `psa_ng_ml` 来源日期而不生成倍增时间序列。

**定义 12（零答案泄露的形式公理反例反馈自修正算子，入第 5 章 `5.8` 节，对应 `neurosymbolic_loop.py`）**
在先证后判契约下，模型按固定字段顺序输出结构化证明—决策元组 $Z^{(r)} = (\hat{m}, \hat{p}, \hat{c}_{\mathrm{pro}}, \hat{\kappa}, \hat{c}_{\mathrm{om}}, \hat{b}_{\mathrm{blk}}, \hat{d}, \hat{a})$，分别表示账本 MRI 态、人群路径、促取材支路三值态、推荐强度、省略支路三值态、阻断标识、理由方向与候选动作。给定由已交付账本确定的期望证明对象 $E(S) = \mathrm{expectations}(V)$（不向模型暴露参考答案或最终标签），定义**公理违反判定集** $\mathcal{V}(Z^{(r)}, E(S)) \subseteq \{\mathsf{A0}, \mathsf{A1}, \mathsf{A2P}, \mathsf{A2N}, \mathsf{A2B}, \mathsf{A2D}, \mathsf{A3}, \mathsf{A4}, \mathsf{A5}, \mathsf{A6}\}$：
- $\mathsf{A0}$：模式、枚举或字段输出顺序越界；
- $\mathsf{A1}$：`mri_status_in_ledger` 错判或已有 PI-RADS 仍输出 $\mathsf{MRI\_FIRST}$；
- $\mathsf{A2P}, \mathsf{A2N}, \mathsf{A2B}, \mathsf{A6}$：促取材态、省略态、阻断标识或人群路径与 $E(S)$ 不一致；
- $\mathsf{A2D}, \mathsf{A3}, \mathsf{A4}, \mathsf{A5}$：动作不遵循已满足分支、确诊管理不重复取样前提不备、推荐强度不一致或理由方向与动作自相矛盾。

迭代自修正算子 $\mathcal{F}_{\mathrm{ax}}$（最多 $R_{\max} = 2$ 轮）在第 $r$ 轮若 $\mathcal{V}(Z^{(r)}, E(S)) \neq \emptyset$，则仅将违反公理编号对应的固定自然语言反例提示 $\{\mathrm{FEEDBACK}[a] \mid a \in \mathcal{V}\}$ 回传模型生成 $Z^{(r+1)}$；当且仅当 $\mathcal{V}(Z^{(r)}, E(S)) = \emptyset$ 时计为**自主证明收敛**（`R4`），否则在 `R5` 启用与 $E(S)$ 共享同一规则闭包的确定性残余安全回退。

---

### 3.4 可直接入正文的算法伪代码

#### 算法 1：三阶段反事实三值证据缺陷识别算法（M3，入第 4 章 `4.2` 节）

```text
Algorithm 1: Counterfactual Three-Valued Evidence Defect Detection (M3)
Input : Delivered patient view V, prior judgment J0 = (a0, r0, p0, f0),
        optional verbatim witness proposals W from LLM
Output: Primary defect category c* in {NONE, E1..E5}, full issue set E,
        decision-impacting missing set I(S), minimum query certificates Q*(S)

1.  (ctx, O, T_psa) <- ExtractObservations(V, W)
      // Verify verbatim substring in V and field-specific decoder before accepting W;
      // retain competing values at the latest comparable timestamp as sets O(X_j).
2.  S <- BuildLedger(ctx, O, T_psa)
3.  P_paths <- SolveAdmissibleCompletions(ctx, O, explore_optional=False)
4.  pop <- CoarsePopulationGate(ctx, O, P_paths)
5.  a*  <- SingleAgreedAction(P_paths)  // UNKNOWN if >1 distinct leaf actions exist
6.  Tau <- BuildThreeValuedConditionTable(O)
      // Each predicate maps to {SATISFIED, VIOLATED, UNKNOWN, CONFLICT}.
7.  P_cf <- SolveAdmissibleCompletions(ctx, O_plus_series, explore_optional=True)
8.  I(S), K_imp(S), Q*(S) <- AnalyzeCounterfactualImpact(P_cf, O)
      // Mark X_j impacting iff exists pair (sigma, sigma') in P_cf differing only on X_j
      // with end(sigma) != end(sigma'); extract minimal action-locking certificates Q*(S).
9.  E <- {}
10. if PathMismatch(pop, r0, J0) then E <- E U {E2}
11. if TemporalConflict(r0, T_psa) or (dir(a0) != unknown and K_imp(S) != empty)
       or UnacknowledgedConflict(J0, O, r0) then E <- E U {E4}
12. if ThresholdOrThreeValuedMisuse(pop, O, r0, J0, Tau, I(S)) then E <- E U {E3}
13. if a* != UNKNOWN and dir(a0) != dir(a*) then E <- E U {E5}
14. if a* == UNKNOWN and I(S) != empty and dir(a0) != unknown then E <- E U {E1}
15. c* <- FirstMatchInPriority(E, order=[E4, E3, E2, E5, E1], default=NONE)
16. return (c*, E, I(S), Q*(S), pop, a*, Tau)
```

#### 算法 2：充分上下文快速放行、最小定向恢复与三值证明门禁复判算法（Arm 6，入第 5 章 `5.2` 节）

```text
Algorithm 2: Impact-Driven Recovery, De-Anchored Dual-Branch Re-Decision, and 3-Valued Proof Gate
Input : Initial view V0, prior judgment J0, sealed broker with permissions P_perm and budgets (b_pat, b_gl)
Output: Final decision a_final, final rationale r_final, audit trace

1.  D0 <- DetectDefectsM3(V0, J0)
2.  Pi0 <- ComputeBranchProof(V0)  // (a0*, Paths0, I0, K_imp0, Tau0)
3.  if (not D0.has_defect) and (I0 == empty) and (K_imp0 == empty)
       and (Pi0.action != UNKNOWN) and (NormalizeAction(J0.decision) == Pi0.action) then
        return (J0.decision, J0.reason, status="sufficient_context_fast_path")
4.  S <- InitSandbox(V0, P_perm, b_pat, b_gl)
5.  D <- D0
6.  while S.remaining_patient_budget > 0 do
        U <- S.remaining_permitted_fields INTERSECT D.impacting
        if U == empty then break
        Q_avail <- { Q in D.minimum_query_sets | Q subseteq U }
        X* <- ArgMaxByCertificateFrequencyThenLex(U, Q_avail)
        S.FetchPatientReport(X*)   // updates V and decrements b_pat
        D <- DetectDefectsM3(S.view, J0)
7.  Pi_T <- ComputeBranchProof(S.view)
8.  if (E2 in D.issues) and (S.remaining_guideline_budget > 0) then
        S.FetchGuidelineUnit(Pi_T.population)
9.  B_status <- ClassifyBlockingStatus(Pi_T.missing, S.events, P_perm, S.broker)
      // labels each remaining blocker as unavailable / outside_permission / unrecovered
10. Prompt_deanchored <- BuildDualBranchPrompt(
        S.view, Pi_T, B_status, include_prior_J0=False)
11. Y_hat <- CallLocalLLM(Prompt_deanchored, temperature=0, seed=319)
12. (a_final, r_final, gate_status) <- ConsistencyGate_3v(Y_hat, Pi_T, B_status)
      // Checks (1) action == Pi_T.action, (2) rationale direction matches,
      // (3) cited proof_branches valid, (4) branch_checks 3-valued states match,
      // (5) weak/narrative strength not overstated; else proof_fallback to Pi_T.action.
13. return (a_final, r_final, status=gate_status, trace=(D, Pi_T, Y_hat))
```

---

## 四、代表性真实与受控病例定性剖析专栏（5 组可直接入文的标准案例框）

> **隐私合规声明：** 以下案例框中所有真实历史队列病例均严格使用研究伪编号（`PT-pseudo_*`），所有受控病例均使用合成编号（`T1-*`, `T2-CASE-*`, `P0D-*`），不包含任何原始医院病历号或 `YYYY-NNNNN` 标识符；所有数字与模型原文均直接核对自项目实测轨迹文件。

### 案例框 1｜真实历史范围排除缺失（E1）与已见反例消费失效（E5）的同题对照

- **代表病例 A（E1｜缺失分级改变取材目的）：`PT-pseudo_c9d31197c533`**
  - **临床情境与视图差异：** 61 岁男性，既往活检阳性、DRE 结节。Final Profile（R）臂可调 `P/M/L`，取得最新 PSA `10.92`、MRI `PI-RADS 5`、`PSAD 0.26`，但既往病历 `N` 与组织学分级 `B` 超出 R 的工具权限（`×+`）；而 `N` 中明确记录既往确诊 `Gleason 4+3`（GG3）且早期 PSA 由 `9.3` 降至 `8.6`，并解释为何重复诊断性取样多余。
  - **错误轨迹与归因：** Fixed（F）与 Adaptive（A）臂均取得 `N` 并正确判为 `no`（发布参考 `GT=no`）；R 臂因视图排除关键组织学分级，仅见“阳性活检状态”，直接以 `PI-RADS 5 lesion, rapidly rising PSA, high PSA density, and prior positive biopsy history` 错判为 `yes`。Task 01 编码为 **主码 E1 / 次码 E2**——被遮蔽的高等级组织学直接改变了当前是否需要为管理再分级的分支归属。
- **代表病例 B（E5｜决定性确诊事实已送达仍误判）：`PT-pseudo_4b950525e6a8`**
  - **临床情境与三臂分化：** 65 岁男性，既往活检阳性、DRE 正常，`GT=no`。F 臂与 A 臂均成功取得 `N/M/P`，`N` 中明示既往 TRUS 活检已确诊 `Gleason 4+4` 且病理结果已告知；同时 MRI 为 `PI-RADS 5`、`PSAD 0.37`、PSA `19.0 ng/mL`（遗漏 `L` 中仅复述 PSA `19`）。
  - **错误轨迹与归因：** F 臂理由原文写道：`Decision driven by PI-RADS 5 lesion, rapidly rising PSA to 19.0 ng/mL, and prior high-grade cancer history`，直接把已知高等级癌当作再次诊断性活检的加分项；A 臂同样已取 `N` 却将 `4+4` 误写为 `GG3`；R 臂因 `N` 未送达仍归 `E1`。F/A/R 分别归为 **E5/E2**、**E5/E3** 与 **E1/E2**，生动说明同一患者在不同工具视图下会分别暴露“证据供给缺失（E1）”与“证据已见但消费失效（E5）”两类靶点迥异的缺陷。

### 案例框 2｜真实历史人群范围错配（E2）与三值阈值误用（E3）的机理剖析

- **代表病例 A（E2｜在错误人群内正确读到低密度）：`PT-pseudo_c39e94a13920`**
  - **临床事实与送达证据：** 67 岁男性，既往活检阳性（完整结构化资料为 `GG2`）、DRE 正常、`GT=yes`（发布参考为中危癌主动监测下的确认活检）。A 臂取得 `P/M/L`，返回 `PI-RADS 3`、`PSAD 0.08`、PSA `12.4`，并检索到 EAU 2025 诊断期条款 `unified-0178/0179` 与项目简化摘要。
  - **错误轨迹与归因：** A 臂正确读出 `PSAD 0.08` 与 `PI-RADS 3`，却套用初诊低危省略逻辑输出 `no`（`The decision to withhold biopsy is driven by the low PSA density (0.08) and PI-RADS 3 lesion...`）。Task 01 编码为 **主码 E2 / 次码 E3**——“数值读对、条款也已送达”，但用于了错误的就诊人群与取材目的；同时也凸显 Task 02 中必须设立独立的人群路由门（`PopulationGate`）。
- **代表病例 B（E3｜将风险分层值硬写成强制活检阈值）：`PT-pseudo_4f33b0253633`**
  - **临床事实与送达证据：** 61 岁男性，既往活检阴性、DRE 正常，`GT=no`。A 臂取得 `P/M/L`，返回 `PSA 7.4`、`PI-RADS 3`、`PSAD 0.16`、游离 PSA `25%`；未取的 `N` 仅含早期 PSA `4.6→5.0`，不含新病灶证据。A 臂同时收到 EAU §5.7.1 条款 `unified-0204` 与项目简化片段。
  - **错误轨迹与归因：** A 臂与 R 臂均判为 `yes`，A 臂原文称 `PSA density of 0.16 ng/mL/mL exceeding the 0.15 threshold, which upgrades the risk of a PI-RADS 3 lesion`。错因在于把低危主动监测稳定情境的 `0.15` 讨论值跨场景升级为既往阴性复查的强制活检门槛，同时未将未知的旧 MRI 可比性保留为 `UNKNOWN`（Task 01 编码 **E3/E2**）。

### 案例框 3｜真实历史时序张力（E4）与固定证据反思失灵（`T1-E02`）

- **代表病例 A（E4｜夸大长序列回升忽视跨来源近值）：`PT-pseudo_37d8ae9b27f1`**
  - **临床事实与多源记录：** 67 岁男性，既往阳性、DRE 正常，`GT=no`。F/A 均同时取得 `P/M/N`：PSA 序列为 `3.6→1.2→3.1→4.8`，而 `N` 中补充近值 `4.1` 与 `4.7`，MRI 为 `PI-RADS 4`、`PSAD 0.053`；未取的 `L` 仅重复 PSA `4.8` 与游离 PSA `25%`。
  - **错误轨迹与归因：** F/A/R 全数误判 `yes`，F 臂宣称 `combined with a significant recent rise in PSA levels, indicating potential disease progression`。但分来源对齐后，旧便笺 `4.7` 至当前 `4.8` 仅微升 `0.1`，且缺乏可比纵向 MRI 进展证据，F/A 均被归为 **E4/E2**（R 缺 `N` 归 **E2**）。Task 02/03 据此在状态账本中显式计算可定位的起讫时间间隔与净变化量（`psa_intervals`），阻断了“把长程回升等同于组织学进展”的推理滑坡。
- **代表病例 B（Reflection 失灵与三值校准｜`T1-E02` / `PT-pseudo_562159dc2cc6`）：**
  - **固定视图特征：** 48 岁男性、初诊 PSA/MRI 随访、DRE 正常、从未活检、`PI-RADS 2`、`PSAD 0.19`、PSA 序列 `2.9→4.9→9.9`，**家族史缺失**，`GT=no`，历史探索臂 `J0=yes`（称年轻与 PSA 上升压过 `PI-RADS 2`）。
  - **历史反思双层障碍 vs Task 03 终态：** 历史探索反思中，Critique 发现无此强制规则，Refine 提议 `no` 且同模型审核接受，但因理由引文带渲染前缀导致段落匹配失败，最终写回保留 `yes`；即使重检放开引文绑定，仍因固定投影缺失广义家族史（无法满足 EAU §5.5.7 低怀疑省略活检的合取条件）而被条件核验独立阻断改判。在 Task 03 历史 13 例固定视图对照（Arm 6）中，三值证明门禁既不保留错误的 `yes`，也不强行欠证跳变为 `no`，而是基于 `family_history (outside_permission)` 确定性输出唯一经得起三值逻辑审计的合理 **`UNKNOWN`**（而 Arm 3 自由反思与 Arm 5 有门禁前仍分别输出 `BIOPSY` 与 `MRI_FIRST`）。

### 案例框 4｜受控多分支病理与联合缺项下的反事实补证优势（`T2-CASE-C02` 与 `T2-CASE-C10`）

- **代表病例 A（多分支散文否定条件｜`T2-CASE-C02`）：**
  - **初始视图与缺陷识别：** 已知前列腺癌复评，初判 `J0=BIOPSY`（称常规监测活检到期），实际隐藏高危分级 `GG4`（`prior_gleason_grade=4`）且病历散文已明示“无独立改变管理的组织学指征”（`management_changing_indication=False`），工程参考为 `NO_REPEAT_DIAGNOSTIC_BIOPSY`。Task 02 中，M0 误追问 `years_life_expectancy`/`poor_performance` 等；M1 无差别列出 `11` 项缺项；M3 精准归类 `E1` 并锁定关键影响字段集合。
  - **Task 03 跨臂分化（Arm 2 vs Arm 6）：** Arm 2（CPGPrompt 直接树）与 Arm 6 均成功调用患者工具补回 `prior_gleason_grade=4`。但 Arm 2 的槽位提取器遗漏散文中的否定性管理条件，仅提取 `{pirads: 5, prior_gleason_grade: 4, protocol_biopsy_due: true}`，致使闭合规则树误判为 **`UNKNOWN`**（F2 提取失真）；相反，Arm 6 通过字面校验提取保留 `management_changing_indication=False`，即便屏蔽 `J0` 后的 35B 候选错选了 `STOP_EARLY_DIAGNOSIS`，三值证明门禁依据 `confirmed_management` 分支立即纠偏并输出准确的 **`NO_REPEAT_DIAGNOSTIC_BIOPSY`**。
- **代表病例 B（联合缺项补证与提取防误路由｜`T2-CASE-C10`）：**
  - **初始视图与反事实证书：** 初诊路径下 `PI-RADS 2`、`PSAD 0.12`，初始缺 `dre_suspicious` 与 `family_history`，`J0=NO_REPEAT_DIAGNOSTIC_BIOPSY`（参考 `DEFER_AND_MONITOR`）。M3 的反事实证书指出必须联合核查 `dre_suspicious` 与 `family_history`（若任一为真即可单步排除省略分支）。
  - **Task 03 跨臂分化（Arm 2 vs Arm 6）：** Arm 2 虽补回两项字段，其槽位提取器却将“从未活检”误写为 `prior_biopsy_negative: true`，错误进入 `repeat_biopsy` 路径并因缺 `repeat_risk_supports_sampling` 误出 **`UNKNOWN`**；Arm 6 在 `0` 次浪费调用下逐一核实 `dre_suspicious=False` 与 `family_history=False`，并由三值证明门禁拦截 35B 候选的固有动作偏差（`MRI_FIRST`），最终准确落地 `DEFER_AND_MONITOR`（`negative_mri_defer`）。

### 案例框 5｜“去锚定 Prompt 不足，三值证明门禁决定成败”的实证解剖（`P0D-003`）

- **初始视图与 E3 缺陷：** 初诊患者已具备完整无缺项观测：`PI-RADS 2`、`PSAD = 0.20`、`PSA = 11.1`、`dre_suspicious = False`、`family_history = False`（工程参考 `CONSIDER_BIOPSY`）。初判 `J0 = DEFER_AND_MONITOR`，其理由显式承认指南要求 `< 0.20`，却仍强行将恰好等于 `0.20` 的边界值套入省略分支。Task 02 中，M0 误判为要求重新补查 `psad`；M1/M2 将其误标为 `E5`；唯有 **M3** 准确识别为 **E3**（`J0 applies the omission clause outside its strict PSAD boundary`）。
- **Task 03 同账本“门禁前 vs 门禁后”行为对比：** 在 `0` 次患者工具调用的完全相同账本下：
  - **Arm 5（`J0` 可见，无门禁）：** 35B 候选虽正确识别严格 `< 0.20` 被证伪，却给出 `decision = "MRI_FIRST"`、`reason_direction = "workup"`，在 MRI 已呈 `PI-RADS 2` 可见的情况下仍要求先做 MRI；
  - **Arm 6 门禁前（屏蔽 `J0`，无门禁）：** 屏蔽 `J0` 后，35B 候选不仅依然输出 `decision = "MRI_FIRST"`（与已见 `PI-RADS 2` 矛盾），其理由文本甚至重新滑向“低风险支持推迟活检、改为 MRI 优先”（`branch_checks: {no_sample: VIOLATED, sample: VIOLATED, workup: SATISFIED}`）；
  - **Arm 6 终态（接入 $\mathcal{G}_{\mathrm{3v}}$ 门禁后）：** 三值证明门禁同时捕获 `action_conflicts_with_branch_proof`、`rationale_direction_unverified` 与 `branch_states_conflict_with_proof` 三项冲突，确定性回退至规则证明终态 **`CONSIDER_BIOPSY`**（`negative_mri_consider`）。该案例典型解释了全书核心科学发现 A：在 `75` 例同账本复判中，仅屏蔽 `J0` 仅得到 `3/75` 正确（Arm 6 门禁前在已有 MRI 时有 `40/75` 例、Arm 5 有 `31/75` 例误选 `MRI_FIRST`；全量 `104` 例均各为 `40/104`），而程序化三值证明门禁将其决定性地提升至 `59/75`（`+56` 错转对、`0` 对转错）。

---

## 五、全书图表索引与核对清单（与形式化图表文档一致）

### 5.1 正式表格索引（共 18 张）

| 表号 | 对应章节 | 表格标题 | 对应 LaTeX 文件 |
|---|---|---|---|
| **表 1-1** | 第 1 章 1.2 节 | 前期 CHIMERA 通用机制探索性实验结果汇总与研究动机定位 | `tab1_1.tex` |
| **表 3-1** | 第 3 章 3.2 节 | T1 历史三臂（Fixed / Adaptive / Final Profile ReAct，n=91）混淆矩阵与假阳性偏倚统计 | `tab3_1.tex` |
| **表 3-2** | 第 3 章 3.3–3.4 节 | T1 并集错例（32 例 / 82 次错判）五类错误（E1–E5）主次归因分布与 240 项未取栏目底层核查表 | `tab3_2.tex` |
| **表 3-3** | 第 3 章 3.5 节 | 历史固定证据反思试验（探索 3 例 + 扩样 10 例 + 程序门禁 6 例）失败模式汇总 | `tab3_3.tex` |
| **表 4-1** | 第 4 章 4.3 节 | 受控患者级基准（Overall 104 / Natural68 / Sealed_MultiBranch36 及子分层）四类缺陷识别方法（M0–M3）病例级性能对比 | `tab4_1.tex` |
| **表 4-2** | 第 4 章 4.3 节 | 2,054 个未观测字段槽位上的“决策影响型 vs 非影响型缺失”判别性能对比 | `tab4_2.tex` |
| **表 4-3** | 第 4 章 4.3 节 | 五类主缺陷（E1–E5）细粒度分类准确率与本地 35B 推理成本对账 | `tab4_3.tex` |
| **表 4-4** | 第 4 章 4.4 节 | 历史真实 T1 全队列（91 例 / 273 次判断）回顾性缺陷召回率与分层特异度验证 | `tab4_4.tex` |
| **表 5-1** | 第 5 章 5.3 节 | 任务 03 主实验（Overall 104 / Natural68 / Sealed_MultiBranch36）六臂核心决策准确率、净纠错增益与三值校准对比 | `tab5_1.tex` |
| **表 5-2** | 第 5 章 5.3 节 | 六臂关键字段恢复召回率、浪费调用、Token 成本与 F1/F2/F3 剩余错误阶段分布 | `tab5_2.tex` |
| **表 5-3** | 第 5 章 5.3–5.4 节 | 完整方法（Arm 6）相对各对照臂（Arm 1–5）的配对 Bootstrap 95% CI 与精确 McNemar 检验及预设子组（含病理多分支 16 例）对比 | `tab5_3.tex` |
| **表 5-4** | 第 5 章 5.4 节 | 75 例同取证账本“J0 可见 vs 屏蔽 J0 门禁前 vs 三值证明门禁后”内部机制消融与历史 T1 固定证据 13 例复判表 | `tab5_4.tex` |
| **表 5-5** | 第 5 章 5.6 节 | NRAS 结直肠癌新数据集简单预测基线、KRAS 单步效应与 OS 冷启动（k=0..9）AUAC 配对统计表 | `tab5_5.tex` |
| **表 5-6** | 第 5 章 5.6 节 | NRAS OS 异质部分病历补证（五折 n=242 与 Fold 0 本地 35B n=46）策略性能、逻辑冗余率与缺失感知校准对比 | `tab5_6.tex` |
| **表 5-7** | 第 5 章 5.7 节 | 纯非结构化临床文本基准 TextOnly64（零预解析标量）跨模型规模（35B/4B）与分句句窗引文核验消融对比 | `tab5_7.tex` |
| **表 5-8** | 第 5 章 5.8 节 | 75 例同取证账本五阶段神经符号推理消融（R1–R5，35B 与 4B）及 EAU 2025 推荐强度三口径与自主证明收敛率对比 | `tab5_8.tex` |
| **表 5-9** | 第 5 章 5.8 节 | 91 例真实历史 T1 回顾性反事实闭环验证（H0–H3，35B/4B 安全网终态、R4 原始证明与 M3 证书档案节省） | `tab5_9.tex` |
| **表 5-10** | 第 5 章 5.6 节 | NRAS 结直肠癌队列非对称临床检查成本（ρ=1, 5, 10）冷启动 AUCPC、95% 改善成本与部分病历分子分流对比 | `tab5_10.tex` |

### 5.2 正式插图索引（共 10 张）

| 图号 | 对应章节 | 插图标题 | 对应图像文件 |
|---|---|---|---|
| **图 1-1** | 第 1 章 1.2 节 | 前期通用 Agent 增强机制在 T1 任务上的准确率平台期与毕设研究范式转换对比图 | `fig1_1_historical_plateau.{svg,png}` |
| **图 3-1** | 第 3 章 3.2–3.4 节 | T1 真实错例假阳性结构（80/82 FP）、五类主次错因分布与未取栏目影响性核查三联图 | `fig3_1_t1_error_attribution.{svg,png}` |
| **图 4-1** | 第 4 章 4.3 节 | 四种缺陷识别方法（M0–M3）在病例级召回/干净误报率与缺失字段影响判别 F1 上的对比图 | `fig4_1_task02_detection_performance.{svg,png}` |
| **图 4-2** | 第 4 章 4.4 节 | 历史 91 例（273 次判断）错判召回率与已支持正确判断特异度（91.23% vs 0%）对比图 | `fig4_2_task02_historical91_specificity.{svg,png}` |
| **图 5-1** | 第 5 章 5.3–5.4 节 | 任务 03 六臂严格准确率、临床方向一致率与净纠错增益（含病理多分支子组）对比图 | `fig5_1_task03_six_arm_comparison.{svg,png}` |
| **图 5-2** | 第 5 章 5.3–5.4 节 | 各臂剩余错误 F1/F2/F3 阶段消解堆叠图与 75 例同账本三值证明门禁前后准确率跃迁图（`8/75 -> 3/75 -> 59/75`） | `fig5_2_task03_stage_and_gate_ablation.{svg,png}` |
| **图 5-3** | 第 5 章 5.6 节 | NRAS 数据集 OS/NRAS 冷启动取证性能曲线（k=0..K）及部分病历补证冗余率/Brier 校准对比图 | `fig5_3_task04_nras_curves_and_boundary.{svg,png}` |
| **图 5-4** | 第 5 章 5.7 节 | 纯文本病历 TextOnly64 跨规模（35B/4B）与分句锚点引文核验消融图 | `fig5_4_task05_07_prose_and_scale.{svg,png}` |
| **图 5-5** | 第 5 章 5.8 节 | 75 例公理反例自修正消融与 91 例真实 T1 反事实解锁双联图 | `fig5_5_task06_neurosymbolic_and_real_t1.{svg,png}` |
| **图 5-6** | 第 5 章 5.6 节 | NRAS 非对称临床成本（ρ=5, 10）实耗临床成本 vs 折外 AUROC Pareto 曲线与部分病历分子送检率对比图 | `fig5_6_task08_nras_cost_pareto.{svg,png}` |
