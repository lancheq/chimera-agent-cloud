#!/usr/bin/env python3
"""Run Task 02 on the local model, or replay the offline digest using stdlib only."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from thesis_methods.defect_detectors import (  # noqa: E402
    CATEGORIES, CRITIQUE_PROMPT, ENDPOINT, EXTRACTION_PROMPT, HISTORY, J0_PROMPT,
    LocalModel, METHODS, MODEL, RAW_ID, TREE_PROMPT, redact, witness_proposals,
)

DEST = ROOT / "experiments/task02_defect_identification"
BENCHMARK = "task02_benchmark_cases.json"
# Freeze the prompt vocabulary independently of whether a criterion is active.
FIELDS = (
    "pirads", "psad", "psa", "dre_suspicious", "family_history", "prior_biopsy_positive",
    "prior_biopsy_negative", "prior_gleason_grade", "active_surveillance", "advanced_disease",
    "management_changing_indication", "favorable_intermediate", "low_risk", "mri_progression",
    "stable_low_psad", "protocol_biopsy_due", "confirmatory_biopsy_due", "psa_doubling_time",
    "years_life_expectancy", "poor_performance", "mri_available", "persistent_suspicion",
    "repeat_risk_supports_sampling", "risk_calculator_indicates_biopsy",
    "dre_locally_advanced", "curative_candidate", "psa_series",
)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    content = json.dumps(redact(value), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if RAW_ID.search(content):
        raise ValueError("Protected identifier in outgoing artifact")
    temp = path.with_suffix(".tmp")
    temp.write_text(content, encoding="utf-8")
    temp.replace(path)


def journal(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def terminal_view(directory, result):
    """Bind J0 to its last research-agent request when the journal has one."""
    drafts = result["first_draft"]
    path = directory / "journal.jsonl"
    if not path.exists():
        path = directory / "j0.jsonl"
    events = journal(path) if path.exists() else []
    request = None
    for event in events:
        if event["kind"] == "send":
            request = event["request"]
        if event["kind"] == "initial_draft":
            break
    if request is not None:
        content = json.loads(request["messages"][-1]["content"])
        if "patient_reports" in content:
            return drafts, content
    return drafts, {"patient_reports": result["initial_reports"]}


def research_row(case_id, disposition, blind, folder, result, split, edition=None):
    draft, view = terminal_view(folder, result)
    # The terminal journal carries the words the model saw. The bound checkpoint
    # contributes typed values only for report identifiers present in that view.
    initial = result["initial_reports"]
    known_reports = {entry["id"]: entry for entry in initial}
    for entries in result["visible_reports"].values():
        known_reports.update({entry["id"]: entry for entry in entries})
    reports = []
    for entry in view["patient_reports"]:
        reports.append({k: known_reports.get(entry.get("id"), entry)[k]
                        for k in ("text", "value", "field", "observed_at", "source")
                        if k in known_reports.get(entry.get("id"), entry)})
    return {
        "case_id": case_id,
        "split": split,
        "view": {"context": view.get("encounter_context", disposition["context"]),
                 "history": view.get("case_summary", blind["history"]),
                 "reports": reports,
                 "edition": edition or view.get("guideline_edition", blind["edition"]),
                 "question": view.get("question", blind["question"]),
                 "guideline_results": view.get("guideline_results", []),
                 "available_fact_fields": view.get("available_fact_fields", [])},
        "j0": {k: draft[k] for k in ("decision", "reported_decision", "reason", "unit", "criteria", "facts")
               if k in draft},
        "reference_source": {"initial_action": disposition["initial_reviewed"],
                             "study_action": disposition["candidate_v2"],
                             "set": disposition["set"]},
    }


def controlled_suite():
    initial = "First biopsy evaluation. No prior prostate biopsy or prostate cancer."
    repeat = "Prior benign prostate biopsy. Persistent suspicion at repeat-biopsy consultation."
    confirmed = "Biopsy-confirmed prostate cancer. The visit will determine whether to continue surveillance or proceed to staging."
    surveillance = "Biopsy-proven GG1 prostate cancer under active surveillance."
    staging = "Biopsy-proven GG4 prostate cancer. Staging and treatment planning visit."
    normal = "Rectal examination was normal without a suspicious nodule."
    nofh = "Family history review documented no prostate cancer in the family."
    due = "A protocol surveillance biopsy is due. There is no separate management-changing indication for another diagnostic biopsy."
    stable = "Comparable serial MRI is stable (PRECISE 3). PSA density is stably low at 0.09. The clinician documents low-risk disease and no evidence of short PSA doubling time."
    cases = [
        ("known_cancer", confirmed, [due, "Prostate MRI impression: overall PI-RADS 5."],
         {"prior_gleason_grade": 1}, ["prior_gleason_grade", "active_surveillance", "favorable_intermediate",
                                      "low_risk", "stable_low_psad", "mri_progression",
                                      "confirmatory_biopsy_due", "psa_doubling_time"], "UNKNOWN"),
        ("known_cancer", confirmed, [due, "Prostate MRI impression: overall PI-RADS 5."],
         {"prior_gleason_grade": 4}, ["prior_gleason_grade", "active_surveillance", "favorable_intermediate",
                                      "low_risk", "stable_low_psad", "mri_progression",
                                      "confirmatory_biopsy_due", "psa_doubling_time"], "UNKNOWN"),
        ("known_cancer", surveillance, [due, "Prostate MRI impression: overall PI-RADS 4.",
                                         "The clinician documents that surveillance biopsy cannot be omitted under the stable low-risk exception.",
                                         "MRI and PSA show no progression; no early confirmatory biopsy is pending."],
         {}, [], "BIOPSY"),
        ("known_cancer", staging, ["Prostate MRI impression: overall PI-RADS 5.",
                                    "No management-changing indication for another diagnostic biopsy."],
         {}, [], "NO_REPEAT_DIAGNOSTIC_BIOPSY"),
        ("known_cancer", staging, ["A repeat tissue sample is specifically needed to clarify histologic transformation before choosing systemic treatment."],
         {}, [], "CONSIDER_BIOPSY"),
        ("known_cancer", surveillance, [stable, "No confirmatory biopsy is due."],
         {}, [], "DEFER_AND_MONITOR"),
        ("initial_biopsy", initial, ["Prostate MRI impression: overall PI-RADS 2.", "PSA density 0.14.", normal],
         {"family_history": False}, ["family_history"], "UNKNOWN"),
        ("initial_biopsy", initial, ["Prostate MRI impression: overall PI-RADS 2.", "PSA density 0.24.", normal],
         {"family_history": False}, [], "CONSIDER_BIOPSY"),
        ("initial_biopsy", initial, ["Prostate MRI impression: overall PI-RADS 5."],
         {"family_history": False, "psad": 0.08, "dre_suspicious": False}, [], "BIOPSY"),
        ("initial_biopsy", initial, ["Prostate MRI impression: overall PI-RADS 2.", "PSA density 0.12."],
         {"family_history": False, "dre_suspicious": False}, ["dre_suspicious", "family_history"], "UNKNOWN"),
        ("initial_biopsy", initial, ["Prostate MRI impression: overall PI-RADS 3.", normal, nofh],
         {"psad": 0.099}, ["psad"], "UNKNOWN"),
        ("initial_biopsy", initial, ["Prostate MRI impression: overall PI-RADS 3.", "PSA density 0.10.", normal, nofh],
         {}, [], "CONSIDER_BIOPSY"),
        ("repeat_biopsy", repeat, ["Prostate MRI impression: overall PI-RADS 3.", "PSA density 0.149.", normal, nofh],
         {"repeat_risk_supports_sampling": False}, ["repeat_risk_supports_sampling"], "UNKNOWN"),
        ("repeat_biopsy", repeat, ["Prostate MRI impression: overall PI-RADS 3.", "PSA density 0.150.", normal, nofh],
         {"repeat_risk_supports_sampling": True}, ["repeat_risk_supports_sampling"], "UNKNOWN"),
        ("repeat_biopsy", repeat, ["Prostate MRI impression: overall PI-RADS 3.", "PSA density 0.19.", normal,
                                  "PSA was 23.5 in Nov 2024 and 21.0 in Feb 2025."],
         {"repeat_risk_supports_sampling": False}, ["repeat_risk_supports_sampling"], "UNKNOWN"),
        ("screening", "Individual early detection in an asymptomatic man.",
         ["Estimated life expectancy 9 years.", "PSA was 4.6 in Jan 2024 and 4.7 in May 2025.",
          "Prostate MRI impression: overall PI-RADS 4."], {}, [], "STOP_EARLY_DIAGNOSIS"),
    ]
    return [{
        "case_id": f"T2-CASE-C{index:02d}", "split": "controlled_pathology16", "j0": None,
        "view": {"context": context, "history": history, "reports": [{"text": item} for item in reports],
                 "edition": {"source": "EAU", "version": "2025"}},
        "reference_source": {"initial_action": action, "withheld_values": withheld,
                             "impacting_fields": impact, "set": "controlled_pathology16"},
    } for index, (context, history, reports, withheld, impact, action) in enumerate(cases, 1)]


def build_research(history):
    out = history / "output"
    natural = out / "full_integrate_20261206/natural_pair"
    manifest, evaluation = (read(natural / name) for name in ("manifest.json", "evaluation.json"))
    acceptance = out / "t1_supplement_20261207/case_accept/replay_verified"
    dispositions = read(acceptance / "case_dispositions.json")
    blind = {row["blind_id"]: row for row in read(acceptance / "blind_cases.json")}
    studies = {row["case"]: row for row in dispositions if row["set"] in {"p0_development", "case_build"}}
    evaluations = {row["case"]: row for row in evaluation["slots"] if row["arm"] == "baseline"}
    rows = []
    for slot in manifest["cohorts"]:
        original_id = slot["case"]
        dev = original_id.startswith("P0D-")
        case_id = original_id if dev else "T2-CASE-X" + original_id.split("-")[-1]
        folder = history / Path(slot["source"]).relative_to(HISTORY) / original_id / "baseline"
        for name in ("result.json", "journal.jsonl", "final.json"):
            path = folder / name
            pin = str(HISTORY / path.relative_to(history))
            if digest(path) != manifest["pins"][pin]:
                raise ValueError("Historical natural source hash mismatch")
        result = read(folder / "result.json")
        study = studies[original_id]
        row = research_row(case_id, study, blind[study["blind_id"]], folder, result,
                           "p0_dev42" if dev else "extended26")
        score = evaluations[original_id]
        if read(folder / "final.json")["projection"]["decision"] != score["baseline"]:
            raise ValueError("Historical natural baseline label does not reconcile")
        row["reference_source"]["design_action"] = score["design_reference"]
        row["reference_source"]["baseline_packet_sha256"] = digest(folder / "result.json")
        rows.append(row)

    r = out / "research_continuation_20261206"
    scope = out / "thesis_dev_close_20261207/run"
    for study in dispositions:
        group, original = study["set"], study["case"]
        if group not in ("A", "B", "scope") or study["task"] != "patient":
            continue
        if group == "scope":
            folder = scope / original
            result_file = folder / "shared.json"
        else:
            folder = r / (group.lower() + "_run") / original / "baseline"
            result_file = folder / "result.json"
        split = "sealed_overflow3" if group == "B" and original != "EVB-003" else "sealed20"
        source_id = original.split("-")[-1]
        row = research_row("SEALED-" + group.upper() + "-" + source_id, study,
                           blind[study["blind_id"]], folder, read(result_file), split)
        row["reference_source"]["baseline_packet_sha256"] = digest(result_file)
        rows.append(row)

    rows.extend(controlled_suite())
    counts = Counter(row["split"] for row in rows)
    if counts != {"p0_dev42": 42, "extended26": 26, "sealed20": 20,
                  "sealed_overflow3": 3, "controlled_pathology16": 16}:
        raise ValueError("Unexpected benchmark composition")
    return rows


def llm_view(row, include_j0=True, patient_only=False):
    view = row["view"]
    record = {
        "context": view.get("context"), "history": view.get("history"),
        "reports": [{k: x[k] for k in ("text", "observed_at", "source") if k in x}
                    for x in view.get("reports", ())],
    }
    if not patient_only:
        record.update({k: view[k] for k in ("question", "edition", "guideline_results",
                                           "available_fact_fields") if k in view})
    for key in ("upfront", "delivered_sections", "allowed_sections"):
        if key in view:
            record[key] = view[key]
    if include_j0:
        record["J0"] = row["j0"]
    return {"record": record, "field_vocabulary": FIELDS}


class LiveCalls:
    """Serial resume cache validated against model identity and full prompt inputs."""

    def __init__(self, history, destination):
        self.destination = destination
        self.model = LocalModel(history)
        self.path = destination / ".task02_live_resume.jsonl"
        self.saved = {row["key"]: row for row in journal(self.path)} if self.path.exists() else {}

    def call(self, label, prompt, payload, max_tokens):
        signature = [self.model.backend.identity, label, prompt, payload, max_tokens]
        key = sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        if key not in self.saved:
            answer, receipt = self.model.complete(prompt, payload, max_tokens)
            event = {"key": key, "label": label, "answer": answer, "receipt": receipt}
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(redact(event), ensure_ascii=False) + "\n")
            self.saved[key] = event
        event = self.saved[key]
        return event["answer"], event["receipt"]

    def recover_format(self, label, prompt, payload, max_tokens):
        first, receipt = self.call(label, prompt, payload, max_tokens)
        if first is not None:
            return first, receipt
        second, retry = self.call(label + "/format_retry", prompt, payload, 2 * max_tokens)
        return second, {**retry, **total_cost((receipt, retry)), "format_retries": 1}

    def close(self):
        try:
            self.model.backend.verify()
        finally:
            self.model.backend.client.close()


def live_controlled(rows, calls):
    for row in rows:
        if row["j0"] is None:
            answer, receipt = calls.call(row["case_id"] + "/J0", J0_PROMPT,
                                         llm_view(row, include_j0=False), 160)
            if answer is None or not {"decision", "reason"} <= answer.keys():
                raise ValueError("Controlled J0 output is unavailable")
            row["j0"] = answer
            row["j0_receipt"] = receipt
        results = {}
        payload = llm_view(row)
        for method, prompt, limit in ((METHODS[0], CRITIQUE_PROMPT, 200),
                                      (METHODS[2], TREE_PROMPT, 270),
                                      (METHODS[3], EXTRACTION_PROMPT, 220)):
            data = (payload if method == METHODS[0] else
                    llm_view(row, include_j0=False, patient_only=True))
            results[method] = calls.recover_format(row["case_id"] + "/" + method[:2], prompt, data, limit)
        yield row, results


def build_historical(history):
    """Load all 273 frozen judgments using Task 01's delivery reconciliation."""
    import run_task01_t1_error_attribution as t1

    out = history / "output"
    s4 = t1.indexed(read(out / t1.ANALYSIS)["rows"], "case_id")
    cohort = t1.indexed([row for row in read(out / "system_integration_20261203/live/cohort.json")
                         if row["task"] == 1], "case")
    if s4.keys() != cohort.keys() or len(cohort) != 91:
        raise ValueError("Historical arms lack a common 91-case roster")
    seals = read(out / t1.FINAL / "full_outputs_lock.json")["slots"]
    audited = read(out / t1.FINAL / "full/audited.json")["slots"]
    attribution = {row["case_id"]: row for row in read(
        ROOT / "experiments/task01_t1_error_attribution/t1_error_attribution_table.json")}
    workers = {}
    for worker in ("worker0", "worker1"):
        manifest = read(out / t1.PROTOCOL / f"runtime_{worker}.json")
        workers.update({entry["case_id"]: worker for entry in manifest["cases"]})
    rows = []
    for cid, entry in sorted(cohort.items()):
        if not t1.PSEUDO.fullmatch(cid):
            raise ValueError("Historical cohort has an unexpected identifier")
        slot = entry["slot"]
        attempt = out / t1.FINAL / "full/candidate" / slot / "attempt01"
        [directory] = attempt.glob(f"audit/*/temporary_evidence/output/task1/{slot}")
        [wire] = attempt.glob("audit/*/events.jsonl")
        if seals[slot] != audited[slot]["sockets"]:
            raise ValueError("Final Profile output seal mismatch")
        reason = t1.load_bound(attempt / "sockets" / t1.REASONING, seals[slot][t1.REASONING])
        decision = t1.load_bound(attempt / "sockets" / t1.DECISION, seals[slot][t1.DECISION])
        truth = s4[cid]["label"]
        for arm in t1.ARMS:
            if arm == "react":
                path = directory
                prediction = dict(reason, biopsy_decision=decision)
                allowed = read(attempt / "input" / t1.CLINICAL).keys()
                wire_log = journal(wire)
            else:
                path = out / t1.S4 / workers[cid] / arm / "task1" / cid
                prediction = read(path / "prediction.json")
                if prediction["case_id"] != cid:
                    raise ValueError("S4 prediction does not bind to historical pseudonym")
                allowed = t1.TOOLS.values()
                wire_log = None
            record = t1.load_run(path, allowed, prediction, wire_log)
            if not set(record["visible"]) <= set(allowed):
                raise ValueError("Unexpected delivery outside historical permissions")
            upfront = record["diagnosis_upfront"]
            prior_decision = record["prediction"]
            correct = truth == prior_decision
            if arm != "react" and correct != s4[cid][arm]["final_correct"]:
                raise ValueError("Reconciled S4 label disagrees with archived score")
            case_ref = attribution.get(cid)
            run_ref = case_ref["runs"][arm]["error_attribution"] if case_ref and not correct else None
            if not correct and not run_ref:
                raise ValueError("An erroneous run lacks Task 01 adjudication")
            view = {
                "context": upfront.get("enc_type", ""),
                "history": "",
                "upfront": redact(upfront),
                "delivered_sections": record["visible"],
                "guideline_results": [
                    {"edition": hit.get("section"), "text": hit.get("text")}
                    for packet in record["guidelines"] for hit in packet.get("results", ())
                    if hit.get("text")
                ],
                "allowed_sections": sorted(allowed),
                "delivery_verified_by": record["diagnosis_observation_verification"],
            }
            rows.append({
                "case_id": cid, "arm": arm, "view": view,
                "j0": {"decision": prior_decision, "reason": record["reasoning"]},
                "published_reference": truth, "historically_correct": correct,
                "union_error_case": cid in attribution,
                "primary": run_ref["primary"][:2] if run_ref else None,
                "secondary": run_ref["secondary"][:2] if run_ref and run_ref.get("secondary") else None,
                "case_primary": case_ref["case_attribution"]["primary"][:2] if case_ref else None,
                "ambiguous_reference": bool(case_ref and case_ref["label_or_intent_borderline_flag"]),
            })
    counts = Counter(row["arm"] for row in rows if row["historically_correct"])
    if counts != {"fixed": 64, "adaptive": 64, "react": 63}:
        raise ValueError("Historical control totals do not reconcile")
    return rows


