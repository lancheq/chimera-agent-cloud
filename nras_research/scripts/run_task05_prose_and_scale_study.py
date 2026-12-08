#!/usr/bin/env python3
"""Run the TextOnly64 paired study using the standard library."""

import argparse
from collections import Counter
from copy import deepcopy
import fcntl
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from thesis_methods import guideline_engine as engine
from thesis_methods.defect_detectors import action_class, redact
from thesis_methods.prose_benchmark import (
    FIELDS, MAX_TOOLS, STRATA, ProseBroker, agent_case, eligible_tools,
    engine_view, grounded_facts, parse_reading, regex_facts, safe_json,
    text_only_64, verify_benchmark, verify_quotes,
)
from thesis_methods.recovery_redecision import (
    ACTIONS, DIRECTIONS, EAU_UNITS, branch_proof, consistency_gate, paired_test,
)

DEST = ROOT / "experiments/task05_prose_and_scale"
BENCHMARK = DEST / "task05_prose64_benchmark.json"
TRACE = DEST / "task05_traces.jsonl"
SUMMARY = DEST / "task05_summary.json"
LOCK = Path("/tmp/thesis_gpu_infer.lock")
SEED = 319
MODELS = {
    "35B": ("http://127.0.0.1:8765", "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"),
    "4B": ("http://127.0.0.1:8766", "qwen3.5-4b"),
}
ARMS = (
    "Pure_Symbolic_Regex_No_LLM", "Plain_ReAct", "Free_Reflection_ReAct",
    "CPGPrompt_OneShot_ClosedTree", "Proposed_NeuroSymbolic_Counterfactual_Gated",
)
UNIT_TEXT = "\n".join(f"{section} {title}. {rules}" for section, title, rules in
                      (EAU_UNITS[pop] for pop in (engine.INITIAL, engine.REPEAT, engine.SURVEILLANCE,
                                                  engine.MANAGEMENT)))
GUIDANCE = """Use this EAU 2025 research endpoint for the current encounter.
""" + UNIT_TEXT + """
Output BIOPSY for definite sampling (including PI-RADS 4/5 in the initial pathway);
CONSIDER_BIOPSY for discretionary sampling; DEFER_AND_MONITOR for surveillance/follow-up;
NO_REPEAT_DIAGNOSTIC_BIOPSY for established higher-grade cancer without a new tissue
question; MRI_FIRST when an MRI must be obtained before the decision; UNKNOWN for an
action-changing gap or unresolved disagreement. Use strict less-than cutoffs.
For confirmed grade group 3–5 and an explicit management-changing tissue question,
use CONSIDER_BIOPSY. In active surveillance, MRI progression, PSA doubling time under
three years, or due confirmatory biopsy triggers BIOPSY. For low-risk surveillance with
stable low density and none of those triggers, use DEFER_AND_MONITOR. Otherwise a due
protocol biopsy triggers BIOPSY, and a known not-due protocol supports monitoring.
Do not infer not-due from silence. An MRI already performed whose report is restricted
is evidence of imaging, without evidence of the category.
"""
SLOT_GUIDANCE = """Read only the delivered documents. Use the newest applicable observation;
preserve competing same-encounter readings in arrays or separate citations. A rule-out,
attempt without cores, bladder procedure, or suspected cancer does not establish prostate
biopsy history. Distinguish no prior biopsy (both history slots false), negative prostate
cores (negative=true, positive=false) and biopsy-proven cancer (positive=true, negative=false).
Family history concerns prostate cancer in biological first-degree relatives. Unobtainable
history and an inconclusive exam are unknown. Respect the final contemporaneous exam over
a superseded preliminary impression. A validated assessment of post-negative combined
risk is distinct from a lone MRI score. Preserve explicit negative management/timing
statements and due confirmations. Record separate total PSA (ng/mL, ug/L equivalent) and
gland volume (mL or cc). Always use psa_ng_ml for the current total PSA.
Use psa_series only for separately dated PSA observations printed in the prose, as
YYYY-MM=number, rather than converting a single lab's document date into a trend. For psa_doubling_time,
use a stated number of years, or 3 as a lower-bound marker for a documented absence of a
short doubling time. Omit all unknown fields. Keep JSON concise.
"""
REACT = GUIDANCE + SLOT_GUIDANCE + """
You choose one named authorized tool if a report could help. If fetching, set fetch to that
tool, leave facts empty and give a brief rationale. For a fetch, decision is provisional. If final, set fetch to the empty string and
give the action, short reason, and observed facts, including calculated psad if possible.
"""
REFLECT = GUIDANCE + SLOT_GUIDANCE + """
Critique the initial assistant decision and rationale freely. Re-evaluate the encounter scope,
report disagreements, and what the prose supports. You may choose one remaining authorized
tool with fetch, or set fetch to the empty string to give your revised action, reason, and
observed facts, including calculated psad if possible. Keep facts empty when requesting a tool.
"""
TREE = SLOT_GUIDANCE + """
Fill the decision-tree slots in one pass. Include the observed psad, or calculate psad as total
PSA divided by prostate volume when both are available, rounded to four decimals. Use typed
booleans/numbers; when unresolved reports give different values put them in an array.
"""
GROUNDED = GUIDANCE + SLOT_GUIDANCE + """
Give your provisional decision, short reason, and the applicable branch ID. Then cite
evidence groups with report_id, a short exact contiguous evidence_quote, and readings as
'field=value' strings. Reuse one quote for multiple slots only when it supports all of them.
Use only verbatim substrings and current delivered reports. Cover all relevant reports,
including each source of a same-day conflict. Quote the statement (including negation,
history scope, dates and units), not a bare number or noun. For each PSA-series measurement,
include its month and number in the quote and encode e.g. 'psa_series=2025-01=5.4'.
Report density as psad only if it is explicitly written in a document. Otherwise cite the
separate numeric components; the verifier computes the ratio. MRI score can witness
mri_available. A long quote is useful only when a short one would lose the clinical scope.
"""
INVALID = "INVALID_OUTPUT"
BRANCHES = tuple(engine.SOURCE)
COST_KEYS = ("requests", "input_tokens", "output_tokens", "http_seconds", "lock_wait_seconds", "format_errors")


