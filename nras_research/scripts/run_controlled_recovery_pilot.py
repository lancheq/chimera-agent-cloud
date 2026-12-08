"""Measure controlled masking and deterministic MCP-based evidence recovery."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nras_adapter import NrasDataStore, NrasMcpToolbox, ObservationLedger

TASK = "controlled_evidence_recovery"
OUTPUT = Path("data/experiments/controlled_recovery_pilot_v1")
SPLITS = Path("data/processed/splits_cv5_seed42.json")
CLINICAL_TOOLS = ("get_staging_info", "get_pathology_features", "get_molecular_testing")
A2_FIELDS = ("pn_stage_raw", "lymph_node_positive_raw", "tumor_deposits_count_raw")
A3_FIELDS = ("tnm_stage_raw", "pm_stage_raw")


def processed_hashes(root: Path) -> dict[str, str]:
    return {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in sorted((root / "data/processed").rglob("*")) if path.is_file()
    }


def n1c_conflict(summary: dict) -> bool:
    return tuple(summary.get(field) for field in A2_FIELDS) == (1, 0, 0)


def stage_conflict(summary: dict) -> bool:
    stage, pm = (summary.get(field) for field in A3_FIELDS)
    return stage in (1, 2, 3, 4) and pm in (0, 1) and (stage == 4) != (pm == 1)


def a1_case(store, toolbox, patient_id: str, case_token: str) -> tuple[dict, list[int]]:
    ledger = store.init_ledger(TASK, patient_id, case_token=case_token)
    prompt = ledger.observed_values()
    coverage = [sum(value is not None for value in prompt.values())]
    for tool in CLINICAL_TOOLS:
        toolbox.call_tool(tool, patient_id=patient_id, ledger=ledger)
        coverage.append(sum(value is not None for value in ledger.observed_values().values()))
    return {
        "initial_summary": prompt,
        "tool_evidence": {
            call["tool_name"]: {name: ledger.observations[name].value for name in call["revealed_fields"]}
            for call in ledger.tool_call_history
        },
    }, coverage


def contradiction_case(
    store: NrasDataStore, toolbox: NrasMcpToolbox, patient_id: str, case_token: str,
    truth: dict, injected: dict, checker, recovery_tool: str,
) -> tuple[dict, Counter]:
    ledger: ObservationLedger = store.init_ledger(TASK, patient_id, case_token=case_token)
    if checker(truth) or truth == injected:
        raise ValueError("Contradiction fixture needs a consistent reference and a changed field")
    for name, value in injected.items():
        ledger.record(name, value, source="synthetic_initial_summary",
                      acquisition_time="UNKNOWN", semantic_verified=False)
    detected = checker(ledger.observed_values())
    if detected:
        toolbox.call_tool(recovery_tool, patient_id=patient_id, ledger=ledger)
    recovered = {name: ledger.observed_values()[name] for name in truth}

    blind = store.init_ledger(TASK, patient_id, case_token=case_token)
    for spec in toolbox.available_tools():
        toolbox.call_tool(spec.name, patient_id=patient_id, ledger=blind)
    blind_recovered = {name: blind.observed_values()[name] for name in truth}
    return {"initial_summary": injected, "reference_fields": truth}, Counter(
        case_count=1, detected=int(detected), exact_recovery=int(recovered == truth),
        no_recovery_exact=int(injected == truth),
        blind_exact_recovery=int(blind_recovered == truth),
        consistent_after_recovery=int(not checker(recovered)),
        fields_matched=sum(recovered[name] == value for name, value in truth.items()),
        field_count=len(truth), targeted_calls=len(ledger.tool_call_history),
        blind_calls=len(blind.tool_call_history),
    )


def run_recovery(root: Path = ROOT) -> tuple[list[dict], dict]:
    store = NrasDataStore(root)
    toolbox = NrasMcpToolbox(store, task_name=TASK)
    folds = json.loads((root / SPLITS).read_text(encoding="utf-8"))["folds"]
    fold_zero = set(folds["fold_0"]["val_patient_ids"])
    n1c = set()
    for patient_id in store.list_patient_ids():
        fields = store.get_full_allowed_baseline(TASK, patient_id)
        pn, ln, td = (fields[name] for name in A2_FIELDS)
        if (pn, ln) == (1, 0) and td is not None and td >= 1:
            n1c.add(patient_id)
    selected = sorted(fold_zero | n1c)
    random.Random(42).shuffle(selected)
    case_records = []
    coverage_counts = [0] * (1 + len(CLINICAL_TOOLS))
    counts = {"A2": Counter(), "A3": Counter()}
    nras_free_tools = store.get_task_config(TASK)["tool_gated_fields"]
    for index, patient_id in enumerate(selected, start=1):
        token = f"synthetic_{index:03d}"
        fields = store.get_full_allowed_baseline(TASK, patient_id)
        a1, coverage = a1_case(store, toolbox, patient_id, token)
        coverage_counts = [total + count for total, count in zip(coverage_counts, coverage)]
        scenarios = {"A1": a1}
        if patient_id in n1c:
            truth = {name: fields[name] for name in A2_FIELDS}
            scenarios["A2"], observed = contradiction_case(
                store, toolbox, patient_id, token, truth, dict(zip(A2_FIELDS, (1, 0, 0))),
                n1c_conflict, "get_pathology_features",
            )
            counts["A2"].update(observed)
        stage, pm = (fields[name] for name in A3_FIELDS)
        if stage in (1, 2, 3, 4) and pm in (0, 1) and not stage_conflict(fields):
            truth = {name: fields[name] for name in A3_FIELDS}
            scenarios["A3"], observed = contradiction_case(
                store, toolbox, patient_id, token, truth, dict(zip(A3_FIELDS, (stage, 1 - pm))),
                stage_conflict, "get_staging_info",
            )
            counts["A3"].update(observed)
        case_records.append({"case_token": token, "synthetic_injected": True, "scenarios": scenarios})

    field_count = len(store.get_task_config(TASK)["prompt_visible_fields"]) + sum(
        len(nras_free_tools[tool]) for tool in CLINICAL_TOOLS
    )
    summary = {
        "schema_version": 1,
        "selection": {"fold_0_count": len(fold_zero), "n1c_count": len(n1c),
                      "n1c_in_fold_0_count": len(n1c & fold_zero), "union_count": len(selected)},
        "A1": {"case_count": len(selected), "coverage_field_count": field_count, "stages": [
            {"stage": name, "mean_observed_fields": total / len(selected),
             "coverage": total / (len(selected) * field_count), "tool_calls_per_case": step}
            for step, (name, total) in enumerate(zip(("prompt_only", *CLINICAL_TOOLS), coverage_counts))
        ]},
    }
    for scenario, totals in counts.items():
        n = totals["case_count"]
        summary[scenario] = {
            **totals, "conflict_detection_rate": totals["detected"] / n,
            "exact_recovery_rate": totals["exact_recovery"] / n,
            "resolved_conflict_rate": totals["consistent_after_recovery"] / n,
            "recovered_field_agreement": totals["fields_matched"] / totals["field_count"],
            "no_recovery_exact_rate": totals["no_recovery_exact"] / n,
            "blind_exact_recovery_rate": totals["blind_exact_recovery"] / n,
            "mean_targeted_calls": totals["targeted_calls"] / n,
            "mean_blind_calls": totals["blind_calls"] / n,
        }
    return case_records, summary


def main() -> None:
    before = processed_hashes(ROOT)
    cases, summary = run_recovery()
    output = ROOT / OUTPUT
    output.mkdir(parents=True, exist_ok=True)
    with (output / "pilot_cases.jsonl").open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case, sort_keys=True) + "\n")
    if before != processed_hashes(ROOT):
        raise RuntimeError("Processed input fingerprint changed during Track A")
    summary["processed_files_sha256_unchanged"] = len(before)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Track A: {len(cases)} synthetic cases. Wrote {OUTPUT / 'summary.json'}.")


if __name__ == "__main__":
    main()
