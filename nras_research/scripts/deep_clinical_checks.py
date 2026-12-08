#!/usr/bin/env python3
"""Deep clinical/statistical verification checks on raw NRAS Excel data."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from audit_raw_excel import RAW_XLSX, parse_xlsx, analyze_sheet

def main() -> None:
    parsed = parse_xlsx(RAW_XLSX)
    sh = parsed["sheets"][0]
    an = analyze_sheet(sh)
    rows = an["dict_records"]
    headers = an["headers"]

    # Build patient map
    p_rows = defaultdict(list)
    for r in rows:
        p_rows[r["patient_id"]].append(r)
    patients = [v[0] for v in p_rows.values()]

    print("=== 1. slide_id == patient_id + section_index check ===")
    mismatch_slide = []
    for r in rows:
        expected = f"{r['patient_id']}{r['section_index']}"
        if r["slide_id"] != expected:
            mismatch_slide.append((r["patient_id"], r["slide_id"], r["section_index"], expected))
    print(f"Mismatches: {len(mismatch_slide)}", mismatch_slide[:10])

    print("\n=== 2. patient_id year distribution & NRAS balance by year ===")
    year_nras = defaultdict(Counter)
    for p in patients:
        yr = str(p["patient_id"]).split("-")[0]
        year_nras[yr][p["NRASstaus"]] += 1
    for yr in sorted(year_nras):
        print(f"  Year {yr}: total={sum(year_nras[yr].values())}, NRAS={dict(year_nras[yr])}")

    print("\n=== 3. Slides per patient by NRASstaus ===")
    nras_slides = defaultdict(list)
    for pid, rlist in p_rows.items():
        nras_slides[rlist[0]["NRASstaus"]].append(len(rlist))
    for k, v in sorted(nras_slides.items()):
        print(f"  NRAS={k}: patients={len(v)}, total_slides={sum(v)}, mean={sum(v)/len(v):.2f}, min={min(v)}, max={max(v)}")

    print("\n=== 4. pNstage=1 & LymphNode=0 vs TD (Tumor Deposits) ===")
    pn_ln_td = Counter((p["pNstage"], p["LymphNode"], p["TD"] > 0) for p in patients)
    for k, v in sorted(pn_ln_td.items()):
        print(f"  (pN={k[0]}, LymphNode={k[1]}, TD>0={k[2]}): {v}")
    print("  Exact rows with pNstage=1 and LymphNode=0:")
    for p in patients:
        if p["pNstage"] == 1 and p["LymphNode"] == 0:
            print("   ", {k: p[k] for k in ["patient_id", "pNstage", "LymphNode", "TD", "TNMstage", "pMstage"]})

    print("\n=== 5. pMstage vs organ mets AND survival/DFS ===")
    for pm_val in [0, 1]:
        sub = [p for p in patients if p["pMstage"] == pm_val]
        any_met = [p for p in sub if any(p[c] == 1 for c in ["livermeta", "lungmeta", "bonemeta", "brainmeta"])]
        no_met = [p for p in sub if all(p[c] == 0 for c in ["livermeta", "lungmeta", "bonemeta", "brainmeta"])]
        print(f"  pMstage={pm_val}: total={len(sub)}, any_4_met=1: {len(any_met)}, all_4_met=0: {len(no_met)}")
        if pm_val == 0 and any_met:
            dfs_stat_cnt = Counter(p["更新_DFS_statue_a"] for p in any_met)
            os_stat_cnt = Counter(p["更新_OS_statue"] for p in any_met)
            tnm_cnt = Counter(p["TNMstage"] for p in any_met)
            print(f"    -> pM=0 & met=1: TNM={dict(tnm_cnt)}, DFS_stat={dict(dfs_stat_cnt)}, OS_stat={dict(os_stat_cnt)}")
            for p in any_met[:10]:
                print("      ", {k: p[k] for k in ["patient_id", "TNMstage", "pMstage", "livermeta", "lungmeta", "bonemeta", "brainmeta", "更新_DFS_statue_a", "更新_DFS_a(月)", "更新_OS_statue", "更新_OS_a(月)"]})
        if pm_val == 1 and no_met:
            dfs_zero_cnt = Counter(float(p["更新_DFS_a(月)"]) == 0 for p in no_met)
            dfs_stat_cnt = Counter(p["更新_DFS_statue_a"] for p in no_met)
            tnm_cnt = Counter(p["TNMstage"] for p in no_met)
            print(f"    -> pM=1 & all_4_met=0: TNM={dict(tnm_cnt)}, DFS_stat={dict(dfs_stat_cnt)}, DFS_time==0={dict(dfs_zero_cnt)}")

    print("\n=== 6. All DFS_time == 0 patients (n=23) ===")
    for p in patients:
        if float(p["更新_DFS_a(月)"]) == 0:
            if p["pMstage"] == 0:
                print("  NON-M1 DFS==0:", {k: p[k] for k in ["patient_id", "TNMstage", "pNstage", "pMstage", "livermeta", "lungmeta", "bonemeta", "brainmeta", "更新_DFS_statue_a", "更新_DFS_a(月)", "更新_OS_statue", "更新_OS_a(月)"]})
    print("  Count by (pMstage, DFS_statue) for DFS_time==0:", Counter((p["pMstage"], p["更新_DFS_statue_a"]) for p in patients if float(p["更新_DFS_a(月)"]) == 0))
    print("  Count by (pMstage, DFS_statue) for ALL patients:", Counter((p["pMstage"], p["更新_DFS_statue_a"]) for p in patients))
    print("  pMstage==1 with DFS_time > 0:")
    for p in patients:
        if p["pMstage"] == 1 and float(p["更新_DFS_a(月)"]) > 0:
            print("   ", {k: p[k] for k in ["patient_id", "TNMstage", "pMstage", "livermeta", "lungmeta", "更新_DFS_statue_a", "更新_DFS_a(月)", "更新_OS_statue", "更新_OS_a(月)"]})

    print("\n=== 7. Molecular markers cross-tab & rare values (EMR, BRAFtest, MMRMSItest, KRAS, NRAS) ===")
    for col in ["EMR", "BRAFtest", "MMRMSItest"]:
        print(f"  Rows where {col} != default:")
        vals = Counter(p[col] for p in patients)
        rare_val = min(vals, key=vals.get)
        for p in patients:
            if p[col] == rare_val:
                print("   ", {k: p[k] for k in ["patient_id", "EMR", "Age50", "Gender", "Location", "BRAFtest", "KRASstaus", "NRASstaus", "MMRMSItest", "TNMstage", "pNstage", "pMstage"]})

    print("\n=== 8. Check OS vs DFS ratio (30 vs 30.4375 days/month) ===")
    ratios = []
    for p in patients:
        if p["更新_OS_statue"] == 0 and p["更新_DFS_statue_a"] == 0:
            os_m = float(p["更新_OS_a(月)"])
            dfs_m = float(p["更新_DFS_a(月)"])
            if dfs_m > 0:
                ratios.append(round(os_m / dfs_m, 6))
    print("  OS/DFS ratio for (OS=0, DFS=0) top 10:", Counter(ratios).most_common(10))

    print("\n=== 9. Survival by NRAS, KRAS, TNMstage ===")
    for col in ["NRASstaus", "KRASstaus", "TNMstage"]:
        print(f"  By {col}:")
        grp = defaultdict(list)
        for p in patients:
            grp[p[col]].append(p)
        for k, plist in sorted(grp.items()):
            os_ev = sum(p["更新_OS_statue"] for p in plist)
            dfs_ev = sum(p["更新_DFS_statue_a"] for p in plist)
            print(f"    {col}={k}: n={len(plist)}, OS_events={os_ev} ({os_ev/len(plist):.1%}), DFS_events={dfs_ev} ({dfs_ev/len(plist):.1%})")

if __name__ == "__main__":
    main()