def obj_schema(properties, required=None):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else list(required),
            "additionalProperties": False}


def array_schema(items, maximum):
    return {"type": "array", "items": items, "maxItems": maximum}


def slot_schema():
    properties = {}
    for field in FIELDS:
        if field == "psa_series":
            properties[field] = array_schema({"type": "string", "maxLength": 28}, 6)
        else:
            typed = {"type": "boolean" if field in engine.BOOLEAN_FIELDS else "number"}
            properties[field] = {"anyOf": [typed, array_schema(typed, 5)]}
    return obj_schema(properties, required=())


SLOTS = slot_schema()
ACTION = {"enum": list(ACTIONS)}
REASON = {"type": "string", "maxLength": 155}
TREE_SCHEMA = obj_schema({"facts": SLOTS})
REACT_SCHEMA = obj_schema({"fetch": {"type": "string", "maxLength": 50},
                           "decision": ACTION, "reason": REASON, "facts": SLOTS})
GROUNDED_SCHEMA = obj_schema({
    "decision": ACTION, "reason": REASON, "branch": {"enum": list(BRANCHES)},
    "evidence": array_schema(obj_schema({
        "report_id": {"type": "string", "maxLength": 8},
        "evidence_quote": {"type": "string", "maxLength": 260},
        "readings": array_schema({"type": "string", "maxLength": 72}, 7),
    }), 20),
})


def _shape_ok(answer, schema):
    if not isinstance(answer, dict) or set(answer) != set(schema["required"]):
        return False
    if "facts" in answer and (not isinstance(answer["facts"], dict) or set(answer["facts"]) - set(FIELDS)):
        return False
    if "decision" in answer and (answer["decision"] not in ACTIONS or not isinstance(answer["reason"], str)):
        return False
    if "fetch" in answer and not isinstance(answer["fetch"], str):
        return False
    if "evidence" in answer and (answer["branch"] not in BRANCHES or not isinstance(answer["evidence"], list)):
        return False
    return True


