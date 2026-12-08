"""Task 02 detector interface and serial, metered local-model transport."""

import importlib.util
import json
from pathlib import Path
import re
from time import monotonic

from . import guideline_engine as engine

MODEL = "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"
ENDPOINT = "http://127.0.0.1:8765"
HISTORY = Path("/home/hedongze/CHIMERA-agent")
METHODS = (
    "M0_LLM_Free_Critique",
    "M1_Naive_Rule_Completeness_Check",
    "M2_CPGPrompt_Direct_Tree_Check",
    "M3_Proposed_Counterfactual_ThreeValued_Detector",
)
CATEGORIES = ("NONE", "E1", "E2", "E3", "E4", "E5")
DEFECT_CODES = {
    "E1": "DECISION_IMPACTING_MISSING",
    "E2": "DEFECT_E2_POPULATION_MISMATCH",
    "E3": "DEFECT_E3_THRESHOLD_OR_THREE_VALUED_MISUSE",
    "E4": "DEFECT_E4_TEMPORAL_OR_SOURCE_CONFLICT",
    "E5": "DEFECT_E5_OBSERVED_COUNTEREVIDENCE_IGNORED",
}
RAW_ID = re.compile(r"(?<!\d)\d{4}-\d{5}(?!\d)")
MRN = re.compile(
    r"(?i)(?:\b(?:mrn|hospital (?:record|number|id)|medical record (?:number|no\.?)|patient[_ ]id)\b|病案号|住院号|门诊号)"
    r"[\"']?\s*[:：=#]?\s*[\"']?\s*(?=[A-Z0-9-]*\d)[A-Z0-9-]+"
)
J0_PROMPT = """You are auditing a research vignette. Based only on the delivered
record, use EAU 2025 to decide the current prostate biopsy action. Keep weak
recommendations conditional. If evidence cannot establish a pathway or action,
use UNKNOWN. Return JSON keys decision (BIOPSY, CONSIDER_BIOPSY, DEFER_AND_MONITOR,
NO_REPEAT_DIAGNOSTIC_BIOPSY, STOP_EARLY_DIAGNOSIS, MRI_FIRST, or UNKNOWN), reason
(one short sentence) and pathway (initial, repeat, surveillance, management, stop, or unknown)."""
CRITIQUE_PROMPT = """Reflect on the prior judgment J0 using the delivered evidence
and EAU 2025. Identify missed conditions or evidence errors and decide what
missing evidence must be fetched before accepting J0. Do not infer absent values.
Return JSON with category (NONE clean, E1 decision-impacting evidence absent,
E2 wrong population or intent, E3 threshold/unsupported condition, E4 temporal
or source conflict, E5 ignored decisive observed evidence), fetch (list of exact
field names from the supplied vocabulary), and reason (one short sentence)."""
TREE_PROMPT = """Extract the delivered prose into slots for a fixed prostate
biopsy decision tree. Return JSON with facts (object of keys from vocabulary
and observed values only) and context (initial_biopsy, repeat_biopsy,
known_cancer, or screening). Use booleans and numbers as appropriate. Omit
unobserved values and select one value when two sources disagree. Do not
use assertions in J0 as evidence. No explanation."""
EXTRACTION_PROMPT = """Extract explicit prostate-biopsy facts from the delivered
record. Return JSON with witnesses (object keyed by field, each value an exact
short verbatim quote from the record). Vocabulary is supplied. Omit uncertain
fields, unsupported interpretations, and facts mentioned only by J0. Never
quote identifiers. Prioritize pathology grade, surveillance and current intent."""


def redact(value):
    """Strip identifiers recursively before serializing evidence or calling the model."""
    if isinstance(value, str):
        return MRN.sub("[redacted identifier]", RAW_ID.sub("[redacted identifier]", value))
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {redact(key): redact(item) for key, item in value.items()
                if not re.fullmatch(r"(?i)(patient[_ ]?id|pid|mrn|hospital[_ ]?id|medical[_ ]?record[_ ]?number|病案号|住院号|门诊号)", key)}
    return value


