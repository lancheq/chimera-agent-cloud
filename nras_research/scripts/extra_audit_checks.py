#!/usr/bin/env python3
"""Additional checks: duplicate feature profiles, Location/Age50/Gender cross-tabs, exact float checks."""

from __future__ import annotations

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

    p_rows = defaultdict(list)
    for r in rows:
        p_rows[r["patient_id"]].append(r)
    patients = [v[0] for v in p_rows.values()]

    # 1. Check identical feature+outcome tuples across different patient_ids
    feat_cols = [h for h in an["headers"] if h not in ("patient_id", "slide_id", "section_index")]
    sig_map = defaultdict(list)
    for p in patients:
        sig = tuple(str(p[c]) for c in feat_cols)
        sig_map[sig].append(p["patient_id"])
    dup_sigs = {k: v for k, v in sig_map.items() if len(v) > 1}
    print(f"Identical 22-field profiles across different patient_ids: {len(dup_sigs)} groups")
    for k, pids in list(dup_sigs.items())[:10]:
        print("  ", pids)

    # Check identical clinical features (excluding survival)
    clin_cols = [h for h in feat_cols if not h.startswith("更新_")]
    csig_map = defaultdict(list)
    for p in patients:
        sig = tuple(p[c] for c in clin_cols)
        csig_map[sig].append(p["patient_id"])
    dup_csigs = [v for v in csig_map.values() if len(v) > 1]
    print(f"Identical 18-field clinical profiles (excluding survival): {len(dup_csigs)} groups (max group size={max((len(x) for x in dup_csigs), default=0)})")

    # 2. Check Location vs NRAS, KRAS, MMRMSI, EMR, Age50, Gender
    print("\n=== Location (1,2,3) cross-tabs ===")
    for loc in sorted({p["Location"] for p in patients}):
        sub = [p for p in patients if p["Location"] == loc]
        print(
            f"  Location={loc} (n={len(sub)}): "
            f"Age50=1:{sum(p['Age50']==1 for p in sub)}, "
            f"Gender=1:{sum(p['Gender']==1 for p in sub)}, "
            f"NRAS=1:{sum(p['NRASstaus']==1 for p in sub)}, "
            f"KRAS=1:{sum(p['KRASstaus']==1 for p in sub)}, "
            f"MMR=0:{sum(p['MMRMSItest']==0 for p in sub)}, "
            f"EMR=1:{sum(p['EMR']==1 for p in sub)}"
        )

    # 3. Check section_index format and slide_id suffix padding
    sec_lens = Counter(len(str(r["section_index"])) for r in rows)
    non_digit_sec = [r["section_index"] for r in rows if not str(r["section_index"]).isdigit()]
    print("\n=== section_index format ===")
    print("  lengths:", dict(sec_lens), "non-digit:", non_digit_sec[:10])

    # 4. Check OS_a and DFS_a numeric conversion for all 323 patients
    os_vals = []
    dfs_vals = []
    os_lt_dfs = []
    surv_anomalies = []
    for p in patients:
        os_s = p["更新_OS_statue"]
        os_t = float(p["更新_OS_a(月)"])
        dfs_s = p["更新_DFS_statue_a"]
        dfs_t = float(p["更新_DFS_a(月)"])
        os_vals.append(os_t)
        dfs_vals.append(dfs_t)
        if dfs_t > os_t + 1e-6:
            os_lt_dfs.append(p["patient_id"])
        # Check if OS_statue==0 and DFS_statue==0 but ratio != 30.4375/30
        if os_s == 0 and dfs_s == 0 and dfs_t > 0:
            ratio = os_t / dfs_t
            if abs(ratio - 30.4375 / 30.0) > 1e-3:
                surv_anomalies.append((p["patient_id"], os_t, dfs_t, ratio))
        # Check if OS_statue==1 and DFS_statue==1 and DFS_time == OS_time*(30/30.4375)
    print("\n=== Survival checks (all 323 patients) ===")
    print(f"  OS_time range: [{min(os_vals):.4f}, {max(os_vals):.4f}], median={sorted(os_vals)[len(os_vals)//2]:.4f}")
    print(f"  DFS_time range: [{min(dfs_vals):.4f}, {max(dfs_vals):.4f}], median={sorted(dfs_vals)[len(dfs_vals)//2]:.4f}")
    print(f"  DFS_time > OS_time count: {len(os_lt_dfs)}")
    print(f"  Censored (OS=0, DFS=0) ratio != 30.4375/30 count: {len(surv_anomalies)}", surv_anomalies[:10])
    # Check OS=0, DFS=1 (recurrence/progression without death)
    os0_dfs1 = [p for p in patients if p["更新_OS_statue"] == 0 and p["更新_DFS_statue_a"] == 1]
    os1_dfs1 = [p for p in patients if p["更新_OS_statue"] == 1 and p["更新_DFS_statue_a"] == 1]
    os0_dfs0 = [p for p in patients if p["更新_OS_statue"] == 0 and p["更新_DFS_statue_a"] == 0]
    os1_dfs0 = [p for p in patients if p["更新_OS_statue"] == 1 and p["更新_DFS_statue_a"] == 0]
    print(f"  (OS, DFS) status pairs: (0,0)={len(os0_dfs0)}, (0,1)={len(os0_dfs1)}, (1,1)={len(os1_dfs1)}, (1,0)={len(os1_dfs0)}")

    # 5. Check pMstage=1 patients: how many have DFS_time==0 vs >0, and check organ mets vs survival
    pm1 = [p for p in patients if p["pMstage"] == 1]
    print("\n=== pMstage=1 breakdown (n=72) ===")
    print("  (any_4_met=1, DFS_time==0, DFS_stat=1):", Counter((any(p[c]==1 for c in ["livermeta","lungmeta","bonemeta","brainmeta"]), float(p["更新_DFS_a(月)"])==0, p["更新_DFS_statue_a"]) for p in pm1))


if __name__ == "__main__":
    main()
