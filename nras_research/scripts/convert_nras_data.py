#!/usr/bin/env python3
"""
Deterministic, lossless conversion script for NRAS使用数据_20261207.xlsx.

Reads the raw Excel workbook in read-only mode (via zipfile + XML parsing),
verifies integrity and patient-slide consistency, and writes standardized:
  - data/raw_manifest.json
  - data/processed/patients.{jsonl,csv}
  - data/processed/slides.{jsonl,csv}
  - data/processed/labels.{jsonl,csv}
  - data/processed/splits_cv5_seed42.json
  - configs/data_dictionary.json
  - data/chimera_adapter/nras_pilot/{agent_input/<pid>/{prompt,clinical}.json,ground_truth.json}

Raw values are preserved without silent imputation, deletion, or semantic guessing.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from audit_raw_excel import RAW_XLSX, analyze_sheet, parse_xlsx, sha256_file  # noqa: E402

CONFIG_DIR = PROJECT_ROOT / "configs"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
CHIMERA_PILOT_DIR = PROJECT_ROOT / "data" / "chimera_adapter" / "nras_pilot"

# Exact raw header -> standardized name + static metadata
FIELD_SPECS: list[dict[str, Any]] = [
    {
        "raw_name": "patient_id",
        "std_name": "patient_id",
        "zh_meaning": "患者唯一标识（疑似年份-流水号格式，如 2015-02447）",
        "en_meaning": "Unique patient identifier (YYYY-NNNNN format)",
        "std_type": "string",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "Raw de-identified/pseudonymized hospital case ID string; prefix year appears to correspond to diagnosis/surgery year (2015–2020).",
        "source": "Hospital pathology/clinical registry",
        "acquisition_time": "BASELINE_REGISTRY_KEY",
        "allowed_tasks": ["linkage_only"],
        "leakage_risk": "HIGH_IF_USED_AS_FEATURE (year prefix / split key; never use as predictor feature or retrieval leak)",
        "semantic_verified": True,
        "notes": "Confirmed unique for 323 patients. Contains no direct name/national ID, but year prefix + case number is a quasi-identifier requiring private storage.",
    },
    {
        "raw_name": "slide_id",
        "std_name": "slide_id",
        "zh_meaning": "病理切片唯一标识（patient_id + 3位section_index）",
        "en_meaning": "Unique pathology slide identifier (patient_id + section_index)",
        "std_type": "string",
        "level": "slide",
        "unit": None,
        "encoding_semantics": "100% equals patient_id + section_index across all 2400 rows.",
        "source": "Pathology WSI index",
        "acquisition_time": "PATHOLOGY_SLIDE_INDEX",
        "allowed_tasks": ["slide_index_linkage_only"],
        "leakage_risk": "HIGH_IF_USED_AS_SPLIT_UNIT_OR_FEATURE (2400 slides map to 323 patients; must split by patient_id)",
        "semantic_verified": True,
        "notes": "No actual WSI image files or embeddings exist in the dataset.",
    },
    {
        "raw_name": "section_index",
        "std_name": "section_index",
        "zh_meaning": "同一患者下的切片序号（3位补零字符串，001–039）",
        "en_meaning": "Three-digit zero-padded slide section index within patient",
        "std_type": "string",
        "level": "slide",
        "unit": None,
        "encoding_semantics": "Zero-padded 3-character string ('001'..'039'); must remain string to preserve leading zeros.",
        "source": "Pathology WSI index",
        "acquisition_time": "PATHOLOGY_SLIDE_INDEX",
        "allowed_tasks": ["slide_index_only"],
        "leakage_risk": "LOW (slide count/section index may correlate with tumor size/resection complexity)",
        "semantic_verified": True,
        "notes": "Only field that varies within a patient (322 multi-slide patients, 1 single-slide patient).",
    },
    {
        "raw_name": "EMR",
        "std_name": "emr_flag_raw",
        "zh_meaning": "EMR标记（未确认：可能为内镜黏膜切除术或急诊/壁外等标记）",
        "en_meaning": "Unverified binary EMR flag (candidate: Endoscopic Mucosal Resection vs other)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED: {0: 321, 1: 2}. Candidate clinical hypothesis: 1 = Endoscopic Mucosal Resection (or EMR), 0 = No. Cannot verify from 2 positive cases alone.",
        "source": "Clinical/surgical table",
        "acquisition_time": "UNKNOWN",
        "allowed_tasks": ["nras_prediction_caution", "os_prognosis_caution", "dfs_prognosis_caution"],
        "leakage_risk": "UNKNOWN (extreme sparsity 2/323)",
        "semantic_verified": False,
        "notes": "Preserve raw value; mark semantic_verified=False.",
    },
    {
        "raw_name": "Age50",
        "std_name": "age_ge_50_flag_raw",
        "zh_meaning": "年龄二分类阈值标记（疑似 >=50 岁为 1，<50 岁为 0，边界需确认）",
        "en_meaning": "Binarized age indicator around 50 years (threshold direction unverified)",
        "std_type": "integer",
        "level": "patient",
        "unit": "boolean_code_50yr_threshold",
        "encoding_semantics": "UNVERIFIED EXACT BOUNDARY: {1: 289 (89.5%), 0: 34 (10.5%)}. Epidemiologically 1 likely denotes age >= 50 (or > 50) years and 0 denotes < 50 (or <= 50) years.",
        "source": "Demographics",
        "acquisition_time": "UNKNOWN (likely baseline/surgery)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": False,
        "notes": "Continuous exact age is absent; only binary Age50 is provided.",
    },
    {
        "raw_name": "Gender",
        "std_name": "gender_raw",
        "zh_meaning": "性别编码（0/1，男女对应关系未由提供方书面确认）",
        "en_meaning": "Binary sex/gender code (0/1 mapping unverified)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED: {1: 192 (59.4%), 0: 131 (40.6%)}. In CRC cohorts male proportion is typically ~55-60%, making 1=Male / 0=Female the leading candidate, but unconfirmed.",
        "source": "Demographics",
        "acquisition_time": "BASELINE",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": False,
        "notes": "Must not hardcode Male/Female text until confirmed.",
    },
    {
        "raw_name": "Location",
        "std_name": "tumor_location_code_raw",
        "zh_meaning": "原发肿瘤解剖部位编码（1/2/3，具体部位映射未确认）",
        "en_meaning": "Primary tumor anatomical location code (1/2/3 mapping unverified)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED: {1: 193 (59.8%), 2: 62 (19.2%), 3: 68 (21.1%)}. Candidate hypotheses: e.g. 1=Rectum / 2=Left / 3=Right OR 1=Right / 2=Left / 3=Rectum (all 4 MMRMSItest=0 cases occur in Location=1).",
        "source": "Clinical/surgical pathology",
        "acquisition_time": "UNKNOWN (likely baseline/surgery)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": False,
        "notes": "Keep integer code 1/2/3; treat strictly as nominal categorical variable, NOT ordinal.",
    },
    {
        "raw_name": "Perineuralinvasion",
        "std_name": "perineural_invasion_raw",
        "zh_meaning": "神经周侵犯（PNI）状态（0/1，按惯例 0=无，1=有，建议最终确认）",
        "en_meaning": "Perineural invasion (PNI) binary status",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "CANDIDATE_STANDARD: {0: 212 (65.6%), 1: 111 (34.4%)}; 0=Absent, 1=Present by pathology convention (needs final provider confirmation).",
        "source": "Surgical pathology",
        "acquisition_time": "UNKNOWN (likely post-resection pathology)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": False,
        "notes": "34.4% positivity matches CRC surgical pathology literature.",
    },
    {
        "raw_name": "TD",
        "std_name": "tumor_deposits_count_raw",
        "zh_meaning": "肿瘤沉积/癌结节数量（0–8，与pN1c结构关系高度一致）",
        "en_meaning": "Tumor deposits count (0–8)",
        "std_type": "integer",
        "level": "patient",
        "unit": "count",
        "encoding_semantics": "STRUCTURALLY CORROBORATED: integer count 0..8 (0: 264, >0: 59). All 10 cases with pNstage=1 & LymphNode=0 have TD >= 1, and 0 cases with pNstage=0 have TD > 0, matching AJCC 8th pN1c.",
        "source": "Surgical pathology",
        "acquisition_time": "UNKNOWN (likely post-resection pathology)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": True,
        "notes": "Strongly corroborated by pNstage & LymphNode cross-check; confirm whether exact count or capped.",
    },
    {
        "raw_name": "BRAFtest",
        "std_name": "braf_test_raw",
        "zh_meaning": "BRAF检测字段（编码极性/含义未确认：1占321例，0仅占2例）",
        "en_meaning": "Unverified BRAF test field (1: 321, 0: 2)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED: {1: 321 (99.4%), 0: 2 (0.6%)}. Ambiguous whether 1=Wild-type & 0=Mutant, OR 1=Tested & 0=Not tested, OR 1=Negative/0=Positive. Both 0 cases also have KRAS=1 or NRAS=1.",
        "source": "Molecular pathology",
        "acquisition_time": "UNKNOWN",
        "allowed_tasks": ["nras_prediction_caution", "os_prognosis_caution", "dfs_prognosis_caution"],
        "leakage_risk": "MEDIUM (unknown whether concurrent with NRAS panel and unverified polarity)",
        "semantic_verified": False,
        "notes": "Do NOT interpret 0/1 as mutant/wild-type without data provider confirmation.",
    },
    {
        "raw_name": "KRASstaus",
        "std_name": "kras_status_raw",
        "zh_meaning": "KRAS状态（原始列名拼写为staus；编码未最终确认，1占95例，0占228例）",
        "en_meaning": "KRAS status (raw typo 'staus'; coding unverified, likely 1=Mutant / 0=Wild-type)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED POLARITY: {0: 228 (70.6%), 1: 95 (29.4%)}. Candidate: 1=Mutant, 0=Wild-type (supported by inverse association with NRAS=1: 17.9% in KRAS=1 vs 64.9% in KRAS=0). Note 17 patients have KRAS=1 & NRAS=1.",
        "source": "Molecular pathology",
        "acquisition_time": "UNKNOWN (testing sequence vs NRAS unknown)",
        "allowed_tasks": ["nras_prediction_with_sequential_assumption", "os_prognosis", "dfs_prognosis", "controlled_evidence_recovery"],
        "leakage_risk": "MEDIUM-HIGH for NRAS prediction if tested on the same simultaneous RAS panel",
        "semantic_verified": False,
        "notes": "Raw column typo 'KRASstaus' preserved in data dictionary.",
    },
    {
        "raw_name": "NRASstaus",
        "std_name": "nras_status_raw",
        "zh_meaning": "NRAS状态（原始列名拼写为staus；1占165例，0占158例，疑似病例对照平衡采样）",
        "en_meaning": "NRAS status (raw typo 'staus'; 1: 165, 0: 158; likely enriched/balanced cohort)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED POLARITY: {1: 165 (51.1%), 0: 158 (48.9%)}. Likely 1=NRAS Mutant / 0=NRAS Wild-type, enriched ~1:1 relative to natural ~3-5% CRC prevalence. Stored in isolated labels table.",
        "source": "Molecular pathology",
        "acquisition_time": "UNKNOWN",
        "allowed_tasks": ["nras_prediction_target", "os_prognosis_feature_caution", "dfs_prognosis_feature_caution"],
        "leakage_risk": "TARGET_LABEL in nras_prediction; strictly isolated in labels table",
        "semantic_verified": False,
        "notes": "Must NOT be stored in baseline patients evidence table; exposed only per task visibility config.",
    },
    {
        "raw_name": "MMRMSItest",
        "std_name": "mmr_msi_status_raw",
        "zh_meaning": "MMR/MSI检测字段（编码含义未确认：1占319例，0占4例）",
        "en_meaning": "Unverified MMR/MSI field (1: 319, 0: 4)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "UNVERIFIED: {1: 319 (98.8%), 0: 4 (1.2%)}. Ambiguous whether 1=pMMR/MSS & 0=dMMR/MSI-H, OR 1=Tested & 0=Not tested.",
        "source": "Molecular pathology / IHC",
        "acquisition_time": "UNKNOWN",
        "allowed_tasks": ["nras_prediction_caution", "os_prognosis_caution", "dfs_prognosis_caution"],
        "leakage_risk": "LOW (extreme sparsity 4/323)",
        "semantic_verified": False,
        "notes": "All 4 cases with value 0 occur in Location=1 and NRASstaus=1.",
    },
    {
        "raw_name": "pNstage",
        "std_name": "pn_stage_raw",
        "zh_meaning": "病理N分期（0/1/2，与TNMstage及LymphNode+TD呈100%结构一致）",
        "en_meaning": "Pathological N stage (0/1/2 -> N0/N1/N2)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "STRUCTURALLY CORROBORATED: {0: 157, 1: 109, 2: 57}. Corresponds to pN0/pN1/pN2. 100% of pN=0 have LymphNode=0 & TD=0; 10 cases with pN=1 & LymphNode=0 all have TD>=1 (pN1c).",
        "source": "Surgical pathology staging",
        "acquisition_time": "UNKNOWN (post-surgical pathology)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": True,
        "notes": "Sub-categories (N1a/N1b/N1c, N2a/N2b) are collapsed to 0/1/2.",
    },
    {
        "raw_name": "pMstage",
        "std_name": "pm_stage_raw",
        "zh_meaning": "病理/基线M分期（0/1，与TNMstage==4完全一一对应）",
        "en_meaning": "Pathological/baseline distant metastasis M stage (0/1 -> M0/M1)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "STRUCTURALLY CORROBORATED: {0: 251, 1: 72}. Exact 1:1 correspondence with TNMstage==4 (all 72 M1 cases have TNMstage=4; all 251 M0 cases have TNMstage in {1,2,3}).",
        "source": "Clinical/surgical pathology staging",
        "acquisition_time": "UNKNOWN (likely baseline/index staging)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": True,
        "notes": "Differs from livermeta/lungmeta/bonemeta/brainmeta in 72 patients (22 pM0 with organ_meta=1; 50 pM1 with all 4 organ_meta=0).",
    },
    {
        "raw_name": "TNMstage",
        "std_name": "tnm_stage_raw",
        "zh_meaning": "总TNM分期（1/2/3/4 对应 I/II/III/IV期，缺独立pT分期字段）",
        "en_meaning": "Overall AJCC TNM stage (1..4 -> Stage I..IV)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "STRUCTURALLY CORROBORATED: {1: 53, 2: 76, 3: 122, 4: 72}. Stage I/II all have pN=0,pM=0; Stage III all have pN in {1,2},pM=0; Stage IV all have pM=1.",
        "source": "Staging summary",
        "acquisition_time": "UNKNOWN (likely baseline/index staging)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW (monotonically associates with OS/DFS events)",
        "semantic_verified": True,
        "notes": "pT stage is absent, so Stage I vs Stage II cannot be derived from pN/pM alone.",
    },
    {
        "raw_name": "LymphNode",
        "std_name": "lymph_node_positive_raw",
        "zh_meaning": "区域淋巴结转移二分类状态（0=阴性，1=阳性）",
        "en_meaning": "Regional lymph node metastasis binary status (0=negative, 1=positive)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "STRUCTURALLY CORROBORATED: {0: 167, 1: 156}. All 156 LymphNode=1 have pNstage in {1,2}; 157 LymphNode=0 have pN=0; remaining 10 LymphNode=0 have pN=1 & TD>=1 (pN1c).",
        "source": "Surgical pathology",
        "acquisition_time": "UNKNOWN (post-surgical pathology)",
        "allowed_tasks": ["nras_prediction", "os_prognosis", "dfs_prognosis", "similar_case_retrieval", "controlled_evidence_recovery"],
        "leakage_risk": "LOW",
        "semantic_verified": True,
        "notes": "Do not treat (pNstage=1, LymphNode=0) as a data error without checking TD.",
    },
    {
        "raw_name": "livermeta",
        "std_name": "liver_meta_raw",
        "zh_meaning": "肝转移标记（0/1，高度疑似含随访复发转移事件：阳性者100%伴DFS事件=1）",
        "en_meaning": "Liver metastasis indicator (0/1; suspected post-op/follow-up leakage risk)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "TIME_UNVERIFIED / SUSPECTED_POSTERIOR: {0: 290, 1: 33}. 12 positive cases have pMstage=0 (TNM 1-3) and 100% (33/33) have DFS_stat=1.",
        "source": "Clinical/follow-up registry",
        "acquisition_time": "UNKNOWN (strongly suspected post-baseline follow-up or cumulative)",
        "allowed_tasks": [],
        "leakage_risk": "CRITICAL_POSTERIOR_LEAKAGE_RISK (blocked from baseline inputs by default)",
        "semantic_verified": False,
        "notes": "Must NOT be used as baseline predictor input until observation time is verified.",
    },
    {
        "raw_name": "lungmeta",
        "std_name": "lung_meta_raw",
        "zh_meaning": "肺转移标记（0/1，高度疑似含随访复发转移事件：阳性者100%伴DFS事件=1）",
        "en_meaning": "Lung metastasis indicator (0/1; suspected post-op/follow-up leakage risk)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "TIME_UNVERIFIED / SUSPECTED_POSTERIOR: {0: 302, 1: 21}. 15 positive cases have pMstage=0 and 100% (21/21) have DFS_stat=1.",
        "source": "Clinical/follow-up registry",
        "acquisition_time": "UNKNOWN (strongly suspected post-baseline follow-up or cumulative)",
        "allowed_tasks": [],
        "leakage_risk": "CRITICAL_POSTERIOR_LEAKAGE_RISK (blocked from baseline inputs by default)",
        "semantic_verified": False,
        "notes": "Must NOT be used as baseline predictor input until observation time is verified.",
    },
    {
        "raw_name": "bonemeta",
        "std_name": "bone_meta_raw",
        "zh_meaning": "骨转移标记（0/1，仅1例阳性且伴pM1与DFS=1）",
        "en_meaning": "Bone metastasis indicator (0/1; n=1 positive; suspected posterior risk)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "TIME_UNVERIFIED / SUSPECTED_POSTERIOR: {0: 322, 1: 1}. Single positive case has pMstage=1 and DFS_stat=1.",
        "source": "Clinical/follow-up registry",
        "acquisition_time": "UNKNOWN",
        "allowed_tasks": [],
        "leakage_risk": "CRITICAL_POSTERIOR_LEAKAGE_RISK (blocked from baseline inputs by default)",
        "semantic_verified": False,
        "notes": "Extreme sparsity (1/323) and unverified timing.",
    },
    {
        "raw_name": "brainmeta",
        "std_name": "brain_meta_raw",
        "zh_meaning": "脑转移标记（0/1，仅1例阳性且pM0/TNM3/DFS=1）",
        "en_meaning": "Brain metastasis indicator (0/1; n=1 positive; suspected posterior risk)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "TIME_UNVERIFIED / SUSPECTED_POSTERIOR: {0: 322, 1: 1}. Single positive case has pMstage=0, TNMstage=3, DFS_stat=1.",
        "source": "Clinical/follow-up registry",
        "acquisition_time": "UNKNOWN",
        "allowed_tasks": [],
        "leakage_risk": "CRITICAL_POSTERIOR_LEAKAGE_RISK (blocked from baseline inputs by default)",
        "semantic_verified": False,
        "notes": "Extreme sparsity (1/323) and pM0 with DFS_stat=1 supports post-op metastasis coding.",
    },
    {
        "raw_name": "更新_OS_statue",
        "std_name": "os_event_raw",
        "zh_meaning": "总生存（OS）事件状态（原始列名拼写statue；0=删失/存活，1=死亡事件）",
        "en_meaning": "Overall survival event status (raw typo 'statue'; 0=censored, 1=event/death)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "CANDIDATE_STANDARD: {0: 239 (74.0%), 1: 84 (26.0%)}. All os_event=1 also have dfs_event=1 (0 exceptions). Exact censoring definition & cause-specific vs all-cause death unconfirmed.",
        "source": "Follow-up survival registry",
        "acquisition_time": "FOLLOW_UP_OUTCOME",
        "allowed_tasks": ["os_prognosis_target"],
        "leakage_risk": "TARGET_LABEL / POSTERIOR_OUTCOME (must never appear in non-OS inputs)",
        "semantic_verified": False,
        "notes": "Stored in isolated labels table.",
    },
    {
        "raw_name": "更新_OS_a(月)",
        "std_name": "os_months_raw",
        "zh_meaning": "总生存时间（月，按 days/30 换算；Excel中混存str和float）",
        "en_meaning": "Overall survival duration in months (converted from days/30; mixed XML types)",
        "std_type": "float",
        "level": "patient",
        "unit": "months (30 days/month)",
        "encoding_semantics": "Numeric duration [0.3, 261.1] months. Censored ratio check proves OS_months = days / 30. Contains 2 calendar outliers: 2015-32434 (261.1m) and 2018-33146 (145.1m). Time origin T0 unconfirmed.",
        "source": "Follow-up survival registry",
        "acquisition_time": "FOLLOW_UP_OUTCOME",
        "allowed_tasks": ["os_prognosis_target"],
        "leakage_risk": "TARGET_LABEL / POSTERIOR_OUTCOME",
        "semantic_verified": False,
        "notes": "Parsed lossless to float64 while keeping raw string representation in raw_manifest/audit.",
    },
    {
        "raw_name": "更新_DFS_statue_a",
        "std_name": "dfs_event_raw",
        "zh_meaning": "无病生存（DFS）事件状态（0=无事件/删失，1=复发/进展/死亡事件）",
        "en_meaning": "Disease-free survival event status (0=censored, 1=DFS event)",
        "std_type": "integer",
        "level": "patient",
        "unit": None,
        "encoding_semantics": "CANDIDATE_STANDARD: {0: 202 (62.5%), 1: 121 (37.5%)}. Consistent with OS (all OS=1 => DFS=1). Exact event definition (recurrence vs progression vs death vs baseline M1) unconfirmed.",
        "source": "Follow-up survival registry",
        "acquisition_time": "FOLLOW_UP_OUTCOME",
        "allowed_tasks": ["dfs_prognosis_target"],
        "leakage_risk": "TARGET_LABEL / POSTERIOR_OUTCOME",
        "semantic_verified": False,
        "notes": "Stored in isolated labels table.",
    },
    {
        "raw_name": "更新_DFS_a(月)",
        "std_name": "dfs_months_raw",
        "zh_meaning": "无病生存时间（月，按 days/30.4375 换算；23例取值为0且DFS_statue=1）",
        "en_meaning": "Disease-free survival duration in months (converted from days/30.4375; 23 zeros)",
        "std_type": "float",
        "level": "patient",
        "unit": "months (30.4375 days/month = 365.25/12)",
        "encoding_semantics": "Numeric duration [0.0, 143.0144] months. Censored ratio check proves DFS_months = days / 30.4375. 23 cases have dfs_months=0 & dfs_event=1 (21 pM1/Stage IV, 2 pM0: 2019-17821, 2020-17604).",
        "source": "Follow-up survival registry",
        "acquisition_time": "FOLLOW_UP_OUTCOME",
        "allowed_tasks": ["dfs_prognosis_target"],
        "leakage_risk": "TARGET_LABEL / POSTERIOR_OUTCOME",
        "semantic_verified": False,
        "notes": "Time unit differs slightly from OS (30.4375 vs 30 days/month); standardized days_approx is additionally computed without overwriting raw months.",
    },
]

# Columns placed in patients vs slides vs labels
PATIENT_EVIDENCE_COLS = [
    "emr_flag_raw",
    "age_ge_50_flag_raw",
    "gender_raw",
    "tumor_location_code_raw",
    "perineural_invasion_raw",
    "tumor_deposits_count_raw",
    "braf_test_raw",
    "kras_status_raw",
    "mmr_msi_status_raw",
    "pn_stage_raw",
    "pm_stage_raw",
    "tnm_stage_raw",
    "lymph_node_positive_raw",
    "liver_meta_raw",
    "lung_meta_raw",
    "bone_meta_raw",
    "brain_meta_raw",
]

LABEL_COLS = [
    "nras_status_raw",
    "os_event_raw",
    "os_months_raw",
    "dfs_event_raw",
    "dfs_months_raw",
]


def parse_float_lossless(val: Any) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        return float(val.strip())
    raise ValueError(f"Cannot convert survival time to float: {val!r}")


def build_cv5_splits(label_rows: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Stratified 5-fold patient-level CV split by (nras_status_raw, tnm_stage_raw)."""
    rng = random.Random(seed)
    strata: dict[tuple[int, int], list[str]] = defaultdict(list)
    for row in label_rows:
        key = (int(row["nras_status_raw"]), int(row["_tnm_stage_for_strat"]))
        strata[key].append(row["patient_id"])

    folds: list[list[str]] = [[] for _ in range(5)]
    # Sort strata deterministically, shuffle within stratum, round-robin assign
    offset = 0
    for key in sorted(strata):
        pids = sorted(strata[key])
        rng.shuffle(pids)
        for pid in pids:
            folds[offset % 5].append(pid)
            offset += 1

    folds = [sorted(f) for f in folds]
    return {
        "schema_version": "1.0.0",
        "provisional": True,
        "note": "Provisional 5-fold patient-level stratified CV split (seed=42, stratified by nras_status_raw x tnm_stage_raw). Freeze only after final task definitions and clinical confirmations.",
        "seed": seed,
        "num_folds": 5,
        "total_patients": len(label_rows),
        "folds": {
            f"fold_{i}": {
                "val_patient_ids": folds[i],
                "val_count": len(folds[i]),
                "train_count": len(label_rows) - len(folds[i]),
            }
            for i in range(5)
        },
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fieldnames})