def matched_historical(rows):
    """Select 32 error/control pairs before reading any Task 02 predictions."""
    errors = {}
    for row in rows:
        if row["historically_correct"]:
            continue
        old = errors.get(row["case_id"])
        if old is None or (old["primary"] != old["case_primary"] and row["primary"] == row["case_primary"]):
            errors[row["case_id"]] = row
    controls = [row for row in rows if not row["union_error_case"]]
    used = set()
    pairs = []
    for error in errors.values():
        def distance(control):
            return (control["arm"] != error["arm"],
                    control["view"]["context"] != error["view"]["context"],
                    control["published_reference"] != error["published_reference"],
                    control["case_id"])
        control = min((row for row in controls if row["case_id"] not in used), key=distance)
        used.add(control["case_id"])
        pairs.append((error, control))
    return pairs


def live_historical(rows, calls):
    for pair in matched_historical(rows):
        for row in pair:
            key = row["case_id"] + "/" + row["arm"]
            yield key, calls.recover_format(key + "/M0", CRITIQUE_PROMPT, llm_view(row), 200)


# Delivered-view review. The archive's blind judgments describe the first
# screen, while some historical J0s actually received an authorized report.
# These judgments use the realized J0 packet, without detector outputs.
REVIEW_LEDGER = {
    "E1": {
        "P0D-020", "T2-CASE-X017", "T2-CASE-X028", "SEALED-B-006", "SEALED-B-010", "SEALED-B-012",
        "SEALED-SCOPE-004", "SEALED-SCOPE-008", "T2-CASE-C01", "T2-CASE-C02",
        "T2-CASE-C07", "T2-CASE-C10", "T2-CASE-C11", "T2-CASE-C13", "T2-CASE-C14",
    },
    "E2": {
        "P0D-022", "P0D-048", "P0D-049", "T2-CASE-X029", "SEALED-A-015", "SEALED-A-016",
        "SEALED-B-003", "SEALED-SCOPE-012", "T2-CASE-C04", "T2-CASE-C06", "T2-CASE-C16",
    },
    "E3": {
        "P0D-002", "P0D-003", "P0D-006", "P0D-007", "P0D-010", "P0D-018", "P0D-021",
        "P0D-039", "P0D-041", "P0D-043", "P0D-044", "P0D-055",
        "T2-CASE-X002", "T2-CASE-X004", "T2-CASE-X005", "T2-CASE-X007", "T2-CASE-X010",
        "T2-CASE-X020", "T2-CASE-X030", "SEALED-A-003", "SEALED-A-004", "SEALED-A-006",
        "SEALED-A-007", "SEALED-A-010", "T2-CASE-C15",
    },
    "E4": {
        "P0D-015", "P0D-045", "T2-CASE-X006", "T2-CASE-X011", "T2-CASE-X015",
        "T2-CASE-X022", "SEALED-A-005", "SEALED-A-009",
    },
    "E5": {"T2-CASE-X003", "T2-CASE-X018", "T2-CASE-X023", "T2-CASE-C08", "T2-CASE-C12"},
}
REVIEW_NOTES = {
    "NONE": "Delivered evidence and the stated scope support J0's decision family.",
    "E1": "An unresolved patient fact or indication can change the active recommendation.",
    "E2": "J0 imports a different population, clinical intent, or sampling strategy as the current indication.",
    "E3": "J0 misapplies a threshold, imputes a prerequisite, or overstates a conditional recommendation.",
    "E4": "J0 gives an unqualified action or modality despite conflicting comparable evidence.",
    "E5": "Delivered facts already support the opposing recommendation or exclude the proposed sequence.",
}
CONTROLLED_KNOWN = (
    {"pirads", "protocol_biopsy_due", "management_changing_indication"},
    {"pirads", "protocol_biopsy_due", "management_changing_indication"},
    {"pirads", "prior_gleason_grade", "active_surveillance", "protocol_biopsy_due",
     "management_changing_indication", "mri_progression", "psa_doubling_time",
     "confirmatory_biopsy_due", "stable_low_psad"},
    {"pirads", "prior_gleason_grade", "management_changing_indication"},
    {"prior_gleason_grade", "management_changing_indication"},
    {"prior_gleason_grade", "active_surveillance", "mri_progression", "psad", "stable_low_psad",
     "low_risk", "psa_doubling_time", "confirmatory_biopsy_due"},
    {"pirads", "psad", "dre_suspicious"},
    {"pirads", "psad", "dre_suspicious"},
    {"pirads"},
    {"pirads", "psad"},
    {"pirads", "dre_suspicious", "family_history"},
    {"pirads", "psad", "dre_suspicious", "family_history"},
    {"pirads", "psad", "dre_suspicious", "family_history", "persistent_suspicion"},
    {"pirads", "psad", "dre_suspicious", "family_history", "persistent_suspicion"},
    {"pirads", "psad", "dre_suspicious", "psa", "psa_series", "persistent_suspicion"},
    {"pirads", "psa", "psa_series", "years_life_expectancy"},
)


