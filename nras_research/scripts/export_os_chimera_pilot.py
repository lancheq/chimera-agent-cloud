#!/usr/bin/env python3
"""Export CHIMERA-compatible per-case pilot files for os_prognosis (60m landmark).

Reads strictly from data/processed/ via NrasDataStore (never modifies processed files
or nras_pilot/). Exposes prompt_visible_fields in prompt.json, tool_gated_fields
(including authorized nras_status_raw under molecular_testing) in clinical.json,
and isolates OS outcomes in ground_truth.json.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nras_adapter import NrasDataStore  # noqa: E402

TASK = "os_prognosis"
CONTRACT_TASK = "os_prognosis_pilot"
OUT_DIR = ROOT / "data" / "chimera_adapter" / "os_pilot"
HORIZON_MONTHS = 60.0


def landmark_60m(event: int, months: float) -> int | None:
    if event not in (0, 1) or not math.isfinite(months) or months < 0:
        raise ValueError(f"Invalid OS outcome: event={event}, months={months}")
    if event == 0 and months < HORIZON_MONTHS:
        return None
    return int(event == 1 and months <= HORIZON_MONTHS)


def export_os_pilot(root: Path = ROOT) -> dict[str, int]:
    store = NrasDataStore(root)
    store.get_task_config(TASK)
    labels_by_pid = {}
    with (root / "data" / "processed" / "labels.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                labels_by_pid[row["patient_id"]] = row

    out_dir = root / "data" / "chimera_adapter" / "os_pilot"
    agent_dir = out_dir / "agent_input"
    agent_dir.mkdir(parents=True, exist_ok=True)

    gt_rows = []
    eligible_count = 0
    outlier_count = 0
    for pid in store.list_patient_ids():
        baseline = store.get_full_allowed_baseline(TASK, pid)
        slides = store.get_patient_slides(pid)
        sec_indices = [s["section_index"] for s in slides]
        case_dir = agent_dir / pid
        case_dir.mkdir(parents=True, exist_ok=True)

        prompt_payload = {
            "case_id": pid,
            "task": CONTRACT_TASK,
            "age_ge_50_flag_raw": baseline["age_ge_50_flag_raw"],
            "gender_raw": baseline["gender_raw"],
            "tumor_location_code_raw": baseline["tumor_location_code_raw"],
            "emr_flag_raw": baseline["emr_flag_raw"],
            "acquisition_time": "UNKNOWN",
        }
        clinical_payload = {
            "case_id": pid,
            "pathology_features": {
                "perineural_invasion_raw": baseline["perineural_invasion_raw"],
                "tumor_deposits_count_raw": baseline["tumor_deposits_count_raw"],
                "lymph_node_positive_raw": baseline["lymph_node_positive_raw"],
            },
            "staging_info": {
                "pn_stage_raw": baseline["pn_stage_raw"],
                "pm_stage_raw": baseline["pm_stage_raw"],
                "tnm_stage_raw": baseline["tnm_stage_raw"],
            },
            "molecular_testing": {
                "kras_status_raw": baseline["kras_status_raw"],
                "nras_status_raw": baseline["nras_status_raw"],
                "braf_test_raw": baseline["braf_test_raw"],
                "mmr_msi_status_raw": baseline["mmr_msi_status_raw"],
            },
            "slide_index": {
                "slide_count": baseline["slide_count"],
                "section_indices": sec_indices,
                "image_available": False,
            },
        }
        (case_dir / "prompt.json").write_text(
            json.dumps(prompt_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (case_dir / "clinical.json").write_text(
            json.dumps(clinical_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        target = store.get_target_labels(TASK, pid)
        lm = landmark_60m(int(target["os_event_raw"]), float(target["os_months_raw"]))
        if lm is not None:
            eligible_count += 1
        outlier = bool(labels_by_pid[pid]["surv_calendar_outlier_flag"])
        if outlier:
            outlier_count += 1
        gt_rows.append({
            "case_id": pid,
            "os_event_raw": int(target["os_event_raw"]),
            "os_months_raw": float(target["os_months_raw"]),
            "os_60m_landmark_label": lm,
            "surv_calendar_outlier_flag": outlier,
        })

    (out_dir / "ground_truth.json").write_text(
        json.dumps(gt_rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {
        "case_count": len(gt_rows),
        "eligible_60m_count": eligible_count,
        "calendar_outlier_count": outlier_count,
    }


def main() -> None:
    stats = export_os_pilot(ROOT)
    print(
        f"Exported OS CHIMERA pilot: {stats['case_count']} cases "
        f"({stats['eligible_60m_count']} eligible for 60m landmark, "
        f"{stats['calendar_outlier_count']} calendar outliers flagged)."
    )


if __name__ == "__main__":
    main()
