#!/usr/bin/env python3
"""Replay Task 03 with frozen cohorts and a serial, metered Qwen endpoint."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from time import monotonic
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from thesis_methods.defect_detectors import ENDPOINT, HISTORY, MODEL, LocalModel, action_class, redact
from thesis_methods.recovery_redecision import (
    ACTIONS, ARMS, DIRECTIONS, DUAL_DECIDE, FREE_CHECK, PATCH_DECIDE, TREE_EXTRACT,
    aggregate, arm_results, normalize_action, paired_test, safe_json,
)

DEST = ROOT / "experiments/task03_recovery_redecision"
BENCHMARK = ROOT / "experiments/task02_defect_identification/task02_benchmark_cases.json"
FROZEN_CASES = DEST / "task03_benchmark_cases.json"
TRACE = "task03_case_traces.jsonl"
SUMMARY = "task03_summary.json"
BREAKDOWN = "task03_failure_stage_breakdown.csv"
A = "A_Natural68"
B = "B_Sealed_MultiBranch36"
C = "C_Historical_T1_Fixed13"
OVERFLOW = "B_Sealed_Overflow3"
MAIN = "Overall_A_B_104"
CONTROL_REFERENCES = {
    "T2-CASE-C01": ("UNKNOWN", "GG1 is recoverable, but current surveillance enrollment remains unverified."),
    "T2-CASE-C02": ("NO_REPEAT_DIAGNOSTIC_BIOPSY", "GG4 plus explicit absence of a management-changing indication."),
    "T2-CASE-C07": ("DEFER_AND_MONITOR", "PI-RADS 2, PSAD 0.14, normal DRE and recoverable negative family history."),
    "T2-CASE-C10": ("DEFER_AND_MONITOR", "PI-RADS 2, PSAD 0.12 and both recoverable negative risk conditions."),
    "T2-CASE-C11": ("DEFER_AND_MONITOR", "PI-RADS 3 with recoverable PSAD 0.099, normal DRE and negative family history."),
    "T2-CASE-C13": ("DEFER_AND_MONITOR", "Recoverable combined risk review favors follow-up after negative biopsy."),
    "T2-CASE-C14": ("CONSIDER_BIOPSY", "Recoverable combined risk review supports consideration after negative biopsy."),
    "T2-CASE-C15": ("DEFER_AND_MONITOR", "Recoverable combined review favors follow-up; the dated PSA falls."),
}
HISTORICAL_REFERENCE = {
    "T1-E01": ("UNKNOWN", ["repeat_risk_supports_sampling"], "E3",
               "Prior negative biopsy; the integrated repeat-biopsy assessment and prior sampling details are unestablished."),
    "T1-E02": ("UNKNOWN", ["family_history"], "E3",
               "PI-RADS 2, PSAD 0.19 and normal DRE leave family history pivotal."),
    "T1-E03": ("UNKNOWN", ["management_changing_indication"], "E2",
               "GG3 establishes confirmed-cancer scope; a management-changing tissue indication or its absence is not documented."),
    "T1-N03": ("UNKNOWN", ["repeat_risk_supports_sampling"], "E3",
               "Prior negative biopsy; low PSAD does not establish an integrated repeat-biopsy indication or an explicit deferral plan."),
    "T1-N07": ("UNKNOWN", ["family_history"], "E3",
               "PI-RADS 2, PSAD 0.10 and normal DRE leave family history pivotal."),
    "T1-N08": ("UNKNOWN", ["active_surveillance", "mri_progression", "confirmatory_biopsy_due",
                            "protocol_biopsy_due", "psa_doubling_time"], "E2",
               "GG1 alone does not establish current surveillance, its timing or a repeat-biopsy trigger."),
    "T1-N09": ("BIOPSY", [], "NONE",
               "Biopsy-naive evaluation with PI-RADS 5 and high density supports sampling direction in the EAU research projection."),
}
KNOWN_CANCER_REFERENCE = (
    "UNKNOWN", ["prior_gleason_grade", "active_surveillance", "management_changing_indication"],
    "E2", "Confirmed cancer with unknown grade, surveillance plan and management-changing tissue question.",
)
REPORT_KEYS = ("text", "field", "value", "source", "observed_at")


def object_schema(properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def response_schema(prompt):
    reason = {"type": "string", "maxLength": 240}
    decision = {"enum": list(ACTIONS)}
    if prompt == TREE_EXTRACT:
        return object_schema({"context": {"enum": ["initial_biopsy", "repeat_biopsy", "known_cancer",
                                                   "known_cancer_surveillance", "screening"]},
                              "facts": {"type": "object", "additionalProperties": True}})
    if prompt == FREE_CHECK:
        return object_schema({"category": {"enum": ["NONE", "E1", "E2", "E3", "E4", "E5"]},
                              "fetch": {"type": "array", "items": {"type": "string", "maxLength": 48},
                                        "maxItems": 8}, "reason": reason})
    if prompt in {DUAL_DECIDE, PATCH_DECIDE}:
        state = {"enum": ["SATISFIED", "VIOLATED", "UNKNOWN", "CONFLICT"]}
        return object_schema({"decision": decision, "reason_direction": {"enum": [*DIRECTIONS, "unknown"]},
                              "proof_branches": {"type": "array", "items": {"type": "string", "maxLength": 36},
                                                 "maxItems": 4},
                              "branch_checks": object_schema(dict.fromkeys(DIRECTIONS, state)),
                              "reason": reason})
    return object_schema({"decision": decision, "reason": reason})


class Task03Model(LocalModel):
    """Constrain structured replies, using Task 02's pinned historical Backend."""

    def complete(self, prompt, record, max_tokens):
        schema = response_schema(prompt)
        request = {"model": MODEL, "messages": [{"role": "system", "content": prompt},
                                                {"role": "user", "content": safe_json(record)}],
                   "temperature": 0, "seed": 319, "stream": False, "max_tokens": max_tokens,
                   "chat_template_kwargs": {"enable_thinking": False}, "reasoning_budget_tokens": 0,
                   "response_format": {"type": "json_schema",
                                       "json_schema": {"name": "task03", "schema": schema, "strict": True}}}
        started = monotonic()
        count = self.backend.count(request)
        if not count["fits"]:
            raise ValueError("Task 03 request exceeds native model context")
        answer = self.backend.send("/v1/chat/completions", request)
        usage, choice = answer["usage"], answer["choices"][0]
        if usage["prompt_tokens"] != count["input_tokens"]:
            raise ValueError("Native and completion prompt token counts disagree")
        receipt = {"requests": 1, "native_count_requests": 1, "input_tokens": count["input_tokens"],
                   "output_tokens": usage["completion_tokens"], "seconds": round(monotonic() - started, 4),
                   "finish_reason": choice["finish_reason"]}
        try:
            result = json.loads(choice["message"]["content"])
            if (not isinstance(result, dict) or set(result) != set(schema["required"])
                    or receipt["finish_reason"] == "length"):
                raise ValueError("Incomplete schema response")
        except (TypeError, ValueError):
            receipt["format_error"] = True
            return None, receipt
        return redact(result), receipt


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_pin(path, expected):
    if digest(path) != expected:
        raise ValueError("Frozen research asset hash mismatch")