class LocalCompletion:
    """Use completion usage from the pinned endpoint and lock each HTTP attempt."""

    def __init__(self, scale):
        self.base, self.model = MODELS[scale]
        self.opener = build_opener(ProxyHandler({}))

    def __call__(self, prompt, record, schema, max_tokens):
        messages = [{"role": "system", "content": prompt},
                    {"role": "user", "content": safe_json(record, separators=(",", ":"))}]
        payload = {"model": self.model, "messages": messages, "temperature": 0, "seed": SEED,
                   "stream": False, "max_tokens": max_tokens,
                   "chat_template_kwargs": {"enable_thinking": False},
                   "response_format": {"type": "json_schema",
                                       "json_schema": {"name": "task05", "strict": True, "schema": schema}}}
        data = safe_json(payload).encode("utf-8")
        request = Request(self.base + "/v1/chat/completions", data, {"Content-Type": "application/json"})
        receipt = dict.fromkeys(COST_KEYS, 0)
        receipt["transient_errors"] = []
        for attempt in range(3):
            waiting = monotonic()
            try:
                with LOCK.open("a+b") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    started = monotonic()
                    receipt["lock_wait_seconds"] += started - waiting
                    receipt["requests"] += 1
                    try:
                        with self.opener.open(request, timeout=180) as response:
                            body = response.read()
                    finally:
                        fcntl.flock(lock, fcntl.LOCK_UN)
                        receipt["http_seconds"] += monotonic() - started
                break
            except (HTTPError, URLError, TimeoutError) as error:
                if isinstance(error, HTTPError):
                    if error.code not in {408, 429, 500, 502, 503, 504}:
                        raise RuntimeError(f"Endpoint rejected Task 05 schema (HTTP {error.code})") from None
                    label = f"HTTP_{error.code}"
                else:
                    label = type(error).__name__
                receipt["transient_errors"].append(label)
                if attempt == 2:
                    raise RuntimeError(f"Endpoint unavailable after three attempts ({label})") from None
                sleep(2 ** attempt)
        wire = json.loads(body)
        if wire.get("model") != self.model:
            raise RuntimeError("Endpoint returned an unexpected model identity")
        usage = wire["usage"]
        receipt["input_tokens"] = usage["prompt_tokens"]
        receipt["output_tokens"] = usage["completion_tokens"]
        choice = wire["choices"][0]
        receipt["finish_reason"] = choice["finish_reason"]
        receipt["prompt_sha256"] = sha256(data).hexdigest()
        try:
            parsed = json.loads(choice["message"]["content"])
            if choice["finish_reason"] != "stop" or not _shape_ok(parsed, schema):
                raise ValueError("Unusable model response")
            return redact(parsed), receipt
        except (ValueError, TypeError, KeyError):
            receipt["format_errors"] = 1
            receipt["response_excerpt"] = redact(str(choice.get("message", {}).get("content", ""))[:600])
            return None, receipt


class OfflineCompletion:
    """Exercise all orchestration and schemas without sockets or scientific claims."""

    def __call__(self, prompt, record, schema, max_tokens):
        del prompt, max_tokens
        facts = regex_facts(record["documents"])
        action = branch_proof(engine_view(facts))["action"]
        if schema is TREE_SCHEMA:
            answer = {"facts": facts}
        elif schema is GROUNDED_SCHEMA:
            answer = {"decision": action, "reason": "Offline stub", "branch": "insufficient", "evidence": []}
        else:
            options = record["authorized_tools"]
            answer = {"decision": action, "reason": "Offline stub", "fetch": options[0] if options else "",
                      "facts": {} if options else facts}
        return answer, {**dict.fromkeys(COST_KEYS, 0), "simulated": True}


def clean_facts(slots):
    result = {}
    for key, raw in slots.items():
        if key not in FIELDS:
            continue
        readings = [parse_reading(key, item) for item in (raw if isinstance(raw, list) else [raw])]
        values = list(dict.fromkeys(item for item in readings if item is not None))
        if values:
            result[key] = values[0] if len(values) == 1 and key != "psa_series" else values
    return result


def _call(complete, prompt, broker, schema, max_tokens, requests, **extra):
    record = {**broker.model_view(), "slot_vocabulary": list(FIELDS), **extra}
    wire_schema = schema
    if schema is REACT_SCHEMA and not isinstance(complete, OfflineCompletion):
        wire_schema = obj_schema({**REACT_SCHEMA["properties"],
                                  "fetch": {"enum": ["", *record["authorized_tools"]]}})
    answer, receipt = complete(prompt, record, wire_schema, max_tokens)
    requests.append({**receipt, "stage": ("provenance_extraction" if schema is GROUNDED_SCHEMA else
                                         "closed_tree_extraction" if schema is TREE_SCHEMA else
                                         "reflection" if prompt == REFLECT else "react"),
                     "visible_report_ids": [doc["report_id"] for doc in record["documents"]],
                     "authorized_tools": record["authorized_tools"], "output": answer})
    return answer


