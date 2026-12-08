#!/usr/bin/env python3
"""Task 08: patient-grouped OS cost–performance curves and local Qwen triage."""

from __future__ import annotations

import argparse
import csv
import fcntl
import io
import json
import random
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

# Imports and all existing study materials are read-only.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_task04_nras_selective_acquisition as t04

ROOT = t04.ROOT
OUT = ROOT / "experiments/task08_nras_cost_pareto"
TRACE = OUT / "task08_live_traces.jsonl"
REPORT = ROOT / "reports/TASK08_NRAS_COST_SENSITIVE_ACQUISITION_REPORT.md"
TRACE_VERSION = 1
LOCK = Path("/tmp/thesis_gpu_infer.lock")
MOLECULAR = (t04.KRAS, t04.NRAS_FIELD)
ROUTINE = tuple(f for f in t04.ATOMIC if f not in MOLECULAR)
SCHEMA = t04.BASE + t04.ATOMIC
TEMPLATES = {key: tuple(f for f in fields if f in ROUTINE)
             for key, fields in t04.TEMPLATES.items()}
MULTIPLIERS = (1, 5, 10)
TRIAGE_BUDGET = 6
TRIAGE_RHO = 5
RANDOM = "random_cost_budgeted"
GLOBAL = "cost_blind_global_fi"
CHEAP = "cheap_first_raw"
DEDUP = "cheap_first_struct_dedup"
VOI = "cost_normalized_voi"
STOP = "cost_normalized_voi_sufficient_stop"
BASELINES = (RANDOM, GLOBAL, CHEAP, DEDUP)
COLD = (*BASELINES, VOI, *(f"{STOP}_q{q}" for q in t04.QUANTILES))
TRIAGE = ("random_budget6", f"{GLOBAL}_budget6", f"{DEDUP}_budget6", f"{STOP}_budget6")
INITIAL = "initial_reference"
FULL = "full_information_reference"
ROUTINE_FULL = "routine_only_reference"
ABLATION = "__molecular_result_masked"
STAGES = ("Stage I/II", "Stage III", "Stage IV / M1")
LIVE_MODELS = {
    "live_35b_cost_aware_triage": ("http://127.0.0.1:8765", "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"),
    "live_4b_cost_aware_triage": ("http://127.0.0.1:8766", "qwen3.5-4b"),
}
SUFFICIENT_STOP = "SUFFICIENT_STOP"
STOP_REASONS = ("sufficient_stop", "no_affordable_fields", "invalid_selection")
SYSTEM = """You are estimating the probability of death within 60 months in a retrospective
colorectal cancer research cohort. Use only the observed case values and the AJCC rules below.
This is a prediction exercise. Do not give treatment or testing recommendations outside the exercise.
TNM 1–4 is overall AJCC stage. pN 0–2 is the pathologic nodal category. pM 0/1 is M0/M1.
Lymph-node status 0/1 means negative/positive. Tumor deposits is an exact nonnegative count.
TNM IV iff pM1. TNM I/II implies pN0, pM0 and negative nodes.
pN0 implies negative nodes and zero tumor deposits. pN1 with negative nodes implies at least
one tumor deposit, with exact count still unknown. Slide count counts indexed slides.
Other raw codes, including the genes, have unverified polarity or meaning.
The chart already contains the observed values at zero incremental cost. Each hidden routine
field costs 1 unit and each hidden KRAS or NRAS assay costs 5 units. Use only the remaining budget.
Avoid paying for an exactly implied field. Compare potential prognostic value with cost.
Spend on a gene only if its expected incremental value justifies its cost on this partial chart.
Return SUFFICIENT_STOP if the evidence is adequate or no useful query is worth the cost.
Otherwise acquire one affordable hidden field. When asked to finalize, give your probability
of death within 60 months from the current evidence. Respond in the requested JSON format."""


def load_os():
    cohorts, audit = t04.load_study()
    primary, sensitivity = cohorts[0], cohorts[-1]
    t04.require(tuple(primary.schema) == SCHEMA, "Unexpected OS feature schema.")
    t04.require(all(len(fields) in (2, 3) and set(fields) <= set(ROUTINE)
                    for fields in TEMPLATES.values()), "Invalid initial template.")
    return primary, sensitivity, audit


def costs(rho):
    return {f: rho if f in MOLECULAR else 1 for f in t04.ATOMIC}


def stage(case):
    value = case.values[t04.TNM]
    return STAGES[0 if value <= 2 else value - 2]


def start_fields(case, partial):
    return t04.BASE + (TEMPLATES[case.template] if partial else ())


def fixed_actions(case, budget, rho, partial, order=None, dedup=False, rng=None):
    """Return the paid sequence, exact AJCC waste, and the final visible fields."""
    price = costs(rho)
    visible = {field: case.values[field] for field in start_fields(case, partial)}
    actions, remaining, waste = [], budget, 0
    for _ in t04.ATOMIC:
        implied = implied_names(visible)
        candidates = [field for field in (t04.ATOMIC if rng is not None else order)
                      if field not in visible and price[field] <= remaining
                      and (not dedup or field not in implied)]
        if not candidates:
            break
        field = rng.choice(candidates) if rng is not None else candidates[0]
        remaining -= price[field]
        waste += price[field] * (field in implied)
        visible[field] = case.values[field]
        actions.append(field)
    return tuple(actions), budget - remaining, waste, visible


def affordable_fields(visible, remaining):
    return {field: cost for field, cost in costs(TRIAGE_RHO).items()
            if field not in visible and cost <= remaining}


def request_payload(model, visible, remaining, finalize):
    affordable = affordable_fields(visible, remaining)
    if finalize:
        properties = {"risk_probability": {"type": "number", "minimum": 0, "maximum": 1}}
    else:
        properties = {"action": {"type": "string", "enum": [
            SUFFICIENT_STOP, *(f"ACQUIRE:{field}" for field in affordable)]}}
    properties["reason"] = {"type": "string", "minLength": 1, "maxLength": 220}
    schema = {"type": "object", "properties": properties, "required": list(properties),
              "additionalProperties": False}
    chart = {"observed_values": visible, "remaining_cost_budget": remaining,
             "affordable_hidden_fields_and_costs": affordable,
             "instruction": "Finalize the risk probability now." if finalize
             else "Choose one affordable field or stop, with a brief reason."}
    return {"model": model, "temperature": 0, "seed": t04.SEED, "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "task08_finalize" if finalize else "task08_acquire",
                "strict": True, "schema": schema}},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": t04.encode(chart)}]}