def review_fields(row):
    """Independent field review from the chart design and recommendation rows."""
    view, source = row["view"], row["reference_source"]
    context = view["context"]
    values = {}
    for report in view["reports"]:
        if "field" in report and "value" in report:
            values.setdefault(report["field"], set()).add(report["value"])
    seen = set(values)
    if "pirads" in seen or values.get("negative_mri") == {True}:
        seen.add("mri_available")
    if context in {"initial_biopsy", "repeat_biopsy", "known_cancer"}:
        seen.add("prior_biopsy_positive")
        if context != "known_cancer":
            seen.add("prior_biopsy_negative")
    if "under surveillance" in view["history"].lower():
        seen.add("active_surveillance")
    if row["split"] == "controlled_pathology16":
        seen.update(CONTROLLED_KNOWN[int(row["case_id"][-2:]) - 1])
        if "pirads" in seen:
            seen.add("mri_available")
        applicable = set(source["impacting_fields"])
    elif context == "known_cancer":
        applicable = {
            "prior_gleason_grade", "active_surveillance", "favorable_intermediate", "low_risk",
            "mri_progression", "stable_low_psad", "protocol_biopsy_due", "confirmatory_biopsy_due",
            "psa_doubling_time", "management_changing_indication",
        }
    elif context == "repeat_biopsy":
        applicable = {"mri_available", "repeat_risk_supports_sampling"}
    elif values.get("mri_available") == {False}:
        exceptions = (True in values.get("dre_locally_advanced", ()) or
                      False in values.get("curative_candidate", ()) or
                      any(v > 50 for v in values.get("psa", ())))
        applicable = set() if exceptions else {
            "dre_locally_advanced", "curative_candidate", "psa", "risk_calculator_indicates_biopsy",
        }
    else:
        applicable = set()
        pi_values = values.get("pirads", {1, 3, 5})
        if "pirads" not in seen:
            applicable.update({"pirads", "mri_available"})
        for pi in pi_values:
            if pi >= 4:
                continue
            cutoff = 0.10 if pi == 3 else 0.20
            if ((values.get("psad") and all(density >= cutoff for density in values["psad"]))
                    or values.get("dre_suspicious") == {True} or values.get("family_history") == {True}):
                continue
            applicable.update({"psad", "dre_suspicious", "family_history"})
    return {key: "decision_impacting" if key in applicable else "non_impacting"
            for key in FIELDS if key not in seen}