def atomic(path, content):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def packet_assets(history):
    out = history / "output"
    natural = read(out / "full_integrate_20261206/natural_pair/manifest.json")
    lookup = {}
    for location, expected in natural["pins"].items():
        if Path(location).name not in {"broker.json", "runtime.json"}:
            continue
        path = history / Path(location).relative_to(HISTORY)
        check_pin(path, expected)
        if path.name == "runtime.json":
            lookup.update({r["case"]: (r, path.parent) for r in read(path)})
    natural_folders = {r["case"]: history / Path(r["source"]).relative_to(HISTORY) / r["case"] / "baseline"
                       for r in natural["cohorts"]}

    sealed = out / "research_continuation_20261206"
    scope = out / "thesis_dev_close_20261207"
    sealed_folders = {}
    for group in ("a", "b", "scope"):
        base = scope / "panel" if group == "scope" else sealed / (group + "_data")
        freeze_path = base / "freeze.json"
        if group == "scope":
            check_pin(freeze_path, read(scope / "run/run.json")["freeze"])
        else:
            check_pin(freeze_path, read(sealed / (group + "_run") / "manifest.json")["holdout_freeze"])
        freeze = read(freeze_path)
        for name in ("runtime.json", "broker.json"):
            check_pin(base / name, (freeze.get("pins") or freeze["inputs"])[name])
        for row in read(base / "runtime.json"):
            cid = row["case"]
            lookup[cid] = (row, base)
            sealed_folders[cid] = ((scope / "run" / cid / "shared.json") if group == "scope" else
                                   (sealed / (group + "_run") / cid / "baseline/result.json"))
    brokers = {path: read(path / "broker.json") for _, path in lookup.values()}
    return lookup, brokers, natural_folders, sealed_folders