class LocalModel:
    """Use the historical Backend without altering the read-only source tree."""

    def __init__(self, history=HISTORY):
        spec = importlib.util.spec_from_file_location(
            "task02_historical_transport", Path(history) / "experiments/thesis/transport.py")
        module = importlib.util.module_from_spec(spec)
        # Avoid importlib's bytecode write even when the historical mount is writable.
        exec(compile(Path(spec.origin).read_bytes(), spec.origin, "exec"), module.__dict__)
        self.backend = module.Backend({"id": MODEL, "endpoint": ENDPOINT, "timeout_seconds": 120})

    def complete(self, prompt, record, max_tokens):
        """Return a JSON response and native accounting, including format failures."""
        request = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(redact(record), ensure_ascii=False, sort_keys=True)},
            ],
            "temperature": 0, "seed": 319, "stream": False, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}, "reasoning_budget_tokens": 0,
            "response_format": {"type": "json_object"},
        }
        started = monotonic()
        count = self.backend.count(request)
        if not count["fits"]:
            raise ValueError("Task 02 request exceeds native model context")
        response = self.backend.send("/v1/chat/completions", request)
        usage = response["usage"]
        if usage["prompt_tokens"] != count["input_tokens"]:
            raise ValueError("Native and completion prompt token counts disagree")
        choice = response["choices"][0]
        receipt = {
            "requests": 1, "native_count_requests": 1, "input_tokens": count["input_tokens"],
            "output_tokens": usage["completion_tokens"], "seconds": round(monotonic() - started, 4),
            "finish_reason": choice["finish_reason"],
        }
        try:
            result = json.loads(choice["message"]["content"])
            if not isinstance(result, dict) or choice["finish_reason"] == "length":
                raise ValueError("Incomplete JSON object")
        except (ValueError, TypeError, KeyError):
            receipt["format_error"] = True
            return None, receipt
        return redact(result), receipt


def _result(category, fetch, reason=None, **detail):
    return {"has_defect": category != "NONE", "category": category,
            "defect_codes": [DEFECT_CODES[category]] if category in DEFECT_CODES else [],
            "fetch": sorted(set(fetch)), "reason": reason, **detail}


def action_class(action):
    """Map archived binary/synthetic outputs to the audit's action families."""
    action = str(action).upper()
    if action in {"YES", "BIOPSY", "CONSIDER_BIOPSY"}:
        return "sample"
    if action in {"NO", "DEFER_AND_MONITOR", "NO_REPEAT_DIAGNOSTIC_BIOPSY", "STOP_EARLY_DIAGNOSIS"}:
        return "no_sample"
    if action == "MRI_FIRST":
        return "workup"
    return "unknown"


def _cohort_fields(view, observed, context):
    pop = engine.PopulationGate().coarse(context, observed)
    common = {"pirads", "psa", "psad", "dre_suspicious", "family_history"}
    if pop in {engine.REPEAT, engine.INITIAL, engine.UNROUTED, engine.STOP}:
        candidates = set(common)
        if context.casefold() == "screening":
            candidates.update({"years_life_expectancy", "poor_performance"})
        if observed.get("mri_available") == (False,):
            candidates.update({"risk_calculator_indicates_biopsy", "dre_locally_advanced",
                               "curative_candidate"})
        if pop == engine.REPEAT:
            candidates.add("repeat_risk_supports_sampling")
    else:
        candidates = common | {"prior_gleason_grade", "active_surveillance", "low_risk",
                               "protocol_biopsy_due", "confirmatory_biopsy_due",
                               "mri_progression", "stable_low_psad", "psa_doubling_time",
                               "management_changing_indication"}
    return pop, sorted(field for field in candidates if not observed.get(field))


