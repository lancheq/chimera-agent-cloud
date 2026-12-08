"""Task 06 proof contract, answer-free verifier and serialized model transport."""

import fcntl
import json
import re
from hashlib import sha256
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from . import guideline_engine as eau
from .defect_detectors import redact

ACTIONS = (eau.BIOPSY, eau.CONSIDER, eau.DEFER, eau.NO_REPEAT, eau.MRI_FIRST,
           eau.STOP_ACTION, "UNKNOWN")
SAMPLING = {eau.BIOPSY, eau.CONSIDER}
OMISSION = {eau.DEFER, eau.NO_REPEAT, eau.STOP_ACTION}
PATHWAYS = (eau.INITIAL, eau.REPEAT, eau.SURVEILLANCE, eau.MANAGEMENT, eau.STOP,
            "KNOWN_CANCER", "UNKNOWN")
MRI = ("COMPLETED_WITH_PIRADS", "UNAVAILABLE_OR_NOT_DONE", "CONFLICT")
STATES = ("SATISFIED", "VIOLATED", "UNKNOWN", "CONFLICT")
STRENGTHS = ("STRONG", "WEAK_DISCRETIONARY", "NONE")
DIRECTIONS = ("sample", "no_sample", "workup", "unresolved")
MODELS = {
    "35B": (8765, "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"),
    "4B": (8766, "qwen3.5-4b"),
}
ARMS = (
    "R1_DecisionFirst_J0_Visible_Raw",
    "R2_DecisionFirst_J0_Masked_Raw",
    "R3_ProofFirst_PreconditionGrounded_Raw",
    "R4_Symbolic_Counterexample_SelfCorrection_NoOverride",
    "R5_NeuroSymbolic_Loop_With_Residual_SafetyNet",
)
PRIVATE_PATTERN = re.compile(r"\d{4}-\d{5}|\bM[\s._-]*R[\s._-]*N\b", re.I)
PRIVATE_KEYS = {"id", "pid", "patient_id", "hospital_id", "m" "rn", "medical_record_number"}
MAX_REVISIONS = 2

RULES = """Evaluate whether evidence supports a prostate biopsy action at this encounter.
Use the study's operational EAU March 2025 projection below. STRONG is an action-intensity
code, not a claim about the published GRADE rating. Treat the evidence as a closed input
with open-world predicates: absence of a fact does not establish its negation. The prior
judgment, if present, is a hypothesis and is never evidence.

MRI_FIRST means obtaining a not-yet-performed MRI in the prior-negative pathway with
persistent suspicion. It does not mean monitoring, risk review, repeating completed imaging
or deferring biopsy. A documented PI-RADS score establishes completed MRI. Differing current
scores, or a score with explicitly unavailable MRI, conflict. Without a current score encode
UNAVAILABLE_OR_NOT_DONE unless discordant; that code alone does not prove MRI is absent.

Resolve the population before applying thresholds. If cancer is already known but grade/risk
does not establish surveillance or confirmed management, use KNOWN_CANCER. Never apply
initial diagnostic indications to known cancer. Confirmed higher grade (GG >= 3, or GG2 with
explicit non-favorable risk) or advanced status enters confirmed management. A witnessed
management-changing indication is discretionary sampling; a witnessed absence supports
NO_REPEAT_DIAGNOSTIC_BIOPSY only with confirmed grade >= 3, high-grade or advanced cancer.
GG1 or favorable GG2 enters the surveillance pathway, but requires established active
surveillance. Documented progression, PSA doubling time < 3 years or a due confirmatory
biopsy supports sampling; a protocol interval alone is discretionary after considering
the low-risk stable MRI/low PSAD exception. Otherwise evaluate explicit no-trigger and
interval evidence; lack of active surveillance leaves the action unresolved.

Initial diagnostic: completed PI-RADS >= 4 supports STRONG operational sampling. For
PI-RADS 3, omission requires PSAD < 0.10, negative DRE and absent family history. For
PI-RADS 1-2 use the same conjuncts with PSAD < 0.20. A single established failing conjunct
supports discretionary sampling; when none fails and a conjunct is missing, abstain.
If MRI is explicitly unavailable, locally advanced DRE, PSA > 50 or explicit non-curative
intent supports discretionary limited sampling. Otherwise the documented risk calculator
determines sampling or monitoring when the limited-sampling exceptions can be ruled out.
In early detection, documented life expectancy < 15 years or poor performance supports
stopping early diagnosis.

Prior-negative: explicit absence of persistent suspicion supports follow-up. If suspicion
persists and MRI is explicitly absent, MRI-first applies. With completed MRI, a documented
combined repeat-risk assessment is needed. If it supports sampling, PI-RADS >= 4 receives
the operational STRONG code and lower categories are discretionary. If that assessment
opposes sampling, follow up. A standalone PSAD cutoff or PSA rise does not establish repeat risk.

For each branch family use SATISFIED when all feasible interpretations support the family;
VIOLATED when none supports it and the scope leaves no unresolved terminal; otherwise
UNKNOWN or CONFLICT according to decision-relevant missingness or discordance. For
sampling, report intensity only when sampling is settled and has a unique intensity,
otherwise NONE. If a decision-critical missing observation or conflict prevents a unique
supported action, mark the blocking flag and emit UNKNOWN. An unresolved route need not
make an irrelevant missing fact blocking. The reason_direction must correspond to the
final action (sample, no_sample, workup, or unresolved). Use the field order requested.
"""