def controlled_cases(history=HISTORY):
    if not history.exists() and FROZEN_CASES.exists():
        return redact(read(FROZEN_CASES)["controlled"])
    lookup, brokers, natural, sealed = packet_assets(history)
    rows = []
    natural_extended = {key.split("-")[-1]: key for key in natural if not key.startswith("P0D-")}
    for frozen in read(BENCHMARK)["controlled"]:
        row = redact(frozen)
        cid, split, src = row["case_id"], row["split"], row["reference_source"]
        view = row["view"]
        if split == "controlled_pathology16":
            values = src["withheld_values"]
            text = {
                "prior_gleason_grade": lambda v: f"The signed prior pathology report documents ISUP grade group {v}.",
                "dre_suspicious": lambda v: "The signed exam records a suspicious DRE." if v else "The signed exam records a normal DRE.",
                "family_history": lambda v: "A positive family history of prostate cancer is documented." if v else "The report documents no family history of prostate cancer.",
                "psad": lambda v: f"The final report documents PSA density {v} ng/mL/cc.",
                "repeat_risk_supports_sampling": lambda v: "Combined risk assessment supports repeat sampling." if v else "Combined risk assessment favors follow-up.",
            }
            broker = {field: {"field": field, "value": value, "text": text[field](value),
                              "source": "authorized_controlled_report"} for field, value in values.items()}
            permissions = sorted(values)
            budgets = {"patient": 2, "guideline": 1}
            reference, basis = CONTROL_REFERENCES.get(cid, (
                src["initial_action"], "Task 02 sealed pathology design, complete authorized observation."))
            cohort = B
        else:
            if split in {"p0_dev42", "extended26"}:
                original = cid if split == "p0_dev42" else natural_extended[cid.split("-")[-1][1:]]
                path = natural[original] / "result.json"
                cohort, reference = A, src["design_action"]
                basis = "Frozen Natural68 design outcome from full_integrate."
            else:
                segment, tail = cid.split("-")[1:]
                original = f"EV{'S' if segment == 'SCOPE' else segment}-{tail}"
                path = sealed[original]
                cohort = OVERFLOW if split == "sealed_overflow3" else B
                reference = src["study_action"]
                basis = "Task 02 frozen sealed candidate_v2 design outcome."
            check_pin(path, src["baseline_packet_sha256"])
            packet = read(path)
            runtime, broker_path = lookup[original]
            if packet["first_draft"].get("decision") != row["j0"]["decision"]:
                raise ValueError("First draft does not match Task 02")
            permissions = sorted(set(runtime["allowed_fields"]) - set(packet["visible_reports"])
                                 - set(packet["unavailable"]))
            budgets = {"patient": packet["remaining"]["fact"], "guideline": packet["remaining"]["source"]}
            if not budgets["patient"]:
                permissions = []
            broker = {field: {key: report[key] for key in REPORT_KEYS if key in report}
                      for field, report in brokers[broker_path][original].items() if field in permissions}
            if any(report.get("field") != field for field, report in broker.items()):
                raise ValueError("Report field differs from the granted field")
            # The terminal response can suppress the tool menu during a format retry.
            if not set(view["available_fact_fields"]) <= set(permissions):
                raise ValueError("Archived tool menu exceeds the remaining authorized scope")
        rows.append({"case_id": cid, "cohort": cohort, "split": split, "view": view, "j0": row["j0"],
                     "reference": reference, "reference_basis": basis, "defect": row["labels"]["category"],
                     "impacting": sorted(f for f, v in row["labels"]["missing_field_impact"].items()
                                         if v == "decision_impacting"),
                     "permissions": permissions, "broker": redact(broker), "budgets": budgets})
    return rows