def _cost(requests, seconds):
    return {**{key: sum(request.get(key, 0) for request in requests) for key in COST_KEYS},
            "wall_seconds": seconds}


def _finish(broker, requests, started, decision, reason, facts, *, inherited=None, **details):
    seconds = monotonic() - started
    incremental = _cost(requests, seconds)
    cost = {key: value + (inherited["cost"][key] if inherited else 0) for key, value in incremental.items()}
    return {"decision": decision, "reason": reason, "facts": facts, "tools": deepcopy(broker.calls),
            "invalid_tool_requests": broker.invalid_requests, "requests": requests, "cost": cost,
            "incremental_cost": incremental, **details}


def react(public, complete, plain=None):
    broker, requests, started = ProseBroker(public), [], monotonic()
    extra = {}
    if plain is not None:
        for call in plain["tools"]:
            if not broker.fetch(call["tool"]):
                raise ValueError("Arm 1 replay exceeded the inherited authorization")
        extra["prior_judgment"] = {key: plain[key] for key in ("decision", "reason")}
    inherited_tools = len(broker.calls)
    for _ in range(MAX_TOOLS - inherited_tools + 1):
        answer = _call(complete, REFLECT if plain is not None else REACT,
                       broker, REACT_SCHEMA, 570, requests, **extra)
        if answer is None or not answer["fetch"]:
            break
        if not broker.fetch(answer["fetch"]):
            answer = None
            break
    if answer is None:
        return _finish(broker, requests, started, INVALID, "Unusable completion or tool request.", {},
                       inherited=plain, inherited_tools=inherited_tools)
    return _finish(broker, requests, started, answer["decision"], answer["reason"], clean_facts(answer["facts"]),
                   inherited=plain, inherited_tools=inherited_tools)


def fixed_tree(public, complete=None):
    broker, requests, started = ProseBroker(public), [], monotonic()
    for tool in broker.options()[:MAX_TOOLS]:
        broker.fetch(tool)
    if complete is None:
        facts = regex_facts(broker.documents)
    else:
        answer = _call(complete, TREE, broker, TREE_SCHEMA, 505, requests)
        if answer is None:
            return _finish(broker, requests, started, INVALID, "Unusable extraction.", {})
        facts = clean_facts(answer["facts"])
    # Shared endpoint rules; no dossier text and no patient components enter a
    # downstream model or trigger arithmetic in the CPGPrompt-style arm.
    proof = branch_proof(engine_view(facts))
    return _finish(broker, requests, started, proof["action"], "Fixed EAU research tree.", facts, proof=proof)


def _gate(answer, proof):
    """Gate the provisional branch/action and render the verified proof if needed."""
    expected = proof["action"]
    direction = action_class(expected)
    branches = {item["branch"] for item in proof["paths"] if item["action"] == expected}
    # Branch-check states are computed by the engine. The model supplies its
    # own action, branch certificate and original free-text rationale.
    candidate = {}
    if answer is not None:
        candidate = {
            "decision": answer["decision"], "reason": answer["reason"],
            "reason_direction": action_class(answer["decision"]),
            "proof_branches": [] if expected == "UNKNOWN" and answer["branch"] == "insufficient"
            else [answer["branch"]],
            "branch_checks": {key: ("SATISFIED" if key == direction else
                                    "UNKNOWN" if expected == "UNKNOWN" else "VIOLATED")
                              for key in DIRECTIONS},
        }
    blockers = {field: "unresolved after authorized search" for field in proof["missing"]}
    verified = consistency_gate(candidate, proof, blockers)
    verified["matching_branches"] = sorted(branches)
    return verified