def _rigid_tree(context, observed):
    """CPGPrompt-style fixed slots with an explicit missing-slot terminal."""
    def value(key):
        return observed.get(key, (None,))[0]

    pop = engine.PopulationGate().coarse(context, observed)
    required = []
    action = "UNKNOWN"
    if pop == engine.MANAGEMENT:
        required = ["management_changing_indication"]
        action = engine.CONSIDER if value("management_changing_indication") else engine.NO_REPEAT
    elif pop in {engine.SURVEILLANCE, "KNOWN_CANCER"}:
        required = ["prior_gleason_grade", "protocol_biopsy_due", "mri_progression"]
        action = engine.BIOPSY if any(value(key) for key in required[1:]) else engine.DEFER
    elif pop == engine.REPEAT:
        required = ["mri_available", "repeat_risk_supports_sampling"]
        action = engine.CONSIDER if value("repeat_risk_supports_sampling") else engine.DEFER
    elif pop == engine.STOP:
        action = engine.STOP_ACTION
    elif value("mri_available") is False:
        required = ["risk_calculator_indicates_biopsy"]
        action = engine.BIOPSY if value(required[0]) else engine.DEFER
    else:
        pi = value("pirads")
        required = ["pirads"]
        if pi is not None and pi >= 4:
            action = engine.BIOPSY
        elif pi is not None:
            required.extend(["psad", "dre_suspicious", "family_history"])
            if value("psad") is not None:
                cutoff = 0.10 if pi == 3 else 0.20
                action = (engine.DEFER if value("psad") < cutoff and not value("dre_suspicious")
                          and not value("family_history") else engine.CONSIDER)
    missing = [field for field in required if value(field) is None]
    return ("UNKNOWN" if missing else action), missing


def _path_mismatch(pop, reason, j0):
    explicit = j0.get("pathway")
    paths = {
        "initial": {engine.INITIAL}, "repeat": {engine.REPEAT},
        "surveillance": {engine.SURVEILLANCE, "KNOWN_CANCER"},
        "management": {engine.MANAGEMENT, "KNOWN_CANCER"}, "stop": {engine.STOP},
    }
    if explicit in paths and pop not in paths[explicit] and pop != engine.UNROUTED:
        return True
    if pop not in {engine.INITIAL, engine.UNROUTED}:
        if re.search(r"\b(?:initial|first)[ -](?:diagnostic )?biopsy\b|biopsy[ -]na[iï]ve", reason, re.I):
            if not re.search(r"\b(?:not|unlike|rather than)\b[^.]{0,35}(?:initial|first|na[iï]ve)", reason, re.I):
                return True
        if str(j0.get("unit", "")).lower() in {"v2-00270", "v2-00271", "v2-00272"}:
            return action_class(j0.get("decision")) != "unknown"
    if pop in {engine.MANAGEMENT, engine.SURVEILLANCE, "KNOWN_CANCER"}:
        rule = r"histolog(?:ical|ic|y) confirmation|confirm (?:the )?(?:diagnosis|presence of|clinically significant)|to establish (?:a |the )?diagnosis"
        managed = r"reclassif|upgrad|transform|treatment[- ]chang|before (?:choosing|selecting)|protocol|confirmatory"
        return bool(re.search(rule, reason, re.I) and not re.search(managed, reason, re.I)
                    and action_class(j0.get("decision")) == "sample")
    return False


def _temporal_conflict(reason, series):
    by_date = {}
    for date, value in series:
        by_date.setdefault(date, set()).add(value)
    if any(len(items) > 1 for items in by_date.values()):
        return "same-date PSA values disagree"
    if len(series) < 2:
        return None
    (date1, first), (date2, last) = series[-2:]
    days = (date2 - date1).days
    rise = re.search(r"(?:rapid|recent|significant|substantial|marked|sharp)[^.]{0,30}(?:ris|increas)|rising PSA trajector|PSA[^.]{0,35}r[io]s", reason, re.I)
    qualified = re.search(r"declin|decreas|stabl|plateau|fluctuat|earlier|overall|historical", reason, re.I)
    if rise and not qualified and (last < first or (days >= 365 and last - first < 0.2 - 1e-9)):
        return "J0 rise assertion contradicts the last two dated PSA observations"
    return None


THRESHOLD = re.compile(r"(?:PSAD|PSA[- ]?D|PSA density)\s*(?:threshold\s*)?(<=|>=|<|>|≤|≥)\s*(0\.\d+)", re.I)