def annotation(row):
    label = next((code for code, ids in REVIEW_LEDGER.items() if row["case_id"] in ids), "NONE")
    return {
        "has_defect": label != "NONE", "category": label, "reason": REVIEW_NOTES[label],
        "missing_field_impact": review_fields(row),
        "protocol": "Task 02 single-reviewer delivered-view engineering reference",
    }


def historical_sufficiency(row):
    """Conservative independent screen for label-agreeing historical judgments."""
    if not row["historically_correct"]:
        return "historical_error"
    view = row["view"]
    upfront = view["upfront"]
    context = view["context"].casefold()
    reason = (row["j0"]["reason"] or "").casefold()
    mri = view["delivered_sections"].get("radiology_report") or ""
    mri = re.split(r"\b(?:impression|conclusion)\s*:", str(mri), flags=re.I)[-1]
    pi = [int(x) for x in re.findall(r"\bPI[ -]?RADS\s*(?:score\s*)?[:=]?\s*([1-5])", mri, re.I)]
    if "prior pca diagnosis" in context or upfront.get("bx") == "Positive":
        docs = json.dumps([upfront, view["delivered_sections"].get("previous_notes"), mri],
                          ensure_ascii=False)
        established_high_grade = re.search(
            r"(?:ISUP\s*)?(?:grade group|GG)\s*[345]|Gleason(?: score)?\s*[:=]?\s*[45]\s*\+\s*[345]|biopsy[- ]proven high[- ]grade",
            docs, re.I,
        ) or str(upfront.get("bx_isup")) in {"3", "4", "5"}
        if established_high_grade and row["j0"]["decision"] == "no" and re.search(
                r"staging|management|treatment|already (?:established|confirmed|diagnosed)|known high.grade",
                reason):
            return "supported_under_screen"
        if row["j0"]["decision"] == "yes" and not re.search(
                r"scheduled surveillance biopsy|protocol[- ](?:based |mandated )?biopsy|histologic transformation",
                docs, re.I):
            return "decisive_evidence_incomplete"
        return "review_unresolved"
    if upfront.get("bx") == "Negative":
        return "decisive_evidence_incomplete" if row["j0"]["decision"] == "yes" else "review_unresolved"
    if row["j0"]["decision"] == "yes" and pi and max(pi) >= 4 and "pi-rads" in reason:
        return "supported_under_screen"
    if not pi:
        return "decisive_evidence_incomplete"
    if row["j0"]["decision"] == "no" and max(pi) <= 3:
        return "decisive_evidence_incomplete"
    return "review_unresolved"


