"""Authorized evidence recovery and paired decision auditing for Task 03."""

from collections import Counter
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from math import comb
import random
import re
from time import monotonic

from . import guideline_engine as engine
from .defect_detectors import (
    METHODS, MRN, RAW_ID, action_class, detect_evidence_defects, redact,
)

ARMS = (
    "Initial_Baseline_J0",
    "CPGPrompt_Direct_Rule_Execution",
    "Free_Reflection_With_Recovery",
    "Naive_Completeness_Feedback_J0_Visible",
    "Counterfactual_Impact_Recovery_J0_Visible",
    "Proposed_Impact_Recovery_DeAnchored_DualBranch",
)
ACTIONS = (engine.BIOPSY, engine.CONSIDER, engine.DEFER, engine.NO_REPEAT,
           engine.STOP_ACTION, engine.MRI_FIRST, "UNKNOWN")
FIELDS = tuple(engine.DOMAINS) + ("psa_series",)
DIRECTIONS = ("sample", "no_sample", "workup")
COST_FIELDS = ("requests", "native_count_requests", "input_tokens", "output_tokens")
REASON_DIRECTIONS = {
    "sample": (r"\b(?:recommend|proceed with|should (?:have|undergo)|consider)\s+"
               r"(?:(?:a|the|repeat|targeted|systematic|prostate)\s+)*biopsy\b"
               r"|\bbiopsy\s+(?:is|would be)\s+(?:recommended|indicated|required|needed|warranted)\b"),
    "no_sample": (r"\b(?:defer|omit|avoid|forgo|do not (?:recommend|perform)|no (?:further|repeat|diagnostic))\s+"
                  r"(?:(?:a|the|repeat|targeted|systematic|prostate|diagnostic)\s+)*biopsy\b"
                  r"|\bbiopsy\s+(?:(?:can|should) be (?:deferred|omitted|avoided)|"
                  r"is not (?:recommended|indicated|required|needed|warranted))\b"),
    "workup": r"\b(?:obtain|perform|order)\s+(?:an?\s+)?MRI\s+(?:first|before)\b",
    "unknown": r"\b(?:cannot decide|cannot determine (?:whether|the action)|insufficient evidence to decide)\b",
}

EAU_UNITS = {
    engine.INITIAL: ("5.5.7", "Diagnostic MRI", "PI-RADS 4–5 supports targeted and perilesional sampling. For PI-RADS 1–2 use PSAD <0.20, and for PI-RADS 3 use PSAD <0.10, with normal DRE and negative family history for either omission pathway. Otherwise consider sampling. When MRI cannot be obtained, use a risk calculator and evaluate limited-biopsy exceptions."),
    engine.REPEAT: ("5.7.1", "Prior negative biopsy", "If suspicion persists and MRI has not been performed, obtain MRI. With MRI available, re-evaluate combined risk and the prior sampling before considering repeat biopsy or follow-up."),
    engine.SURVEILLANCE: ("6.2.1.3", "Active surveillance", "Evaluate scheduled, confirmatory and trigger-based repeat biopsy. A short PSA doubling time or MRI progression prompts reassessment and repeat biopsy. Stable MRI and persistently low PSA density can support omission in selected low-risk disease."),
    engine.MANAGEMENT: ("6.3", "Confirmed cancer management (encounter projection)", "Assess staging and management first. A new tissue sample has a separate indication when it would materially answer a current management question. The current-encounter rule is the Task 01/02 projection."),
    engine.STOP: ("5.1.4", "Individual early detection", "Evaluate fitness and life expectancy for benefit; limited life expectancy can support stopping early diagnosis."),
}
TREE_EXTRACT = """Extract case facts for the fixed EAU 2025 research decision tree.
Use only patient evidence. Return JSON with facts (vocabulary keys and observed numbers
or booleans), and context (initial_biopsy, repeat_biopsy, known_cancer,
known_cancer_surveillance, or screening). Keep competing contemporaneous values in
an array, preserving uncertainty. Use the newest comparable measurement for a
dated observation. Missing facts are omitted. No decision or explanation."""
FREE_CHECK = """Check whether the prior judgment omitted guideline conditions or patient
reports. You may request available patient reports and a guideline unit if the applicable
scope needs review. Return JSON category (NONE, E1 missing, E2 population mismatch, E3
condition misuse, E4 conflicting or temporal evidence, E5 ignored observed evidence),
fetch (list of requested field names) and reason (one short sentence)."""
FREE_DECIDE = """Review the prior judgment and available evidence. Revise if indicated.
Return JSON decision (one of allowed_actions) and reason (one short sentence).
Use UNKNOWN when evidence does not support an action. Keep conditional guidance conditional."""
NAIVE_DECIDE = """Recheck the prior judgment using the reports and the completeness
feedback. Consider each flagged missing field and any new report before revising.
Return JSON decision (one of allowed_actions) and reason (one short sentence).
Keep conditional guidance conditional."""
DUAL_DECIDE = """Evaluate the branches for the current prostate biopsy encounter independently.
Use the patient ledger and the applicable guideline evidence. Assess (i) pro-biopsy,
(ii) deferral, stopping, or confirmed-cancer management, and (iii) MRI-first work-up.
Use UNKNOWN only for a genuinely action-blocking missing or conflicting condition.
A violated prerequisite can rule out a branch despite other missing facts.
Return JSON decision (one of allowed_actions), reason_direction (sample, no_sample,
workup, or unknown), reason (one short final-action sentence), proof_branches
(array of applicable branch IDs, empty for UNKNOWN), and branch_checks (an object
with sample, no_sample and workup each mapping to SATISFIED, VIOLATED, UNKNOWN, or CONFLICT).
Do not assert unobserved facts or upgrade a weak recommendation to a mandate."""
PATCH_DECIDE = DUAL_DECIDE + "\nReview the prior judgment and revise it where these branch checks justify a change."