def clean(value):
    if isinstance(value, dict):
        return {clean(key): clean(item) for key, item in redact(value).items()
                if key.casefold() not in PRIVATE_KEYS}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, str):
        return PRIVATE_PATTERN.sub("[redacted identifier]", redact(value))
    return value


def safe_json(value):
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if PRIVATE_PATTERN.search(encoded):
        raise ValueError("Identifier pattern detected in Task 06 serialization")
    return encoded


def fingerprint(value):
    return sha256(safe_json(value).encode()).hexdigest()


def schema(proof_first=True):
    fields = {
        "mri_status_in_ledger": {"enum": list(MRI)},
        "population_pathway": {"enum": list(PATHWAYS)},
        "pro_sampling_branch_state": {"enum": list(STATES)},
        "recommendation_strength": {"enum": list(STRENGTHS)},
        "non_sampling_or_omission_branch_state": {"enum": list(STATES)},
        "has_unrecoverable_blocking_unknown_or_conflict": {"type": "boolean"},
        "reason_direction": {"enum": list(DIRECTIONS)},
    }
    action = {"decision": {"enum": list(ACTIONS)}}
    properties = {**fields, **action} if proof_first else {**action, **fields}
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def direction(action):
    if action in SAMPLING:
        return "sample"
    if action in OMISSION:
        return "no_sample"
    return "workup" if action == eau.MRI_FIRST else "unresolved"


def branch_action(leaf, values, *, literal=False):
    """Project action strength while holding the sampling direction fixed."""
    action, branch = leaf.action, leaf.branch
    if branch == "confirmed_management":
        if not any(values.get(key) for key in ("high_grade_confirmed", "advanced_disease")):
            if values.get("prior_gleason_grade", 0) < 3:
                return "UNKNOWN"
    if branch == "positive_mri" and literal:
        return eau.CONSIDER
    if branch == "repeat_risk_review":
        if not literal and values.get("pirads", 0) >= 4:
            return eau.BIOPSY
    if branch == "surveillance_interval" and action == eau.BIOPSY and not literal:
        return eau.CONSIDER
    return action


