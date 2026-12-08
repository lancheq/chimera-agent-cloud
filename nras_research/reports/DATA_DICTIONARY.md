# NRAS 新数据集标准化数据字典

- **机读版本：** [data_dictionary.json](file:///Users/lancheq/.gemini/antigravity/scratch/nras_data_project/configs/data_dictionary.json)
- **原始数据 SHA256：** `e19db9fd41eb6f94b9f2868b551df0d1ff1864a0b20410773b43cb409086696d`
- **编码原则：** 未经数据提供方书面确认的编码均保留原始值并标注 `UNVERIFIED`；医学文献中的通用定义仅作“候选解释”，不得直接充当真实语义。

## 1. 标识与切片索引字段（`slides` / 关联键）

| 原始字段名 | 标准化字段名 | 中英文含义 | 类型 | 原始取值与患者/切片分布 | 编码语义与候选解释 | 单位 | 层级 | 来源 / 获取时点 | 可用任务 | 泄露风险 | 确认状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `patient_id` | `patient_id` | 患者唯一标识 / Unique patient ID | `string` | 323 唯一值（`2015-*` 至 `2020-*`），覆盖 2400 行 | `YYYY-NNNNN` 院内脱敏编号；前缀年份疑似手术/确诊年份 | 无 | 患者级 | 医院临床/病理登记 / `BASELINE_REGISTRY_KEY` | 仅主键关联与患者级划分 | **高**（禁作特征，禁跨分区检索） | **已确认（主键）** |
| `slide_id` | `slide_id` | 病理切片标识 / Slide ID | `string` | 2400 唯一值 | 100% 等于 `patient_id + section_index` | 无 | 切片级 | 病理 WSI 索引 / `PATHOLOGY_SLIDE_INDEX` | 仅切片索引表关联 | **高**（不得当作独立患者样本） | **已确认（主键）** |
| `section_index` | `section_index` | 切片序号 / Slide section index | `string` | 39 个唯一值（`'001'`–`'039'`），2400 行 | 3 位补零字符串；唯一在患者内变化的字段（322 例多切片） | 无 | 切片级 | 病理 WSI 索引 / `PATHOLOGY_SLIDE_INDEX` | 切片索引元数据 | 低 | **已确认** |

## 2. 人口学与临床基线字段（`patients`）

| 原始字段名 | 标准化字段名 | 中英文含义 | 类型 | 患者级分布（n=323） | 编码语义与候选解释（未确认项仅列候选） | 单位 | 层级 | 来源 / 获取时点 | 可用任务 | 泄露风险 | 确认状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `EMR` | `emr_flag_raw` | EMR 标记 / Unverified EMR flag | `int` | `0`: 321 (99.4%), `1`: 2 (0.6%) | 候选解释：内镜黏膜切除术（Endoscopic Mucosal Resection）或急诊/壁外相关标记；仅 2 例阳性无法自证 | 无 | 患者级 | 临床/手术记录 / `UNKNOWN` | 仅谨慎标注（极度稀疏） | 未知 | **UNVERIFIED** |
| `Age50` | `age_ge_50_flag_raw` | 50 岁阈值年龄二分类 / Age threshold 50 flag | `int` | `1`: 289 (89.5%), `0`: 34 (10.5%) | 候选解释：CRC 流行病学中绝大多数患者 >=50 岁，推测 `1` 为 `>=50`（或 `>50`）岁，`0` 为 `<50` 岁；缺连续年龄及精确边界 | 二分类阈值（50 岁） | 患者级 | 人口学 / `UNKNOWN`（疑似基线） | NRAS 预测、OS/DFS 预后、相似病例检索 | 低 | **UNVERIFIED** |
| `Gender` | `gender_raw` | 性别编码 / Sex/gender code | `int` | `1`: 192 (59.4%), `0`: 131 (40.6%) | 候选解释：CRC 队列常见男性比例约 55–60%，推测 `1=男, 0=女`，但未经书面确认 | 无 | 患者级 | 人口学 / `BASELINE` | NRAS 预测、OS/DFS 预后、相似病例检索 | 低 | **UNVERIFIED** |
| `Location` | `tumor_location_code_raw` | 原发灶解剖部位 / Tumor location code | `int` | `1`: 193 (59.8%), `2`: 62 (19.2%), `3`: 68 (21.1%) | 候选解释：直肠 / 左半结肠 / 右半结肠三分法（顺序未知；注意全表 4 例 `MMRMSItest=0` 与 2 例 `EMR=1` 均在 `Location=1`）。须按名义分类变量处理 | 无 | 患者级 | 临床/病理 / `UNKNOWN`（疑似基线） | NRAS 预测、OS/DFS 预后、相似病例检索 | 低 | **UNVERIFIED** |

## 3. 病理特征与分期字段（`patients`）

| 原始字段名 | 标准化字段名 | 中英文含义 | 类型 | 患者级分布（n=323） | 编码语义与候选解释 | 单位 | 层级 | 来源 / 获取时点 | 可用任务 | 泄露风险 | 确认状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `Perineuralinvasion` | `perineural_invasion_raw` | 神经周侵犯 / Perineural invasion (PNI) | `int` | `0`: 212 (65.6%), `1`: 111 (34.4%) | 候选标准解释：`0=阴性/无，1=阳性/有`（34.4% 阳性率符合 CRC 手术病理文献） | 无 | 患者级 | 术后病理 / `UNKNOWN`（疑似术后） | NRAS 预测、OS/DFS 预后、相似检索、受控恢复 | 低 | **UNVERIFIED（需最终确认）** |
| `TD` | `tumor_deposits_count_raw` | 癌结节数量 / Tumor deposits count | `int` | `0`: 264, `1`: 35, `2`: 10, `3`: 8, `4`: 3, `5`: 1, `6`: 1, `8`: 1 | 癌结节计数（0–8）。全表 10 例 `(pN=1, LymphNode=0)` 100% 对应 `TD>=1`，与 AJCC 第 8 版 pN1c 规则完全吻合 | 个（count） | 患者级 | 术后病理 / `UNKNOWN`（疑似术后） | 全基线与受控恢复任务 | 低 | **结构交叉验证支持（建议确认是否截尾）** |
| `LymphNode` | `lymph_node_positive_raw` | 区域淋巴结转移 / Lymph node status | `int` | `0`: 167 (51.7%), `1`: 156 (48.3%) | `0=区域淋巴结阴性，1=阳性`。全部 156 例 `1` 均对应 `pNstage in {1,2}`；157 例 `0` 对应 `pN=0`；余 10 例 `0` 为 `pN=1 & TD>=1`（pN1c） | 无 | 患者级 | 术后病理 / `UNKNOWN`（疑似术后） | 全基线与受控恢复任务 | 低 | **结构交叉验证支持** |
| `pNstage` | `pn_stage_raw` | 病理 N 分期 / Pathological N stage | `int` | `0`: 157 (48.6%), `1`: 109 (33.7%), `2`: 57 (17.6%) | 对应 AJCC pN0 / pN1 / pN2（亚分期 N1a/b/c、N2a/b 已合并）。与 `TNMstage`、`LymphNode+TD` 100% 一致 | 无 | 患者级 | 病理分期 / `UNKNOWN`（疑似术后） | 全基线与受控恢复任务 | 低 | **结构交叉验证支持** |
| `pMstage` | `pm_stage_raw` | 基线/病理 M 分期 / Pathological M stage | `int` | `0`: 251 (77.7%), `1`: 72 (22.3%) | 对应 M0 / M1。与 `TNMstage==4` 呈 100% 一一对应（72/72） | 无 | 患者级 | 分期汇总 / `UNKNOWN`（疑似基线/手术时点） | 全基线与受控恢复任务 | 低（但与器官转移字段存在时序差异） | **结构交叉验证支持** |
| `TNMstage` | `tnm_stage_raw` | 总 TNM 分期 / Overall TNM stage | `int` | `1`: 53 (16.4%), `2`: 76 (23.5%), `3`: 122 (37.8%), `4`: 72 (22.3%) | 对应 AJCC I–IV 期；无独立 `pT` 字段，故 I/II 期不可由 `pN/pM` 反推 | 无 | 患者级 | 分期汇总 / `UNKNOWN` | 全基线与受控恢复任务 | 低 | **结构交叉验证支持** |

## 4. 分子检测字段（`patients` & `labels`）

| 原始字段名 | 标准化字段名 | 中英文含义 | 类型 | 患者级分布（n=323） | 编码语义与候选解释 | 单位 | 层级 | 来源 / 获取时点 | 可用任务 | 泄露风险 | 确认状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `BRAFtest` | `braf_test_raw` | BRAF 检测字段 / Unverified BRAF field | `int` | `1`: 321 (99.4%), `0`: 2 (0.6%) | **高度歧义**：可能为 `1=野生型, 0=突变` 或 `1=已检测, 0=未检测`（2 例 `0` 分别伴随 `KRAS=1` 或 `NRAS=1`，而临床中 BRAF V600E 常与 RAS 互斥） | 无 | 患者级 | 分子病理 / `UNKNOWN` | 仅受限/敏感性分析使用 | 中（检测顺序与极性未知） | **UNVERIFIED** |
| `KRASstaus` | `kras_status_raw` | KRAS 状态（原始拼写 `staus`） / KRAS status | `int` | `0`: 228 (70.6%), `1`: 95 (29.4%) | 候选解释：`1=突变, 0=野生型`（在 `KRAS=0` 中 `NRAS=1` 达 64.9%，在 `KRAS=1` 中仅 17.9%，符合 RAS 通路近似互斥规律；存在 17 例双阳性） | 无 | 患者级 | 分子病理 / `UNKNOWN` | OS/DFS 预后；NRAS 预测须显式假设序贯检测 | **中高**（若与 NRAS 同 panel 同步检测则构成共检测泄露风险） | **UNVERIFIED** |
| `NRASstaus` | `nras_status_raw` | NRAS 状态（原始拼写 `staus`） / NRAS status | `int` | `1`: 165 (51.1%), `0`: 158 (48.9%) | 候选解释：`1=NRAS 突变, 0=野生型`，队列疑似按 ~1:1 富集采样（自然 CRC 仅 ~3–5%）。**独立保存在 `labels` 表中** | 无 | 患者级 | 分子病理 / `UNKNOWN` | **NRAS 预测目标标签**；OS/DFS 预后输入（须声明采样偏差） | **目标标签**（NRAS 任务中严格隔离） | **UNVERIFIED** |
| `MMRMSItest` | `mmr_msi_status_raw` | MMR/MSI 检测字段 / Unverified MMR/MSI field | `int` | `1`: 319 (98.8%), `0`: 4 (1.2%) | **高度歧义**：可能为 `1=pMMR/MSS, 0=dMMR/MSI-H`（若为 dMMR 则 1.2% 显著低于常规结肠癌 ~10-15%）或 `1=已检测, 0=未检测` | 无 | 患者级 | 分子病理/IHC / `UNKNOWN` | 仅受限/敏感性分析使用 | 低（极度稀疏） | **UNVERIFIED** |

## 5. 器官转移字段（`patients`，**默认高风险后验禁用**）

| 原始字段名 | 标准化字段名 | 中英文含义 | 类型 | 患者级分布（n=323） | 编码语义与审计证据 | 单位 | 层级 | 来源 / 获取时点 | 可用任务 | 泄露风险 | 确认状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `livermeta` | `liver_meta_raw` | 肝转移标记 / Liver metastasis | `int` | `0`: 290, `1`: 33 (10.2%) | 33 例阳性中 12 例基线 `pMstage=0`，且 **33/33 (100%) `DFS_stat=1`** | 无 | 患者级 | 随访/转移记录 / `UNKNOWN`（疑似随访后验） | **基线任务默认禁用** | **极高后验泄露风险** | **UNVERIFIED** |
| `lungmeta` | `lung_meta_raw` | 肺转移标记 / Lung metastasis | `int` | `0`: 302, `1`: 21 (6.5%) | 21 例阳性中 15 例基线 `pMstage=0`，且 **21/21 (100%) `DFS_stat=1`** | 无 | 患者级 | 随访/转移记录 / `UNKNOWN`（疑似随访后验） | **基线任务默认禁用** | **极高后验泄露风险** | **UNVERIFIED** |
| `bonemeta` | `bone_meta_raw` | 骨转移标记 / Bone metastasis | `int` | `0`: 322, `1`: 1 (0.3%) | 仅 1 例阳性（`pMstage=1, DFS_stat=1`） | 无 | 患者级 | 随访/转移记录 / `UNKNOWN` | **基线任务默认禁用** | **极高后验泄露风险** | **UNVERIFIED** |
| `brainmeta` | `brain_meta_raw` | 脑转移标记 / Brain metastasis | `int` | `0`: 322, `1`: 1 (0.3%) | 仅 1 例阳性（`pMstage=0, TNMstage=3, DFS_stat=1`） | 无 | 患者级 | 随访/转移记录 / `UNKNOWN` | **基线任务默认禁用** | **极高后验泄露风险** | **UNVERIFIED** |

## 6. 生存结局与随访字段（独立保存于 `labels`）

| 原始字段名 | 标准化字段名 | 中英文含义 | 类型 | 患者级分布（n=323） | 编码语义与审计发现 | 单位 | 层级 | 来源 / 获取时点 | 可用任务 | 泄露风险 | 确认状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `更新_OS_statue` | `os_event_raw` | 总生存事件状态（拼写 `statue`）/ OS event | `int` | `0`: 239 (74.0%), `1`: 84 (26.0%) | 候选：`0=删失/存活, 1=死亡事件`；全部 `OS=1` 均满足 `DFS=1`；死因口径未确认 | 无 | 患者级 | 生存随访 / `FOLLOW_UP_OUTCOME` | **OS 预后目标** | **目标标签 / 后验结局** | **UNVERIFIED** |
| `更新_OS_a(月)` | `os_months_raw` | 总生存时长 / OS duration | `float` | 范围 `[0.3, 261.1]`，中位数 `61.4333` | 经 202 例双删失比值反推：`月数 = 天数 / 30`；含 2 例日历超限异常值（`2015-32434`=261.1, `2018-33146`=145.1）；`T0` 起点未确认 | 月（30 天/月） | 患者级 | 生存随访 / `FOLLOW_UP_OUTCOME` | **OS 预后目标** | **目标标签 / 后验结局** | **UNVERIFIED** |
| `更新_DFS_statue_a` | `dfs_event_raw` | 无病生存事件状态 / DFS event | `int` | `0`: 202 (62.5%), `1`: 121 (37.5%) | 候选：`0=无复发/删失, 1=复发/进展/死亡`；含 29 例 `pMstage=1` 却记 `DFS_stat=0`（需确认是否行 M1 根治术及事件定义） | 无 | 患者级 | 生存随访 / `FOLLOW_UP_OUTCOME` | **DFS 预后目标** | **目标标签 / 后验结局** | **UNVERIFIED** |
| `更新_DFS_a(月)` | `dfs_months_raw` | 无病生存时长 / DFS duration | `float` | 范围 `[0.0, 143.0144]`，中位数 `50.0370`；`0` 值共 `23` 例 | 经 202 例双删失比值反推：`月数 = 天数 / 30.4375`（`365.25/12`）；`23` 例 `0` 值全部为 `DFS=1`（21 例 `pM1`，2 例 `pM0`） | 月（30.4375 天/月） | 患者级 | 生存随访 / `FOLLOW_UP_OUTCOME` | **DFS 预后目标** | **目标标签 / 后验结局** | **UNVERIFIED** |