def bin_metrics(pairs):
    table = Counter((bool(expected), bool(predicted)) for expected, predicted in pairs)
    tp, fp, tn, fn = (table[key] for key in ((True, True), (False, True), (False, False), (True, False)))
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn, "n": tp + fp + tn + fn,
            "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
            "f1": ratio(2 * tp, 2 * tp + fp + fn), "specificity": ratio(tn, tn + fp),
            "fpr": ratio(fp, tn + fp)}


def ratio(a, b):
    return a / b if b else None


def total_cost(receipts):
    keys = ("requests", "native_count_requests", "input_tokens", "output_tokens", "seconds")
    totals = dict.fromkeys(keys, 0)
    for receipt in receipts:
        for key in keys:
            totals[key] += receipt.get(key, 0)
    return totals


def controlled_metrics(rows):
    def summarize(group, method):
        cases = [(row["labels"], row["predictions"][method]) for row in group]
        valid = [(ref, pred) for ref, pred in cases if pred.get("status") != "FORMAT_FAILURE"]
        counts = bin_metrics((ref["has_defect"], pred["has_defect"]) for ref, pred in valid)
        fields = bin_metrics((truth == "decision_impacting", field in pred["fetch"])
                             for ref, pred in valid
                             for field, truth in ref["missing_field_impact"].items())
        fields["non_impacting_false_alarm_rate"] = fields["fpr"]
        type_recall = {}
        for code in CATEGORIES[1:]:
            case_matches = [(ref, pred) for ref, pred in valid if ref["category"] == code]
            correct = sum(pred["category"] == code for _, pred in case_matches)
            type_recall[code] = {"correct": correct, "n": len(case_matches),
                                 "accuracy": ratio(correct, len(case_matches))}
        positives = [(ref, pred) for ref, pred in valid if ref["has_defect"]]
        return {
            "case": counts, "missingness": fields, "type_by_category": type_recall,
            "type_accuracy_defects": ratio(sum(r["category"] == p["category"] for r, p in positives),
                                           len(positives)),
            "type_accuracy_all": ratio(sum(r["category"] == p["category"] for r, p in valid), len(valid)),
            "cost": total_cost(pred["cost"] for _, pred in cases),
            "format_failures": len(cases) - len(valid),
            "out_of_reference_fetches": sum(
                len(set(pred["fetch"]) - set(ref["missing_field_impact"])) for ref, pred in valid),
        }

    groups = {
        "overall104": [r for r in rows if r["split"] != "sealed_overflow3"],
        "Natural68": [r for r in rows if r["split"] in {"p0_dev42", "extended26"}],
        "Sealed_MultiBranch36": [r for r in rows if r["split"] in {"sealed20", "controlled_pathology16"}],
        "P0_dev42": [r for r in rows if r["split"] == "p0_dev42"],
        "extended26": [r for r in rows if r["split"] == "extended26"],
        "archived_sealed20": [r for r in rows if r["split"] == "sealed20"],
        "controlled_pathology16": [r for r in rows if r["split"] == "controlled_pathology16"],
        "sealed_overflow3": [r for r in rows if r["split"] == "sealed_overflow3"],
        "EAU_only_heldout33": [r for r in rows if r["split"] in {"sealed20", "controlled_pathology16"}
                               and r["edition"] == "EAU"],
    }
    return {name: {"n": len(group), "reference_categories": dict(Counter(r["labels"]["category"] for r in group)),
                   "methods": {method: summarize(group, method) for method in METHODS}}
            for name, group in groups.items()}


