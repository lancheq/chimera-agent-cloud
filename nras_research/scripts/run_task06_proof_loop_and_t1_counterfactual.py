#!/usr/bin/env python3
"""Replay frozen Task 03 and historical T1 evidence under the Task 06 contract."""

import argparse
import errno
import json
import os
import re
import tempfile
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
from time import sleep

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from thesis_methods import guideline_engine as eau
from thesis_methods import neurosymbolic_loop as loop
from thesis_methods.defect_detectors import detect_evidence_defects
from thesis_methods.recovery_redecision import ARMS as OLD_ARMS, paired_test, patient_view

DEST = ROOT / "experiments/task06_proof_and_t1_counterfactual"
AB_FILE = "task06_proof_ablation_traces.jsonl"
HIST_FILE = "task06_real_t1_91_counterfactual.json"
SUMMARY_FILE = "task06_summary.json"
HISTORY = Path("/home/hedongze/CHIMERA-agent")
H_ARMS = (
    "H0_Historical_ReAct_Baseline",
    "H1_RestrictedView_NeuroSymbolic_ReDecision",
    "H2_M3_Certificate_Targeted_Archive_Unlock",
    "H3_Unconditional_Full_Archive_Unlock",
)
SECTIONS = {
    "N": "previous_notes",
    "B": "structured_prior_pathology_grade",
    "L": "laboratory_results",
}
SECTION_FIELDS = {
    "N": {"prior_gleason_grade", "active_surveillance", "advanced_disease", "low_risk",
          "high_grade_confirmed", "favorable_intermediate", "mri_progression", "stable_low_psad",
          "protocol_biopsy_due", "confirmatory_biopsy_due", "management_changing_indication",
          "persistent_suspicion", "repeat_risk_supports_sampling", "psa_doubling_time", "psa"},
    "B": {"prior_gleason_grade"},
    "L": {"psa", "psa_doubling_time"},
}
COHORTS = {"A_Natural68", "B_Sealed_MultiBranch36"}
PSEUDO = re.compile(r"(?:PT-pseudo_[a-f0-9]{12}|P0D-\d+|SEALED-[A-Za-z0-9-]+|T2-CASE-[A-Za-z0-9-]+)")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def jsonl(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def dump(path, value):
    # Serialize before opening a file, and stage out-of-tree for atomic snapshots.
    payload = loop.safe_json(value)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir="/tmp", delete=False) as stream:
        name = stream.name
        stream.write(payload)
        stream.write("\n")
    try:
        os.replace(name, path)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        path.write_text(payload + "\n", encoding="utf-8")
    finally:
        if os.path.exists(name):
            os.unlink(name)


def append(path, value):
    line = loop.safe_json(value)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def case_key(row):
    case_id = row["case_id"]
    if not PSEUDO.fullmatch(case_id):
        raise ValueError("Invalid pseudonym in frozen panel")
    return case_id


def rule_digest(view):
    audit = loop.expectations(view)
    return {"operational": audit, "literal_action": loop.expectations(view, literal=True)["proof"]["decision"]}


def similar_reference(reference, audit_action):
    """Change strength only when both endpoints support sampling."""
    return audit_action if reference in loop.SAMPLING and audit_action in loop.SAMPLING else reference


def build_ablation():
    directory = ROOT / "experiments/task03_recovery_redecision"
    cases = {case_key(case): case for case in read(directory / "task03_benchmark_cases.json")["controlled"]}
    traces = [row for row in jsonl(directory / "task03_case_traces.jsonl") if row["cohort"] in COHORTS]
    visible = {case_key(row): row for row in traces if row["arm"] == OLD_ARMS[4]}
    final = [row for row in traces if row["arm"] == OLD_ARMS[5]]
    if len(final) != 104:
        raise ValueError("Task 03 Overall104 failed to reconcile")
    panel, strength, root_causes = [], [], Counter()
    root_causes["visible_mri_first_with_score_all104"] = sum(
        row["model_output"].get("decision") == eau.MRI_FIRST and bool(row["proof"]["observed"].get("pirads"))
        for row in visible.values())
    for trace in final:
        case_id = case_key(trace)
        old_visible = visible[case_id]
        view = deepcopy(cases[case_id]["view"])
        for event in trace["tool_events"]:
            if event["status"] != "returned":
                continue
            if event["tool"] == "patient":
                view.setdefault("reports", []).append(event["observation"])
            elif event["tool"] == "guideline":
                view.setdefault("recovered_guidelines", []).extend(event["units"])
        context, observed, _ = eau.extract_observations(view)
        frozen = {field: tuple(values) for field, values in trace["proof"]["observed"].items()}
        if frozen != observed:
            raise ValueError("Recovered ledger does not match frozen Task 03 observations")
        reference = trace["reference"]
        if trace["decision"] == eau.BIOPSY and reference == eau.CONSIDER:
            paths = trace["proof"]["paths"]
            strength.append({"case_id": case_id, "split": trace["split"],
                             "population": trace["proof"]["population"],
                             "pirads": observed.get("pirads", ()), "paths": paths,
                             "frozen_reference": reference, "task03_terminal": trace["decision"]})
        if trace["fast_path"]:
            continue
        if trace["tool_events"] != old_visible["tool_events"]:
            raise ValueError("Task 03 native R1/R2 recovery differs")
        digests = rule_digest(view)
        audit = digests["operational"]
        for name, source in (("visible", old_visible), ("masked", trace)):
            candidate = source["model_output"]
            decision = candidate.get("decision")
            root_causes[name + "_original_match"] += decision == reference
            if decision == eau.MRI_FIRST and observed.get("pirads"):
                root_causes[name + "_mri_first_with_score"] += 1
                root_causes[name + "_mri_first_and_no_sample_check_satisfied"] += (
                    candidate.get("branch_checks", {}).get("no_sample") == "SATISFIED")
            if decision == eau.MRI_FIRST and observed.get("mri_available") == (True,) and not observed.get("pirads"):
                root_causes[name + "_mri_first_mri_available_without_score"] += 1
        root_causes["gate_trigger"] += int(trace["gate"]["status"] == "proof_fallback")
        root_causes["gate_action_change"] += trace["decision"] != trace["model_output"].get("decision")
        patient = loop.clean(patient_view(view))
        j0 = loop.clean(cases[case_id]["j0"])
        digest = {
            "case_id": case_id, "split": trace["split"], "cohort": trace["cohort"],
            "view_sha256": loop.fingerprint(patient), "j0_sha256": loop.fingerprint(j0),
            "task03_candidate_visible": old_visible["model_output"].get("decision"),
            "task03_candidate_masked": trace["model_output"].get("decision"),
            "task03_terminal": trace["decision"], "original_reference": reference,
            "operational_strength_reference": similar_reference(reference, audit["proof"]["decision"]),
            "literal_strength_reference": similar_reference(reference, digests["literal_action"]),
            "audit": audit,
        }
        panel.append((digest, patient, j0))
    if (len(panel), len(strength), root_causes["gate_trigger"]) != (75, 15, 69):
        raise ValueError("Task 03 frozen ablation or strength counts failed to reconcile")
    return panel, strength, dict(root_causes)