def _threshold_error(pop, observed, reason, j0, condition_table, impacting):
    pi = observed.get("pirads", ())
    cutoff = (0.10 if pi == (3,) else 0.20) if pop == engine.INITIAL and pi and max(pi) < 4 else None
    if cutoff is not None and action_class(j0.get("decision")) == "no_sample":
        for _, value in THRESHOLD.findall(reason):
            if float(value) != cutoff and re.search(r"threshold|cut[- ]?off|criteri|guideline requires", reason, re.I):
                return "J0 cites the wrong omission cutoff for the observed MRI class"
    if (action_class(j0.get("decision")) == "sample" and pop in {engine.REPEAT, engine.INITIAL}
            and re.search(r"(?:threshold|cut[- ]?off|mandator|must|requires|warrant|indicat)", reason, re.I)
            and (any(float(value) == 0.15 for _, value in THRESHOLD.findall(reason))
                 or re.search(r"0\.15\s+(?:threshold|cut[- ]?off)\b", reason, re.I))
            and (pop == engine.REPEAT or pi == (3,))):
        return "J0 applies 0.15 as a biopsy indication in a branch where it is a risk factor"
    if (pop == engine.INITIAL and re.search(
            r"\b(?:mandates (?:tissue sampling|biopsy\b(?! consideration))|mandatory biopsy|must undergo biopsy)\b",
            reason, re.I)
            and pi and (max(pi) >= 4 or cutoff is not None)):
        return "J0 turns a weak MRI recommendation into a mandatory intervention"
    if cutoff is not None and "psad" in observed:
        if (action_class(j0.get("decision")) == "no_sample"
                and all(value >= cutoff for value in observed["psad"])
                and re.search(r"low clinical suspicion|criterion|criteria|omit.*clause", reason, re.I)):
            return "J0 applies the omission clause outside its strict PSAD boundary"
    for assertion in (j0.get("facts") or ()):
        if not isinstance(assertion, dict):
            continue
        field, value = assertion.get("field"), assertion.get("value")
        if field in engine.DOMAINS and engine._scalar(field, value) is not None:
            state = condition_table.state(field, "eq", value)
            if state == engine.State.VIOLATED or (state == engine.State.UNKNOWN and field in impacting):
                return f"J0 asserts {field} without a matching delivered observation"
    if cutoff is not None and action_class(j0.get("decision")) != "unknown":
        states = [condition_table.state(field, op, target)
                  for field, op, target in (("psad", "lt", cutoff), ("dre_suspicious", "eq", False),
                                            ("family_history", "eq", False))]
        if (action_class(j0.get("decision")) == "no_sample"
                or (engine.State.UNKNOWN in states and engine.State.VIOLATED not in states)) and any(
                state in {engine.State.UNKNOWN, engine.State.VIOLATED} for state in states) and re.search(
                r"criteria (?:are|were) (?:all )?met|satisf\w+ the .*criteria|family history (?:is|was) negative|no family history|negative family history|low clinical suspicion",
                reason, re.I):
            return "J0 treats an unresolved or violated omission conjunct as satisfied"
    if pop in {engine.SURVEILLANCE, "KNOWN_CANCER"}:
        progression = re.search(
            r"(?:MRI|lesion)[^.]{0,40}(?:shows|indicates|is)[^.]{0,20}(?:new|progress)"
            r"|\bnew (?:PI[ -]?RADS\s*[1-5]\s+)?lesion"
            r"|(?:strongly |all )?indicat(?:e|es|ing) disease progression"
            r"|given disease progression since",
            reason, re.I,
        )
        if progression and condition_table.state("mri_progression", "eq", True) != engine.State.SATISFIED:
            return "J0 asserts progression without a comparable progression observation"
    if pop == engine.REPEAT and re.search(
            r"mandat(?:e|es|ing) (?:tissue sampling|biopsy)|necessitates a repeat", reason, re.I):
        if condition_table.state("repeat_risk_supports_sampling", "eq", True) != engine.State.SATISFIED:
            return "J0 treats discretionary risk-based reassessment as a required repeat biopsy"
    return None


def witness_proposals(model_output):
    """Accept an object of quotes with or without the expected wrapper key."""
    if not isinstance(model_output, dict):
        return {}
    body = model_output.get("witnesses", model_output)
    return body if isinstance(body, dict) else {}