def normalize_action(value):
    aliases = {"YES": engine.BIOPSY, "NO": engine.DEFER,
               "NO_REPEAT_DIAGNOSTIC_BIOPIC": "UNKNOWN"}
    action = str(value).strip().upper()
    return aliases.get(action, action if action in ACTIONS else "UNKNOWN")


def safe_json(value):
    content = json.dumps(redact(value), ensure_ascii=False, sort_keys=True, allow_nan=False)
    if RAW_ID.search(content) or MRN.search(content):
        raise ValueError("Protected identifier at the serialization boundary")
    return content


def guideline_units(population):
    keys = (population,) if population in EAU_UNITS else (
        (engine.SURVEILLANCE, engine.MANAGEMENT) if population == "KNOWN_CANCER"
        else (engine.INITIAL, engine.REPEAT))
    return [{"edition": "EAU 2025", "section": EAU_UNITS[key][0],
             "population": EAU_UNITS[key][1], "conditions": EAU_UNITS[key][2]}
            for key in keys]


def branch_proof(view):
    context, observed, series = engine.extract_observations(view)
    leaves = {leaf for _, leaf in engine._solve(context, observed, explore_optional=True)}
    impact = engine.CounterfactualImpactAnalyzer().analyze(context, observed)
    actions = {leaf.action for leaf in leaves}
    known = next(iter(actions)) if len(actions) == 1 else "UNKNOWN"
    paths = []
    for leaf in sorted(leaves, key=lambda leaf: (leaf.population, leaf.action, leaf.branch)):
        section, strength = engine.SOURCE[leaf.branch]
        paths.append({"branch": leaf.branch, "action": leaf.action, "population": leaf.population,
                      "section": section, "strength": strength})
    timestamps = []
    for when, value in series:
        if timestamps and when.date().isoformat() == timestamps[-1]["date"]:
            timestamps[-1]["values"].append(value)
        else:
            timestamps.append({"date": when.date().isoformat(), "values": [value]})
    # Only compute a slope interval when both endpoints have a unique value.
    intervals = []
    if timestamps:
        pairs = list(zip(timestamps, timestamps[1:]))
        if len(timestamps) > 2:
            pairs.append((timestamps[0], timestamps[-1]))
        for a, b in pairs:
            elapsed = (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days
            if len(a["values"]) == len(b["values"]) == 1:
                intervals.append({"start": a["date"], "end": b["date"], "days": elapsed,
                                  "net_change": round(b["values"][0] - a["values"][0], 6)})
    blockers = impact["impacting"]
    if known == "UNKNOWN" and not blockers and not impact["conflicts_affecting_endpoint"]:
        # A witnessed absence of a defined surveillance pathway can itself
        # leave a decision-critical encounter purpose unestablished.
        blockers = ["encounter_intent"]
    return {"action": known, "paths": paths,
            "population": engine.PopulationGate().coarse(context, observed),
            "missing": blockers, "conflicts": impact["conflicts_affecting_endpoint"],
            "conditions": engine._states(observed),
            "observed": observed, "psa_timestamps": timestamps, "psa_intervals": intervals}


class RecoveryTools:
    """Replay a sealed broker per arm, without exposing its inventory to a prompt."""

    def __init__(self, case):
        self.view = deepcopy(case["view"])
        self.permissions = set(case["permissions"])
        self.left = dict(case["budgets"])
        self.events = []
        self._broker = case["broker"]
        self._fixed = case.get("fixed_evidence", False)

    def candidates(self):
        done = {event["field"] for event in self.events if event["tool"] == "patient"}
        return sorted(self.permissions - done) if self.left["patient"] else []

    def patient(self, field, impacting):
        if self._fixed or field not in self.candidates():
            raise ValueError("Patient query outside the active permission or budget")
        self.left["patient"] -= 1
        report = self._broker.get(field)
        if report:
            self.view.setdefault("reports", []).append(deepcopy(report))
        self.events.append({"tool": "patient", "field": field, "status": "returned" if report else "unavailable",
                            "decision_impacting_at_query": field in impacting, "observation": deepcopy(report)})

    def guideline(self, population):
        if self._fixed or not self.left["guideline"]:
            return
        self.left["guideline"] -= 1
        units = guideline_units(population)
        self.view.setdefault("recovered_guidelines", []).extend(units)
        self.events.append({"tool": "guideline", "field": population, "status": "returned",
                            "decision_impacting_at_query": True, "units": units})

    def blocking_status(self, fields):
        unsuccessful = {event["field"] for event in self.events if event["status"] == "unavailable"}
        return {field: ("unavailable" if field in unsuccessful else
                        "outside_permission" if field not in self.permissions else
                        "unrecovered" if field in self._broker else "unavailable")
                for field in fields}

    def targeted(self, j0, detector):
        while self.candidates():
            impact = detector["impact"]
            options = set(self.candidates()) & set(impact["impacting"])
            if not options:
                break
            minimal = [set(query) for query in impact["minimum_query_sets"] if set(query) <= options]
            ranking = Counter(field for query in minimal for field in query)
            field = min(options, key=lambda name: (-ranking[name], name))
            self.patient(field, impact["impacting"])
            detector = detect_evidence_defects(self.view, j0)


def patient_view(view):
    return {key: view[key] for key in ("context", "history", "reports", "upfront",
                                       "delivered_sections", "psa_series", "limitations") if key in view}


def decision_prompt(view, proof, blocking, *, j0=None):
    """Arm 6 takes only evidence inputs. Arm 5 opts into seeing the earlier judgment."""
    fixed = view.get("fixed_evidence", False)
    source = {"frozen": view.get("guideline_results", [])} if fixed else {
        "matched": view.get("recovered_guidelines") or guideline_units(proof["population"]),
    }
    # A frozen audit cannot be given guideline passages absent from its projection.
    # The verified logical states can be used without adding source text.
    record = {"patient": patient_view(view), "observed_fields": proof["observed"],
              "psa_timestamps": proof["psa_timestamps"], "psa_intervals": proof["psa_intervals"],
              "guideline": source, "population": proof["population"],
              "conditions": proof["conditions"], "blocking_missing": blocking,
              "blocking_conflicts": proof["conflicts"], "allowed_actions": ACTIONS}
    record["candidate_branches"] = sorted({p["branch"] for p in proof["paths"]})
    if j0 is not None:
        record["prior_judgment"] = j0
    return (PATCH_DECIDE if j0 is not None else DUAL_DECIDE), record


def consistency_gate(response, proof, blocking):
    """Check code, rationale direction and branch support. Retain the raw candidate separately."""
    response = response or {}
    expected = proof["action"]
    raw = normalize_action(response.get("decision"))
    expected_dir = action_class(expected)
    reason = response.get("reason") if isinstance(response.get("reason"), str) else ""
    matching = {p["branch"] for p in proof["paths"] if p["action"] == expected}
    cited = response.get("proof_branches")
    branches_ok = isinstance(cited, list) and all(isinstance(branch, str) for branch in cited)
    branches_ok = branches_ok and (bool(cited) and set(cited) <= matching if expected != "UNKNOWN" else not cited)
    checks = response.get("branch_checks")
    checks_ok = (isinstance(checks, dict) and all(isinstance(checks.get(key), str) and checks[key] in {"SATISFIED", "VIOLATED", "UNKNOWN", "CONFLICT"}
                                                for key in DIRECTIONS))
    negative = REASON_DIRECTIONS["no_sample"]
    asserted = {key for key, pattern in REASON_DIRECTIONS.items()
                if re.search(pattern, re.sub(negative, "", reason, flags=re.I)
                             if key == "sample" else reason, re.I)}
    issues = []
    if response.get("decision") not in ACTIONS or raw != expected:
        issues.append("action_conflicts_with_branch_proof")
    if not reason.strip() or response.get("reason_direction") != expected_dir or asserted - {expected_dir}:
        issues.append("rationale_direction_unverified")
    if not branches_ok or not checks_ok:
        issues.append("branch_justification_incomplete")
    elif {key for key in DIRECTIONS if checks[key] == "SATISFIED"} != ({expected_dir} - {"unknown"}):
        issues.append("branch_states_conflict_with_proof")
    strengths = {p["strength"] for p in proof["paths"] if p["action"] == expected}
    if (strengths and strengths <= {"Weak", "narrative", "Task 01 scope projection"}
            and re.search(r"\b(?:mandat(?:e[sd]?|ory)|must (?:undergo|receive|perform|have))\b", reason, re.I)):
        issues.append("recommendation_strength_overstated")
    if expected == "UNKNOWN" and not (blocking or proof["conflicts"]):
        raise ValueError("UNKNOWN lacks a recorded blocking condition")
    if not issues:
        return {"decision": raw, "reason": reason, "status": "accepted", "issues": []}
    if expected == "UNKNOWN":
        explanation = ", ".join([*(f"{key} ({status})" for key, status in sorted(blocking.items())),
                                  *(f"{key} (conflict)" for key in proof["conflicts"])])
        reason = f"The current decision cannot be resolved while these conditions remain open: {explanation}."
    else:
        reason = f"{expected}: the delivered evidence resolves the applicable branch ({', '.join(sorted(matching))})."
    return {"decision": expected, "reason": reason, "status": "proof_fallback", "issues": issues}


def direct_tree(view, output):
    """Run the existing explicit EAU tree on model slots plus authoritative structured fields."""
    typed_view = {"context": view.get("context"), "reports": [
        row for row in view.get("reports", ()) if row.get("field") in engine.DOMAINS and "value" in row],
        "upfront": view.get("upfront", {}), "facts": view.get("facts", {})}
    _, typed, _ = engine.extract_observations(typed_view)
    output = output or {}
    slots = output.get("facts")
    projected = {key: value for key, value in slots.items()
                 if key in engine.DOMAINS} if isinstance(slots, dict) else {}
    context = view.get("context") or output.get("context")
    slot_view = {"context": context, "facts": {**projected, **{k: list(v) for k, v in typed.items()}}}
    return branch_proof(slot_view)


def is_fast_path(detector, j0, proof):
    return (not detector["has_defect"] and not detector["impact"]["impacting"]
            and not detector["impact"]["conflicts_affecting_endpoint"]
            and proof["action"] != "UNKNOWN"
            and normalize_action(j0.get("decision")) == proof["action"])


def exact(case, decision, reference=None):
    target = reference or case["reference"]
    if case.get("fixed_evidence") and target in {"yes", "no"}:
        return action_class(decision) == ("sample" if target == "yes" else "no_sample")
    return decision == target


def extraction_scope_conflicts(delivered, extracted):
    """Flag contradictory scope slots only when they change the selected population."""
    if not extracted or extracted["population"] == delivered["population"]:
        return []
    scope = {"prior_biopsy_positive", "prior_biopsy_negative", "prior_gleason_grade",
             "active_surveillance", "advanced_disease", "high_grade_confirmed"}
    observed, slots = delivered["observed"], extracted["observed"]
    return sorted(field for field in scope & observed.keys() & slots.keys()
                  if set(observed[field]).isdisjoint(slots[field]))


def failure_stage(case, row):
    """Allocate each observable error once, using decision, detection and acquisition receipts."""
    if exact(case, row["decision"]):
        return None, None
    detected = row["detector"]
    covered = set(detected.get("fetch", ())) & set(case["impacting"])
    proof = row["proof"]
    pivotal_absent = (set(proof["missing"]) & set(case["impacting"])) or set(proof["conflicts"])
    j0_wrong = not exact(case, row["j0_decision"])
    joined = case["defect"] in set(detected.get("issues", ())) | {detected.get("category")}
    recognized = bool(covered or joined or (pivotal_absent and row["arm"] == ARMS[1]))
    persists = action_class(row["decision"]) == action_class(row["j0_decision"])
    if j0_wrong and persists and not recognized and case["defect"] != "NONE" and row["arm"] != ARMS[1]:
        return "F1", "initial_defect_persists_without_matching_detection"
    if case["reference"] == "UNKNOWN" and row["decision"] != "UNKNOWN" and proof["action"] == "UNKNOWN":
        return "F2", "deterministic_action_despite_blocking_evidence"
    if set(row["recoverable"]) & pivotal_absent and pivotal_absent - set(row["recovered"]):
        return "F2", "required_authorized_report_not_recovered"
    if row.get("extraction_scope_conflicts"):
        return "F2", "extracted_scope_contradicts_delivered_evidence"
    if row.get("extraction_omissions"):
        return "F2", "extraction_lost_pivotal_delivered_field"
    if pivotal_absent and proof["action"] == "UNKNOWN" and row["decision"] == "UNKNOWN":
        return "F2", "unresolved_view_differs_from_determinate_reference"
    if row["fast_path"]:
        return "F1", "sufficiency_certification_preserved_wrong_decision"
    return "F3", ("false_unknown_after_evidence" if row["decision"] == "UNKNOWN"
                  else "wrong_action_after_evidence")


def arm_results(case, complete=None):
    """Run isolated arms serially on a case. Without a transport, use marked stand-ins."""
    j0 = case["j0"]
    baseline = normalize_action(j0["decision"])
    initial = case["view"]
    m3 = detect_evidence_defects(initial, j0)
    initial_proof = branch_proof(initial)
    recoverable = sorted(set(case["impacting"]) & set(case["permissions"]) & case["broker"].keys())
    rows = []
    for index, arm in enumerate(ARMS):
        started = monotonic()
        sandbox = RecoveryTools(case)
        receipts = []
        detector = {}
        output = {}
        gate = None
        projected = None
        omissions = []
        fast = index == 5 and is_fast_path(m3, j0, initial_proof)

        def ask(prompt, record, tokens, surrogate):
            safe_json(record)
            if complete is None:
                return surrogate
            for attempt in range(2):
                answer, receipt = complete(prompt, record, tokens if attempt == 0 else tokens * 2)
                receipts.append(receipt)
                if answer is not None:
                    return answer
            return {}

        if index == 0 or fast:
            detector = m3 if fast else {}
            proof = initial_proof
            decision = baseline
            reason = j0.get("reason", "")
        elif index == 1:
            for field in sandbox.candidates():
                if field in sandbox.candidates():
                    sandbox.patient(field, m3["impact"]["impacting"])
            _, observed, _ = engine.extract_observations(sandbox.view)
            record = {"patient": patient_view(sandbox.view), "field_vocabulary": FIELDS}
            output = ask(TREE_EXTRACT, record, 360, {"facts": observed})
            projected = direct_tree(sandbox.view, output)
            proof = branch_proof(sandbox.view)
            omissions = sorted(set(projected["missing"]) & set(proof["observed"]) - set(proof["missing"]))
            detector = {"fetch": projected["missing"], "category": "E1" if projected["missing"] else "NONE"}
            decision = projected["action"]
            reason = "Deterministic EAU research tree on extracted slots."
        else:
            if index == 2:
                record = {"patient": patient_view(initial), "prior_judgment": j0,
                          "guideline": initial.get("guideline_results", []) if case.get("fixed_evidence")
                          else [*initial.get("guideline_results", []), *guideline_units(initial_proof["population"])],
                          "permitted_patient_fields": sandbox.candidates(), "field_vocabulary": FIELDS}
                critique = ask(FREE_CHECK, record, 180, {"category": m3["category"], "fetch": m3["fetch"]})
                detector = detect_evidence_defects(initial, j0, method=METHODS[0], model_output=critique)
            elif index == 3:
                detector = detect_evidence_defects(initial, j0, method=METHODS[1])
            else:
                detector = m3
            if index in (2, 3):
                queries = critique.get("fetch") if index == 2 else detector["fetch"]
                if isinstance(queries, list):
                    for query in queries:
                        if isinstance(query, str) and query in sandbox.candidates():
                            impact_at_query = branch_proof(sandbox.view)["missing"]
                            sandbox.patient(query, impact_at_query)
            else:
                sandbox.targeted(j0, detector)
            matched = branch_proof(sandbox.view)
            if (index == 2 and detector["category"] == "E2") or (
                    index >= 4 and "E2" in detector["issues"]):
                sandbox.guideline(matched["population"])
            proof = matched
            blocking = sandbox.blocking_status(proof["missing"])
            if index in (2, 3):
                record = {"patient": patient_view(sandbox.view), "prior_judgment": j0,
                          "allowed_actions": ACTIONS,
                          "guideline": initial.get("guideline_results", []) if case.get("fixed_evidence")
                          else [*initial.get("guideline_results", []), *guideline_units(proof["population"])]}
                if index == 3:
                    record["completeness_feedback"] = {
                        "missing_from_initial_view": detector["fetch"],
                        "still_missing": sorted(set(detector["fetch"]) - set(proof["observed"])),
                    }
                prompt = FREE_DECIDE if index == 2 else NAIVE_DECIDE
            else:
                prompt, record = decision_prompt(sandbox.view, proof, blocking, j0=j0 if index == 4 else None)
            surrogate = {"decision": proof["action"], "reason": "Offline proof stand-in.",
                         "reason_direction": action_class(proof["action"]),
                         "branch_checks": dict.fromkeys(DIRECTIONS, "UNKNOWN"),
                         "proof_branches": sorted({p["branch"] for p in proof["paths"]
                                                  if proof["action"] != "UNKNOWN" and p["action"] == proof["action"]})}
            prompt_sha = sha256((prompt + safe_json(record)).encode()).hexdigest()
            output = ask(prompt, record, 400, surrogate)
            if index == 5:
                gate = consistency_gate(output, proof, blocking)
            final = gate or output
            decision, reason = normalize_action(final.get("decision")), final.get("reason", "")
        events = sandbox.events
        recovered = sorted({event["field"] for event in events if event["tool"] == "patient"
                            and event["status"] == "returned" and event["field"] in case["impacting"]
                            and event["field"] in proof["observed"]})
        for event in events:
            event["reference_non_impacting"] = (event["tool"] == "patient" and
                                                event["field"] not in case["impacting"])
            event["wasted"] = (event["status"] != "returned" or
                               (event["tool"] == "patient" and not event["decision_impacting_at_query"]))
        row = {"case_id": case["case_id"], "cohort": case["cohort"], "split": case["split"], "arm": arm,
               "reference": case["reference"], "published_reference": case.get("published_reference"),
               "reference_basis": case["reference_basis"], "j0_decision": baseline,
               "decision": decision, "reason": reason, "fast_path": fast, "detector": detector,
               "recovered": recovered, "recoverable": recoverable, "reference_impacting": case["impacting"],
               "tool_events": events, "proof": proof, "initial_proof_action": initial_proof["action"],
               "blocking_status": sandbox.blocking_status(proof["missing"]), "model_output": output,
               "gate": gate, "extracted_tree_proof": projected, "extraction_omissions": omissions,
               "extraction_scope_conflicts": extraction_scope_conflicts(proof, projected),
               "projection_sha256": case.get("projection_sha256"),
               "receipts": receipts, "wall_seconds": round(monotonic() - started, 4),
               "correct": exact(case, decision), "j0_correct": exact(case, baseline)}
        if index >= 2 and not fast:
            row["decision_prompt_sha256"] = prompt_sha
            row["prior_judgment_in_decision_prompt"] = index != 5
        row["failure_stage"], row["failure_detail"] = failure_stage(case, row) if index else (None, None)
        rows.append(row)
    return rows


def aggregate(rows):
    count = len(rows)
    correct = sum(row["correct"] for row in rows)
    rescued = sum(row["correct"] and not row["j0_correct"] for row in rows)
    regressions = [row for row in rows if row["j0_correct"] and not row["correct"]]
    false_unknown = sum(row["decision"] == "UNKNOWN" for row in regressions)
    expected_unknown = [row for row in rows if row["reference"] == "UNKNOWN"]
    recoverable = sum(len(row["recoverable"]) for row in rows)
    recovered = sum(len(set(row["recovered"]) & set(row["recoverable"])) for row in rows)
    all_impacting = sum(len(row["reference_impacting"]) for row in rows)
    events = [event for row in rows for event in row["tool_events"]]
    receipts = [receipt for row in rows for receipt in row["receipts"]]
    raw = [row for row in rows if row["gate"]]
    return {
        "n": count, "correct": correct, "accuracy": correct / count, "wrong_to_right": rescued,
        "right_to_wrong": len(regressions), "right_to_false_unknown": false_unknown,
        "right_to_wrong_action": len(regressions) - false_unknown,
        "right_to_false_unknown_rate": false_unknown / sum(r["j0_correct"] for r in rows)
        if any(r["j0_correct"] for r in rows) else None,
        "net_gain": rescued - len(regressions),
        "appropriate_unknown": sum(row["decision"] == "UNKNOWN" for row in expected_unknown),
        "false_unknown": sum(row["decision"] == "UNKNOWN" and row["reference"] != "UNKNOWN" for row in rows),
        "unsafe_deterministic_guess": sum(action_class(row["decision"]) in {"sample", "no_sample"}
                                          for row in expected_unknown),
        "unsupported_mri_first": sum(row["decision"] == engine.MRI_FIRST for row in expected_unknown),
        "unsupported_determinate_action": sum(row["decision"] != "UNKNOWN" for row in expected_unknown),
        "recovered_facts": recovered, "recoverable_facts": recoverable,
        "reference_impacting_missing_facts": all_impacting,
        "recovery_recall": recovered / recoverable if recoverable else None,
        "recovery_recall_all_missing": recovered / all_impacting if all_impacting else None,
        "non_impacting_tool_calls": sum(not event["decision_impacting_at_query"] for event in events),
        "reference_non_impacting_tool_calls": sum(event["reference_non_impacting"] for event in events),
        "wasted_tool_calls": sum(event["wasted"] for event in events), "tool_calls": len(events),
        "patient_tool_calls": sum(e["tool"] == "patient" for e in events),
        "guideline_tool_calls": sum(e["tool"] == "guideline" for e in events),
        **{key: sum(x[key] for x in receipts) for key in COST_FIELDS},
        "llm_wall_seconds": round(sum(x["seconds"] for x in receipts), 4),
        "wall_seconds": round(sum(row["wall_seconds"] for row in rows), 4),
        "format_errors": sum(bool(x.get("format_error")) for x in receipts),
        "fast_paths": sum(row["fast_path"] for row in rows),
        "gate_fallbacks": sum(row["gate"]["status"] == "proof_fallback" for row in raw),
        "gate_action_changes": sum(row["decision"] != normalize_action(row["model_output"].get("decision"))
                                   for row in raw),
        "failure_stages": {stage: sum(row["failure_stage"] == stage for row in rows)
                           for stage in ("F1", "F2", "F3")},
    }


def paired_test(proposed, comparator, draws=10000):
    """Exact paired McNemar and patient-paired percentile bootstrap."""
    other = {row["case_id"]: row["correct"] for row in comparator}
    if len(other) != len(comparator) or set(other) != {row["case_id"] for row in proposed}:
        raise ValueError("Comparison does not share the same unique patient panel")
    deltas = [int(row["correct"]) - int(other[row["case_id"]]) for row in proposed]
    n = len(deltas)
    wins, losses = deltas.count(1), deltas.count(-1)
    discordant = wins + losses
    p = min(1.0, 2 * sum(comb(discordant, k) for k in range(min(wins, losses) + 1)) / 2**discordant)
    rng = random.Random(319)
    sampling = sorted(sum(rng.choices(deltas, k=n)) for _ in range(draws))
    lower, upper = sampling[int((draws - 1) * .025)], sampling[int((draws - 1) * .975)]
    return {"n": n, "wins": wins, "losses": losses, "mcnemar_exact_p": p,
            "accuracy_delta": (wins - losses) / n, "accuracy_delta_ci95": [lower / n, upper / n],
            "net_gain_difference": wins - losses, "net_gain_difference_ci95": [lower, upper],
            "bootstrap_draws": draws, "bootstrap_seed": 319}