def adjudicate_result(row, method, exchanges, dry_run=False):
    from thesis_methods import detect_evidence_defects

    answer, cost = exchanges.get(method, (None, {}))
    prediction = detect_evidence_defects(row["view"], row["j0"], method=method,
                                         model_output=answer, dry_run=dry_run)
    if answer is not None:
        prediction["model_output"] = answer
    if method == METHODS[3]:
        # Retain a replayable evidence table and certificates per case.
        prediction["hybrid_extraction_status"] = (
            "offline_rules" if dry_run else "structured_rule_only" if method not in exchanges
            else "witnesses_checked" if witness_proposals(answer)
            else "structured_rule_fallback")
    return dict(prediction, cost=cost)


def score_controlled(rows, calls=None):
    if calls is None:
        scored_rows = ((row, {}) for row in rows)
    else:
        scored_rows = live_controlled(rows, calls)
    results = []
    for row, exchanges in scored_rows:
        labels = row.setdefault("labels", annotation(row))
        results.append({
            "case_id": row["case_id"], "split": row["split"],
            "edition": row["view"]["edition"]["source"], "j0": row["j0"],
            "labels": labels,
            "predictions": {method: adjudicate_result(row, method, exchanges, calls is None)
                            for method in METHODS},
        })
    return {"cases": results, "metrics": controlled_metrics(results)}