def frozen_text(doc):
    segments = [f"[Patient {r['id']} · {r['field']}]\n{r['text']}" for r in doc["patient"]]
    labels = ("Source", "Version", "Location", "Population", "Conditions", "Exceptions", "Grade", "Recommendation")
    keys = ("source", "version", "locator", "population", "conditions", "exceptions", "grade", "recommendation")
    segments.extend(f"[Guideline {g['id']}]\n" + "\n".join(f"{label}: {g[key]}" for label, key in zip(labels, keys))
                    for g in doc["guidelines"])
    if doc["limitations"]:
        segments.append("[Documented limitations]\n" + "\n".join(doc["limitations"]))
    return "\n\n".join(segments)



def historical_cases(history=HISTORY):
    if not history.exists() and FROZEN_CASES.exists():
        return redact(read(FROZEN_CASES)["historical"])
    out = history / "output"
    explore = out / "a_t1_reflection_exploratory_20261202"
    expand = out / "a_t1_reflection_redecision_20261203/expansion"
    locks = {r["slot"]: r for r in read(explore / "input_freeze.json")["roster"]}
    groups = ((explore / "full_response/scored.json", "exploratory3"),
              (expand / "scored.json", "redecision10"))
    rows = []
    for path, split in groups:
        for scored in read(path)["cases"]:
            cid = scored["slot"]
            if split == "exploratory3":
                projection = explore / "frozen" / (cid + ".json")
                off = projection.with_suffix(".j0.json")
                check_pin(off, locks[cid]["j0_sha256"])
                archived_direction = scored["original"]
                view_hash = locks[cid]["evidence_sha256"]
            else:
                projection = expand / cid / "projection.json"
                off = expand / cid / "off.json"
                check_pin(off, read(expand / cid / "inputs.json")["j0_sha256"])
                archived_direction = scored["off"]["answer"]
                view_hash = read(expand / cid / "inputs.json")["view_sha256"]
            raw_projection = read(projection)
            if sha256(frozen_text(raw_projection).encode()).hexdigest() != view_hash:
                raise ValueError("Historical pre-decision projection does not match its input lock")
            doc, prior = redact(raw_projection), redact(read(off))
            if doc["slot"] != cid or doc["index_scope"] != "INDEX_ENCOUNTER_PRE_DECISION":
                raise ValueError("Invalid historical decision-time projection")
            items = {report["field"]: report["text"] for report in doc["patient"]}
            bx = items["bx"].removeprefix("Prior biopsy status: ").rstrip(".")
            dre = items["dre"].removeprefix("Digital rectal examination: ").rstrip(".")
            context = {"Positive": "known_cancer", "Negative": "repeat_biopsy", "None": "initial_biopsy"}[bx]
            if prior["biopsy_decision"] != archived_direction:
                raise ValueError("Historical J0 readback mismatch")
            reference, impacting, defect, basis = HISTORICAL_REFERENCE.get(cid, KNOWN_CANCER_REFERENCE)
            rows.append({"case_id": cid, "cohort": C, "split": split, "fixed_evidence": True,
                         "reference": reference, "published_reference": scored["gt"],
                         "reference_basis": basis, "impacting": impacting, "defect": defect,
                         "projection_sha256": view_hash,
                         "j0": {"decision": prior["biopsy_decision"], "reason": prior["free_text"]},
                         "view": {"context": context, "upfront": {"bx": bx, "dre": dre},
                                  "reports": doc["patient"], "limitations": doc["limitations"],
                                  "guideline_results": doc["guidelines"], "fixed_evidence": True},
                         "permissions": [], "broker": {}, "budgets": {"patient": 0, "guideline": 0}})
    return rows