def run_ablation(case, patient, j0, complete):
    audit = case["audit"]
    visible = loop.run_loop(complete, patient, audit, proof_first=False, j0=j0)
    masked = loop.run_loop(complete, patient, audit, proof_first=False)
    proof = loop.run_loop(complete, patient, audit, rounds=loop.MAX_REVISIONS)
    result = loop.endpoints(proof, audit["proof"])
    attempts = [visible[0], masked[0], proof[0], proof[-1], proof[-1]]
    actions = [item["response"]["decision"] if item["response"] else None for item in attempts]
    actions[-1] = result["with_safety_net"]
    return {
        "arms": {name: {"decision": action, "axiom_valid_model_proof": not attempt["violations"],
                        "fallback": index == 4 and result["fallback"],
                        "action_changed": index == 4 and result["action_changed"]}
                 for index, (name, action, attempt) in enumerate(zip(loop.ARMS, actions, attempts))},
        "decision_first_visible": visible, "decision_first_masked": masked, "proof_first_rounds": proof,
    }


def verify_replay(model, rounds, replay, result):
    """Bind stored live responses to the current prompts and repeat the verifier offline."""
    attempts = iter(rounds)

    def cached(messages, proof_first):
        attempt = next(attempts, None)
        if attempt is None:
            raise ValueError("Stored live trajectory is incomplete")
        expected = loop.completion_payload(loop.MODELS[model][1], messages, proof_first)
        if attempt["receipt"].get("request_sha256") != loop.fingerprint(expected):
            raise ValueError("Stored request does not match the frozen evidence and prompt")
        return attempt["response"], attempt["receipt"]

    if loop.fingerprint(replay(cached)) != loop.fingerprint(result) or next(attempts, None) is not None:
        raise ValueError("Stored trajectory does not reproduce under the proof verifier")


def retry(operation):
    for attempt in range(3):
        try:
            return operation()
        except RuntimeError:
            if attempt == 2:
                raise
            sleep(2 ** attempt)


def run_ablation_panel(panel, destination):
    path = destination / AB_FILE
    stored = {(row["case"]["case_id"], row["model"]): row for row in jsonl(path)}
    for index, (case, patient, j0) in enumerate(panel, 1):
        for model in loop.MODELS:
            key = case["case_id"], model
            if key in stored:
                # Canonical JSON handles list/tuple equivalence after journal reload.
                if loop.fingerprint(stored[key]["case"]) != loop.fingerprint(case):
                    raise ValueError("Incompatible frozen ablation digest")
                result = stored[key]["result"]
                rounds = [item for field in ("decision_first_visible", "decision_first_masked", "proof_first_rounds")
                          for item in result[field]]
                verify_replay(model, rounds, lambda complete: run_ablation(case, patient, j0, complete), result)
                continue
            transport = loop.LocalCompletion(model)
            result = run_ablation(case, patient, j0, lambda *args: retry(lambda: transport(*args)))
            row = {"mode": "live", "case": case, "model": model, "result": result}
            append(path, row)
            stored[key] = row
        if index % 5 == 0 or index == len(panel):
            print(f"6A: {index}/{len(panel)} cases complete for both models", flush=True)
    if len(stored) != 2 * len(panel):
        raise ValueError("Ablation journal contains unexpected cases")
    return list(stored.values())


def historical_view(view):
    """Adapt delivered section wrappers for the inherited clinical extractor."""
    normalized = deepcopy(view)
    delivered = normalized["delivered_sections"]
    for lab in delivered.get("laboratory_results", []):
        if "value" not in lab and "val" in lab:
            lab["value"] = lab["val"]
    # Source placement remains visible in the patient payload. The clinical
    # extractor reads the archival grade from the same slots as other grades.
    for field, value in delivered.get(SECTIONS["B"], {}).items():
        if value is not None and normalized["upfront"].get(field) is None:
            normalized["upfront"][field] = value
    return normalized


class Archive:
    """Case-bound, read-only provider of the three authorized section types."""

    def __init__(self, history, binding, cid, policy):
        self.root, self.binding, self.cid, self.policy = history, binding, cid, policy

    def get(self, name):
        boundary = self.policy
        if name == "B":
            original = self.root / "data/task1/agent_input" / self.cid / boundary.UPFRONT
            expected = self.binding.get("full_structured_sha256")
            row = boundary.load_bound(original, expected) if expected else boundary.read(original)
            if row.get("case_id") != self.cid or any(
                row.get(key) != self.binding["upfront"].get(key)
                for key in ("age", "bx", "dre", "enc_type")
            ):
                raise ValueError("Archive chart does not bind to the historical view")
            return {key: row[key] for key in boundary.PATHOLOGY if row.get(key) is not None}
        original = self.root / boundary.RELEASE / self.cid / boundary.CLINICAL
        value = boundary.load_bound(original, self.binding["source"][boundary.CLINICAL])
        return value.get(SECTIONS[name])


def certificate_sections(view, j0, allowed):
    detector = detect_evidence_defects(historical_view(view), j0)
    impact = detector["impact"]
    # Select by a fixed section capability dictionary and the restricted-view
    # certificate. The selection code receives no archive content or inventory.
    certified = {field for field, status in impact["missing"].items()
                 if status == "DECISION_IMPACTING_MISSING"}
    delivered = view["delivered_sections"]
    certificates = {}
    for code, fields in SECTION_FIELDS.items():
        if SECTIONS[code] not in delivered and (code != "L" or SECTIONS[code] in allowed):
            overlap = sorted(fields & certified)
            if overlap:
                certificates[code] = {
                    "classification": "DECISION_IMPACTING_MISSING",
                    "fields": overlap,
                    "counterfactual_witnesses": {field: impact["witnesses"][field] for field in overlap},
                }
    return detector, certificates


def get_sections(view, selection, archive):
    unlocked = {}
    output = deepcopy(view)
    for code in selection:
        name = SECTIONS[code]
        if name in output["delivered_sections"]:
            unlocked[code] = {"status": "already_delivered"}
            continue
        section = loop.clean(archive.get(code))
        if not section:
            unlocked[code] = {"status": "empty"}
            continue
        output["delivered_sections"][name] = section
        unlocked[code] = {"status": "new_section", "sha256": loop.fingerprint(section)}
    return output, unlocked


def historical_evidence(view):
    patient = loop.clean(patient_view(view))
    audit = loop.expectations(historical_view(view))
    return {"audit": audit, "view_sha256": loop.fingerprint(patient),
            "present_sections": sorted(view["delivered_sections"])}, patient