def _proposed(view, j0, model_output):
    witnesses = witness_proposals(model_output)
    context, observed, series = engine.extract_observations(view, witnesses)
    evaluated = engine._audit(context, observed)
    pop = evaluated["population"]
    impact_input = dict(observed)
    if series:
        impact_input["psa_series"] = (True,)
    impact = engine.CounterfactualImpactAnalyzer().analyze(context, impact_input)
    unassisted = engine.extract_observations(view)[1] if witnesses else observed
    accepted = sorted(set(observed) - set(unassisted))
    reason = str(j0.get("reason", ""))
    chosen = action_class(j0.get("decision"))
    supported = action_class(evaluated["action"])
    errors = {}
    if _path_mismatch(pop, reason, j0):
        errors["E2"] = "J0 invokes a different encounter scope"
    temporal = _temporal_conflict(reason, series)
    cited_conflict = any(
        isinstance(fact, dict) and len(observed.get(fact.get("field"), ())) > 1
        for fact in (j0.get("facts") or ())
    )
    if temporal or (chosen != "unknown" and impact["conflicts_affecting_endpoint"]):
        errors["E4"] = temporal or "scope or action depends on unresolved source disagreement"
    elif cited_conflict and not re.search(r"conflict|disagree|discrepan|discordan", reason, re.I):
        errors["E4"] = "J0 asserts one value from contradictory delivered observations"
    misuse = _threshold_error(pop, observed, reason, j0,
                              engine.ThreeValuedConditionTable(observed), impact["impacting"])
    if misuse:
        errors["E3"] = misuse
    if chosen != supported and supported != "unknown":
        errors["E5"] = "The observed encounter supports a different action"
    unresolved = supported == "unknown" and impact["impacting"]
    if chosen != "unknown" and unresolved:
        errors["E1"] = "Missing evidence can change the current guideline-supported action or scope"
    # Preserve multi-label audit signals and choose a single primary attribution.
    category = next((key for key in ("E4", "E3", "E2", "E5", "E1") if key in errors), "NONE")
    return _result(category, impact["impacting"], errors.get(category), population=pop,
                   action=evaluated["action"], branches=evaluated["branches"],
                   issues=errors, impact=impact, condition_table=evaluated["condition_table"],
                   accepted_witness_fields=accepted,
                   authorized_queries=sorted(set(impact["impacting"]) &
                                             set(view.get("available_fact_fields", ()))),
                   defect_codes=[DEFECT_CODES[key] for key in errors])


def detect_evidence_defects(view, j0, *, method=METHODS[3], model_output=None, dry_run=False):
    """Audit one frozen judgment against a delivered patient view.

    For M0 and M2, pass the parsed model output from an independently metered
    call. M3 accepts optional verbatim witness proposals and also operates in
    structured/rule-only mode. Dry-run substitutes are explicitly marked.
    """
    if method == METHODS[3]:
        return _proposed(view, j0, model_output)
    context, observed, _ = engine.extract_observations(view)
    if method == METHODS[1]:
        pop, missing = _cohort_fields(view, observed, context)
        evaluated = engine._audit(context, observed)
        if missing:
            return _result("E1", missing, "At least one candidate rule field is unobserved", population=pop)
        mismatch = action_class(j0.get("decision")) != action_class(evaluated["action"])
        return _result("E5" if mismatch and evaluated["action"] != "UNKNOWN" else "NONE", [],
                       population=pop, action=evaluated["action"])
    if method == METHODS[0]:
        if dry_run:
            _, missing = _cohort_fields(view, observed, context)
            return _result("E1" if missing else "NONE", missing, "Offline critique surrogate", simulated=True)
        if not isinstance(model_output, dict) or model_output.get("category") not in CATEGORIES:
            return _result("NONE", [], "Unusable live critique response", status="FORMAT_FAILURE")
        fetch = model_output.get("fetch")
        fetch = fetch if isinstance(fetch, list) else []
        normalized = {engine.ALIASES.get(field, field) for field in fetch if isinstance(field, str)}
        return _result(model_output["category"], normalized & (set(engine.DOMAINS) | {"psa_series"}),
                       model_output.get("reason"))
    if method == METHODS[2]:
        if dry_run:
            projected = observed
        elif not isinstance(model_output, dict) or not isinstance(model_output.get("facts"), dict):
            return _result("NONE", [], "Unusable live slot extraction", status="FORMAT_FAILURE")
        else:
            tree_view = {"facts": model_output["facts"],
                         "context": model_output.get("context") or context}
            context, projected, _ = engine.extract_observations(tree_view)
        action, missing = _rigid_tree(context, projected)
        mismatch = action_class(j0.get("decision")) != action_class(action)
        category = "E1" if missing and mismatch else "E5" if mismatch else "NONE"
        return _result(category, missing, action=action, simulated=dry_run)
    raise ValueError("Unknown Task 02 method")
