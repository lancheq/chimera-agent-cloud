#!/usr/bin/env python3
"""
Comprehensive raw audit of NRAS使用数据_20261207.xlsx using Python stdlib + lxml.
Checks workbook metadata, hidden sheets/rows/cols, formulas, styles, cell types,
exact raw values, uniqueness, patient-slide consistency, anomalies, and potential leakage.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

RAW_XLSX = Path("/Users/lancheq/Desktop/NRAS使用数据_20261207.xlsx")
OUT_DIR = Path("/Users/lancheq/.gemini/antigravity/scratch/nras_data_project/reports")

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def col_to_idx(col_ref: str) -> int:
    idx = 0
    for ch in col_ref:
        if ch.isalpha():
            idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx - 1


def split_cell_ref(ref: str) -> tuple[int, int]:
    m = re.match(r"^([A-Za-z]+)(\d+)$", ref)
    if not m:
        raise ValueError(f"Invalid cell ref: {ref}")
    return int(m.group(2)) - 1, col_to_idx(m.group(1))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_xlsx(path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(path, "r") as z:
        names = z.namelist()
        meta = {}
        for doc_name in ["docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"]:
            if doc_name in names:
                meta[doc_name] = z.read(doc_name).decode("utf-8", errors="replace")

        wb_xml = ET.fromstring(z.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rel_map = {
            el.attrib["Id"]: el.attrib["Target"]
            for el in rels_xml
        }

        defined_names = []
        dn_parent = wb_xml.find(f"{{{NS_MAIN}}}definedNames")
        if dn_parent is not None:
            for dn in dn_parent:
                defined_names.append({"name": dn.attrib, "text": dn.text})

        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            ss_xml = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in ss_xml.findall(f"{{{NS_MAIN}}}si"):
                parts = []
                for t in si.iter(f"{{{NS_MAIN}}}t"):
                    if t.text is not None:
                        parts.append(t.text)
                shared_strings.append("".join(parts))

        num_fmts = {}
        cell_xfs = []
        if "xl/styles.xml" in names:
            st_xml = ET.fromstring(z.read("xl/styles.xml"))
            nf_el = st_xml.find(f"{{{NS_MAIN}}}numFmts")
            if nf_el is not None:
                for nf in nf_el.findall(f"{{{NS_MAIN}}}numFmt"):
                    num_fmts[nf.attrib["numFmtId"]] = nf.attrib.get("formatCode", "")
            cx_el = st_xml.find(f"{{{NS_MAIN}}}cellXfs")
            if cx_el is not None:
                for xf in cx_el.findall(f"{{{NS_MAIN}}}xf"):
                    cell_xfs.append(xf.attrib)

        sheets_info = []
        sheets_el = wb_xml.find(f"{{{NS_MAIN}}}sheets")
        for s_el in sheets_el.findall(f"{{{NS_MAIN}}}sheet"):
            rid = s_el.attrib.get(f"{{{NS_REL}}}id")
            target = rel_map.get(rid, "")
            if not target.startswith("xl/"):
                target = "xl/" + target.lstrip("/")
            sheet_xml = ET.fromstring(z.read(target))

            hidden_cols = []
            cols_el = sheet_xml.find(f"{{{NS_MAIN}}}cols")
            if cols_el is not None:
                for col_el in cols_el.findall(f"{{{NS_MAIN}}}col"):
                    if col_el.attrib.get("hidden") in ("1", "true"):
                        hidden_cols.append(col_el.attrib)

            hidden_rows = []
            formula_cells = []
            style_ids_by_col = defaultdict(Counter)
            cell_types_by_col = defaultdict(Counter)
            rows_dict: dict[int, dict[int, Any]] = {}
            max_row = 0
            max_col = 0

            sheet_data = sheet_xml.find(f"{{{NS_MAIN}}}sheetData")
            for row_el in sheet_data.findall(f"{{{NS_MAIN}}}row"):
                r_idx = int(row_el.attrib["r"]) - 1
                if row_el.attrib.get("hidden") in ("1", "true"):
                    hidden_rows.append(r_idx + 1)
                max_row = max(max_row, r_idx + 1)
                row_map = rows_dict.setdefault(r_idx, {})
                for c_el in row_el.findall(f"{{{NS_MAIN}}}c"):
                    ref = c_el.attrib["r"]
                    rr, cc = split_cell_ref(ref)
                    max_col = max(max_col, cc + 1)
                    ctype = c_el.attrib.get("t", "n_or_empty")
                    s_id = c_el.attrib.get("s", "")
                    f_el = c_el.find(f"{{{NS_MAIN}}}f")
                    v_el = c_el.find(f"{{{NS_MAIN}}}v")
                    is_el = c_el.find(f"{{{NS_MAIN}}}is")
                    if f_el is not None:
                        formula_cells.append((ref, f_el.text))

                    val: Any = None
                    if ctype == "s" and v_el is not None and v_el.text is not None:
                        val = shared_strings[int(v_el.text)]
                    elif ctype == "inlineStr" and is_el is not None:
                        val = "".join(t.text or "" for t in is_el.iter(f"{{{NS_MAIN}}}t"))
                    elif ctype == "str" and v_el is not None:
                        val = v_el.text
                    elif ctype == "b" and v_el is not None:
                        val = bool(int(v_el.text))
                    elif ctype == "e" and v_el is not None:
                        val = f"#ERR:{v_el.text}"
                    elif v_el is not None and v_el.text is not None:
                        raw_txt = v_el.text
                        # Keep int if exact int, else float
                        if re.fullmatch(r"-?\d+", raw_txt):
                            val = int(raw_txt)
                        else:
                            val = float(raw_txt)
                    else:
                        ctype = "empty"

                    row_map[cc] = val
                    cell_types_by_col[cc][ctype] += 1
                    if s_id:
                        style_ids_by_col[cc][s_id] += 1

            # Check comments, autoFilter, mergeCells, dataValidations
            extra_tags = []
            merge_cells = []
            for child in sheet_xml:
                tag = child.tag.split("}")[-1]
                if tag not in ("sheetViews", "sheetFormatPr", "cols", "sheetData", "pageMargins", "dimension"):
                    extra_tags.append(tag)
                if tag == "mergeCells":
                    for mc in child:
                        merge_cells.append(mc.attrib.get("ref"))

            sheets_info.append({
                "name": s_el.attrib.get("name"),
                "sheetId": s_el.attrib.get("sheetId"),
                "state": s_el.attrib.get("state", "visible"),
                "target": target,
                "max_row": max_row,
                "max_col": max_col,
                "hidden_cols": hidden_cols,
                "hidden_rows_count": len(hidden_rows),
                "hidden_rows_sample": hidden_rows[:20],
                "formula_cells_count": len(formula_cells),
                "formula_cells_sample": formula_cells[:20],
                "extra_tags": extra_tags,
                "merge_cells": merge_cells,
                "rows_dict": rows_dict,
                "cell_types_by_col": {k: dict(v) for k, v in cell_types_by_col.items()},
                "style_ids_by_col": {k: dict(v) for k, v in style_ids_by_col.items()},
                "num_fmts": num_fmts,
                "cell_xfs": cell_xfs,
            })

        return {
            "zip_entries": names,
            "docProps": meta,
            "defined_names": defined_names,
            "shared_strings_count": len(shared_strings),
            "sheets": sheets_info,
        }


def analyze_sheet(sheet: dict[str, Any]) -> dict[str, Any]:
    rows_dict = sheet["rows_dict"]
    max_col = sheet["max_col"]
    max_row = sheet["max_row"]

    # Detect header row: skip leading title/merged banner rows where <=2 cells are populated
    header_row_idx = 0
    title_rows = []
    for r in range(min(5, max_row)):
        row_vals = [rows_dict.get(r, {}).get(c) for c in range(max_col)]
        non_empty = [v for v in row_vals if v is not None and str(v).strip() != ""]
        if len(non_empty) >= max(3, max_col // 2):
            header_row_idx = r
            break
        title_rows.append({"excel_row": r + 1, "values": [v for v in row_vals if v is not None]})

    headers = [rows_dict.get(header_row_idx, {}).get(c) for c in range(max_col)]

    records = []
    empty_rows = []
    for r in range(header_row_idx + 1, max_row):
        row = [rows_dict.get(r, {}).get(c) for c in range(max_col)]
        if all(v is None or (isinstance(v, str) and v.strip() == "") for v in row):
            empty_rows.append(r + 1)
            continue
        records.append((r + 1, row))  # 1-based Excel row number

    # Per-column profile
    col_profiles = []
    for c_idx, h in enumerate(headers):
        vals = [row[c_idx] for _, row in records]
        non_null = [v for v in vals if v is not None and not (isinstance(v, str) and v.strip() == "")]
        null_count = len(vals) - len(non_null)
        py_types = Counter(type(v).__name__ for v in non_null)
        ws_issues = [v for v in non_null if isinstance(v, str) and v != v.strip()]
        str_vals = [str(v) for v in non_null]
        distinct_count = len(set(non_null))
        freq = Counter(non_null)
        top_values = [(repr(k), cnt) for k, cnt in freq.most_common(25)]

        num_stats = None
        if non_null and all(isinstance(v, (int, float)) for v in non_null):
            s_vals = sorted(non_null)
            num_stats = {
                "min": s_vals[0],
                "max": s_vals[-1],
                "mean": round(sum(s_vals) / len(s_vals), 4),
                "median": s_vals[len(s_vals) // 2],
                "negative_count": sum(1 for v in s_vals if v < 0),
                "zero_count": sum(1 for v in s_vals if v == 0),
                "non_integer_count": sum(1 for v in s_vals if isinstance(v, float) and not v.is_integer()),
            }

        # Get style formats used in data rows
        style_counts = sheet["style_ids_by_col"].get(c_idx, {})
        fmt_codes = set()
        for sid in style_counts:
            xf = sheet["cell_xfs"][int(sid)]
            nf_id = xf.get("numFmtId", "0")
            fmt_codes.add(f"{nf_id}:{sheet['num_fmts'].get(nf_id, 'builtin')}")

        col_profiles.append({
            "col_index": c_idx,
            "header": h,
            "non_null_count": len(non_null),
            "null_count": null_count,
            "python_types": dict(py_types),
            "cell_types_xml": sheet["cell_types_by_col"].get(c_idx, {}),
            "distinct_count": distinct_count,
            "whitespace_issues_count": len(ws_issues),
            "top_values": top_values,
            "numeric_stats": num_stats,
            "excel_num_formats": sorted(fmt_codes),
        })

    # Convert records into dicts keyed by header
    dict_records = []
    for excel_row, row in records:
        d = {"_excel_row": excel_row}
        for i, h in enumerate(headers):
            d[h] = row[i]
        dict_records.append(d)

    # Exact duplicate rows (excluding _excel_row)
    row_tuples = [tuple(row) for _, row in records]
    dup_rows = sum(cnt - 1 for cnt in Counter(row_tuples).values() if cnt > 1)

    return {
        "title_rows": title_rows,
        "header_row_excel": header_row_idx + 1,
        "headers": headers,
        "total_data_rows": len(records),
        "empty_rows": empty_rows,
        "exact_duplicate_data_rows": dup_rows,
        "col_profiles": col_profiles,
        "dict_records": dict_records,
    }


def deep_patient_slide_audit(headers: list[str], records: list[dict[str, Any]]) -> dict[str, Any]:
    # Identify likely ID columns by checking headers
    patient_col = None
    slide_col = None
    for h in headers:
        hl = str(h).lower()
        if "patient" in hl and "id" in hl:
            patient_col = h
        if ("slide" in hl or "wsi" in hl or "image" in hl or "path" in hl) and ("id" in hl or "name" in hl):
            slide_col = h
    # Fallback print headers if not found
    if not patient_col or not slide_col:
        return {"headers": headers, "note": "Could not auto-detect patient_col or slide_col"}

    p_groups = defaultdict(list)
    s_groups = defaultdict(list)
    for r in records:
        p_groups[r[patient_col]].append(r)
        s_groups[r[slide_col]].append(r)

    # Check which columns vary within a patient!
    within_patient_varying = defaultdict(int)
    within_patient_examples = defaultdict(list)
    for pid, rows in p_groups.items():
        if len(rows) <= 1:
            continue
        for h in headers:
            if h == slide_col:
                continue
            vals = set(rows[i][h] for i in range(len(rows)))
            if len(vals) > 1:
                within_patient_varying[h] += 1
                if len(within_patient_examples[h]) < 5:
                    within_patient_examples[h].append({"patient_id": pid, "values": list(vals)})

    # Deduplicated patient-level table (assuming invariant fields, or flag if varying)
    patient_records = []
    for pid, rows in p_groups.items():
        patient_records.append(rows[0])

    # Check slide count distribution per patient
    slides_per_patient = Counter(len(rows) for rows in p_groups.values())
    dup_slide_ids = {sid: len(rows) for sid, rows in s_groups.items() if len(rows) > 1}

    # Check cross-field clinical relationships at patient level
    def get_col(name_candidates):
        for c in name_candidates:
            if c in headers:
                return c
        return None

    cross_checks = {}

    # Check KRAS vs NRAS
    kras_col = get_col(["KRASstaus", "KRASstatus", "KRAS"])
    nras_col = get_col(["NRASstaus", "NRASstatus", "NRAS"])
    braf_col = get_col(["BRAFtest", "BRAF"])
    if kras_col and nras_col:
        combo = Counter((r[kras_col], r[nras_col], r.get(braf_col)) for r in patient_records)
        cross_checks["KRAS_NRAS_BRAF_combos"] = {str(k): v for k, v in combo.items()}
        both_1 = [r[patient_col] for r in patient_records if r[kras_col] == 1 and r[nras_col] == 1]
        cross_checks["KRAS_1_and_NRAS_1_patients"] = both_1

    # Check pMstage vs organ metastases
    pm_col = get_col(["pMstage", "Mstage"])
    met_cols = [h for h in headers if "met" in str(h).lower() or "liver" in str(h).lower() or "lung" in str(h).lower() or "periton" in str(h).lower()]
    if pm_col:
        pm_vs_mets = Counter()
        pm_inconsistent = []
        for r in patient_records:
            pm = r[pm_col]
            mets_tuple = tuple((mc, r[mc]) for mc in met_cols)
            pm_vs_mets[(pm, mets_tuple)] += 1
            any_met_pos = any(r[mc] == 1 for mc in met_cols)
            all_met_zero = all(r[mc] == 0 for mc in met_cols)
            if (pm == 0 and any_met_pos) or (pm == 1 and all_met_zero) or (pm not in (0, 1)):
                pm_inconsistent.append({
                    "patient_id": r[patient_col],
                    pm_col: pm,
                    "mets": {mc: r[mc] for mc in met_cols},
                    "TNMstage": r.get("TNMstage"),
                })
        cross_checks["met_cols_detected"] = met_cols
        cross_checks["pM_vs_mets_distribution"] = {str(k): v for k, v in pm_vs_mets.items()}
        cross_checks["pM_vs_mets_potential_discrepancies_count"] = len(pm_inconsistent)
        cross_checks["pM_vs_mets_potential_discrepancies_sample"] = pm_inconsistent[:30]

    # Check pNstage vs LymphNode
    pn_col = get_col(["pNstage", "Nstage"])
    ln_col = get_col(["LymphNode", "lymphnode"])
    if pn_col and ln_col:
        pn_vs_ln = Counter((r[pn_col], r[ln_col]) for r in patient_records)
        cross_checks["pN_vs_LymphNode_distribution"] = {str(k): v for k, v in pn_vs_ln.items()}

    # Check TNMstage vs pNstage and pMstage
    tnm_col = get_col(["TNMstage"])
    if tnm_col and pn_col and pm_col:
        tnm_combo = Counter((r[tnm_col], r[pn_col], r[pm_col]) for r in patient_records)
        cross_checks["TNM_pN_pM_distribution"] = {str(k): v for k, v in tnm_combo.items()}

    # Check OS and DFS
    os_cols = [h for h in headers if "os" in str(h).lower() or "dfs" in str(h).lower()]
    cross_checks["survival_cols_detected"] = os_cols
    # Specific checks for OS/DFS values
    if all(c in headers for c in ["OS", "OS_time", "DFS", "DFS_time"]):
        pass
    surv_stats = {}
    for c in os_cols:
        vals = [r[c] for r in patient_records]
        surv_stats[c] = {
            "counter_top15": Counter(vals).most_common(15),
            "zero_count": sum(1 for v in vals if v == 0),
            "neg_count": sum(1 for v in vals if isinstance(v, (int, float)) and v < 0),
        }
    cross_checks["survival_col_stats"] = surv_stats

    # Check DFS_time == 0 or DFS_time > OS_time or DFS_status vs OS_status
    # Find exact survival col names
    os_time_col = next((h for h in os_cols if "os" in h.lower() and any(k in h.lower() for k in ("time", "month", "day", "surv", "月", "_a("))), None)
    os_stat_col = next((h for h in os_cols if h != os_time_col and "os" in h.lower()), None)
    dfs_time_col = next((h for h in os_cols if "dfs" in h.lower() and any(k in h.lower() for k in ("time", "month", "day", "surv", "月", "_a("))), None)
    dfs_stat_col = next((h for h in os_cols if h != dfs_time_col and "dfs" in h.lower()), None)
    cross_checks["detected_surv_mapping"] = {
        "os_stat": os_stat_col, "os_time": os_time_col,
        "dfs_stat": dfs_stat_col, "dfs_time": dfs_time_col,
    }
    if os_time_col and dfs_time_col and os_stat_col and dfs_stat_col:
        def to_float_or_none(v):
            if isinstance(v, (int, float)):
                return float(v)
            if isinstance(v, str):
                try:
                    return float(v.strip())
                except ValueError:
                    return None
            return None

        non_numeric_surv = []
        dfs_gt_os = []
        dfs_zero = []
        os_zero = []
        os1_dfs0 = []
        for r in patient_records:
            os_t_raw = r[os_time_col]
            dfs_t_raw = r[dfs_time_col]
            os_t = to_float_or_none(os_t_raw)
            dfs_t = to_float_or_none(dfs_t_raw)
            if (os_t_raw is not None and os_t is None) or (dfs_t_raw is not None and dfs_t is None) or isinstance(os_t_raw, str) or isinstance(dfs_t_raw, str):
                non_numeric_surv.append({
                    "patient_id": r[patient_col],
                    os_stat_col: r[os_stat_col], os_time_col: repr(os_t_raw),
                    dfs_stat_col: r[dfs_stat_col], dfs_time_col: repr(dfs_t_raw),
                })
            if os_t is not None and dfs_t is not None and dfs_t > os_t + 1e-6:
                dfs_gt_os.append({
                    "patient_id": r[patient_col],
                    os_stat_col: r[os_stat_col], os_time_col: os_t_raw,
                    dfs_stat_col: r[dfs_stat_col], dfs_time_col: dfs_t_raw,
                })
            if dfs_t == 0:
                dfs_zero.append({
                    "patient_id": r[patient_col],
                    os_stat_col: r[os_stat_col], os_time_col: os_t_raw,
                    dfs_stat_col: r[dfs_stat_col], dfs_time_col: dfs_t_raw,
                    pm_col: r.get(pm_col) if pm_col else None,
                    tnm_col: r.get(tnm_col) if tnm_col else None,
                })
            if os_t == 0:
                os_zero.append({
                    "patient_id": r[patient_col],
                    os_stat_col: r[os_stat_col], os_time_col: os_t_raw,
                    dfs_stat_col: r[dfs_stat_col], dfs_time_col: dfs_t_raw,
                })
            if r[os_stat_col] == 1 and r[dfs_stat_col] == 0:
                os1_dfs0.append({
                    "patient_id": r[patient_col],
                    os_stat_col: r[os_stat_col], os_time_col: os_t_raw,
                    dfs_stat_col: r[dfs_stat_col], dfs_time_col: dfs_t_raw,
                })

        cross_checks["non_numeric_or_str_surv_times"] = non_numeric_surv[:30]
        cross_checks["non_numeric_or_str_surv_times_count"] = len(non_numeric_surv)
        cross_checks["dfs_time_gt_os_time"] = dfs_gt_os
        cross_checks["dfs_time_eq_0_count"] = len(dfs_zero)
        cross_checks["dfs_time_eq_0_sample"] = dfs_zero[:30]
        cross_checks["os_time_eq_0"] = os_zero
        cross_checks["os_stat_1_and_dfs_stat_0"] = os1_dfs0

    # Patient-level distributions for ALL fields
    patient_level_distributions = {}
    for h in headers:
        if h == slide_col:
            continue
        vals = [r[h] for r in patient_records]
        c = Counter(vals)
        if len(c) <= 30:
            patient_level_distributions[h] = {repr(k): v for k, v in c.most_common()}
        else:
            non_null_vals = [v for v in vals if v is not None]
            types_present = sorted({type(v).__name__ for v in non_null_vals})
            num_vals = [float(v) for v in non_null_vals if isinstance(v, (int, float))]
            patient_level_distributions[h] = {
                "distinct": len(c),
                "types": types_present,
                "numeric_min": min(num_vals) if num_vals else None,
                "numeric_max": max(num_vals) if num_vals else None,
                "top10": [(repr(k), v) for k, v in c.most_common(10)],
            }

    return {
        "patient_col": patient_col,
        "slide_col": slide_col,
        "unique_patients": len(p_groups),
        "unique_slides": len(s_groups),
        "duplicate_slide_ids": dup_slide_ids,
        "slides_per_patient_dist": dict(sorted(slides_per_patient.items())),
        "within_patient_varying_fields": dict(within_patient_varying),
        "within_patient_varying_examples": dict(within_patient_examples),
        "patient_level_distributions": patient_level_distributions,
        "cross_checks": cross_checks,
        "sample_rows_first_5": records[:5],
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    digest = sha256_file(RAW_XLSX)
    parsed = parse_xlsx(RAW_XLSX)

    summary = {
        "file_path": str(RAW_XLSX),
        "file_size_bytes": RAW_XLSX.stat().st_size,
        "sha256": digest,
        "zip_entries": parsed["zip_entries"],
        "docProps": parsed["docProps"],
        "defined_names": parsed["defined_names"],
        "shared_strings_count": parsed["shared_strings_count"],
        "sheets": [],
    }

    for sh in parsed["sheets"]:
        an = analyze_sheet(sh)
        deep = deep_patient_slide_audit(an["headers"], an["dict_records"])
        summary["sheets"].append({
            "name": sh["name"],
            "sheetId": sh["sheetId"],
            "state": sh["state"],
            "max_row": sh["max_row"],
            "max_col": sh["max_col"],
            "hidden_cols": sh["hidden_cols"],
            "hidden_rows_count": sh["hidden_rows_count"],
            "formula_cells_count": sh["formula_cells_count"],
            "extra_tags": sh["extra_tags"],
            "merge_cells": sh["merge_cells"],
            "title_rows": an["title_rows"],
            "header_row_excel": an["header_row_excel"],
            "headers": an["headers"],
            "total_data_rows": an["total_data_rows"],
            "empty_rows": an["empty_rows"],
            "exact_duplicate_data_rows": an["exact_duplicate_data_rows"],
            "col_profiles": an["col_profiles"],
            "deep_audit": deep,
        })

    out_path = OUT_DIR / "raw_excel_audit.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")
    print(f"SHA256: {digest}")
    for sh in summary["sheets"]:
        print(f"Sheet '{sh['name']}' (state={sh['state']}): {sh['max_row']} rows x {sh['max_col']} cols, data_rows={sh['total_data_rows']}")
        print("Headers:", sh["headers"])
        da = sh["deep_audit"]
        print(f"Unique patients ({da.get('patient_col')}): {da.get('unique_patients')}, Unique slides ({da.get('slide_col')}): {da.get('unique_slides')}")
        print("Within-patient varying fields:", da.get("within_patient_varying_fields"))


if __name__ == "__main__":
    main()