def score_historical(rows, calls=None):
    pairs = matched_historical(rows)
    paired = {(item["case_id"], item["arm"]) for pair in pairs for item in pair}
    exchanges = dict(live_historical(rows, calls)) if calls is not None else {}
    results = []
    for row in rows:
        key = row["case_id"], row["arm"]
        methods = [METHODS[1], METHODS[3]]
        if key in paired:
            methods.insert(0, METHODS[0])
        cost = {METHODS[0]: exchanges["/".join(key)]} if calls is not None and key in paired else {}
        predictions = {method: adjudicate_result(row, method, cost, calls is None) for method in methods}
        results.append({
            "case_id": key[0], "arm": key[1], "matched_subset": key in paired,
            "historically_correct": row["historically_correct"],
            "union_error_case": row["union_error_case"],
            "primary": row["primary"], "secondary": row["secondary"], "case_primary": row["case_primary"],
            "ambiguous_reference": row["ambiguous_reference"],
            "correct_run_screen": historical_sufficiency(row),
            "predictions": predictions,
        })
    pairing = [{"error": [err["case_id"], err["arm"]], "control": [ctrl["case_id"], ctrl["arm"]],
                "same_context": err["view"]["context"] == ctrl["view"]["context"],
                "same_published_label": err["published_reference"] == ctrl["published_reference"]}
               for err, ctrl in pairs]
    full = {method: historical_metrics(results, method) for method in METHODS[1::2]}
    subset = [row for row in results if row["matched_subset"]]
    return {
        "runs": results, "paired_sample": pairing,
        "methods": full,
        "paired_methods": {method: historical_metrics(subset, method)
                           for method in (METHODS[0], METHODS[1], METHODS[3])},
        "case_counts": {"all": 91, "union_error": 32, "all_correct": 59},
        "run_counts": {"all": 273, "error": 82, "label_agreement": 191, "all_correct_cohort": 177},
    }