def main() -> None:
    if not RAW_XLSX.exists():
        raise FileNotFoundError(f"Raw Excel not found: {RAW_XLSX}")

    sha256 = sha256_file(RAW_XLSX)
    parsed = parse_xlsx(RAW_XLSX)
    sh = parsed["sheets"][0]
    an = analyze_sheet(sh)
    raw_rows = an["dict_records"]
    headers = an["headers"]

    raw_to_std = {sp["raw_name"]: sp["std_name"] for sp in FIELD_SPECS}
    missing_specs = [h for h in headers if h not in raw_to_std]
    if missing_specs:
        raise ValueError(f"Unmapped raw headers: {missing_specs}")

    # Group by patient_id and verify 100% patient-level invariance
    patient_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in raw_rows:
        patient_groups[str(r["patient_id"])].append(r)

    slides_out: list[dict[str, Any]] = []
    patients_out: list[dict[str, Any]] = []
    labels_out: list[dict[str, Any]] = []
    strat_helper: list[dict[str, Any]] = []

    seen_slides: set[str] = set()
    for pid in sorted(patient_groups):
        grp = patient_groups[pid]
        first = grp[0]

        # Strict invariance check across all patient-level raw columns
        for h in headers:
            if h in ("slide_id", "section_index"):
                continue
            vals = {r[h] for r in grp}
            if len(vals) != 1:
                raise ValueError(f"Inconsistent patient-level column {h} for {pid}: {vals}")

        # Build slide records sorted by section_index
        sec_list: list[str] = []
        for r in sorted(grp, key=lambda x: str(x["section_index"])):
            sid = str(r["slide_id"])
            sec = str(r["section_index"])
            if sid in seen_slides:
                raise ValueError(f"Duplicate slide_id: {sid}")
            if sid != f"{pid}{sec}":
                raise ValueError(f"slide_id mismatch: {sid} != {pid}{sec}")
            seen_slides.add(sid)
            sec_list.append(sec)
            slides_out.append({
                "slide_id": sid,
                "patient_id": pid,
                "section_index": sec,
                "image_path": None,
                "image_available": False,
                "source_excel_row": int(r["_excel_row"]),
            })

        # Map patient evidence fields (raw preserved)
        p_rec: dict[str, Any] = {"patient_id": pid}
        for raw_h, std_h in raw_to_std.items():
            if std_h in PATIENT_EVIDENCE_COLS:
                p_rec[std_h] = int(first[raw_h])

        p_rec["slide_count"] = len(grp)
        p_rec["section_indices"] = sec_list
        p_rec["id_year_prefix"] = int(pid.split("-")[0])

        # Compute transparent audit flags without altering raw values
        os_m = parse_float_lossless(first["更新_OS_a(月)"])
        dfs_m = parse_float_lossless(first["更新_DFS_a(月)"])
        os_ev = int(first["更新_OS_statue"])
        dfs_ev = int(first["更新_DFS_statue_a"])
        any_organ_meta = any(
            int(first[c]) == 1 for c in ("livermeta", "lungmeta", "bonemeta", "brainmeta")
        )
        max_calendar_m = (2026 - int(pid.split("-")[0]) + 1) * 12

        audit_flags = {
            "kras_nras_dual_positive_flag": bool(
                int(first["KRASstaus"]) == 1 and int(first["NRASstaus"]) == 1
            ),
            "pn1_with_ln0_td_pos_flag": bool(
                int(first["pNstage"]) == 1 and int(first["LymphNode"]) == 0 and int(first["TD"]) > 0
            ),
            "pm0_with_organ_meta_flag": bool(int(first["pMstage"]) == 0 and any_organ_meta),
            "pm1_without_4organ_meta_flag": bool(int(first["pMstage"]) == 1 and not any_organ_meta),
            "dfs_zero_flag": bool(dfs_m == 0.0),
            "surv_calendar_outlier_flag": bool(os_m > max_calendar_m),
        }
        p_rec["audit_flags_non_outcome"] = {
            "kras_nras_dual_positive_flag": audit_flags["kras_nras_dual_positive_flag"],
            "pn1_with_ln0_td_pos_flag": audit_flags["pn1_with_ln0_td_pos_flag"],
            "pm0_with_organ_meta_flag": audit_flags["pm0_with_organ_meta_flag"],
            "pm1_without_4organ_meta_flag": audit_flags["pm1_without_4organ_meta_flag"],
        }
        p_rec["acquisition_time"] = "UNKNOWN"
        patients_out.append(p_rec)

        lbl_rec: dict[str, Any] = {
            "patient_id": pid,
            "nras_status_raw": int(first["NRASstaus"]),
            "os_event_raw": os_ev,
            "os_months_raw": os_m,
            "os_months_raw_str": str(first["更新_OS_a(月)"]),
            "os_days_approx": round(os_m * 30.0, 4),
            "dfs_event_raw": dfs_ev,
            "dfs_months_raw": dfs_m,
            "dfs_months_raw_str": str(first["更新_DFS_a(月)"]),
            "dfs_days_approx": round(dfs_m * 30.4375, 4),
            "dfs_zero_flag": audit_flags["dfs_zero_flag"],
            "surv_calendar_outlier_flag": audit_flags["surv_calendar_outlier_flag"],
        }
        labels_out.append(lbl_rec)
        strat_helper.append({**lbl_rec, "_tnm_stage_for_strat": int(first["TNMstage"])})

    # Write processed datasets
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    write_jsonl(PROCESSED_DIR / "patients.jsonl", patients_out)
    write_jsonl(PROCESSED_DIR / "slides.jsonl", slides_out)
    write_jsonl(PROCESSED_DIR / "labels.jsonl", labels_out)

    # CSV exports (flatten list/dict cols cleanly)
    patients_csv_rows = []
    for p in patients_out:
        row = {k: v for k, v in p.items() if k not in ("section_indices", "audit_flags_non_outcome")}
        row["section_indices"] = "|".join(p["section_indices"])
        for fk, fv in p["audit_flags_non_outcome"].items():
            row[fk] = fv
        patients_csv_rows.append(row)
    patient_csv_cols = [
        "patient_id",
        *PATIENT_EVIDENCE_COLS,
        "slide_count",
        "section_indices",
        "id_year_prefix",
        "acquisition_time",
        "kras_nras_dual_positive_flag",
        "pn1_with_ln0_td_pos_flag",
        "pm0_with_organ_meta_flag",
        "pm1_without_4organ_meta_flag",
    ]
    write_csv(PROCESSED_DIR / "patients.csv", patients_csv_rows, patient_csv_cols)

    slide_csv_cols = ["slide_id", "patient_id", "section_index", "image_path", "image_available", "source_excel_row"]
    write_csv(PROCESSED_DIR / "slides.csv", slides_out, slide_csv_cols)

    label_csv_cols = [
        "patient_id",
        "nras_status_raw",
        "os_event_raw",
        "os_months_raw",
        "os_months_raw_str",
        "os_days_approx",
        "dfs_event_raw",
        "dfs_months_raw",
        "dfs_months_raw_str",
        "dfs_days_approx",
        "dfs_zero_flag",
        "surv_calendar_outlier_flag",
    ]
    write_csv(PROCESSED_DIR / "labels.csv", labels_out, label_csv_cols)

    # Write provisional CV5 split manifest
    cv5 = build_cv5_splits(strat_helper, seed=42)
    (PROCESSED_DIR / "splits_cv5_seed42.json").write_text(
        json.dumps(cv5, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Build complete machine-readable data dictionary with observed distributions
    col_prof_by_raw = {cp["header"]: cp for cp in an["col_profiles"]}
    dict_entries = []
    all_records_by_patient = {pid: grp[0] for pid, grp in patient_groups.items()}
    for sp in FIELD_SPECS:
        raw_h = sp["raw_name"]
        cp = col_prof_by_raw[raw_h]
        if sp["level"] == "patient":
            pvals = [r[raw_h] for r in all_records_by_patient.values()]
            if raw_h in ("更新_OS_a(月)", "更新_DFS_a(月)"):
                fvals = [parse_float_lossless(v) for v in pvals]
                p_dist = {
                    "count": len(fvals),
                    "min": min(fvals),
                    "max": max(fvals),
                    "median": sorted(fvals)[len(fvals) // 2],
                    "zero_count": sum(1 for x in fvals if x == 0.0),
                }
            elif raw_h == "patient_id":
                p_dist = {"unique_count": len(set(pvals))}
            else:
                p_dist = {str(k): v for k, v in sorted(Counter(pvals).items(), key=lambda kv: str(kv[0]))}
        else:
            p_dist = {
                "slide_rows_count": cp["non_null_count"],
                "distinct_count": cp["distinct_count"],
            }
        dict_entries.append({
            **sp,
            "excel_raw_python_types": cp["python_types"],
            "null_count_raw": cp["null_count"],
            "patient_level_distribution": p_dist,
        })

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (CONFIG_DIR / "data_dictionary.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "source_file": str(RAW_XLSX),
                "source_sha256": sha256,
                "field_count": len(dict_entries),
                "fields": dict_entries,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Raw manifest
    manifest = {
        "raw_file_path": str(RAW_XLSX),
        "raw_file_size_bytes": RAW_XLSX.stat().st_size,
        "raw_file_sha256": sha256,
        "converted_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "sheet_name": sh["name"],
        "excel_title_row": an["title_rows"],
        "excel_header_row": an["header_row_excel"],
        "raw_data_rows": len(raw_rows),
        "unique_patients": len(patients_out),
        "unique_slides": len(slides_out),
        "outputs": {
            "patients_jsonl": str(PROCESSED_DIR / "patients.jsonl"),
            "slides_jsonl": str(PROCESSED_DIR / "slides.jsonl"),
            "labels_jsonl": str(PROCESSED_DIR / "labels.jsonl"),
            "splits_cv5": str(PROCESSED_DIR / "splits_cv5_seed42.json"),
            "data_dictionary": str(CONFIG_DIR / "data_dictionary.json"),
        },
    }
    (PROJECT_ROOT / "data" / "raw_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Build minimal CHIMERA-compatible pilot view for nras_prediction (strictly isolated)
    agent_input_dir = CHIMERA_PILOT_DIR / "agent_input"
    agent_input_dir.mkdir(parents=True, exist_ok=True)
    gt_list = []
    for p_rec, lbl_rec in zip(patients_out, labels_out):
        pid = p_rec["patient_id"]
        case_dir = agent_input_dir / pid
        case_dir.mkdir(parents=True, exist_ok=True)
        prompt_payload = {
            "case_id": pid,
            "task": "nras_prediction_pilot",
            "age_ge_50_flag_raw": p_rec["age_ge_50_flag_raw"],
            "gender_raw": p_rec["gender_raw"],
            "tumor_location_code_raw": p_rec["tumor_location_code_raw"],
            "emr_flag_raw": p_rec["emr_flag_raw"],
            "acquisition_time": "UNKNOWN",
        }
        clinical_payload = {
            "case_id": pid,
            "pathology_features": {
                "perineural_invasion_raw": p_rec["perineural_invasion_raw"],
                "tumor_deposits_count_raw": p_rec["tumor_deposits_count_raw"],
                "lymph_node_positive_raw": p_rec["lymph_node_positive_raw"],
            },
            "staging_info": {
                "pn_stage_raw": p_rec["pn_stage_raw"],
                "pm_stage_raw": p_rec["pm_stage_raw"],
                "tnm_stage_raw": p_rec["tnm_stage_raw"],
            },
            "molecular_testing": {
                "kras_status_raw": p_rec["kras_status_raw"],
                "braf_test_raw": p_rec["braf_test_raw"],
                "mmr_msi_status_raw": p_rec["mmr_msi_status_raw"],
            },
            "slide_index": {
                "slide_count": p_rec["slide_count"],
                "section_indices": p_rec["section_indices"],
                "image_available": False,
            },
        }
        (case_dir / "prompt.json").write_text(
            json.dumps(prompt_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (case_dir / "clinical.json").write_text(
            json.dumps(clinical_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        gt_list.append({
            "case_id": pid,
            "nras_status_raw": lbl_rec["nras_status_raw"],
        })
    (CHIMERA_PILOT_DIR / "ground_truth.json").write_text(
        json.dumps(gt_list, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(
        f"Converted {len(raw_rows)} slide rows -> {len(patients_out)} patients, "
        f"{len(slides_out)} slides, {len(labels_out)} labels. SHA256={sha256}"
    )


if __name__ == "__main__":
    main()