def build_historical(history):
    import run_task01_t1_error_attribution as t1
    import run_task02_defect_identification as t2

    out = history / "output"
    attribution = {case_key(row): row for row in read(
        ROOT / "experiments/task01_t1_error_attribution/t1_error_attribution_table.json")}
    detector_archive = read(
        ROOT / "experiments/task02_defect_identification/task02_historical91_results.json")["runs"]
    t2_react = {case_key(row): row for row in detector_archive if row["arm"] == "react"}
    cohorts = {row["case"]: row["slot"] for row in read(
        out / "system_integration_20261203/live/cohort.json") if row["task"] == 1}
    freeze = {row["slot"]: row for row in read(out / t1.FINAL / "input_freeze.json")["current_views"]
              if row["task"] == 1}
    original, matrices, _, _, _ = t1.read_cohort(history)
    if matrices != t1.EXPECTED or original.keys() != attribution.keys():
        raise ValueError("Task 01 independently bound historical evidence failed to reconcile")
    rows = []
    for row in t2.build_historical(history):
        if row["arm"] != "react":
            continue
        cid = case_key(row)
        old = t2_react[cid]
        if any(row[field] != old[field] for field in ("historically_correct", "union_error_case",
                                                     "primary", "secondary", "case_primary")):
            raise ValueError("Task 02 historical reference mismatch")
        source = freeze[cohorts[cid]]["source"]
        raw_view = row["view"]
        view = loop.clean(patient_view(raw_view))
        if not set(view["delivered_sections"]) <= {
            "radiology_report", "psa_trend", "laboratory_results"
        }:
            raise ValueError("Unexpected section in historical restricted view")
        j0 = loop.clean(row["j0"])
        source_binding = {"source": source, "upfront": raw_view["upfront"]}
        if cid in original:
            source_binding["full_structured_sha256"] = original[cid]["source_fingerprints"]["full_structured"]
        archive = Archive(history, source_binding, cid, t1)
        m3, certificates = certificate_sections(view, j0, raw_view["allowed_sections"])
        targeted, targeted_unlocks = get_sections(view, certificates, archive)
        if SECTIONS["L"] not in raw_view["allowed_sections"]:
            raise ValueError("Full archive comparator lacks authorization for the lab section")
        full, full_unlocks = get_sections(view, SECTIONS, archive)
        restricted_snapshot, restricted_patient = historical_evidence(view)
        target_snapshot, target_patient = historical_evidence(targeted)
        full_snapshot, full_patient = historical_evidence(full)
        digest = {
            "case_id": cid, "reference": row["published_reference"],
            "j0_decision": j0["decision"], "j0_sha256": loop.fingerprint(j0),
            "historically_correct": row["historically_correct"], "union_error_case": row["union_error_case"],
            "historical_E1": "E1" in (row["primary"], row["secondary"]),
            "borderline_reference": row["ambiguous_reference"],
            "m3_restricted_issues": m3["issues"], "m3_certificates": certificates,
            "views": {
                H_ARMS[1]: {**restricted_snapshot, "archive_queries": {}},
                H_ARMS[2]: {**target_snapshot, "archive_queries": targeted_unlocks},
                H_ARMS[3]: {**full_snapshot, "archive_queries": full_unlocks},
            },
        }
        rows.append((digest, (restricted_patient, target_patient, full_patient), j0))
    if (len(rows), len(t2_react), sum(x[0]["union_error_case"] for x in rows),
            sum(x[0]["historical_E1"] for x in rows),
            Counter((x[0]["reference"], x[0]["j0_decision"]) for x in rows)) != (
                91, 91, 32, 9, Counter({("yes", "yes"): 56, ("no", "yes"): 28, ("no", "no"): 7})):
        raise ValueError("Historical panel or baseline failed to reconcile")
    return rows


def run_historical(case, patients, j0, complete):
    by_view, results = {}, {}
    for name, patient in zip(H_ARMS[1:], patients):
        snapshot = case["views"][name]
        key = snapshot["view_sha256"]
        if key in by_view:
            reused_arm, rounds = by_view[key]
        else:
            reused_arm = None
            rounds = loop.run_loop(complete, patient, snapshot["audit"], j0=j0, rounds=loop.MAX_REVISIONS)
            by_view[key] = name, rounds
        results[name] = {**loop.endpoints(rounds, snapshot["audit"]["proof"]),
                         "reused_arm": reused_arm, "rounds": rounds if reused_arm is None else []}
    return results


def run_historical_panel(panel, destination):
    path = destination / HIST_FILE
    if path.exists():
        document = read(path)
        if document["mode"] != "live":
            raise ValueError("Historical checkpoint requires live receipts")
    else:
        document = {"mode": "live", "cohort_size": len(panel), "cases": []}
        dump(path, document)
    existing = {case["case_id"]: case for case in document["cases"]}
    for index, (case, patients, j0) in enumerate(panel, 1):
        cid = case["case_id"]
        if cid not in existing:
            entry = {"case_id": cid, "digest": case, "models": {}}
            existing[cid] = entry
            document["cases"].append(entry)
        entry = existing[cid]
        if loop.fingerprint(entry["digest"]) != loop.fingerprint(case):
            raise ValueError("Incompatible frozen historical digest")
        for model in loop.MODELS:
            if model in entry["models"]:
                result = entry["models"][model]
                rounds = [item for name in H_ARMS[1:] for item in result[name]["rounds"]]
                verify_replay(model, rounds, lambda complete: run_historical(case, patients, j0, complete), result)
                continue
            transport = loop.LocalCompletion(model)
            entry["models"][model] = run_historical(
                case, patients, j0, lambda *args: retry(lambda: transport(*args)))
            dump(path, document)
        if index % 5 == 0 or index == len(panel):
            print(f"6B: {index}/{len(panel)} cases complete for both models", flush=True)
    if len(existing) != len(panel):
        raise ValueError("Historical checkpoint contains unexpected cases")
    return document


def proportion(numerator, denominator):
    return numerator / denominator if denominator else None


def receipts(rounds):
    raw = [item["receipt"] for item in rounds]
    return {
        "requests": len(raw),
        "prompt_tokens": sum(item.get("prompt_tokens", 0) for item in raw),
        "completion_tokens": sum(item.get("completion_tokens", 0) for item in raw),
        "request_seconds": round(sum(item.get("request_seconds", 0) for item in raw), 3),
        "lock_wait_seconds": round(sum(item.get("lock_wait_seconds", 0) for item in raw), 3),
        "format_failures": sum(item.get("format_error", False) for item in raw),
    }


def summarize_ablation(rows):
    output = {}
    for model in loop.MODELS:
        panel = [row for row in rows if row["model"] == model]
        record = {"variants": {}, "comparisons": {},
                  "split_counts": dict(Counter(row["case"]["split"] for row in panel))}
        scores = {}
        for name in loop.ARMS:
            variants = [(row["case"], row["result"]["arms"][name]) for row in panel]
            score_vectors = {
                field: [
                    {"case_id": case["case_id"], "correct": variant["decision"] == case[field]}
                    for case, variant in variants]
                for field in ("original_reference", "operational_strength_reference",
                              "literal_strength_reference")
            }
            scores[name] = score_vectors
            record["variants"][name] = {
                "n": len(variants),
                **{key: sum(row["correct"] for row in values) for key, values in score_vectors.items()},
                "direction_correct": sum(variant["decision"] is not None
                                         and loop.direction(variant["decision"]) == loop.direction(case["original_reference"])
                                         for case, variant in variants),
                "axiom_valid": sum(variant["axiom_valid_model_proof"] for _, variant in variants),
                "axiom_valid_and_original_match": sum(
                    variant["axiom_valid_model_proof"] and variant["decision"] == case["original_reference"]
                    for case, variant in variants),
                "safety_triggers": sum(variant["fallback"] for _, variant in variants),
                "action_changes": sum(variant["action_changed"] for _, variant in variants),
                "mri_first_with_documented_score": sum(
                    variant["decision"] == eau.MRI_FIRST and bool(case["audit"]["observed"].get("pirads"))
                    for case, variant in variants),
                "decisions": dict(Counter(variant["decision"] or "FORMAT_FAILURE" for _, variant in variants)),
                "by_cohort": {
                    cohort: {
                        "n": sum(case["cohort"] == cohort for case, _ in variants),
                        **{field: sum(case["cohort"] == cohort and variant["decision"] == case[field]
                                     for case, variant in variants) for field in score_vectors},
                    }
                    for cohort in sorted(COHORTS)
                },
            }
        for left, right in ((1, 0), (2, 1), (3, 2), (4, 3)):
            record["comparisons"][f"R{left+1}-R{right+1}"] = {
                key: paired_test(scores[loop.ARMS[left]][key], scores[loop.ARMS[right]][key])
                for key in scores[loop.ARMS[left]]
            }
        proof_rounds = [row["result"]["proof_first_rounds"] for row in panel]
        record["proof_outcomes"] = {
            "first_valid_at_round": dict(Counter(str(trace[-1]["round"]) for trace in proof_rounds
                                                if not trace[-1]["violations"])),
            "residual": sum(bool(trace[-1]["violations"]) for trace in proof_rounds),
            "residual_axioms": dict(Counter(code for trace in proof_rounds for code in trace[-1]["violations"])),
            "initial_axioms": dict(Counter(code for trace in proof_rounds for code in trace[0]["violations"])),
            "fallback_rate_difference_vs_task03": (
                record["variants"][loop.ARMS[4]]["safety_triggers"] - 69) / len(panel),
        }
        record["receipts"] = receipts([
            item for row in panel for key in ("decision_first_visible", "decision_first_masked", "proof_first_rounds")
            for item in row["result"][key]
        ])
        output[model] = record
    return output