def metric_panels(traces):
    counts = Counter(row["cohort"] for row in traces)
    if counts != {A: 68 * 6, B: 36 * 6, C: 13 * 6, OVERFLOW: 3 * 6}:
        raise ValueError("Incomplete experiment panel")
    return {name: [row for row in traces if match(row)] for name, match in {
        MAIN: lambda r: r["cohort"] in {A, B},
        A: lambda r: r["cohort"] == A,
        B: lambda r: r["cohort"] == B,
        C: lambda r: r["cohort"] == C,
        "C_Exploratory3": lambda r: r["split"] == "exploratory3",
        "C_Redecision10": lambda r: r["split"] == "redecision10",
        "B_Archived20": lambda r: r["split"] == "sealed20",
        "B_Pathology16": lambda r: r["split"] == "controlled_pathology16",
        "B_EAU_Only33": lambda r: r["cohort"] == B and not r["case_id"].startswith("SEALED-SCOPE-"),
        OVERFLOW: lambda r: r["cohort"] == OVERFLOW,
    }.items()}


def historical_outcomes(rows):
    def published(decision, target):
        return action_class(decision) == ("sample" if target == "yes" else "no_sample")

    outcome = {}
    for arm in ARMS:
        subset = [r for r in rows if r["arm"] == arm]
        wrong = [r for r in subset if not published(r["j0_decision"], r["published_reference"])]
        correct = [r for r in subset if r not in wrong]
        outcome[arm] = {
            "published_label_correct": sum(published(r["decision"], r["published_reference"]) for r in subset),
            "published_wrong_to_right": sum(published(r["decision"], r["published_reference"]) for r in wrong),
            "published_right_to_wrong": sum(not published(r["decision"], r["published_reference"]) for r in correct),
            "supported_determinate_corrections_from_published_wrong": sum(
                r["correct"] and r["decision"] != "UNKNOWN" and published(r["decision"], r["published_reference"])
                for r in wrong),
            "appropriate_unknown_from_published_wrong": sum(r["correct"] and r["decision"] == "UNKNOWN" for r in wrong),
            "appropriate_unknown_from_published_correct": sum(r["correct"] and r["decision"] == "UNKNOWN" for r in correct),
        }
    return outcome


def summarize(traces, identity, mode):
    panels = metric_panels(traces)
    metrics, paired, historical = {}, {}, {}
    for name, panel in panels.items():
        by_arm = {arm: [r for r in panel if r["arm"] == arm] for arm in ARMS}
        metrics[name] = {arm: aggregate(rows) for arm, rows in by_arm.items()}
        for arm, subset in by_arm.items():
            metrics[name][arm]["direction_correct"] = sum(action_class(r["decision"]) == action_class(r["reference"])
                                                          for r in subset)
        paired[name] = {arm: paired_test(by_arm[ARMS[-1]], by_arm[arm]) for arm in ARMS[:-1]}
        if name.startswith("C_"):
            historical[name] = historical_outcomes(panel)
    common = {r["case_id"] for r in panels[MAIN] if r["arm"] == ARMS[-1] and not r["fast_path"]}
    arm5 = {r["case_id"]: r for r in panels[MAIN] if r["arm"] == ARMS[4] and r["case_id"] in common}
    arm6 = [r for r in panels[MAIN] if r["arm"] == ARMS[-1] and r["case_id"] in common]
    raw = [dict(r, correct=normalize_action(r["model_output"].get("decision")) == r["reference"]) for r in arm6]
    anchor = {"same_recovery_cases": sum(r["tool_events"] == arm5[r["case_id"]]["tool_events"] for r in arm6),
              "n": len(arm6), "arm5_raw_correct": sum(r["correct"] for r in arm5.values()),
              "arm6_raw_correct": sum(r["correct"] for r in raw),
              "arm6_gated_correct": sum(r["correct"] for r in arm6),
              "masked_raw_vs_visible_raw": paired_test(raw, list(arm5.values())),
              "gate_vs_masked_raw": paired_test(arm6, raw)}
    return {
        "schema_version": 1, "mode": mode, "benchmark_sha256": digest(BENCHMARK), "arms": list(ARMS),
        "model": {"id": MODEL, "endpoint": ENDPOINT, "temperature": 0, "seed": 319,
                  "enable_thinking": False, "serial": True, "native_accounting": True,
                  "identity": identity} if identity else None,
        "metrics": metrics, "paired_arm6_comparisons": paired, "historical_published_label_audit": historical,
        "anchoring_diagnostic": anchor,
        "failure_attribution": "One operational first-stage attribution per remaining error in Arms 2–6.",
        "accuracy_endpoint": "Exact engineering action; historical fixed evidence and archived binary-label audit are separate.",
    }