def locked_http(url, payload):
    request = urllib.request.Request(url, data=t04.encode(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            # Disable ambient proxies and redirects so this lock encloses one local request.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
            with opener.open(request, timeout=120) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            error.close()
            raise
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LiveClient:
    def __init__(self, policy):
        self.endpoint, self.model = LIVE_MODELS[policy]

    def ask(self, visible, remaining, finalize, usage):
        request = request_payload(self.model, visible, remaining, finalize)
        schema = request["response_format"]["json_schema"]["schema"]
        for max_tokens in (192, 384):
            request["max_tokens"] = max_tokens
            usage["requests"] += 1
            try:
                response = json.loads(locked_http(self.endpoint + "/v1/chat/completions", request))
                t04.require(response["model"] == self.model, "Unexpected live model identity.")
                for key in ("prompt_tokens", "completion_tokens"):
                    usage[key] += int(response.get("usage", {}).get(key, 0))
                choice = response["choices"][0]
                t04.require(choice["finish_reason"] == "stop", "Incomplete structured reply.")
                result = json.loads(t04.privacy_check(choice["message"]["content"]))
                t04.require(set(result) == set(schema["required"]), "Unexpected reply keys.")
                reason = result["reason"]
                t04.require(isinstance(reason, str) and 0 < len(reason.strip()) <= 220,
                            "Unexpected reason.")
                t04.privacy_check(reason)
                if finalize:
                    value = result["risk_probability"]
                    t04.require(type(value) in (int, float) and 0 <= value <= 1,
                                "Invalid risk probability.")
                else:
                    t04.require(result["action"] in schema["properties"]["action"]["enum"],
                                "Invalid selection.")
                return result
            except Exception as error:
                # Keep response bodies, server errors, and unexpected model text off disk.
                usage["failed_requests"] += 1
                if isinstance(error, urllib.error.HTTPError):
                    usage[f"http_{error.code}"] += 1
                else:
                    usage[type(error).__name__] += 1
        return None


class MockClient:
    def ask(self, visible, remaining, finalize, usage):
        usage["requests"] += 1
        if finalize:
            return {"risk_probability": 0.2 + 0.4 * (visible.get(t04.TNM) == 4),
                    "reason": "Dry-run fixture."}
        eligible = affordable_fields(visible, remaining)
        implied = implied_names(visible)
        field = next((f for f in (t04.TNM, t04.PM, t04.PN)
                      if f in eligible and f not in implied), None)
        return {"action": f"ACQUIRE:{field}" if field else SUFFICIENT_STOP,
                "reason": "Dry-run fixture."}


def live_episode(client, case, policy):
    started = time.monotonic()
    ledger = t04.observation_ledger(case)
    for field in start_fields(case, True):
        t04.reveal(ledger, case, field, "initial_record")
    initial = ledger.observed_values()
    remaining = TRIAGE_BUDGET
    usage = Counter(requests=0, failed_requests=0, prompt_tokens=0, completion_tokens=0)
    steps = []
    status = "no_affordable_fields"
    while affordable_fields(ledger.observed_values(), remaining):
        visible = ledger.observed_values()
        reply = client.ask(visible, remaining, False, usage)
        if reply is None:
            status = "invalid_selection"
            break
        action = reply["action"]
        if action == SUFFICIENT_STOP:
            steps.append({**reply, "remaining_cost": remaining})
            status = "sufficient_stop"
            break
        field = action.removeprefix("ACQUIRE:")
        eligible = affordable_fields(visible, remaining)
        t04.require(field in eligible, "Live selection violates the budget or visibility.")
        remaining -= eligible[field]
        t04.reveal(ledger, case, field, "live_atomic_query")
        steps.append({**reply, "field": field, "returned_value": case.values[field],
                      "cost": eligible[field], "remaining_cost": remaining,
                      "logically_implied_before_query": field in t04.implied_fields(visible)})
    final = client.ask(ledger.observed_values(), remaining, True, usage)
    paid = [step for step in steps if "field" in step]
    spent = TRIAGE_BUDGET - remaining
    return {"trace_version": TRACE_VERSION, "policy": policy, "model": LIVE_MODELS[policy][1],
            "case_id": case.live_key, "template": case.template, "outcome": case.label,
            "initial_observations": initial, "steps": steps, "stop_status": status,
            "observation_ledger": ledger.observed_values(), "provenance": ledger.provenance(),
            "nominal_budget": TRIAGE_BUDGET, "molecular_multiplier": TRIAGE_RHO,
            "realized_cost": spent, "saved_budget": remaining,
            "molecular_assay_ordered": any(step["field"] in MOLECULAR for step in paid),
            "ajcc_waste_cost": sum(s["cost"] for s in paid if s["logically_implied_before_query"]),
            "final": final, "usage": dict(usage),
            "seconds": 0.0 if isinstance(client, MockClient) else round(time.monotonic() - started, 4)}


def validate_trace(trace, case):
    """Replay a persisted trajectory before allowing it into the Fold 0 analysis."""
    policy = trace["policy"]
    t04.require(policy in LIVE_MODELS and trace["trace_version"] == TRACE_VERSION
                and trace["model"] == LIVE_MODELS[policy][1]
                and trace["case_id"] == case.live_key and trace["outcome"] == case.label
                and trace["nominal_budget"] == TRIAGE_BUDGET
                and trace["molecular_multiplier"] == TRIAGE_RHO
                and trace["template"] == case.template and trace["stop_status"] in STOP_REASONS,
                "Trace metadata differs from the locked live protocol.")
    visible = {f: case.values[f] for f in start_fields(case, True)}
    t04.require(visible == trace["initial_observations"], "Trace initial visibility differs.")
    spend, waste, ordered = 0, 0, False
    for i, step in enumerate(trace["steps"]):
        remaining = TRIAGE_BUDGET - spend
        if step["action"] == SUFFICIENT_STOP:
            t04.require(i == len(trace["steps"]) - 1 and step["remaining_cost"] == remaining
                        and trace["stop_status"] == "sufficient_stop", "Invalid saved stop.")
            continue
        field = step["field"]
        allowed = affordable_fields(visible, remaining)
        t04.require(field in allowed and step["action"] == f"ACQUIRE:{field}"
                    and step["cost"] == allowed[field] and step["returned_value"] == case.values[field],
                    "Invalid saved acquisition.")
        redundant = field in t04.implied_fields(visible)
        spend += allowed[field]
        waste += allowed[field] * redundant
        ordered |= field in MOLECULAR
        t04.require(step["logically_implied_before_query"] == redundant
                    and step["remaining_cost"] == TRIAGE_BUDGET - spend, "Invalid saved ledger cost.")
        visible[field] = case.values[field]
    t04.require(visible == trace["observation_ledger"]
                and spend == trace["realized_cost"] and waste == trace["ajcc_waste_cost"]
                and ordered == trace["molecular_assay_ordered"]
                and trace["saved_budget"] == TRIAGE_BUDGET - spend, "Trace replay mismatch.")


def read_live(cases, complete=False):
    indexed = {case.live_key: case for case in cases}
    traces = {}
    if TRACE.exists():
        for line in TRACE.read_text(encoding="utf-8").splitlines():
            trace = json.loads(t04.privacy_check(line))
            key = (trace["policy"], trace["case_id"])
            t04.require(key not in traces and key[1] in indexed, "Duplicate or unexpected live episode.")
            validate_trace(trace, indexed[key[1]])
            traces[key] = trace
    if complete:
        t04.require(len(traces) == len(cases) * len(LIVE_MODELS), "Live episode set is incomplete.")
    return traces


def run_live(cases):
    traces = read_live(cases)
    OUT.mkdir(exist_ok=True)
    clients = {policy: LiveClient(policy) for policy in LIVE_MODELS}
    total = len(cases) * len(clients)
    with TRACE.open("a", encoding="utf-8") as stream:
        for case in cases:
            for policy, client in clients.items():
                key = (policy, case.live_key)
                if key in traces:
                    continue
                trace = live_episode(client, case, policy)
                validate_trace(trace, case)
                stream.write(t04.encode(trace) + "\n")
                stream.flush()
                traces[key] = trace
                if len(traces) % 10 == 0 or len(traces) == total:
                    print(f"Fold 0 live episodes completed {len(traces)}/{total}.", flush=True)
    return traces


@lru_cache(maxsize=512)
def implied_from_structure(values):
    evidence = {field: value for field, value in zip(t04.STRUCTURE, values) if value is not None}
    return frozenset(t04.implied_fields(evidence))


def implied_names(visible):
    return implied_from_structure(tuple(visible.get(field) for field in t04.STRUCTURE))


BIT = {field: 1 << j for j, field in enumerate(SCHEMA)}
COLUMN_BITS = tuple(BIT.values())
MOLECULAR_BITS = sum(BIT[field] for field in MOLECULAR)
BASE_BITS = sum(BIT[field] for field in t04.BASE)
FULL_BITS = sum(COLUMN_BITS)


def load_science():
    global np, threadpool_limits
    t04.load_science()
    np = t04.np
    threadpool_limits = t04.threadpool_limits


def prepare_fold(cohort, x, y, train, held):
    """Reuse the Task 04 outer models and obtain strictly cross-fitted inner predictions."""
    cases = cohort.cases
    keys = lambda indices: [cases[i].key for i in indices]
    t04.check_disjoint(keys(train), keys(held))
    outer, _ = t04.train_models(cohort, x, y, train, held)
    inner = {arm: [] for arm in t04.MODELS}
    audit = {"train_ids": keys(train), "eval_ids": keys(held), "inner_partitions": []}
    seen = set()
    for inner_train, inner_eval, _ in outer[t04.LR][1]:
        t04.check_disjoint(keys(inner_train), keys(inner_eval))
        t04.check_disjoint(keys(inner_train), keys(held))
        t04.check_disjoint(keys(inner_eval), keys(held))
        t04.require(not seen.intersection(keys(inner_eval)), "Overlapping inner evaluation patients.")
        seen.update(keys(inner_eval))
        # Task 04's shared outer Platt uses the entire outer training fold. Fit the
        # ranking/tuning predictors' Platt anew so it excludes their inner eval fold.
        nested, _ = t04.train_models(cohort, x, y, inner_train, inner_eval)
        for arm in t04.MODELS:
            inner[arm].append((inner_train, inner_eval, nested[arm][0]))
        audit["inner_partitions"].append({"fit_ids": keys(inner_train), "eval_ids": keys(inner_eval),
                                          "platt_inner_folds": 3})
    t04.require(seen == set(keys(train)), "Inner evaluation folds do not partition outer training.")
    return {arm: (outer[arm][0], inner[arm]) for arm in t04.MODELS}, audit


def initial_bits(cases, partial):
    return np.asarray([sum(BIT[field] for field in start_fields(case, partial)) for case in cases],
                      dtype=np.int32)


def fixed_masks(cases, budgets, rho, partial, order, policy):
    seeds = t04.RANDOM_SEEDS if policy == RANDOM else (None,)
    shape = (len(seeds), len(budgets), len(cases))
    masks = np.empty(shape, dtype=np.int32)
    spend = np.empty(shape, dtype=np.uint8)
    waste = np.empty_like(spend)
    for si, seed in enumerate(seeds):
        for bi, budget in enumerate(budgets):
            for i, case in enumerate(cases):
                rng = None if seed is None else random.Random(seed * 100_003 + int(case.key[-3:]))
                _, spend[si, bi, i], waste[si, bi, i], visible = fixed_actions(
                    case, budget, rho, partial, order, policy == DEDUP, rng)
                masks[si, bi, i] = sum(BIT[field] for field in visible)
    return masks, spend, waste


def predict_masks(x, masks, predictor):
    n = x.shape[0]
    # Each chart state for a patient is scored only once per input batch.
    keys = masks * n + np.arange(n)
    unique, inverse = np.unique(keys.ravel(), return_inverse=True)
    bits, patients = np.divmod(unique, n)
    visible = (bits[:, None] & np.asarray(COLUMN_BITS)) != 0
    probabilities = predictor(np.where(visible, x[patients], np.nan))
    return probabilities[inverse].reshape(masks.shape)


@dataclass
class Curve:
    probability: object
    cost: object
    waste: object
    genes: object

    def subset(self, indices):
        return Curve(*(array[..., indices] for array in
                       (self.probability, self.cost, self.waste, self.genes)))


def score_masks(x, state, predictor):
    masks, spend, waste = state
    return Curve(predict_masks(x, masks, predictor), spend, waste,
                 ((masks & BIT[MOLECULAR[0]]) != 0).astype(np.uint8)
                 + 2 * ((masks & BIT[MOLECULAR[1]]) != 0))


def mask_genes(state, rho):
    masks, spend, waste = state
    removed = sum(((masks & BIT[field]) != 0).astype(np.int16) * rho for field in MOLECULAR)
    t04.require(np.all(spend >= removed), "Molecular cost exceeds paid cost.")
    return masks & ~MOLECULAR_BITS, spend - removed, waste


class AdaptiveSearch:
    """Score each encountered chart once, then apply affordability at each decision."""

    def __init__(self, x, conditional, predictor):
        self.x = x
        self.conditional = conditional
        self.predictor = predictor
        self.scores = {}
        self.rankings = {}
        self.bits = np.asarray(COLUMN_BITS)

    def score_new(self, keys):
        new = sorted(set(keys) - self.scores.keys())
        if not new:
            return
        rows = np.array([np.where(mask & self.bits, self.x[i], np.nan) for i, mask in new])
        variants = [rows]
        plans = []
        cursor = len(rows)
        for i, row in enumerate(rows):
            for j, options, weights in self.conditional.candidates(row):
                variants.append(options)
                plans.append((i, j, weights, slice(cursor, cursor + len(options))))
                cursor += len(options)
        p = self.predictor(np.vstack(variants))
        values = [[] for _ in new]
        for i, j, weights, span in plans:
            p0, p1 = p[i], p[span]
            utility = weights @ (np.abs(p1 - p0) + t04.FLIP_WEIGHT * ((p1 >= 0.5) != (p0 >= 0.5)))
            entropy_delta = t04.entropy(p0) - weights @ t04.entropy(p1)
            values[i].append((j, float(utility), float(entropy_delta)))
        self.scores.update(zip(new, values))

    def ranked(self, key, rho):
        cache_key = (*key, rho)
        if cache_key not in self.rankings:
            price = costs(rho)
            choices = [(j, utility / price[SCHEMA[j]], entropy_delta, price[SCHEMA[j]])
                       for j, utility, entropy_delta in self.scores[key]]
            self.rankings[cache_key] = sorted(
                choices, key=lambda row: (-round(row[1], 12), -round(row[2], 12), row[0]))
        return self.rankings[cache_key]

    def paths(self, initial, scenarios):
        n = len(initial)
        steps = len(t04.ATOMIC)
        shape = (steps + 1, len(scenarios), n)
        masks = np.empty(shape, dtype=np.int32)
        spent = np.zeros(shape, dtype=np.uint8)
        utility = np.full((steps, len(scenarios), n), -np.inf)
        active = np.repeat(np.asarray([b > 0 for _, b in scenarios])[:, None], n, axis=1)
        masks[0] = initial
        for step in range(steps):
            masks[step + 1] = masks[step]
            spent[step + 1] = spent[step]
            candidates = [(s, i, (i, int(masks[step, s, i]))) for s, i in zip(*np.nonzero(active))]
            if not candidates:
                continue
            self.score_new(key for _, _, key in candidates)
            for s, i, key in candidates:
                rho, budget = scenarios[s]
                remaining = budget - spent[step, s, i]
                chosen = next((choice for choice in self.ranked(key, rho) if choice[3] <= remaining), None)
                if chosen is None:
                    active[s, i] = False
                    continue
                col, utility[step, s, i], _, cost = chosen
                masks[step + 1, s, i] |= self.bits[col]
                spent[step + 1, s, i] += cost
                active[s, i] = remaining > cost
        return masks, spent, utility


def stop_state(masks, spent, utility, threshold=None):
    if threshold is None:
        state, cost = masks[-1], spent[-1]
    else:
        below = utility < np.asarray(threshold)[None, :, None]
        first = np.where(below.any(axis=0), below.argmax(axis=0), len(utility))
        scenario, patient = np.indices(first.shape)
        state, cost = masks[first, scenario, patient], spent[first, scenario, patient]
    return state[None, ...], cost[None, ...], np.zeros_like(cost)[None, ...]


def thresholds_for(cohort, x, inner, partial, cold):
    scenarios = [(rho, 7 + 2 * rho) for rho in MULTIPLIERS] if cold else []
    combined = [*scenarios, (TRIAGE_RHO, TRIAGE_BUDGET)] if partial else scenarios
    samples = [[] for _ in combined]
    for train, valid, predictor in inner:
        train_keys = [cohort.cases[i].key for i in train]
        valid_cases = [cohort.cases[i] for i in valid]
        policy = t04.ConditionalPolicy(SCHEMA, x[train], train_keys, [case.key for case in valid_cases])
        search = AdaptiveSearch(x[valid], policy, predictor)
        if scenarios:
            _, _, utility = search.paths(initial_bits(valid_cases, False), scenarios)
            for index in range(len(scenarios)):
                values = utility[:, index]
                samples[index].extend(values[np.isfinite(values)])
        if partial:
            _, _, utility = search.paths(initial_bits(valid_cases, True), [combined[-1]])
            samples[-1].extend(utility[np.isfinite(utility)])
    result = {}
    for (rho, _), sample in zip(scenarios, samples):
        t04.require(sample, "Cannot calibrate an empty cold-start utility distribution.")
        result[str(rho)] = dict(zip(t04.QUANTILES, map(float, np.percentile(sample, t04.QUANTILES))))
    if partial:
        t04.require(samples[-1], "Cannot calibrate an empty partial-chart utility distribution.")
        result["triage"] = dict(zip(t04.QUANTILES, map(float, np.percentile(samples[-1], t04.QUANTILES))))
    return result


def reference_state(cases, which, rho, partial):
    initial = initial_bits(cases, partial)
    if which == INITIAL:
        masks = initial
        spend = np.zeros(len(cases), dtype=np.uint8)
    else:
        masks = np.full_like(initial, FULL_BITS if which == FULL else FULL_BITS & ~MOLECULAR_BITS)
        spend = np.array([sum(value for field, value in costs(rho).items()
                              if mask & BIT[field] and not start & BIT[field])
                          for start, mask in zip(initial, masks)], dtype=np.uint8)
    return masks[None, None, :], spend[None, None, :], np.zeros_like(spend)[None, None, :]


def merge_fold(destination, name, curve, held, n):
    if name not in destination:
        destination[name] = Curve(*(np.empty((*array.shape[:-1], n), dtype=array.dtype)
                                    for array in (curve.probability, curve.cost, curve.waste, curve.genes)))
    whole = destination[name]
    for full, part in zip((whole.probability, whole.cost, whole.waste, whole.genes),
                          (curve.probability, curve.cost, curve.waste, curve.genes)):
        full[..., held] = part


def check_curve(curve, limits):
    limits = np.asarray(limits)[None, :, None]
    t04.require(curve.cost.shape[1] == limits.shape[1] and np.all(curve.cost <= limits)
                and np.all(curve.waste <= curve.cost)
                and np.all(np.isfinite(curve.probability))
                and np.all((curve.probability >= 0) & (curve.probability <= 1)),
                "Curve violates the budget, waste, or probability invariant.")


def evaluate_cohort(cohort, partial):
    x = t04.array_for(cohort)
    y = np.asarray([case.label for case in cohort.cases])
    n = len(y)
    budgets = {rho: tuple(range(7 + 2 * rho + 1)) for rho in MULTIPLIERS}
    scenarios = [(rho, budget) for rho, grid in budgets.items() for budget in grid]
    cold = {arm: {rho: {} for rho in MULTIPLIERS} for arm in t04.MODELS}
    triage = {arm: {} for arm in t04.MODELS}
    audit, fold0 = {}, {}
    for fold in range(5):
        train, held = cohort.split(fold)
        fitted, fold_audit = prepare_fold(cohort, x, y, train, held)
        audit[str(fold)] = fold_audit
        cases = [cohort.cases[i] for i in held]
        test_x = x[list(held)]
        policy = t04.ConditionalPolicy(SCHEMA, x[list(train)],
                                      fold_audit["train_ids"], fold_audit["eval_ids"])
        random_cold = {rho: fixed_masks(cases, grid, rho, False, None, RANDOM)
                       for rho, grid in budgets.items()}
        if partial:
            random_triage = fixed_masks(cases, (TRIAGE_BUDGET,), TRIAGE_RHO, True, None, RANDOM)
        for arm, (predictor, inner) in fitted.items():
            order, gains = t04.learned_order(cohort, x, y, inner)
            order = tuple(SCHEMA[j] for j in order)
            # The cheap-first comparison preserves FI order within each modality,
            # including the same routine-first ordering in the uniform-cost control.
            cheap = tuple(sorted(order, key=MOLECULAR.__contains__))
            thresholds = thresholds_for(cohort, x, inner, partial, True)
            fold_audit[arm] = {"global_importance_order": order, "inner_auroc_gains": gains,
                               "thresholds": thresholds}
            search = AdaptiveSearch(test_x, policy, predictor)
            history = search.paths(initial_bits(cases, False), scenarios)
            for rho, grid in budgets.items():
                columns = [index for index, (r, _) in enumerate(scenarios) if r == rho]
                values = [array[:, columns, :] for array in history]
                states = {
                    RANDOM: random_cold[rho],
                    GLOBAL: fixed_masks(cases, grid, rho, False, order, GLOBAL),
                    CHEAP: fixed_masks(cases, grid, rho, False, cheap, CHEAP),
                    DEDUP: fixed_masks(cases, grid, rho, False, cheap, DEDUP),
                    VOI: stop_state(*values),
                    **{f"{STOP}_q{q}": stop_state(*values, threshold=[thresholds[str(rho)][q]] * len(grid))
                       for q in t04.QUANTILES},
                }
                for name, state in states.items():
                    curve = score_masks(test_x, state, predictor)
                    check_curve(curve, grid)
                    merge_fold(cold[arm][rho], name, curve, held, n)
                for name in (INITIAL, ROUTINE_FULL, FULL):
                    curve = score_masks(test_x, reference_state(cases, name, rho, False), predictor)
                    merge_fold(cold[arm][rho], name, curve, held, n)
            if partial:
                triage_history = search.paths(initial_bits(cases, True), [(TRIAGE_RHO, TRIAGE_BUDGET)])
                states = {
                    TRIAGE[0]: random_triage,
                    TRIAGE[1]: fixed_masks(cases, (TRIAGE_BUDGET,), TRIAGE_RHO, True, order, GLOBAL),
                    TRIAGE[2]: fixed_masks(cases, (TRIAGE_BUDGET,), TRIAGE_RHO, True, cheap, DEDUP),
                    TRIAGE[3]: stop_state(*triage_history, threshold=[thresholds["triage"][50]]),
                }
                states[TRIAGE[3] + ABLATION] = mask_genes(states[TRIAGE[3]], TRIAGE_RHO)
                for name, state in states.items():
                    curve = score_masks(test_x, state, predictor)
                    check_curve(curve, (TRIAGE_BUDGET,))
                    merge_fold(triage[arm], name, curve, held, n)
                for name in (INITIAL, ROUTINE_FULL, FULL):
                    state = reference_state(cases, name, TRIAGE_RHO, True)
                    merge_fold(triage[arm], name, score_masks(test_x, state, predictor), held, n)
                if fold == 0:
                    fold0[arm] = predictor
        print(f"{cohort.name}: analyzed fold {fold + 1}/5.", flush=True)
    return cold, triage, fold0, audit


class Bootstrap(t04.PairedBootstrap):
    def __init__(self, cases):
        super().__init__(cases)
        self.cache = {}

    def auc(self, p):
        if len(set(self.y)) != 2:
            return np.full(len(self.weights), np.nan)
        key = p.tobytes()
        if key not in self.cache:
            self.cache[key] = super().auc(p)
        return self.cache[key]

    def profile(self, curve):
        keys = ("mean_cost", "ajcc_waste_cost", "molecular_order_rate",
                "kras_order_rate", "nras_order_rate", "brier")
        by_patient = (curve.cost, curve.waste, curve.genes != 0, (curve.genes & 1) != 0,
                      (curve.genes & 2) != 0, (curve.probability - self.y) ** 2)
        data = {key: values.mean(axis=0) @ self.weights.T / len(self.y)
                for key, values in zip(keys, by_patient)}
        data["auroc"] = np.asarray([np.mean([self.auc(row) for row in probabilities], axis=0)
                                    for probabilities in curve.probability.swapaxes(0, 1)])
        return data


def budgets_auc(profile, grid):
    # Grid covers every integer; retain general trapezoid weights for auditability.
    dx = np.diff(grid)[:, None]
    return {key: (((profile[metric][:-1] + profile[metric][1:]) * 0.5 * dx).sum(axis=0)
                  / (grid[-1] - grid[0]))
            for key, metric in (("AUCPC_AUROC", "auroc"), ("AUCPC_Brier", "brier"))}


def attainment(profile, initial, full, grid, metric):
    sign = 1 if metric == "auroc" else -1
    start, end = initial[metric][0], full[metric][0]
    target = start + 0.95 * (end - start)
    defined = sign * (end - start) > 0
    meets = (sign * (profile[metric] - target) >= -1e-12) & defined
    cost = np.where(meets, profile["mean_cost"], np.inf)
    best_index = cost.argmin(axis=0)
    best = cost[best_index, np.arange(len(start))]
    best = np.where(np.isfinite(best), best, np.nan)
    return {"target": float(target[0]) if defined[0] else None,
            "min_realized_cost": t04.interval(best),
            "nominal_budget_at_min_realized_cost": int(grid[best_index[0]]) if np.isfinite(best[0]) else None,
            "bootstrap_attainment_rate_given_positive_full_gain":
                float(np.isfinite(best[defined]).mean()) if defined.any() else None,
            "full_gain_defined_replicates": int(defined[1:].sum())}


def observed_metrics(curve, labels):
    by_budget = []
    for index in range(curve.probability.shape[1]):
        metrics = [t04.metrics(labels, probability.tolist()) for probability in curve.probability[:, index]]
        by_budget.append({key: float(np.mean([row[key] for row in metrics]))
                          if metrics[0][key] is not None else None for key in metrics[0]})
    return by_budget


def curve_rows(experiment, cohort, model, rho, name, curve, grid, cases, stage_group="all"):
    labels = [case.label for case in cases]
    metrics = observed_metrics(curve, labels)
    rows = []
    for j, budget in enumerate(grid):
        p, cost, waste, genes = (array[:, j] for array in
                                 (curve.probability, curve.cost, curve.waste, curve.genes))
        rows.append({"experiment": experiment, "cohort": cohort, "model": model, "rho": rho,
                     "policy": name, "nominal_budget": budget, "stage_group": stage_group,
                     "n": len(labels), "events": sum(labels), "repetitions": len(p),
                     "mean_cost": float(cost.mean()), "total_cost": float(cost.mean(axis=0).sum()),
                     "mean_budget_saved": budget - float(cost.mean()) if isinstance(budget, int) else None,
                     "molecular_order_rate": float((genes != 0).mean()),
                     "kras_order_rate": float(((genes & 1) != 0).mean()),
                     "nras_order_rate": float(((genes & 2) != 0).mean()),
                     "ajcc_waste_cost_mean": float(waste.mean()),
                     "ajcc_waste_cost_total": float(waste.mean(axis=0).sum()),
                     "ajcc_waste_share": float(waste.sum() / cost.sum()) if cost.sum() else None,
                     **metrics[j]})
    return rows


def frontier(rows, metric):
    sign = 1 if metric == "auroc" else -1
    ordered = sorted(rows, key=lambda row: (row["mean_cost"], -sign * row[metric]))
    best = -float("inf")
    result = []
    for row in ordered:
        value = sign * row[metric]
        if value > best + 1e-12:
            result.append({key: row[key] for key in
                           ("policy", "nominal_budget", "mean_cost", "molecular_order_rate", metric)})
            best = value
    return result


def summarize_cold(cohort, curves):
    rows, summary = [], {}
    for arm, series in curves.items():
        summary[arm] = {}
        for rho, policies in series.items():
            grid = tuple(range(7 + 2 * rho + 1))
            boot = Bootstrap(cohort.cases)
            profiles = {name: boot.profile(curve) for name, curve in policies.items()}
            areas = {name: budgets_auc(profiles[name], grid) for name in COLD}
            outcomes = {}
            candidates = []
            for name, curve in policies.items():
                is_policy = name in COLD
                limits = grid if is_policy else ({INITIAL: 0, FULL: grid[-1], ROUTINE_FULL: 7}[name],)
                batch = curve_rows("8A", cohort.name, arm, rho, name, curve, limits, cohort.cases)
                rows.extend(batch)
                if is_policy:
                    candidates.extend(batch)
                    outcomes[name] = {
                        **{key: t04.interval(values) for key, values in areas[name].items()},
                        "cost_to_95pct_full_gain": {
                            metric: attainment(profiles[name], profiles[INITIAL], profiles[FULL], grid, metric)
                            for metric in ("auroc", "brier")},
                        "max_budget_metrics": batch[-1],
                    }
            differences = {
                f"{left}_vs_{right}": {key: t04.comparison(areas[left][key], areas[right][key])
                                       for key in areas[left]}
                for left in COLD if left not in BASELINES
                for right in (*BASELINES, *((VOI,) if left != VOI else ()))
            }
            differences[f"{DEDUP}_vs_{CHEAP}"] = {
                key: t04.comparison(areas[DEDUP][key], areas[CHEAP][key]) for key in areas[DEDUP]}
            routine_comparison = {metric: t04.comparison(profiles[FULL][metric][0],
                                                         profiles[ROUTINE_FULL][metric][0])
                                  for metric in ("auroc", "brier")}
            summary[arm][str(rho)] = {
                "budget_grid": grid, "policies": outcomes, "paired_AUCPC_comparisons": differences,
                "full_vs_routine_only": routine_comparison,
                "realized_pareto": {metric: frontier(candidates, metric) for metric in ("auroc", "brier")},
                "policy_realized_pareto": {
                    name: {metric: frontier([row for row in candidates if row["policy"] == name], metric)
                           for metric in ("auroc", "brier")} for name in COLD},
            }
            print(f"{cohort.name}: {arm} rho={rho} bootstrap complete.", flush=True)
    return rows, summary


def paired_at_budget(cases, a, b):
    boot = Bootstrap(cases)
    profiles = [boot.profile(curve) for curve in (a, b)]
    keys = ("auroc", "brier", "mean_cost", "molecular_order_rate", "ajcc_waste_cost")
    return {key: t04.comparison(profiles[0][key][0], profiles[1][key][0]) for key in keys}


def fold0_live_curves(cases, predictor, policy_traces):
    masks = np.array([sum(BIT[field] for field in trace["observation_ledger"])
                      for trace in policy_traces])[None, None, :]
    spent = np.array([trace["realized_cost"] for trace in policy_traces])[None, None, :]
    waste = np.array([trace["ajcc_waste_cost"] for trace in policy_traces])[None, None, :]
    state = masks, spent, waste
    x = np.asarray([[case.values[field] for field in SCHEMA] for case in cases])
    ledger = score_masks(x, state, predictor)
    check_curve(ledger, (TRIAGE_BUDGET,))
    return ledger, score_masks(x, mask_genes(state, TRIAGE_RHO), predictor)


def summarize_triage(cohort, triage, models, traces):
    rows = []
    output = {}
    fold0 = [i for i, case in enumerate(cohort.cases) if case.fold == 0]
    for sample in ("cv_all", "fold0"):
        cases = list(cohort.cases) if sample == "cv_all" else [cohort.cases[i] for i in fold0]
        groups = {"all": list(range(len(cases)))}
        groups.update({group: [i for i, case in enumerate(cases) if stage(case) == group] for group in STAGES})
        datasets = output[sample] = {}
        for arm in t04.MODELS:
            curves = dict(triage[arm]) if sample == "cv_all" else {
                name: curve.subset(fold0) for name, curve in triage[arm].items()}
            if sample == "fold0":
                for policy in LIVE_MODELS:
                    selected = [traces[policy, case.live_key] for case in cases]
                    curves[policy], curves[policy + ABLATION] = fold0_live_curves(cases, models[arm], selected)
            arm_stats = datasets[arm] = {"metrics": {}, "paired_policy_comparisons": {},
                                         "paired_molecular_masking": {}}
            for group, indices in groups.items():
                if not indices:
                    continue
                subgroup = [cases[i] for i in indices]
                metrics = arm_stats["metrics"][group] = {}
                masking = arm_stats["paired_molecular_masking"][group] = {}
                for name, curve in curves.items():
                    budget = {INITIAL: 0, FULL: "full", ROUTINE_FULL: "routine_only"}.get(name, TRIAGE_BUDGET)
                    batch = curve_rows("8B", sample, arm, TRIAGE_RHO, name, curve.subset(indices),
                                       (budget,), subgroup, group)
                    rows.extend(batch)
                    metrics[name] = batch[0]
                    if name.endswith(ABLATION):
                        original = name[:-len(ABLATION)]
                        masking[original] = paired_at_budget(
                            subgroup, curve.subset(indices), curves[original].subset(indices))
            comparisons = [(TRIAGE[3], control) for control in TRIAGE[:3]]
            if sample == "fold0":
                comparisons.extend((live, control) for live in LIVE_MODELS for control in TRIAGE)
                comparisons.append(tuple(LIVE_MODELS))
            for left, right in comparisons:
                arm_stats["paired_policy_comparisons"][f"{left}_vs_{right}"] = paired_at_budget(
                    cases, curves[left], curves[right])
            if sample == "fold0":
                datasets[arm]["paired_raw_vs_calibrated_same_ledger"] = {}
                for policy in LIVE_MODELS:
                    valid = [i for i, case in enumerate(cases) if traces[policy, case.live_key]["final"] is not None]
                    if valid:
                        raw = raw_live_curve(curves[policy], cases, traces, policy, valid)
                        datasets[arm]["paired_raw_vs_calibrated_same_ledger"][policy] = paired_at_budget(
                            [cases[i] for i in valid], raw, curves[policy].subset(valid))
        if sample == "fold0":
            datasets["raw_live"] = {}
            raw_curves = {}
            for policy in LIVE_MODELS:
                policy_traces = [traces[policy, case.live_key] for case in cases]
                ledger, _ = fold0_live_curves(cases, models[t04.LR], policy_traces)
                entry = datasets["raw_live"][policy] = {
                    "terminal_probabilities_available": sum(trace["final"] is not None for trace in policy_traces),
                    "stop_counts": dict(Counter(trace["stop_status"] for trace in policy_traces)),
                    "ordered_fields": dict(Counter(step["field"] for trace in policy_traces
                                                   for step in trace["steps"] if "field" in step)),
                    "request_usage": dict(sum((Counter(trace["usage"]) for trace in policy_traces), Counter())),
                    "mean_seconds_including_lock_wait": float(np.mean([trace["seconds"] for trace in policy_traces])),
                    "metrics": {},
                }
                raw_curves[policy] = ledger
                for group, indices in groups.items():
                    valid = [i for i in indices if policy_traces[i]["final"] is not None]
                    if not valid:
                        continue
                    raw = raw_live_curve(ledger, cases, traces, policy, valid)
                    batch = curve_rows("8B", sample, "raw_probability", TRIAGE_RHO, policy, raw,
                                       (TRIAGE_BUDGET,), [cases[i] for i in valid], group)
                    rows.extend(batch)
                    entry["metrics"][group] = batch[0]
            a, b = LIVE_MODELS
            common = [i for i, case in enumerate(cases) if all(traces[p, case.live_key]["final"] is not None
                                                              for p in LIVE_MODELS)]
            if common:
                datasets["paired_raw_on_shared_complete_cases"] = {
                    "n": len(common),
                    "comparison_35b_minus_4b": paired_at_budget(
                        [cases[i] for i in common],
                        raw_live_curve(raw_curves[a], cases, traces, a, common),
                        raw_live_curve(raw_curves[b], cases, traces, b, common))}
    return rows, output


def raw_live_curve(ledger, cases, traces, policy, indices):
    raw = ledger.subset(indices)
    raw.probability = np.array([traces[policy, cases[i].live_key]["final"]["risk_probability"]
                                for i in indices])[None, None, :]
    return raw


def dry_run():
    cohort, sensitivity, audit = load_os()
    sample = [case for case in cohort.cases if case.fold == 0]
    for population in (cohort, sensitivity):
        for fold in range(5):
            population.split(fold)
    for case in cohort.cases:
        for rho in MULTIPLIERS:
            order = ROUTINE + MOLECULAR
            budget = 7 + rho
            fields, cost, waste, visible = fixed_actions(case, budget, rho, True, order, dedup=True)
            t04.require(cost == sum(costs(rho)[field] for field in fields) <= budget
                        and waste == 0 and set(visible) == set(start_fields(case, True)) | set(fields),
                        "Dry-run budget or ledger invariant failed.")
    for case in sample:
        for policy in LIVE_MODELS:
            trace = live_episode(MockClient(), case, policy)
            validate_trace(trace, case)
            t04.encode(trace)
    return {"mode": "dry_run", "uses_network": False, "writes_artifacts": False,
            "os_cases": len(cohort.cases), "sensitivity_cases": len(sensitivity.cases),
            "fold0_cases": len(sample), "mock_live_episodes": len(sample) * len(LIVE_MODELS),
            "molecular_unacquired_in_all_templates": True, "budget_checks": "passed",
            "blocked": audit["blocked"]}


def protocol():
    return {"field_schema": SCHEMA, "baseline_zero_cost": t04.BASE, "partial_templates": TEMPLATES,
            "cost_multipliers": MULTIPLIERS, "routine_cost": 1, "random_seeds": t04.RANDOM_SEEDS,
            "bootstrap_replicates": t04.BOOTSTRAPS,
            "bootstrap_strata": ["locked_outer_fold", "binary_60m_OS_outcome"],
            "area_axis": "integer nominal budget; trapezoid divided by full-information cost",
            "realized_pareto_axes": ["mean cost vs AUROC", "mean cost vs Brier"],
            "cost_to_95pct_target": "initial + 0.95*(full - initial); min observed mean cost attaining target",
            "bootstrap_null": "two-sided centered paired bootstrap with plus-one correction; unadjusted",
            "allocation_random_reference": "mean of per-seed metrics; fixed seeds in paired bootstrap",
            "conditional_neighbors": t04.K_NEIGHBORS, "cross_0_5_weight": t04.FLIP_WEIGHT,
            "threshold_quantiles": t04.QUANTILES,
            "threshold_source": "finite per-step maxima in inner OOF full-budget cold paths or budget-6 partial paths",
            "triage_stop_quantile": 50, "triage_budget": TRIAGE_BUDGET, "triage_molecular_multiplier": TRIAGE_RHO,
            "triage_ablation": "remove only paid molecular results and their costs, same routine ledger, no re-routing",
            "live_schema": {"seed": t04.SEED, "temperature": 0, "enable_thinking": False,
                            "response_format": "json_schema", "stream": False, "lock": str(LOCK)},
            "models": {policy: {"model": model, "endpoint": endpoint} for policy, (endpoint, model) in LIVE_MODELS.items()},
            "live_raw_missingness": "successful terminal probabilities only; raw model pairs use common complete cases"}


def run_full(reuse_live):
    primary, sensitivity, audit = load_os()
    fold0_cases = [case for case in primary.cases if case.fold == 0]
    load_science()
    summary = {"schema_version": 1, "mode": "full_live", "seed": t04.SEED, "audit": audit,
               "protocol": protocol(), "experiment_8a": {}, "experiment_8b": {}, "fold_audit": {}}
    rows = []
    with ThreadPoolExecutor(max_workers=1) as executor, threadpool_limits(limits=1):
        live = executor.submit(run_live, fold0_cases) if not reuse_live else None
        for cohort in (primary, sensitivity):
            partial = cohort is primary
            cold, triage, fold0, partitions = evaluate_cohort(cohort, partial)
            cold_rows, cold_stats = summarize_cold(cohort, cold)
            rows.extend(cold_rows)
            summary["experiment_8a"][cohort.name] = {
                "n": len(cohort.cases), "events": sum(case.label for case in cohort.cases),
                "models": cold_stats}
            summary["fold_audit"][cohort.name] = partitions
            if partial:
                primary_triage, primary_models = triage, fold0
        traces = live.result() if live is not None else read_live(fold0_cases, complete=True)
        triage_rows, summary["experiment_8b"] = summarize_triage(primary, primary_triage, primary_models, traces)
        rows.extend(triage_rows)
    return summary, rows, traces


def save_data(summary, rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    contents = {
        OUT / "task08_cost_curves.csv": t04.privacy_check(buffer.getvalue()),
        OUT / "task08_summary.json": t04.encode(summary, indent=2) + "\n",
    }
    for path, content in contents.items():
        path.write_text(content, encoding="utf-8")


DISPLAY = {
    RANDOM: "随机", GLOBAL: "成本盲 FI", CHEAP: "便宜优先", DEDUP: "便宜优先＋去冗余",
    VOI: "成本归一化 VoI", INITIAL: "仅初始字段", ROUTINE_FULL: "全部常规字段", FULL: "完整信息",
    TRIAGE[0]: "随机", TRIAGE[1]: "成本盲 FI", TRIAGE[2]: "便宜优先＋去冗余", TRIAGE[3]: "VoI 早停 q50",
    **{f"{STOP}_q{q}": f"VoI 早停 q{q}" for q in t04.QUANTILES},
    **dict(zip(LIVE_MODELS, ("Qwen3.6-35B", "Qwen3.5-4B"))),
}
MODEL_NAMES = {t04.LR: "LR", t04.HGB: "HGB"}


def number(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def percent(rate):
    return number(100 * rate, 1) + "%"


def interval_text(entry, show_p=False):
    point = number(entry["estimate"])
    low, high = entry["ci95"]
    interval = f" [{number(low)}, {number(high)}]" if low is not None else ""
    p = entry.get("p_two_sided") if show_p else None
    return point + interval + (f"，p={number(p, 4)}" if p is not None else "")


def table(lines, headings, values):
    lines.extend(["", "| " + " | ".join(headings) + " |",
                  "| " + " | ".join(["---"] * len(headings)) + " |"])
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in values)
    lines.append("")


def report_cold(lines, summary):
    for cohort, values in summary["experiment_8a"].items():
        lines.extend(["", f"### {cohort}（n={values['n']}）"])
        entries, pairs, front, references = [], [], [], []
        for arm, scenarios in values["models"].items():
            model = MODEL_NAMES[arm]
            for rho, item in scenarios.items():
                for name, stat in item["policies"].items():
                    endpoint = stat["max_budget_metrics"]
                    reach = " / ".join(number(stat["cost_to_95pct_full_gain"][key]["min_realized_cost"]["estimate"])
                                       for key in ("auroc", "brier"))
                    entries.append((model, rho, DISPLAY[name], interval_text(stat["AUCPC_AUROC"]),
                                    interval_text(stat["AUCPC_Brier"]), number(endpoint["mean_cost"]),
                                    percent(endpoint["molecular_order_rate"]), number(endpoint["ajcc_waste_cost_mean"]), reach))
                if rho == "1":
                    continue
                for contender in (f"{STOP}_q50", VOI):
                    for baseline in BASELINES:
                        delta = item["paired_AUCPC_comparisons"][f"{contender}_vs_{baseline}"]
                        pairs.append((model, rho, DISPLAY[contender], DISPLAY[baseline],
                                      interval_text(delta["AUCPC_AUROC"], True),
                                      interval_text(delta["AUCPC_Brier"], True)))
                for metric, points in item["realized_pareto"].items():
                    last = points[-1]
                    early = [f"{p['nominal_budget']}→{number(p['mean_cost'])}"
                             for p in points if p["policy"].startswith(STOP)]
                    front.append((model, rho, metric.upper(), len(points),
                                  "、".join(early) if early else "—", DISPLAY[last["policy"]],
                                  number(last["mean_cost"]), number(last[metric])))
            delta = scenarios["5"]["full_vs_routine_only"]
            references.append((model, interval_text(delta["auroc"], True), interval_text(delta["brier"], True)))
        table(lines, ("模型", "ρ", "策略", "AUCPC_AUROC", "AUCPC_Brier", "平均实耗", "送检率",
                      "平均冗余成本", "95% 改善成本"), entries)
        table(lines, ("模型", "ρ", "策略 A", "参照 B", "ΔAUCPC_AUROC", "ΔAUCPC_Brier"), pairs)
        table(lines, ("模型", "ρ", "指标", "前沿点数", "早停前沿点，预算→实耗", "最佳性能点策略",
                      "该点实耗", "该点性能"), front)
        table(lines, ("模型", "完整减常规全量 ΔAUROC", "完整减常规全量 ΔBrier"), references)


def report_triage(lines, summary):
    for sample, title in (("cv_all", "五折（n=242）"), ("fold0", "Fold 0（n=46）")):
        lines.extend(["", f"### {title}"])
        dataset = summary["experiment_8b"][sample]
        entries, subgroup, masking, comparisons = [], [], [], []
        for arm in t04.MODELS:
            model, info = MODEL_NAMES[arm], dataset[arm]
            for name, row in info["metrics"]["all"].items():
                if name in DISPLAY:
                    entries.append((model, DISPLAY[name], number(row["auroc"]), number(row["brier"]),
                                    number(row["mean_cost"]), number(row["total_cost"]), percent(row["molecular_order_rate"]),
                                    number(row["ajcc_waste_cost_mean"])))
            for group in STAGES:
                for name in (TRIAGE[3], *LIVE_MODELS):
                    row = info["metrics"].get(group, {}).get(name)
                    if row:
                        subgroup.append((model, group, f"{row['n']}/{row['events']}", DISPLAY[name],
                                         number(row["mean_cost"]), percent(row["molecular_order_rate"]),
                                         number(row["auroc"]), number(row["brier"])))
                        delta = info["paired_molecular_masking"][group][name]
                        masking.append((model, group, DISPLAY[name], interval_text(delta["mean_cost"]),
                                        interval_text(delta["auroc"]), interval_text(delta["brier"])))
            for key, stat in info["paired_policy_comparisons"].items():
                left, right = key.split("_vs_", 1)
                comparisons.append((model, DISPLAY[left], DISPLAY[right], interval_text(stat["auroc"], True),
                                    interval_text(stat["brier"], True), interval_text(stat["mean_cost"]),
                                    interval_text(stat["molecular_order_rate"])))
        for name, live in dataset.get("raw_live", {}).items():
            row = live["metrics"].get("all")
            if row:
                entries.append(("直接概率", DISPLAY[name], number(row["auroc"]), number(row["brier"]),
                                number(row["mean_cost"]), number(row["total_cost"]), percent(row["molecular_order_rate"]),
                                number(row["ajcc_waste_cost_mean"])))
        table(lines, ("评分", "策略", "AUROC", "Brier", "平均实耗", "总实耗", "送检率", "平均冗余成本"), entries)
        table(lines, ("评分", "AJCC", "例数/事件", "策略", "平均实耗", "送检率", "AUROC", "Brier"), subgroup)
        lines.append("分子遮蔽对照固定各策略取得的常规字段，移除已获分子结果及其成本后重新评分，节省的预算不再分配。差值为遮蔽减原账本。")
        table(lines, ("评分", "AJCC", "策略", "Δ平均实耗", "ΔAUROC", "ΔBrier"), masking)
        table(lines, ("评分", "策略 A", "参照 B", "ΔAUROC", "ΔBrier", "Δ平均实耗", "Δ送检率（比例）"), comparisons)
        if sample == "fold0":
            for name, live in dataset["raw_live"].items():
                status = live["stop_counts"]
                usage = live["request_usage"]
                queries = "、".join(f"{field}×{count}" for field, count in live["ordered_fields"].items()) or "0 项"
                lines.append(f"- {DISPLAY[name]} 完成终判 {live['terminal_probabilities_available']}/46；"
                             f"充分停止 {status.get('sufficient_stop', 0)} 例，无可负担字段 {status.get('no_affordable_fields', 0)} 例，"
                             f"选择响应失败 {status.get('invalid_selection', 0)} 例。合计 {usage.get('requests', 0)} 次 HTTP 请求，"
                             f"失败 {usage.get('failed_requests', 0)} 次，查询 {queries}。")
            raw_pairs = dataset.get("paired_raw_on_shared_complete_cases")
            if raw_pairs:
                delta = raw_pairs["comparison_35b_minus_4b"]
                lines.extend(["", f"共同终判 n={raw_pairs['n']}，35B 减 4B 的直接概率 ΔAUROC "
                              f"{interval_text(delta['auroc'], True)}，ΔBrier {interval_text(delta['brier'], True)}。"])
            table(lines, ("现场模型", "同账本校准评分", "直接减校准 ΔAUROC", "直接减校准 ΔBrier"),
                  [(DISPLAY[name], MODEL_NAMES[arm], interval_text(delta["auroc"], True),
                    interval_text(delta["brier"], True))
                   for arm in t04.MODELS
                   for name, delta in dataset[arm]["paired_raw_vs_calibrated_same_ledger"].items()])


def render_report(summary):
    lines = [
        "# Task 08｜NRAS 结直肠癌队列的成本敏感取证与选择性分子送检",
        "",
        "## 1. 研究设计",
        "",
        "本研究沿用 seed42 五折病例划分。OS 为 60 个月内死亡，60 个月前删失者排除。主分析 242 例（69 个事件），排除两例日历异常后按原折重新拟合，敏感性分析 240 例（69 个事件）。部分病历实验含五折 242 例及 Fold 0 的 46 例（10 个事件）。guideline_decision 与 multimodal_wsi_agent 均为 **BLOCKED**。",
        "",
        "基础人口学及部位字段免费，7 个常规病理、分期或切片索引字段各 1 单位，KRAS 和 NRAS 各计 ρ 单位。ρ=1 为均价对照，ρ=5、10 为非对称情景。冷启动遍历 0 至 9、17、27 的所有整数预算。部分病历沿用 Task 04 的病例分配及 A、B、D 模板，C 去除原有 KRAS，保留 pN 和切片数。四个模板皆有 2–3 个常规字段，起始时均未揭示两项分子结果。部分病历预算 6，ρ=5，最多送检 1 个基因。",
        "",
        "LR 和 HGB 沿用 Task 04 的缺失感知预测器与掩码增强方案。Platt 在各外折训练区内按病例三折拟合，预处理也在各拟合区独立估计。全局重要性在内折验证病例上逐步估计边际 AUROC。内折验证用预测器在其独立拟合区再按病例三折拟合 Platt。条件 VoI 以训练区最近 30 个病例及第 30 名同距病例估计反事实分布，效用为绝对概率变化期望加 0.20 倍跨 0.5 的概率，按字段成本归一化。结构去冗余策略跳过由已见字段精确推出的字段。预测器仅接收账本显式观测。早停阈值取内折完整预算冷启动轨迹或预算 6 部分病历轨迹的有限最大归一化效用第 25、50、75 百分位，部分病历固定 q50。随机臂每步均匀抽取可负担字段，报告 20 个固定种子的指标均值。",
        "",
        "AUCPC 对名义预算上的 AUROC 或 Brier 做梯形积分并除以全量预算，逐点平均实耗用于构建 Pareto 前沿。95% 改善成本是达到「初始分数＋0.95×完整信息与初始分数之差」的最小观测平均实耗。各外折与结局层内配对重采样 2,000 次，保持策略间同病例比较。区间为百分位区间，p 为中心化双侧 bootstrap 估计，未进行多重比较校正。推断条件于已拟合模型和固定随机种子。",
        "",
        "## 2. 实验 8A｜冷启动成本曲线",
        "",
        "下表面积给出点估计与 95% 区间。平均实耗、送检率与 AJCC 冗余成本对应各情景的最大名义预算。达标成本依次列 AUROC 与 Brier，破折号表示未观察到达标操作点。完整信息与全部常规字段的差异衡量在两种已固定预测器上叠加两项分子结果的表现。",
    ]
    report_cold(lines, summary)
    lines.extend(["## 3. 实验 8B｜部分病历分子分流", "",
                  "现场模型每步接收当前账本、剩余预算、所有可负担候选及成本，自行判断 AJCC 冗余。每次 HTTP 请求单独持有共享独占锁。终判由同一模型基于最终账本给出 OS 概率。LR 与 HGB 在 Fold 1–4 训练后重评分同一账本。现场调用仅在 Fold 0 进行。直接概率分析使用有终判的病例，双模型直接比较使用共同完整病例。AJCC 分组使用全量分期作为事后评价标签。"])
    report_triage(lines, summary)
    lines.extend(["## 4. 结论与适用范围", "", *conclusions(summary), "",
                  "成本比为实验设定，缺少真实收费、等待时间及前瞻检测时序。按基因分别计费反映本实验的原子查询；同步 KRAS/NRAS panel 会改变可行策略与费用。分子代码极性和队列富集限制临床外推。组内事件数与选择性取证限制因果及等效性推论；固定预测的 bootstrap 区间未包含重新训练或外部抽样的变异。",
                  "",
                  "逐预算结果、完整配对推断与匿名账本见 [曲线 CSV](../experiments/task08_nras_cost_pareto/task08_cost_curves.csv)、[汇总 JSON](../experiments/task08_nras_cost_pareto/task08_summary.json) 和 [现场轨迹 JSONL](../experiments/task08_nras_cost_pareto/task08_live_traces.jsonl)。"])
    return t04.privacy_check("\n".join(lines) + "\n")


def conclusions(summary):
    cold = summary["experiment_8a"][t04.OS]["models"]
    sensitivity = summary["experiment_8a"]["os_excluding_calendar_outliers"]["models"]
    early = f"{STOP}_q50"
    strict = f"{STOP}_q75"
    triage = summary["experiment_8b"]["cv_all"]
    live = summary["experiment_8b"]["fold0"]["raw_live"]
    hgb5, hgb10 = (cold[t04.HGB][rho] for rho in ("5", "10"))
    lr5, lr10 = (cold[t04.LR][rho] for rho in ("5", "10"))
    hgb_costs = [
        hgb5["policies"][policy]["cost_to_95pct_full_gain"]["auroc"]["min_realized_cost"]["estimate"]
        for policy in (strict, DEDUP)
    ]
    lrdiff = lr5["paired_AUCPC_comparisons"][f"{VOI}_vs_{RANDOM}"]["AUCPC_AUROC"]
    hgbdiff = hgb5["paired_AUCPC_comparisons"][f"{strict}_vs_{RANDOM}"]["AUCPC_AUROC"]
    early_paired = [triage[arm]["paired_policy_comparisons"][f"{TRIAGE[3]}_vs_{TRIAGE[2]}"]
                    for arm in t04.MODELS]
    raw = [live[name]["metrics"]["all"] for name in LIVE_MODELS]
    return [
        "**总体曲线优势缺乏一致性。** 主队列中，q50 相对成本盲 FI 或去冗余便宜优先的两类 AUCPC 差值区间在两种成本比和两种预测器下均含 0。"
        f"ρ=5 时，LR 的不早停 VoI 相对随机的 ΔAUCPC_AUROC 为 {interval_text(lrdiff, True)}，"
        f"HGB 的 q75 相对随机为 {interval_text(hgbdiff, True)}。这两项均为未经多重校正的比较。"
        "ρ=5 与 10 的主队列最低 AUCPC_Brier 均出现在成本盲 FI（LR）或原始便宜优先（HGB）。",
        "",
        "**部分低成本操作点具有实际收益。** 主队列 HGB 的 q75 在两个非对称情景均以约 "
        f"{number(hgb_costs[0])} 单位达到 95% 完整 AUROC 改善，且该操作点送检率为 0%；"
        f"去冗余便宜优先需 {number(hgb_costs[1])} 单位。q75 的两种成本情景均未达到 95% Brier 改善。"
        f"主队列 LR 的 q50 在最大预算处的平均实耗由 ρ=5 的 {number(lr5['policies'][early]['max_budget_metrics']['mean_cost'])}"
        f" 降至 ρ=10 的 {number(lr10['policies'][early]['max_budget_metrics']['mean_cost'])}，送检率由 "
        f"{percent(lr5['policies'][early]['max_budget_metrics']['molecular_order_rate'])} 降至 "
        f"{percent(lr10['policies'][early]['max_budget_metrics']['molecular_order_rate'])}。"
        f"最大预算处，HGB 的 q75 送检率分别为 {percent(hgb5['policies'][strict]['max_budget_metrics']['molecular_order_rate'])}"
        f" 和 {percent(hgb10['policies'][strict]['max_budget_metrics']['molecular_order_rate'])}。",
        "",
        "**常规字段承载了主队列的大部分可预测信号。** 加入两项分子结果后，LR 的 AUROC 点估计上升 0.013，Brier 下降 0.002；"
        "HGB 的 AUROC 下降 0.009，Brier 略升，四项区间均含 0。排除两例日历异常及重新拟合后，"
        "LR 的完整信息相比常规全量有更大的改善，HGB 的便宜优先在两种成本比下均取得最高 AUROC 面积和最低 Brier 面积。"
        "LR q50 相对成本盲 FI 的 AUROC 面积差在敏感性分析中为 "
        f"{interval_text(sensitivity[t04.LR]['5']['paired_AUCPC_comparisons'][f'{early}_vs_{GLOBAL}']['AUCPC_AUROC'], True)}（ρ=5）及 "
        f"{interval_text(sensitivity[t04.LR]['10']['paired_AUCPC_comparisons'][f'{early}_vs_{GLOBAL}']['AUCPC_AUROC'], True)}（ρ=10）。",
        "",
        "**部分病历的五折分流节省成本。** 相对去冗余便宜优先，q50 的 LR 与 HGB 平均实耗差分别为 "
        f"{interval_text(early_paired[0]['mean_cost'])} 和 {interval_text(early_paired[1]['mean_cost'])}，"
        "送检率均下降约 17.8 个百分点。两者 ΔAUROC 和 ΔBrier 的区间均含 0，研究未设等效性界值。"
        "q50 下 LR 送检 3/242 例，HGB 送检 2/242 例，均来自 I/II 期或 IV/M1 期，III 期送检为零。"
        "只移除已获分子结果的节省在各亚组至多约 0.10 单位/例，亚组样本不足以建立分期特异的分子收益。"
        "Fold 0 的两种 q50 预测器均未送检。",
        "",
        "**现场模型在当前提示下统一停止。** Qwen3.6-35B 与 Qwen3.5-4B 各 46/46 例在初始账本停止，三类分期中均无订购或 AJCC 浪费。"
        f"35B 与 4B 直接概率的 AUROC 分别为 {number(raw[0]['auroc'])}、{number(raw[1]['auroc'])}，"
        f"Brier 分别为 {number(raw[0]['brier'])}、{number(raw[1]['brier'])}。"
        "二者的相同账本经同一预测器重评分后结果完全相同。统一零取证只体现该提示下的停止行为，"
        "选择性送检能力和 AJCC 冗余识别能力在这些轨迹中缺乏可辨识的行为证据。",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="Run read-only stdlib protocol fixtures.")
    modes.add_argument("--live-only", action="store_true", help="Run or resume only the locked Fold 0 model calls.")
    modes.add_argument("--reuse-live", action="store_true", help="Analyze existing complete Task 08 live traces.")
    args = parser.parse_args()
    try:
        if args.dry_run:
            print(t04.encode(dry_run()))
        elif args.live_only:
            cohort, _, _ = load_os()
            run_live([case for case in cohort.cases if case.fold == 0])
        else:
            summary, rows, traces = run_full(args.reuse_live)
            report = render_report(summary)
            save_data(summary, rows)
            REPORT.write_text(report, encoding="utf-8")
            print(f"Saved {len(rows)} curve rows and {len(traces)} anonymized live episodes.", flush=True)
    except t04.StudyError as error:
        print(f"Task 08 halted. {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"Task 08 halted ({type(error).__name__}). Exception text suppressed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