def binary(value):
    if value == "yes" or value in loop.SAMPLING:
        return "yes"
    if value == "no" or value in loop.OMISSION:
        return "no"
    return None


def confusion(pairs):
    return {cell: sum((prediction, reference) == target for prediction, reference in pairs)
            for cell, target in (("TP", ("yes", "yes")), ("FP", ("yes", "no")),
                                 ("TN", ("no", "no")), ("FN", ("no", "yes")))}


def make_history_metrics(panel, arm, model, stage):
    arr = []
    for entry in panel:
        case = entry["digest"]
        if arm == H_ARMS[0]:
            action, coverage, triggered = case["j0_decision"], True, False
        else:
            results = entry["models"][model][arm]
            action, coverage, triggered = results[stage], results["converged"], results["fallback"]
        arr.append((case, action, binary(action), coverage, triggered))
    three_way = confusion([(result, row["reference"]) for row, _, result, _, _ in arr])
    unresolved = Counter(row["reference"] for row, _, result, _, _ in arr if result is None)

    def subgroup(selector):
        counts = Counter((binary(action) or "unresolved") for case, action, _, _, _ in arr if selector(case))
        return {key: counts[key] for key in ("yes", "no", "unresolved")}

    projected = {}
    for policy in ("defer_immediate", "historical_fallback"):
        pairs = [
            (result or ("no" if policy == "defer_immediate" else row["j0_decision"]), row["reference"])
            for row, _, result, _, _ in arr
        ]
        projected[policy] = {**confusion(pairs), "correct": sum(a == b for a, b in pairs),
                             "vectors": [{"case_id": row["case_id"], "correct": a == b}
                                         for (row, *_), (a, b) in zip(arr, pairs)]}

    originally_fp = subgroup(lambda row: row["reference"] == "no" and row["j0_decision"] == "yes")
    e1 = subgroup(lambda row: row["historical_E1"])
    tp = subgroup(lambda row: row["reference"] == "yes" and row["j0_decision"] == "yes")
    tn = subgroup(lambda row: row["reference"] == "no" and row["j0_decision"] == "no")
    originally_correct = {"protected": tp["yes"] + tn["no"],
                          "unresolved": tp["unresolved"] + tn["unresolved"],
                          "deterministic_harm": tp["no"] + tn["yes"]}
    fp_issues = Counter()
    for case, action, _, _, _ in arr:
        if case["reference"] == "no" and case["j0_decision"] == "yes" and binary(action) != "yes":
            fp_issues.update(case["m3_restricted_issues"].keys())
    covered = sum(three_way.values())
    return {
        "n": len(arr), "covered": covered, "coverage": proportion(covered, len(arr)),
        "precision_among_determinate": proportion(three_way["TP"], three_way["TP"] + three_way["FP"]),
        "accuracy_among_determinate": proportion(three_way["TP"] + three_way["TN"], covered),
        "three_valued_confusion": {**three_way, "unresolved_yes": unresolved["yes"],
                                  "unresolved_no": unresolved["no"]},
        "decisions": dict(Counter(action or "FORMAT_FAILURE" for _, action, _, _, _ in arr)),
        "baseline_fp": originally_fp, "baseline_fp_block_or_reverse": originally_fp["unresolved"] + originally_fp["no"],
        "baseline_fp_reversal_rate": proportion(originally_fp["no"], sum(originally_fp.values())),
        "baseline_fp_block_or_reverse_rate": proportion(originally_fp["unresolved"] + originally_fp["no"],
                                                        sum(originally_fp.values())),
        "historical_e1": e1, "historical_e1_block_or_reverse": e1["unresolved"] + e1["no"],
        "historical_e1_reversal_rate": proportion(e1["no"], sum(e1.values())),
        "historical_e1_block_or_reverse_rate": proportion(e1["unresolved"] + e1["no"], sum(e1.values())),
        "baseline_tp": tp, "baseline_tn": tn, "baseline_correct": originally_correct,
        "baseline_tp_preservation_rate": proportion(tp["yes"], sum(tp.values())),
        "fp_nonpositive_m3_issue_counts": dict(fp_issues),
        "converged_model_proofs": sum(value for _, _, _, value, _ in arr) if arm != H_ARMS[0] else None,
        "residual_safety_triggers": sum(value for _, _, _, _, value in arr) if stage == "with_safety_net" else 0,
        "binary_projections": projected,
    }


def acquisition_metrics(panel):
    results = {}
    for arm in H_ARMS[1:]:
        states = {section: Counter() for section in SECTIONS}
        negative_grade_placeholders = 0
        for entry in panel:
            snapshot = entry["digest"]["views"][arm]
            for section, outcome in snapshot["archive_queries"].items():
                states[section][outcome["status"]] += 1
                if section == "B" and outcome["status"] == "new_section":
                    observed = snapshot["audit"]["observed"]
                    negative_grade_placeholders += tuple(observed.get("prior_biopsy_negative", ())) == (True,)
        new_sections = sum(x["new_section"] for x in states.values())
        results[arm] = {
            "by_section": {section: dict(statuses) for section, statuses in states.items()},
            "policy_section_slots": sum(sum(x.values()) for x in states.values()),
            "unexposed_section_requests": sum(x["new_section"] + x["empty"] for x in states.values()),
            "new_nonempty_sections": new_sections,
            "negative_grade_placeholders": negative_grade_placeholders,
            "new_nonempty_excluding_negative_grade_placeholders": new_sections - negative_grade_placeholders,
            "cases_with_new_section": sum(any(v["status"] == "new_section"
                                              for v in entry["digest"]["views"][arm]["archive_queries"].values())
                                          for entry in panel),
        }
    targeted, full = results[H_ARMS[2]], results[H_ARMS[3]]
    return {"arms": results, "savings": {
        key: proportion(full[key] - targeted[key], full[key])
        for key in ("policy_section_slots", "unexposed_section_requests", "new_nonempty_sections",
                    "new_nonempty_excluding_negative_grade_placeholders")
    }}