def expectations(view, *, literal=False):
    """Evaluate only delivered observations and feasible predicate completions."""
    context, observed, series = eau.extract_observations(view)
    pirads = observed.get("pirads", ())
    available = observed.get("mri_available", ())
    discordant_mri = len(pirads) > 1 or len(available) > 1 or bool(pirads and False in available)
    mri = MRI[2] if discordant_mri else MRI[0] if pirads else MRI[1]
    population = eau.PopulationGate().coarse(context, observed)
    history_conflict = any(len(observed.get(field, ())) > 1
                           for field in ("prior_biopsy_positive", "prior_biopsy_negative"))
    history_conflict |= (True in observed.get("prior_biopsy_positive", ())
                         and True in observed.get("prior_biopsy_negative", ()))
    if history_conflict:
        population = "UNKNOWN"
    impact = eau.CounterfactualImpactAnalyzer().analyze(context, observed)
    # The Task 02 solver does not branch over PI-RADS for repeat risk or grade
    # for an explicitly advanced case. Supply the witnessed value to the projection.
    fixed = {key: values[0] for key, values in observed.items() if len(values) == 1}
    terminals = set()
    for assignment, leaf in eau._solve(context, observed, explore_optional=True):
        selected = branch_action(leaf, {**fixed, **assignment}, literal=literal)
        if selected == eau.NO_REPEAT and observed.get("management_changing_indication") != (False,):
            selected = "UNKNOWN"
        if selected == eau.MRI_FIRST and (mri != MRI[1] or available != (False,)):
            selected = "UNKNOWN"
        terminals.add(selected)
    # A contradictory history undermines the population. A diagnostic MRI
    # contradiction invalidates MRI-dependent actions even if their labels agree.
    if history_conflict or (discordant_mri and population in {eau.INITIAL, eau.REPEAT}):
        terminals = {"UNKNOWN"}
    action = next(iter(terminals)) if len(terminals) == 1 else "UNKNOWN"
    conflict = history_conflict or (discordant_mri and population in {eau.INITIAL, eau.REPEAT})
    conflict |= bool(impact["conflicts_affecting_endpoint"])
    unresolved_state = "CONFLICT" if conflict else "UNKNOWN"

    def state(family):
        if terminals and terminals <= family:
            return "SATISFIED"
        if terminals & family or "UNKNOWN" in terminals:
            return unresolved_state
        return "VIOLATED"

    strength = "STRONG" if action == eau.BIOPSY else (
        "WEAK_DISCRETIONARY" if action == eau.CONSIDER else "NONE")
    return {
        "proof": {
            "mri_status_in_ledger": mri,
            "population_pathway": population,
            "pro_sampling_branch_state": state(SAMPLING),
            "recommendation_strength": strength,
            "non_sampling_or_omission_branch_state": state(OMISSION),
            "has_unrecoverable_blocking_unknown_or_conflict": action == "UNKNOWN",
            "reason_direction": direction(action),
            "decision": action,
        },
        "observed": observed,
        "series": [[date.date().isoformat(), value] for date, value in series],
        "impacting": impact["impacting"],
        "conflicts": impact["conflicts_affecting_endpoint"],
    }


FEEDBACK = {
    "A0": "The submitted object is incomplete, out of schema or out of order. Rebuild all fields in the required order.",
    "A1": "The MRI workflow predicate or current workflow action contradicts the delivered imaging evidence. Check completion, current score and source agreement.",
    "A2P": "The pro-sampling branch assertion is unsupported by the delivered predicates. Re-evaluate its preconditions across feasible evidence interpretations.",
    "A2N": "The omission branch assertion is unsupported by the delivered predicates. Re-evaluate its preconditions across feasible evidence interpretations.",
    "A2B": "The blocking flag does not match the effect of missing or discordant evidence on the current endpoint. Re-evaluate decision-critical preconditions.",
    "A2D": "The action does not follow from a satisfied branch in the delivered evidence. Re-evaluate the action after checking branch sufficiency.",
    "A3": "The selected management-only action requires confirmed higher grade or advanced disease and a documented absence of a management-changing indication.",
    "A4": "The asserted recommendation intensity or the action's intensity disagrees with the applicable study rule. Re-evaluate the indication and intensity separately.",
    "A5": "The coded reason direction contradicts the action in the submitted object.",
    "A6": "The claimed population is unsupported by the documented biopsy history, grade or encounter scope.",
}


def shape(response, proof_first):
    properties = schema(proof_first)["properties"]
    if not isinstance(response, dict) or set(response) != set(properties):
        return False
    return all(type(response[key]) is bool if "type" in spec else response[key] in spec["enum"]
               for key, spec in properties.items())


def violations(response, expected, *, proof_first=True):
    if not shape(response, proof_first):
        return ["A0"]
    failures = []
    if list(response) != list(schema(proof_first)["properties"]):
        failures.append("A0")
    selected = response["decision"]
    if (response["mri_status_in_ledger"] != expected["mri_status_in_ledger"]
            or (selected == eau.MRI_FIRST and expected["decision"] != eau.MRI_FIRST)):
        failures.append("A1")
    for key, axiom in (
        ("pro_sampling_branch_state", "A2P"),
        ("non_sampling_or_omission_branch_state", "A2N"),
        ("has_unrecoverable_blocking_unknown_or_conflict", "A2B"),
        ("population_pathway", "A6"),
    ):
        if response[key] != expected[key]:
            failures.append(axiom)
    if selected == eau.NO_REPEAT and expected["decision"] != eau.NO_REPEAT:
        failures.append("A3")
    if (response["recommendation_strength"] != expected["recommendation_strength"]
            or (selected in SAMPLING and selected != expected["decision"]
                and expected["decision"] in SAMPLING)):
        failures.append("A4")
    if response["reason_direction"] != direction(selected):
        failures.append("A5")
    if (selected != expected["decision"]
            or (selected in SAMPLING and response["pro_sampling_branch_state"] != "SATISFIED")
            or (selected in OMISSION and response["non_sampling_or_omission_branch_state"] != "SATISFIED")):
        failures.append("A2D")
    return failures