def _proof_reason(proof):
    if proof["action"] == "UNKNOWN":
        open_items = [*(f"{field} (missing)" for field in proof["missing"]),
                      *(f"{field} (conflict)" for field in proof["conflicts"])]
        return "The delivered evidence leaves the action unresolved: " + ", ".join(open_items) + "."
    paths = {(path["branch"], path["section"], path["strength"]) for path in proof["paths"]}
    citations = [f"{branch}, EAU 2025 §{section} ({strength})" for branch, section, strength in sorted(paths)]
    return f"{proof['action']} follows the verified branch evidence: " + "; ".join(citations) + "."


def proposed(public, complete):
    broker, requests, started = ProseBroker(public), [], monotonic()
    ledger, rejected, stages = [], [], []
    candidate = None
    for stage in range(MAX_TOOLS + 1):
        answer = _call(complete, GROUNDED, broker, GROUNDED_SCHEMA, 1600, requests,
                       branch_vocabulary=list(BRANCHES))
        if answer is not None:
            candidate = answer
            accepted, failures = verify_quotes(answer["evidence"], broker.documents)
            # Keep earlier valid observations when re-extraction simply omits
            # them. New supported readings replace a source's earlier reading
            # for that field, while different reports stay independent.
            updated = {(item["report_id"], item["field"]) for item in accepted if item["field"] != "psa_series"}
            ledger = [item for item in ledger if (item["report_id"], item["field"]) not in updated]
            ledger.extend(item for item in accepted if item not in ledger)
            rejected.extend({**item, "stage": stage} for item in failures)
        facts, derived = grounded_facts(ledger, broker.documents)
        proof = branch_proof(engine_view(facts))
        options, impacting = eligible_tools(facts, broker.options())
        stages.append({"action_from_proof": proof["action"], "blocking_fields": proof["missing"],
                       "conflicts": proof["conflicts"], "derived": derived, "eligible_tools": impacting,
                       "candidate_action": answer["decision"] if answer else None})
        if not options:
            break
        if not broker.fetch(options[0]):
            raise ValueError("The selected recovery tool is not authorized")
    if candidate is None:
        return _finish(broker, requests, started, INVALID, "Unusable quote extraction.", facts,
                       proof=proof, stages=stages, accepted_claims=ledger, rejected_claims=rejected,
                       fast_path=False, gate={"status": "format_failure"})
    gate = _gate(candidate, proof)
    fast = (len(stages) == 1 and not rejected and not proof["missing"] and not proof["conflicts"]
            and proof["action"] != "UNKNOWN" and gate["status"] == "accepted")
    return _finish(broker, requests, started, gate["decision"], _proof_reason(proof), facts,
                   proof=proof, gate=gate, fast_path=fast, stages=stages,
                   accepted_claims=ledger, rejected_claims=rejected)


def _atoms(facts):
    return {(key, value) for key, readings in facts.items()
            for value in (readings if isinstance(readings, list) else [readings])}


def _equal_atom(first, second):
    if first[0] != second[0]:
        return False
    a, b = first[1], second[1]
    if type(a) in (int, float) and type(b) in (int, float):
        tolerance = 0.00005 if first[0] == "psad" else 1e-7
        return isclose(a, b, rel_tol=0, abs_tol=tolerance)
    return type(a) is type(b) and a == b


def evaluate(case, model, arm, result, fingerprint, *, simulated):
    truth = case["eval_ground_truth"]
    target = truth["reference_action"]
    gold, predicted = _atoms(truth["facts"]), _atoms(result["facts"])
    unmatched = sorted(gold)
    matching, extra = [], []
    for claim in sorted(predicted):
        item = next((item for item in unmatched if _equal_atom(claim, item)), None)
        if item is not None:
            matching.append(claim)
            unmatched.remove(item)
        else:
            extra.append(claim)
    called = {event["tool"] for event in result["tools"]}
    critical = set(truth["impacting_tools"])
    actual = result["decision"]
    return {"case_id": case["case_id"], "stratum": case["stratum"], "model": model, "arm": arm,
            "protocol_sha256": fingerprint, "simulated": simulated, "reference_action": target,
            "correct": actual == target, "direction_correct": actual != INVALID and
            action_class(actual) == action_class(target),
            **result,
            "score": {"appropriate_unknown": actual == target == "UNKNOWN",
                      "false_unknown": actual == "UNKNOWN" and target != "UNKNOWN",
                      "missed_unknown": target == "UNKNOWN" and actual != "UNKNOWN",
                      "slot_true_positive": len(matching), "slot_false_positive": len(extra),
                      "slot_false_negative": len(unmatched), "slot_extra": extra, "slot_missing": unmatched,
                      "impacting_recovered": len(called & critical), "impacting_available": len(critical),
                      "nonimpacting_calls": len(called - critical),
                      "wasted_calls": len(called - critical) + len(result["invalid_tool_requests"])}}