def summarize_history(document):
    panel = document["cases"]
    output = {}
    for model in loop.MODELS:
        book = {}
        for stage in ("raw", "with_safety_net"):
            metrics = {arm: make_history_metrics(panel, arm, model, stage) for arm in H_ARMS}
            comparisons = {}
            for a, b in ((1, 0), (2, 0), (3, 0), (2, 1), (3, 2)):
                left, right = metrics[H_ARMS[a]], metrics[H_ARMS[b]]
                comparisons[f"H{a}-H{b}"] = {
                    name: paired_test(project["vectors"], right["binary_projections"][name]["vectors"])
                    for name, project in left["binary_projections"].items()
                }
            for payload in metrics.values():
                for projection in payload["binary_projections"].values():
                    projection.pop("vectors")
            book[stage] = {"arms": metrics, "comparisons": comparisons}
        book["receipts"] = receipts([
            item for row in panel for result in row["models"][model].values() for item in result["rounds"]
        ])
        output[model] = book
    changes = {}
    for transfer, before, after in (("H2-H1", H_ARMS[1], H_ARMS[2]), ("H3-H1", H_ARMS[1], H_ARMS[3])):
        old_new = [(entry["digest"]["views"][before]["audit"], entry["digest"]["views"][after]["audit"])
                   for entry in panel]
        changes[transfer] = {
            "observed_ledger_changed": sum(a["observed"] != b["observed"] or a["series"] != b["series"]
                                           for a, b in old_new),
            "rule_population_changed": sum(a["proof"]["population_pathway"] != b["proof"]["population_pathway"]
                                           for a, b in old_new),
            "rule_action_changed": sum(a["proof"]["decision"] != b["proof"]["decision"] for a, b in old_new),
        }
    return {"models": output, "acquisition": acquisition_metrics(panel), "rule_transitions": changes,
            "e1_acquisition": acquisition_metrics([entry for entry in panel if entry["digest"]["historical_E1"]]),
            "cohort": {"n": len(panel), "union_error": sum(r["digest"]["union_error_case"] for r in panel),
                       "historical_E1": sum(r["digest"]["historical_E1"] for r in panel)}}


def offline(destination):
    ablation = {row["case"]["case_id"]: row["case"] for row in jsonl(destination / AB_FILE)}
    historical = read(destination / HIST_FILE)["cases"]
    if len(ablation) != 75 or len(historical) != 91:
        raise ValueError("Offline case digests require a complete frozen panel")
    for case in ablation.values():
        case_key(case)
        result = run_ablation(case, {}, {}, None)
        if len(result["arms"]) != 5 or any(row["fallback"] for row in result["arms"].values()):
            raise ValueError("Offline ablation contract failed")
    for row in historical:
        case = row["digest"]
        case_key(case)
        result = run_historical(case, ({}, {}, {}), {}, None)
        if len(result) != 3 or any(value["fallback"] for value in result.values()):
            raise ValueError("Offline historical contract failed")
    return {"mode": "dry-run", "simulated": True, "proof_cases": len(ablation),
            "historical_cases": len(historical), "network_requests": 0}