def counterexample_feedback(codes):
    """A closed vocabulary prevents labels, reference values or J0 from leaking."""
    return "\n".join(f"AXIOM_{code}_VIOLATED: {FEEDBACK[code]}" for code in codes)


def request_messages(patient, facts, *, proof_first, j0=None, revision=None):
    fields = ", ".join(schema(proof_first)["properties"])
    system = RULES + "\nJSON field order: " + fields
    record = {"delivered_patient_evidence": patient, "normalized_ledger": facts}
    if j0 is not None:
        record["historical_judgment"] = j0
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": safe_json(record)}]
    if revision:
        previous, codes = revision
        messages.extend([
            {"role": "assistant", "content": safe_json(previous)},
            {"role": "user", "content": counterexample_feedback(codes)
             + "\nRecompute the proof and revise the JSON using the same evidence."},
        ])
    return messages


def completion_payload(model, messages, proof_first):
    return {"model": model, "messages": messages, "temperature": 0, "seed": 319,
            "stream": False, "max_tokens": 384,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "encounter_proof", "strict": True, "schema": schema(proof_first)}}}


class LocalCompletion:
    def __init__(self, model):
        port, self.model = MODELS[model]
        self.url = f"http://127.0.0.1:{port}/v1/chat/completions"

    def __call__(self, messages, proof_first):
        payload = completion_payload(self.model, messages, proof_first)
        request = Request(self.url, data=safe_json(payload).encode(),
                          headers={"Content-Type": "application/json"})
        started = monotonic()
        try:
            with open("/tmp/thesis_gpu_infer.lock", "a+b") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                acquired = monotonic()
                try:
                    with urlopen(request, timeout=300) as response:
                        body = response.read()
                finally:
                    fcntl.flock(lock, fcntl.LOCK_UN)
        except HTTPError as error:
            raise RuntimeError(f"Local completion HTTP {error.code}") from None
        except (URLError, TimeoutError, OSError) as error:
            raise RuntimeError(f"Local completion transport error ({type(error).__name__})") from None
        result = json.loads(body)
        choice = result["choices"][0]
        receipt = {
            "prompt_tokens": result["usage"]["prompt_tokens"],
            "completion_tokens": result["usage"]["completion_tokens"],
            "finish_reason": choice["finish_reason"],
            "lock_wait_seconds": round(acquired - started, 4),
            "request_seconds": round(monotonic() - acquired, 4),
            "request_sha256": fingerprint(payload),
        }
        try:
            parsed = json.loads(choice["message"]["content"], object_pairs_hook=unique_fields)
        except (ValueError, TypeError):
            parsed = None
        # Record structured fields only. Free text from a malformed reply is
        # never persisted or inserted into a subsequent model turn.
        parsed = clean(parsed) if isinstance(parsed, dict) else None
        if not shape(parsed, proof_first) or choice["finish_reason"] == "length":
            parsed = None
            receipt["format_error"] = True
        return parsed, receipt


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated JSON property")
    return result


def run_loop(complete, patient, audit, *, proof_first=True, j0=None, rounds=0):
    expected, history = audit["proof"], []
    facts = {"observations": audit["observed"], "dated_psa_series": audit["series"]}
    for index in range(rounds + 1):
        revision = (history[-1]["response"], history[-1]["violations"]) if index else None
        if complete is None:
            # Exercise the offline interface using an explicitly simulated proof.
            response = {key: expected[key] for key in schema(proof_first)["properties"]}
            receipt = {"simulated": True}
        else:
            messages = request_messages(patient, facts, proof_first=proof_first, j0=j0, revision=revision)
            response, receipt = complete(messages, proof_first)
        codes = violations(response, expected, proof_first=proof_first)
        history.append({"round": index, "response": response, "violations": codes, "receipt": receipt})
        if not codes:
            break
    return history


def endpoints(history, expected):
    last = history[-1]
    raw = last["response"]["decision"] if last["response"] is not None else None
    residual = bool(last["violations"])
    final = expected["decision"] if residual else raw
    return {"raw": raw, "with_safety_net": final, "converged": not residual,
            "fallback": residual, "action_changed": residual and final != raw}