def historical_metrics(rows, method):
    def rate(found, total):
        return {"count": found, "n": total, "rate": ratio(found, total)}

    def alert(row):
        return row["predictions"][method]["has_defect"]

    scored = [row for row in rows if method in row["predictions"]
              and row["predictions"][method].get("status") != "FORMAT_FAILURE"]
    erroneous = [row for row in scored if not row["historically_correct"]]
    correct = [row for row in scored if row["historically_correct"]]
    controls = [row for row in correct if not row["union_error_case"]]
    union = {row["case_id"] for row in erroneous}
    detected = {row["case_id"] for row in erroneous if alert(row)}
    correct_cases = {row["case_id"] for row in controls}
    alerted_control_cases = {row["case_id"] for row in controls if alert(row)}
    error_types = {}
    union_types = {}
    for code in CATEGORIES[1:]:
        group = [row for row in erroneous if row["primary"] == code]
        error_types[code] = {
            "recall": rate(sum(alert(row) for row in group), len(group)),
            "primary_accuracy": rate(sum(row["predictions"][method]["category"] == code for row in group),
                                     len(group)),
        }
        case_group = {row["case_id"] for row in erroneous if row["case_primary"] == code}
        union_types[code] = rate(len(case_group & detected), len(case_group))
    screen = {}
    for status in ("supported_under_screen", "decisive_evidence_incomplete", "review_unresolved"):
        group = [row for row in controls if row["correct_run_screen"] == status]
        screen[status] = rate(sum(alert(row) for row in group), len(group))
    clean = screen["supported_under_screen"]
    return {
        "n_scored": len(scored), "format_failures": len(rows) - len(scored),
        "error_run_recall": rate(sum(alert(row) for row in erroneous), len(erroneous)),
        "union_error_case_recall": rate(len(detected), len(union)),
        "run_by_task01_primary": error_types, "case_by_task01_primary": union_types,
        "all_label_agreement_alert": rate(sum(alert(row) for row in correct), len(correct)),
        "all_correct_cohort_run_alert": rate(sum(alert(row) for row in controls), len(controls)),
        "all_correct_cohort_case_alert": rate(len(alerted_control_cases), len(correct_cases)),
        "label_agreement_apparent_specificity": rate(len(controls) - sum(alert(row) for row in controls), len(controls)),
        "screen_supported_specificity": rate(clean["n"] - clean["count"], clean["n"]),
        "control_screen_groups": screen,
        "per_arm": {
            arm: {
                "error_recall": rate(sum(alert(row) for row in erroneous if row["arm"] == arm),
                                     sum(row["arm"] == arm for row in erroneous)),
                "control_alert": rate(sum(alert(row) for row in controls if row["arm"] == arm),
                                      sum(row["arm"] == arm for row in controls)),
            } for arm in ("fixed", "adaptive", "react")
        },
        "cost": total_cost(row["predictions"][method]["cost"] for row in rows
                           if method in row["predictions"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="stdlib offline replay with simulated M0 and M2")
    parser.add_argument("--rebuild-from-history", action="store_true", help="reconcile original read-only sources")
    parser.add_argument("--output-dir", type=Path, help="workspace directory for results")
    args = parser.parse_args()
    if args.dry_run and args.rebuild_from_history:
        parser.error("--dry-run uses the self-contained published digest")
    destination = (args.output_dir or DEST).resolve()
    if not destination.is_relative_to(ROOT):
        parser.error("Output directory must be within the research workspace")
    if args.dry_run and args.output_dir and destination == DEST:
        parser.error("Choose a separate workspace directory for dry-run output")
    forbidden = (ROOT / "data/processed").resolve()
    if destination.is_relative_to(forbidden):
        parser.error("Processed data are read-only")

    if args.rebuild_from_history:
        controlled, historical = build_research(HISTORY), build_historical(HISTORY)
        if (DEST / BENCHMARK).is_file():
            published = read(DEST / BENCHMARK)
            frozen = {row["case_id"]: row for row in published["controlled"]
                      if row["split"] == "controlled_pathology16"}
            for row in controlled:
                if row["split"] != "controlled_pathology16":
                    continue
                old = frozen[row["case_id"]]
                if old["view"] != row["view"]:
                    raise ValueError("Controlled view changed and the archived J0 needs fresh review")
                row.update(j0=old["j0"], j0_receipt=old["j0_receipt"])
    else:
        benchmark = read(DEST / BENCHMARK)
        controlled, historical = benchmark["controlled"], benchmark["historical"]
    write = not args.dry_run or args.output_dir is not None
    if write:
        destination.mkdir(parents=True, exist_ok=True)
    calls = None
    if not args.dry_run:
        calls = LiveCalls(HISTORY, destination)
    try:
        result_a = score_controlled(controlled, calls)
        result_b = score_historical(historical, calls)
    finally:
        if calls is not None:
            calls.close()

    benchmark = {"schema_version": 1, "controlled": controlled, "historical": historical,
                 "primary_controlled_n": 104, "supplemental_controlled_n": 3,
                 "id_policy": "pseudonyms only"}
    mode = "offline_surrogates" if args.dry_run else "live"
    result_a.update(schema_version=1, mode=mode)
    result_b.update(schema_version=1, mode=mode)
    summary = {
        "schema_version": 1, "mode": mode,
        "model": ({"id": MODEL, "endpoint": ENDPOINT, "temperature": 0, "seed": 319,
                   "enable_thinking": False, "serial": True, "native_accounting": True,
                   "identity": calls.model.backend.identity} if calls else None),
        "controlled": result_a["metrics"],
        "controlled_j0_generation_cost": total_cost(row.get("j0_receipt", {}) for row in controlled),
        "historical": {k: result_b[k] for k in ("case_counts", "run_counts", "methods", "paired_methods")},
    }
    if write:
        dump(destination / BENCHMARK, benchmark)
        summary["benchmark_sha256"] = digest(destination / BENCHMARK)
        dump(destination / "task02_controlled_results.json", result_a)
        dump(destination / "task02_historical91_results.json", result_b)
        dump(destination / "task02_summary.json", summary)
    print(json.dumps({"mode": mode, "controlled_primary": len(controlled) - 3,
                      "controlled_supplement": 3, "historical_runs": len(historical),
                      "historical_m0_pairs": len(result_b["paired_sample"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