def _ratio(num, den):
    return num / den if den else None


def _metrics(rows):
    score = Counter()
    for row in rows:
        score.update({key: value for key, value in row["score"].items() if type(value) in (int, bool)})
    tp, fp, fn = (score[f"slot_{status}"] for status in ("true_positive", "false_positive", "false_negative"))
    correct = sum(row["correct"] for row in rows)
    direction = sum(row["direction_correct"] for row in rows)
    unknown = sum(row["reference_action"] == "UNKNOWN" for row in rows)
    request_time = {key: round(sum(row["cost"][key] for row in rows), 4)
                    for key in (*COST_KEYS, "wall_seconds")}
    incremental = {key: round(sum(row["incremental_cost"][key] for row in rows), 4)
                   for key in (*COST_KEYS, "wall_seconds")}
    return {"n": len(rows), "strict_correct": correct, "strict_accuracy": _ratio(correct, len(rows)),
            "direction_correct": direction, "direction_accuracy": _ratio(direction, len(rows)),
            "slot_f1_micro": _ratio(2 * tp, 2 * tp + fp + fn), "slot_precision": _ratio(tp, tp + fp),
            "slot_recall": _ratio(tp, tp + fn), "hallucination_rate": _ratio(fp, tp + fp),
            "reference_unknown": unknown, "appropriate_unknown_rate": _ratio(score["appropriate_unknown"], unknown),
            "false_unknown_rate": _ratio(score["false_unknown"], len(rows) - unknown),
            "impacting_tool_recall": _ratio(score["impacting_recovered"], score["impacting_available"]),
            "tool_calls": sum(len(row["tools"]) for row in rows),
            "invalid_tool_requests": sum(len(row["invalid_tool_requests"]) for row in rows),
            "invalid_final_outputs": sum(row["decision"] == INVALID for row in rows),
            "fast_paths": sum(row.get("fast_path", False) for row in rows),
            "gate_status": dict(Counter(row["gate"]["status"] for row in rows if "gate" in row)),
            "rejected_claims": dict(Counter(claim["reason"] for row in rows for claim in row.get("rejected_claims", ()))),
            **score, "cost": request_time, "incremental_cost": incremental}


def summarize(rows, cases, fingerprint, simulated, seconds):
    comparisons = (
        (("35B", ARMS[4]), ("35B", ARMS[3])),
        (("35B", ARMS[4]), ("model_free", ARMS[0])),
        (("4B", ARMS[4]), ("35B", ARMS[1])),
        (("4B", ARMS[4]), ("35B", ARMS[2])),
        (("35B", ARMS[4]), ("4B", ARMS[4])),
    )
    grouped_metrics, paired = {}, {}
    for group in ("Overall_64", *STRATA):
        groups = {}
        for row in rows:
            if group == "Overall_64" or row["stratum"] == group:
                groups.setdefault((row["model"], row["arm"]), []).append(row)
        grouped_metrics[group] = {f"{model}/{arm}": _metrics(items) for (model, arm), items in groups.items()}
        paired[group] = []
        for proposed_arm, comparator in comparisons:
            if proposed_arm not in groups or comparator not in groups:
                continue
            paired[group].append({"proposed": "/".join(proposed_arm), "comparator": "/".join(comparator),
                                  **paired_test(groups[proposed_arm], groups[comparator])})
    return {"study": "TextOnly64", "protocol_sha256": fingerprint, "simulated": simulated,
            "reference_consistency": {"matched": len(cases), "total": len(cases)},
            "reference_actions": dict(Counter(c["eval_ground_truth"]["reference_action"] for c in cases)),
            "episodes": {"model_free": sum(row["model"] == "model_free" for row in rows),
                         "llm": sum(row["model"] != "model_free" for row in rows), "total": len(rows)},
            "configuration": {"temperature": 0, "seed": SEED, "enable_thinking": False,
                              "response_format": "json_schema", "patient_tool_budget": MAX_TOOLS,
                              "token_source": "completion_usage", "models": MODELS},
            "distinct_live_cost": {key: round(sum(row["incremental_cost"][key] for row in rows), 4)
                                   for key in (*COST_KEYS, "wall_seconds")},
            "invocation_wall_seconds": round(seconds, 4),
            "metrics": grouped_metrics, "paired_strict_accuracy": paired}