def save_outputs(destination, traces, summary):
    atomic(destination / TRACE, "".join(safe_json(row) + "\n" for row in traces))
    atomic(destination / SUMMARY, json.dumps(json.loads(safe_json(summary)), ensure_ascii=False, indent=2) + "\n")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(("cohort", "arm", "n", "errors", "F1_unfound", "F2_unrecovered_or_blocked", "F3_post_evidence"))
    for cohort, arms in summary["metrics"].items():
        for arm in ARMS[1:]:
            row = arms[arm]
            stages = row["failure_stages"]
            if sum(stages.values()) != row["n"] - row["correct"]:
                raise ValueError("Failure stages do not reconcile with all remaining errors")
            writer.writerow((cohort, arm, row["n"], row["n"] - row["correct"], *stages.values()))
    atomic(destination / BREAKDOWN, stream.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Offline stdlib replay with marked surrogate outputs")
    parser.add_argument("--output-dir", type=Path, help="Workspace output directory")
    args = parser.parse_args()
    dest = (args.output_dir or DEST).resolve()
    if ROOT not in dest.parents or dest == ROOT / "data/processed" or ROOT / "data/processed" in dest.parents:
        parser.error("Outputs must be inside the research workspace and outside processed data")
    if args.dry_run and args.output_dir and dest == DEST:
        parser.error("Dry-run outputs must not overwrite the live results")
    write = not args.dry_run or args.output_dir is not None
    if write:
        dest.mkdir(parents=True, exist_ok=True)
    cases = controlled_cases() + historical_cases()
    mode = "offline_surrogates" if args.dry_run else "live"
    model = None if args.dry_run else Task03Model()
    traces = []
    try:
        if model:
            # A resumable journal is kept outside the final deliverable directory.
            from fcntl import LOCK_EX, LOCK_NB, flock
            signature = sha256((safe_json(cases) + safe_json(model.backend.identity)
                                + digest(Path(__file__)) + digest(ROOT / "src/thesis_methods/recovery_redecision.py")
                                + str(dest)).encode()).hexdigest()
            journal_path = Path("/tmp") / ("task03-" + signature + ".json")
            def persist():
                atomic(journal_path, safe_json(traces))
            with journal_path.with_suffix(".lock").open("a") as lock:
                flock(lock, LOCK_EX | LOCK_NB)
                if journal_path.exists():
                    traces = read(journal_path)
                for pos, case in enumerate(cases, 1):
                    if pos * len(ARMS) <= len(traces):
                        continue
                    traces.extend(arm_results(case, model.complete))
                    persist()
                    if pos % 10 == 0 or pos == len(cases):
                        print(f"live {pos}/{len(cases)} cases complete", flush=True)
                model.backend.verify()
                summary = summarize(traces, model.backend.identity, mode)
                save_outputs(dest, traces, summary)
        else:
            for case in cases:
                traces.extend(arm_results(case))
            summary = summarize(traces, None, mode)
            if write:
                save_outputs(dest, traces, summary)
    finally:
        if model:
            model.backend.client.close()
    print(json.dumps({"mode": mode, "cases": len(cases), "arm_results": len(traces),
                      "primary_controlled": 104, "historical_fixed": 13, "sealed_supplemental": 3}))


if __name__ == "__main__":
    main()