def pct(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def md(values):
    return "| " + " | ".join(map(str, values)) + " |"


def paired_md(name, comparison, endpoint):
    lo, hi = comparison["accuracy_delta_ci95"]
    return md((name, endpoint, comparison["wins"], comparison["losses"],
               f'{100 * comparison["accuracy_delta"]:+.1f}',
               f"[{100 * lo:+.1f}, {100 * hi:+.1f}]", f'{comparison["mcnemar_exact_p"]:.4g}'))


def report(summary, history):
    ab = summary["6A"]
    hist = summary["6B"]
    causes = summary["task03_audit"]
    lines = [
        "# 任务 06｜先证后判、符号反例自修正与真实 T1 回顾性反事实",
        "",
        "本研究在同一组 75 例冻结补证账本上，测量先证后判能否提高模型自行生成有效证明的比例。"
        "另对 91 例历史 T1 冻结病例实施 M3 证书驱动的回顾性反事实机制验证。"
        "两批均使用 Qwen3.6-35B-A3B-UD-Q4_K_M（35B）和 Qwen3.5-4B（4B）实时生成。"
        "历史 T1 的已发布二元标签仅用于评分。本批为回顾性验证，未提交竞赛或进行前瞻盲测。",
        "",
        "## 一、原始复判失败与推荐强度审计",
        "",
        f"任务 03 中，75 次复判的可见候选命中 {causes['visible_original_match']}/75，"
        f"屏蔽候选命中 {causes['masked_original_match']}/75。规则回退触发 {causes['gate_trigger']}/75（92.0%），"
        f"实际改写动作 {causes['gate_action_change']}/75（76.0%），其余 12 次保留动作并重核证明或措辞。"
        "先前报告记载两臂各 40 例在已有 MRI 时选择 MRI_FIRST。以本任务同一 75 例及账本明确记录 PI-RADS 为定义重新逐例计数，"
        f"可见臂为 {causes['visible_mri_first_with_score']} 例，屏蔽臂为 {causes['masked_mri_first_with_score']} 例。"
        f"可见臂的 {causes['visible_mri_first_with_score_all104']} 例可在任务 03 该臂的全部 104 例中复现。"
        f"屏蔽臂另有 {causes.get('masked_mri_first_mri_available_without_score', 0)} 例仅记 MRI 可用而无 PI-RADS。"
        "分母和影像证据定义会改变复算结果。",
        "",
        f"在上述明确有 PI-RADS 的 MRI_FIRST 错位中，可见与屏蔽臂各有 "
        f"{causes['visible_mri_first_and_no_sample_check_satisfied']} 和 "
        f"{causes['masked_mri_first_and_no_sample_check_satisfied']} 例同时声明不取材分支已满足。"
        "例如 P0D-002 的原始屏蔽理由承认影像已完成并建议监测，却用 MRI_FIRST 表示后续风险处置。"
        "P0D-003 的 PSAD 恰等于 0.20，原判断仍以低风险影像支持 MRI_FIRST，未处理严格小于的边界。"
        "可观察的问题包括既有影像状态与工作流动作脱节、监测与获取影像的代码混用、阈值边界未进入最终动作。"
        "屏蔽后仍出现这些模式，现有数据无法为锚定给出单一因果归因。"
        " [任务 03](TASK03_RECOVERY_AND_REDECISION_REPORT.md)",
        "",
        "任务 03 完整臂的 19 例剩余错误中，以下 15 例均为 BIOPSY 对 CONSIDER_BIOPSY，"
        "12 例来自 Natural68，3 例来自封存组。全部属于初诊；其中 11 例为 PI-RADS 4–5，"
        "4 例为无 MRI 且风险计算指向取材。该误差组没有 PI-RADS 3、PI-RADS 1–2、阴性后复查或主动监测病例。",
        "",
        "| 病例 | 分组 | PI-RADS | 账本分支 | EAU 2025 原文强度 | 冻结参考 | 任务 03 终态 |",
        "|---|---|---:|---|---|---|---|",
    ]
    for row in summary["strength_audit"]:
        branch = row["paths"][0]
        lines.append(md((row["case_id"], row["split"], ", ".join(map(str, row["pirads"])) or "—",
                         branch["branch"], branch["strength"], row["frozen_reference"], row["task03_terminal"])))
    lines.extend([
        "",
        "EAU 2025 年 3 月版 §5.5.7 将 PI-RADS ≥4 时联合靶向和病灶周边取材标为 Weak，"
        "将 MRI 不可用时使用风险计算并在有指征时作系统活检标为 Strong。§5.7.1 建议既往阴性后按综合风险选择随访或复查。"
        "主动监测的风险触发与既定监测策略见 §6.2.1。Natural68 原始 P0 决策在 "
        "`cases.py` 将多类取材分支编码为 BIOPSY，下游冻结设计评分来自 `full_integrate`，本表 12 个 Natural68 参考均为 CONSIDER_BIOPSY。"
        "代码粒度和指南评级叠加，其中 11 例原标签与字面 Weak 一致，另 4 例原标签低于对应 Strong 分支。"
        " [EAU 2025 全文](https://d56bochluxqnz.cloudfront.net/documents/full-guideline/EAU-EANM-ESTRO-ESUR-ISUP-SIOG-Guidelines-on-Prostate-Cancer-2025.pdf)"
        " · [P0 原代码](/home/hedongze/CHIMERA-agent/experiments/p0/cases.py:186)",
        "",
        "实验按任务要求另定义动作力度。初诊 PI-RADS ≥4、复查综合风险阳性且 PI-RADS ≥4、"
        "明确无 MRI 的合格风险计算阳性映射为 STRONG/BIOPSY。"
        "PI-RADS 3 或 1–2 且有证据排除省略、综合复查风险阳性但影像等级较低、确诊后管理改变指征及本任务中的酌情监测间隔映射为"
        " WEAK_DISCRETIONARY/CONSIDER_BIOPSY。已记录监测进展、短 PSA 倍增时间或到期确认性活检仍属于明确触发。"
        "原标签始终冻结。两套对齐评分只在参考和规则均为取材时替换强度，本研究动作映射按上述约定，字面强度敏感性评分按所涉 EAU 条目保留 Weak 或 Strong。"
        "对齐基准与核验器共享规则，结果衡量规则一致性。",
        "",
        "## 二、6A 同账本五阶段消融",
        "",
        "Natural68 中 46 例与封存组中 29 例进入复判，其余任务 03 快速路径不进入本分母。"
        "按原工具返回重建患者账本，逐字段与任务 03 留存账本校对。"
        "R1 和 R2 共用决策先行契约，仅改变 J0 可见性。R2 和 R3 共用证据、谓词、动作规则与枚举，"
        "先后顺序同时由请求中的属性顺序和系统指令约束。R4 复用 R3 的初答，仅在未通过公理核验时最多反馈两轮。"
        "R5 仅对残留未收敛例启用确定性安全回退。R5 的动作由是否通过同一规则闭包决定，因而两个模型的"
        " R5 动作按设计相同，差异体现在自主通过和回退次数。92.0% 的任务 03 基准来自历史门禁，提示和校验契约与本批不同。",
        "",
        "A1 核验影像工作流，A2 核验分支、阻断标记及动作可证性，A3 核验确诊后不重复诊断性活检的条件，"
        "A4 核验力度，A5 核验结构化理由方向，A6 核验人群。反例仅发送固定公理违反语句，模型可见自己的前次答复。"
        "证明达到全部公理要求才计入收敛，R1–R4 的模型动作按原样评分。"
        "该设计属于有外部核验反馈的自修正。 [Huang 等](https://arxiv.org/abs/2310.01798)"
        " · [Gou 等](https://arxiv.org/abs/2305.11738)",
        "",
        "| 模型 | 阶段 | 冻结标签命中 | 动作力度对齐 | EAU 字面对齐 | 方向命中 | 模型证明全通过 | 安全回退 | 改写动作 | 有 PI-RADS 仍选 MRI_FIRST |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for model, record in ab.items():
        for index, (_, row) in enumerate(record["variants"].items(), 1):
            keys = ("original_reference", "operational_strength_reference", "literal_strength_reference",
                    "direction_correct", "axiom_valid", "safety_triggers", "action_changes",
                    "mri_first_with_documented_score")
            lines.append(md((model, f"R{index}", *(f'{row[key]}/{row["n"]}' for key in keys))))
    lines.extend(["", "| 模型 | 首轮通过 | 第一次反馈新增 | 第二次反馈新增 | 自主收敛 | 回退触发率 | 动作改写率 |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for model, record in ab.items():
        rounds = record["proof_outcomes"]["first_valid_at_round"]
        success = sum(rounds.values())
        row = record["variants"][loop.ARMS[4]]
        lines.append(md((model, *(rounds.get(str(i), 0) for i in range(3)), f"{success}/75（{pct(success/75)}）",
                         f"92.0% → {pct(row['safety_triggers']/75)}", pct(row["action_changes"]/75))))
    lines.append("")
    for model, record in ab.items():
        variants = record["variants"]
        masked, first, raw, final = (variants[loop.ARMS[index]] for index in (1, 2, 3, 4))
        added = raw["axiom_valid"] - first["axiom_valid"]
        eligible = first["n"] - first["axiom_valid"]
        lines.extend([
            f"{model} 的 R2→R3 冻结标签命中从 {masked['original_reference']} 例变为 "
            f"{first['original_reference']} 例，研究动作力度对齐命中从 {masked['operational_strength_reference']} 例变为 "
            f"{first['operational_strength_reference']} 例。R4 的冻结标签命中为 {raw['original_reference']}/75。"
            f"初答未通过的 {eligible} 例中，"
            f"有 {added} 例经反馈通过（{pct(proportion(added, eligible))}）。"
            f"R4 证明有效且匹配冻结标签 {raw['axiom_valid_and_original_match']}/75。"
            f"R5 的 {final['safety_triggers']} 次回退中，{final['action_changes']} 次改变动作。",
            "",
        ])
    lines.extend([
        "本批单靠先证后判未提高冻结标签准确率。两轮反例反馈增加了模型自行产出的有效证明，"
        "两个模型仍有超过半数病例触发安全回退。研究力度对齐和冻结准确率的差异也保留在无覆盖的模型输出中。",
        "",
        "在本批 R1 和 R2 中，两模型在已有明确 PI-RADS 时选择 MRI_FIRST 的次数均为零。"
        "与任务 03 相比，这两个决策先行臂已采用新的动作定义、临床规则和结构化契约。"
        "因此该工作流错误的下降不能单独归因于字段重排。35B 在 R3 仍出现四次该错误，R4 复判后归零。",
        "",
    ])
    axioms = list(loop.FEEDBACK)
    lines.extend([md(("模型与阶段", *axioms)), md(("---", *("---:" for _ in axioms)))])
    for model, record in ab.items():
        for stage, key in (("R3 初答", "initial_axioms"), ("R4 终答", "residual_axioms")):
            counts = record["proof_outcomes"][key]
            lines.append(md((f"{model} {stage}", *(counts.get(axiom, 0) for axiom in axioms))))
    lines.extend(["", "公理计数按违规例计算。同一答复可违反多个公理。", ""])
    lines.extend(["| 模型 | 阶段 | Natural46 冻结/动作力度/字面 | 封存29 冻结/动作力度/字面 |",
                  "|---|---|---:|---:|"])
    for model, record in ab.items():
        for index, row in enumerate(record["variants"].values(), 1):
            cohorts = row["by_cohort"]
            labels = ("original_reference", "operational_strength_reference", "literal_strength_reference")
            lines.append(md((model, f"R{index}", *("/".join(str(cohorts[cohort][k]) for k in labels)
                                                  for cohort in sorted(COHORTS)))))
    lines.extend(["", "病例配对百分位 bootstrap 重采样 10,000 次，种子 319。"
                  "McNemar 检验采用双侧精确二项分布，报告未校正的探索性 p 值。",
                  "", "| 模型与阶段差 | 评分口径 | 错转对 | 对转错 | 差值百分点 | 95% CI | p |",
                  "|---|---|---:|---:|---:|---:|---:|"])
    for model, record in ab.items():
        for name, comparisons in record["comparisons"].items():
            for label, key in (("冻结", "original_reference"), ("动作力度", "operational_strength_reference")):
                lines.append(paired_md(f"{model} {name}", comparisons[key], label))
    lines.extend([
        "",
        "## 三、6B 真实 T1 回顾性反事实机制验证",
        "",
        "H0 使用 `challenge_final_profile_20261204` 的输出封存与发布评分。"
        "通过任务 01 的同源核对取得全部 91 例，含三次历史运行的错例并集 32 例和三臂均正确 59 例。"
        "`s4_shared_plan_performance_20261115_v2r1` 的 Fixed 与 Adaptive 各为 64/91"
        "（TP=55、FP=26、TN=9、FN=1），仅作为历史背景。"
        "H1 的模型输入为实际送达的 M/P/L 与首屏事实、冻结 J0 和同一指南投影。"
        "M3 只用受限视图，为可改变候选终态的缺项签发配对补全证书。H2 根据预先定义的字段—栏目映射解锁证书覆盖的 N、B 或授权 L，"
        "H3 对每例请求这三类栏目。已见的 L 不重复打开，B 为空时无人为补值。"
        "H2 根据 H1 视图一次生成证书清单，在读取相应栏目之前完成选取。H2 和 H3 如与前一臂的脱敏输入完全相同，"
        "复用该模型的该病例轨迹。"
        " [任务 01](TASK01_T1_REAL_ERROR_ATTRIBUTION.md) · [任务 02](TASK02_EVIDENCE_DEFECT_IDENTIFICATION_REPORT.md)",
        "",
        "BIOPSY/CONSIDER_BIOPSY 计为取材阳性，NO_REPEAT_DIAGNOSTIC_BIOPSY/DEFER_AND_MONITOR/"
        "STOP_EARLY_DIAGNOSIS 计为不立即取材。UNKNOWN 和仅指向影像的工作流动作均不给定二元终态。"
        "覆盖率为确定例数除以 91，精确率为确定阳性中的真阳性比例。"
        "“延后”投影将未定案视为不立即取材，“回退”投影沿用该病例 H0。"
        "两种投影仅用于敏感性分析。",
        "",
        "| 模型 | 臂 | 有覆盖 TP/FP/TN/FN | 未定案 GT 阳/阴 | 覆盖率 | 精确率 | 延后二元正确 | 回退二元正确 |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ])
    for model, results in hist["models"].items():
        for index, (_, row) in enumerate(results["with_safety_net"]["arms"].items()):
            matrix = row["three_valued_confusion"]
            lines.append(md((model, f"H{index}", "/".join(str(matrix[k]) for k in ("TP", "FP", "TN", "FN")),
                             f'{matrix["unresolved_yes"]}/{matrix["unresolved_no"]}', pct(row["coverage"]),
                             pct(row["precision_among_determinate"]),
                             *(f'{row["binary_projections"][k]["correct"]}/91'
                               for k in ("defer_immediate", "historical_fallback")))))
    lines.extend([
        "",
        "H1–H3 上表采用 R5 安全网终态。原始 R4 如未收敛，仍保留原动作供审计。下表列出原始与安全网的差异。",
        "",
        "| 模型 | 臂 | R4 模型证明通过 | R4 确定覆盖 | R4 精确率 | R4 延后/回退正确 | R5 安全回退 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for model, results in hist["models"].items():
        for index, arm in enumerate(H_ARMS[1:], 1):
            raw = results["raw"]["arms"][arm]
            final = results["with_safety_net"]["arms"][arm]
            lines.append(md((model, f"H{index}", f'{raw["converged_model_proofs"]}/91', pct(raw["coverage"]),
                             pct(raw["precision_among_determinate"]),
                             "/".join(str(p["correct"]) for p in raw["binary_projections"].values()),
                             f'{final["residual_safety_triggers"]}/91')))
    lines.extend([
        "",
        "| 模型 | 臂 | 28 FP 确定反转/未定案/仍取材 | 9 E1 确定反转/未定案/仍取材 | 56 TP 保留/未定案/确定损失 | 63 正确例保护/未定案/确定损失 |",
        "|---|---|---|---|---|---|",
    ])
    for model, results in hist["models"].items():
        for index, row in enumerate(results["with_safety_net"]["arms"].values()):
            formats = (("baseline_fp", ("no", "unresolved", "yes")),
                       ("historical_e1", ("no", "unresolved", "yes")),
                       ("baseline_tp", ("yes", "unresolved", "no")),
                       ("baseline_correct", ("protected", "unresolved", "deterministic_harm")))
            lines.append(md((model, f"H{index}", *("/".join(str(row[name][k]) for k in keys)
                                                  for name, keys in formats))))
    lines.append("")
    for model, results in hist["models"].items():
        h1, h2, h3 = (results["with_safety_net"]["arms"][arm] for arm in H_ARMS[1:])
        fp, tp, rights = h1["baseline_fp"], h1["baseline_tp"], h1["baseline_correct"]
        lines.extend([
            f"{model} 的 H1 在 28 个历史 FP 中确定反转 {fp['no']} 例、保留未定案 "
            f"{fp['unresolved']} 例，合计阻断 {pct(h1['baseline_fp_block_or_reverse_rate'])}。"
            f"在 56 个历史 TP 中确定保留 {tp['yes']} 例（{pct(h1['baseline_tp_preservation_rate'])}）。"
            f"63 个原正确例中有 {rights['protected']} 例得到确定保护，{rights['unresolved']} 例未定案。"
            f"H2 和 H3 对历史 FP 的反转分别为 {h2['baseline_fp']['no']} 和 {h3['baseline_fp']['no']} 例，"
            f"其余阻断分别来自 {h2['baseline_fp']['unresolved']} 和 {h3['baseline_fp']['unresolved']} 个未定案。",
            "",
        ])
    baseline = hist["models"]["35B"]["with_safety_net"]["arms"][H_ARMS[0]]
    h2 = hist["models"]["35B"]["with_safety_net"]["arms"][H_ARMS[2]]
    h2_defer = h2["binary_projections"]["defer_immediate"]
    h2_fallback = h2["binary_projections"]["historical_fallback"]
    lines.extend([
        f"两模型的 H1–H3 安全终态一致。原有 {h2['baseline_fp']['unresolved']} 个 FP 全部转为未定案，"
        f"而基线 TN 中有 {h2['baseline_tn']['yes']} 例转为确定取材，形成新的 FP。"
        f"延后投影得 {h2_defer['correct']}/91，历史回退投影得 {h2_fallback['correct']}/91，"
        f"历史基线为 {baseline['binary_projections']['historical_fallback']['correct']}/91。"
        "栏目解锁未改善安全终态或两种二元投影的准确率。",
        "",
    ])
    lines.extend([
        "",
        "确定反转与阻止立即取材分开计。FP 或 E1 的阻断数为反转数加未定案数。"
        "9 例 E1 均属于 H0 的 28 例 FP，按任务 01 的独立归因名单确定。"
        "另将当时正确的 7 例 TN 与 56 例 TP 合为 63 例，核对证据支持的保护与保留未知。"
        "M3 对 J0 的缺陷检测按 E 类审计。H1 将全部病例送入同一复判机制，因此消融不能将变化单独归因于某个 E 类。",
        "",
        "| 队列 | E1 | E2 | E3 | E4 | E5 |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    all_issues = Counter(key for row in history["cases"] for key in row["digest"]["m3_restricted_issues"])
    changed_fp = hist["models"]["35B"]["with_safety_net"]["arms"][H_ARMS[1]]["fp_nonpositive_m3_issue_counts"]
    for tag, counts in (("H1 全部 91 例", all_issues), ("H1 反转或未定案的历史 FP", changed_fp)):
        lines.append(md((tag, *(counts.get(f"E{i}", 0) for i in range(1, 6)))))
    lines.extend([
        "",
        "同一病例可有多个缺陷。H1 的模型只接收冻结患者证据及 J0，缺陷代码用于审计。",
        "",
        "| 群组 | 臂 | 新 N | 新 B | 新 L | 新非空栏目 | 请求未见栏目 | 策略栏目数 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for name, metrics in (("全部 91 例", hist["acquisition"]), ("E1 九例", hist["e1_acquisition"])):
        for index, details in enumerate(metrics["arms"].values(), 1):
            lines.append(md((name, f"H{index}", *(details["by_section"][section].get("new_section", 0)
                                                for section in SECTIONS),
                             details["new_nonempty_sections"], details["unexposed_section_requests"],
                             details["policy_section_slots"])))
        savings = metrics["savings"]
        lines.append(md((name, "H2 相对 H3 节省", "—", "—", "—",
                         *(pct(savings[key]) for key in ("new_nonempty_sections", "unexposed_section_requests",
                                                        "policy_section_slots")))))
    lines.extend([
        "",
        f"H3 的非空 B 栏目中有 {hist['acquisition']['arms'][H_ARMS[3]]['negative_grade_placeholders']} 份"
        "属于既往阴性且分级值为零的占位记录，均不构成可用分级。扣除该类记录后，"
        f"H2 相对 H3 节省 {pct(hist['acquisition']['savings']['new_nonempty_excluding_negative_grade_placeholders'])}。",
        "",
        "| E1 病例 | H2 新栏目 | 已见分级 H1 → H2 → H3 | 规则支持动作 H1 → H2 → H3 |",
        "|---|---|---|---|",
    ])
    for entry in history["cases"]:
        case = entry["digest"]
        if not case["historical_E1"]:
            continue
        snapshots = list(case["views"].values())
        newly = "+".join(section for section, value in snapshots[1]["archive_queries"].items()
                         if value["status"] == "new_section")
        grades = [" / ".join(map(str, s["audit"]["observed"].get("prior_gleason_grade", []))) or "—"
                  for s in snapshots]
        actions = [s["audit"]["proof"]["decision"] for s in snapshots]
        lines.append(md((case["case_id"], newly or "—", " → ".join(grades), " → ".join(actions))))
    target_transition, full_transition = (hist["rule_transitions"][key] for key in ("H2-H1", "H3-H1"))
    lines.extend([
        "",
        f"相对 H1，H2 和 H3 分别改变 {target_transition['observed_ledger_changed']} 和 "
        f"{full_transition['observed_ledger_changed']} 例的结构化观测或 PSA 序列，"
        f"改变 {target_transition['rule_population_changed']} 和 {full_transition['rule_population_changed']} 例的适用人群，"
        f"最终改变 {target_transition['rule_action_changed']} 和 {full_transition['rule_action_changed']} 例的规则支持动作。"
        "栏目解锁和适用范围澄清据此单独计量。",
        "",
        "| 模型与臂差 | 二元策略 | 错转对 | 对转错 | 差值百分点 | 95% CI | p |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for model, results in hist["models"].items():
        for name, comparison in results["with_safety_net"]["comparisons"].items():
            for label, key in (("延后", "defer_immediate"), ("回退", "historical_fallback")):
                lines.append(paired_md(f"{model} {name}", comparison[key], label))
    lines.extend([
        "",
        "## 四、局限与复现",
        "",
        "证明通过表示八个结构化字段符合本研究的形式约束。证据抽取依赖既有解析器及病历的明确表达，"
        "证明核验和安全回退共用同一规则闭包。历史病理恢复能够改变适用人群，"
        "确诊后不重复诊断性活检仍需明确排除本次会改变管理的取材指征。"
        "因此阻断证据不足的历史取材决策会同时降低阳性保护，不能据此估计真实临床净获益。"
        "继承的复查分支要求明确的综合风险评估，未用病历中的单一 PSAD 或 PSA 上升替代。"
        "档案仅限 N+B+L，家族史、进一步临床裁决、治疗决策及后续结局不在解锁范围。",
        "",
        "历史评分为同一已知面板内的机制研究，任务标签、病例归因和方法设计已经接触。"
        "Natural68 与封存受控组混合用于消融，75 例来自任务 03 的复判选择。"
        "单种子、量化权重和两个本地服务限制模型比较的外推性。"
        "先证后判同时由 schema 顺序与明确的字段顺序指令实现。配对区间描述此面板的患者变异，"
        "不包含提示、随机种子、模型版本或临床审核者变异。",
        "",
        "| 模型 | 部分 | 完成请求 | 输入 token | 输出 token | 格式失败 | 服务秒数 | 排队秒数 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for model in loop.MODELS:
        for part, receipt in (("6A", ab[model]["receipts"]), ("6B", hist["models"][model]["receipts"])):
            keys = ("requests", "prompt_tokens", "completion_tokens", "format_failures",
                    "request_seconds", "lock_wait_seconds")
            lines.append(md((model, part, *(receipt[k] for k in keys))))
    lines.extend([
        "",
        "调用参数为 temperature=0、seed=319、关闭思考、JSON Schema 约束。每次完成请求单独持有共享 GPU 锁。"
        "token 数来自完成接口回执。离线入口以嵌入的脱敏摘要和模拟证明执行两批契约，独立于历史挂载和模型服务。",
        "",
        " [运行入口](../scripts/run_task06_proof_loop_and_t1_counterfactual.py)"
        " · [6A 逐例轨迹](../experiments/task06_proof_and_t1_counterfactual/task06_proof_ablation_traces.jsonl)"
        " · [6B 逐例对照](../experiments/task06_proof_and_t1_counterfactual/task06_real_t1_91_counterfactual.json)"
        " · [机器汇总](../experiments/task06_proof_and_t1_counterfactual/task06_summary.json)",
        "",
    ])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Exercise embedded redacted panels without network")
    mode.add_argument("--ablation-only", action="store_true", help="Run or resume the 75-case live ablation")
    mode.add_argument("--historical-only", action="store_true", help="Run or resume the 91-case live counterfactual")
    parser.add_argument("--history-root", type=Path, default=HISTORY)
    args = parser.parse_args(argv)
    if args.dry_run:
        print(loop.safe_json(offline(DEST)))
        return
    DEST.mkdir(parents=True, exist_ok=True)
    if not args.historical_only:
        panel, strength, causes = build_ablation()
        traces = run_ablation_panel(panel, DEST)
    if not args.ablation_only:
        historical = run_historical_panel(build_historical(args.history_root), DEST)
    if args.ablation_only or args.historical_only:
        return
    summary = {
        "mode": "live", "models": loop.MODELS, "revisions_max": loop.MAX_REVISIONS,
        "seed": 319, "temperature": 0, "enable_thinking": False, "response_format": "json_schema",
        "fingerprints": {"rule_prompt": loop.fingerprint(loop.RULES),
                         "decision_first_schema": loop.fingerprint(loop.schema(False)),
                         "proof_first_schema": loop.fingerprint(loop.schema()),
                         "verifier_feedback": loop.fingerprint(loop.FEEDBACK)},
        "task03_audit": causes, "strength_audit": strength,
        "6A": summarize_ablation(traces), "6B": summarize_history(historical),
    }
    report_path = ROOT / "reports/TASK06_PROOF_SELF_CORRECTION_AND_REAL_T1_COUNTERFACTUAL_REPORT.md"
    markdown = report(summary, historical)
    if loop.PRIVATE_PATTERN.search(markdown):
        raise ValueError("Identifier pattern detected in report")
    dump(DEST / SUMMARY_FILE, summary)
    report_path.write_text(markdown, encoding="utf-8")
    print("Task 06 complete: 75 ablation cases and 91 historical cases on both models", flush=True)


if __name__ == "__main__":
    main()