def _fingerprint(benchmark):
    sources = (Path(__file__), ROOT / "src/thesis_methods/prose_benchmark.py",
               ROOT / "src/thesis_methods/guideline_engine.py", ROOT / "src/thesis_methods/recovery_redecision.py",
               ROOT / "src/thesis_methods/defect_detectors.py")
    return sha256(benchmark.encode() + b"".join(path.read_bytes() for path in sources)).hexdigest()


def run(simulated, restart=False, smoke=False):
    started = monotonic()
    cases = text_only_64()
    verify_benchmark(cases)
    benchmark = safe_json({"name": "TextOnly64", "cases": cases}, indent=2) + "\n"
    fingerprint = _fingerprint(benchmark)
    key = lambda row: (row["case_id"], row["model"], row["arm"])
    rows = {}
    if not simulated and not smoke:
        DEST.mkdir(parents=True, exist_ok=True)
        if restart:
            TRACE.write_text("", encoding="utf-8")
        if TRACE.exists():
            for line in TRACE.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["simulated"] or row["protocol_sha256"] != fingerprint:
                    raise ValueError("Trace belongs to another protocol; use --restart for a fresh live run")
                if key(row) in rows:
                    raise ValueError("Duplicate episode in checkpoint")
                rows[key(row)] = row
        BENCHMARK.write_text(benchmark, encoding="utf-8")

    def execute(case, scale, arm, make):
        identity = case["case_id"], scale, arm
        if identity not in rows:
            result = evaluate(case, scale, arm, make(), fingerprint, simulated=simulated)
            rows[identity] = result
            if not simulated and not smoke:
                with TRACE.open("a", encoding="utf-8") as trace:
                    trace.write(safe_json(result, separators=(",", ":")) + "\n")
        return rows[identity]

    transports = {scale: OfflineCompletion() if simulated else LocalCompletion(scale) for scale in MODELS}
    panel = cases[:1] if smoke else cases
    for i, case in enumerate(panel, 1):
        public = agent_case(case)
        execute(case, "model_free", ARMS[0], lambda: fixed_tree(public))
        # Reconstruct the previous arm state from an isolated result on resume.
        for scale, complete in transports.items():
            plain = execute(case, scale, ARMS[1], lambda: react(public, complete))
            execute(case, scale, ARMS[2], lambda: react(public, complete, {
                k: plain[k] for k in ("decision", "reason", "tools", "cost")
            }))
            execute(case, scale, ARMS[3], lambda: fixed_tree(public, complete))
            execute(case, scale, ARMS[4], lambda: proposed(public, complete))
        if not simulated and not smoke:
            print(f"{i}/{len(panel)} cases, {len(rows)} episodes checkpointed", flush=True)
    if smoke:
        print(safe_json([{k: row[k] for k in ("model", "arm", "decision", "cost", "facts", "requests")}
                         for row in rows.values()], indent=2))
        return
    if len(rows) != len(cases) * (1 + 4 * len(MODELS)):
        raise ValueError("Incomplete factorial")
    summary = summarize(list(rows.values()), cases, fingerprint, simulated, monotonic() - started)
    if not simulated:
        SUMMARY.write_text(safe_json(summary, indent=2) + "\n", encoding="utf-8")
    print(safe_json({k: summary[k] for k in ("study", "simulated", "reference_consistency", "episodes",
                                            "distinct_live_cost")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Offline checks; never writes live artifacts")
    mode.add_argument("--smoke", action="store_true", help="Live transport check on one case; no artifact writes")
    parser.add_argument("--restart", action="store_true", help="Replace this task's existing live trace")
    args = parser.parse_args()
    if args.restart and (args.dry_run or args.smoke):
        parser.error("--restart applies only to a full live run")
    run(args.dry_run, args.restart, args.smoke)


if __name__ == "__main__":
    main()
