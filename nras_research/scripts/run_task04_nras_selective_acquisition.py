#!/usr/bin/env python3
"""Locked patient-level NRAS atomic evidence acquisition and local 35B study."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

# Existing source and CHIMERA are read-only, including import caches.
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nras_adapter.datastore import ObservationLedger

SEED = 319
OS = "os_prognosis"
NRAS = "nras_prediction"
TNM = "tnm_stage_raw"
PN = "pn_stage_raw"
PM = "pm_stage_raw"
LN = "lymph_node_positive_raw"
TD = "tumor_deposits_count_raw"
PNI = "perineural_invasion_raw"
SLIDE = "slide_count"
KRAS = "kras_status_raw"
NRAS_FIELD = "nras_status_raw"
BASE = ("age_ge_50_flag_raw", "gender_raw", "tumor_location_code_raw", "emr_flag_raw")
ATOMIC = (SLIDE, PNI, LN, TD, PN, PM, TNM, KRAS, NRAS_FIELD)
STRUCTURE = (TNM, PN, PM, LN, TD)
VERIFIED = frozenset((*STRUCTURE, SLIDE))
TEMPLATES = {"A": (TNM, PNI, SLIDE), "B": (LN, PM, PNI),
             "C": (PN, KRAS, SLIDE), "D": (TD, SLIDE, PNI)}
BLOCKED = ("guideline_decision", "multimodal_wsi_agent")
EXCLUDED = {"patient_id", "slide_id", "liver_meta_raw", "lung_meta_raw",
            "bone_meta_raw", "brain_meta_raw", "braf_test_raw", "mmr_msi_status_raw"}
RAW_ID = re.compile(r"[0-9]{4}-[0-9]{5}")
LR = "lr_missing_ind_cal"
HGB = "hgb_native_nan_states_cal"
MODELS = (LR, HGB)
RANDOM_SEEDS = tuple(range(SEED, SEED + 20))
BOOTSTRAPS = 2000
K_NEIGHBORS = 30
FLIP_WEIGHT = 0.20
QUANTILES = (25, 50, 75)
MODEL = {"id": "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf",
         "endpoint": "http://127.0.0.1:8765", "timeout_seconds": 120}
HIGH, LOW = "HIGH_RISK_60M", "LOW_RISK_60M"
OUT = ROOT / "experiments/task04_nras_applicability"
REPORT = ROOT / "reports/TASK04_NRAS_SELECTIVE_ACQUISITION_REPORT.md"

COLD_POLICIES = {
    "random": "random_acquisition",
    "clinical": "clinical_routine_fixed",
    "global": "global_fi_fixed",
    "dedup": "structural_dedup_fixed",
    "adaptive": "conditional_voi_adaptive",
    "stop": "conditional_voi_sufficient_stop",
}
RECOVERY_POLICIES = {
    "random": "random_recovery",
    "clinical": "clinical_fixed_recovery",
    "global": "global_fi_fixed_recovery",
    "dedup": "structural_dedup_fixed_recovery",
    "adaptive": "conditional_voi_adaptive_recovery",
    "stop": "conditional_voi_sufficient_stop",
}
LIVE_SELECT = "live_35b_selection_plus_cal_predictor"
LIVE_DIRECT = "live_35b_end_to_end"


class StudyError(RuntimeError):
    """Failure with an identifier-safe public message."""


def require(condition, message):
    if not condition:
        raise StudyError(message)


def privacy_check(content):
    require(not RAW_ID.search(content), "Output rejected by raw identifier guard.")
    return content


def encode(value, **options):
    return privacy_check(json.dumps(value, ensure_ascii=False, allow_nan=False, **options))


def read_index(path):
    index = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            identifier = row["patient_id"]
            require(RAW_ID.fullmatch(identifier) and identifier not in index,
                    "Invalid or duplicate cohort identifier.")
            index[identifier] = row
    return index


def fmt_id(prefix, index, width=3):
    return f"{prefix}_{index:0{width}d}"


def allowed_schema(task, fields):
    schema = BASE + fields
    require(not any(f in EXCLUDED or f.startswith(("os_", "dfs_")) for f in schema),
            "Forbidden input feature.")
    require(task != NRAS or NRAS_FIELD not in schema, "NRAS target in feature schema.")
    return schema


def landmark(event, months):
    require(event in (0, 1) and math.isfinite(months) and months >= 0, "Invalid OS endpoint.")
    if event == 0 and months < 60:
        return None
    return int(event == 1 and months <= 60)


def valid_world(stage, pn, pm, ln, td_positive):
    return ((stage == 4) == (pm == 1)
            and (stage not in (1, 2) or (pn, pm, ln) == (0, 0, 0))
            and (pn != 0 or (ln, td_positive) == (0, 0))
            and ((ln, pn) != (0, 1) or td_positive == 1))


STRUCTURAL_WORLDS = tuple(
    row for row in itertools.product(range(1, 5), range(3), range(2), range(2), range(2))
    if valid_world(*row)
)


def compatible_worlds(observed):
    entries = [(i, int(value > 0) if f == TD else value)
               for i, f in enumerate(STRUCTURE)
               if (value := observed.get(f)) is not None]
    return [world for world in STRUCTURAL_WORLDS
            if all(world[i] == value for i, value in entries)]


def implied_fields(observed):
    """Exact values forced by the supplied rules; positivity alone does not fix TD count."""
    worlds = compatible_worlds(observed)
    require(worlds, "Observed staging fields conflict with the locked rules.")
    return {field: worlds[0][i] for i, field in enumerate(STRUCTURE)
            if field not in observed
            and len({world[i] for world in worlds}) == 1
            and (field != TD or worlds[0][i] == 0)}


@dataclass(frozen=True)
class Case:
    key: str
    fold: int
    label: int
    values: dict
    template: str = ""
    live_key: str = ""


@dataclass(frozen=True)
class Cohort:
    name: str
    task: str
    fields: tuple
    cases: tuple

    @property
    def schema(self):
        return allowed_schema(self.task, self.fields)

    def split(self, fold):
        train = tuple(i for i, case in enumerate(self.cases) if case.fold != fold)
        held = tuple(i for i, case in enumerate(self.cases) if case.fold == fold)
        check_disjoint((self.cases[i].key for i in train), (self.cases[i].key for i in held))
        return train, held


def check_disjoint(train, held):
    train, held = set(train), set(held)
    require(train and held and train.isdisjoint(held), "Empty or overlapping patient partitions.")


def load_study(root=ROOT):
    processed = root / "data/processed"
    patients = read_index(processed / "patients.jsonl")
    labels = read_index(processed / "labels.jsonl")
    require(patients.keys() == labels.keys(), "Patient and label tables differ.")
    split_path = processed / "splits_cv5_seed42.json"
    locked = json.loads(split_path.read_text(encoding="utf-8"))
    partitions = locked["folds"]
    require(locked["seed"] == 42 and locked["num_folds"] == 5
            and locked["total_patients"] == len(patients)
            and set(partitions) == {f"fold_{i}" for i in range(5)}, "Unexpected locked folds.")
    membership = {}
    for fold in range(5):
        part = partitions[f"fold_{fold}"]
        identifiers = part["val_patient_ids"]
        require(len(set(identifiers)) == len(identifiers) == part["val_count"]
                and not membership.keys() & set(identifiers), "Invalid locked partition.")
        membership.update((key, fold) for key in identifiers)
    require(membership.keys() == patients.keys(), "Locked folds do not cover the cohort.")

    configs = json.loads((root / "configs/experiment_visibility.json").read_text(encoding="utf-8"))["tasks"]
    blocked = {task: configs[task]["admission_status"] for task in BLOCKED}
    require(all(value == "BLOCKED" for value in blocked.values()), "Blocked tasks must remain blocked.")
    for task, fields in ((OS, ATOMIC), (NRAS, ATOMIC[:-1])):
        cfg = configs[task]
        available = set(cfg["prompt_visible_fields"])
        available.update(itertools.chain.from_iterable(cfg["tool_gated_fields"].values()))
        forbidden = set(cfg["target_fields"] + cfg["forbidden_posterior_fields"]
                        + cfg["forbidden_identity_fields"])
        schema = set(allowed_schema(task, fields))
        require(schema <= available and not schema & forbidden, "Schema violates task visibility.")

    eligible = [pid for pid in sorted(patients)
                if landmark(labels[pid]["os_event_raw"], float(labels[pid]["os_months_raw"])) is not None]
    templates = {}
    for fold in range(5):
        group = [pid for pid in eligible if membership[pid] == fold]
        random.Random(SEED + fold).shuffle(group)
        templates.update((pid, tuple(TEMPLATES)[i % len(TEMPLATES)]) for i, pid in enumerate(group))
    fold0 = {pid: fmt_id("os_f0", i, 2)
             for i, pid in enumerate((p for p in eligible if membership[p] == 0), 1)}

    counters = Counter()
    os_cases, clean_cases, nras_cases = [], [], []
    for i, pid in enumerate(sorted(patients), 1):
        patient, label = patients[pid], labels[pid]
        values = {f: patient[f] for f in BASE + ATOMIC[:-1]}
        require(all(type(v) is int for v in values.values())
                and label[NRAS_FIELD] in (0, 1) and values[KRAS] in (0, 1)
                and values[TD] >= 0 and compatible_worlds(values), "Invalid approved feature or AJCC rule.")
        counters[(values[KRAS], label[NRAS_FIELD])] += 1
        counters["braf_ones"] += int(patient["braf_test_raw"] == 1)
        counters["mmr_ones"] += int(patient["mmr_msi_status_raw"] == 1)
        nras_cases.append(Case(fmt_id("nras_cv", i), membership[pid], label[NRAS_FIELD], values))
        if pid in templates:
            os_case = Case(fmt_id("os_cv", len(os_cases) + 1), membership[pid],
                           landmark(label["os_event_raw"], float(label["os_months_raw"])),
                           {**values, NRAS_FIELD: label[NRAS_FIELD]}, templates[pid], fold0.get(pid, ""))
            os_cases.append(os_case)
            if not label["surv_calendar_outlier_flag"]:
                clean_cases.append(os_case)
    clinical = tuple(Case(c.key, c.fold, c.label, {f: v for f, v in c.values.items() if f != KRAS})
                     for c in nras_cases)
    cohorts = (
        Cohort(OS, OS, ATOMIC, tuple(os_cases)),
        Cohort("nras_clinicopathology", NRAS, ATOMIC[:-2], clinical),
        Cohort("nras_sequential_kras", NRAS, ATOMIC[:-1], tuple(nras_cases)),
        Cohort("os_excluding_calendar_outliers", OS, ATOMIC, tuple(clean_cases)),
    )
    require([(len(c.cases), sum(row.label for row in c.cases)) for c in cohorts]
            == [(242, 69), (323, 165), (323, 165), (240, 69)] and len(fold0) == 46,
            "Locked endpoint cohort counts differ from protocol.")
    audit = {"blocked": blocked, "split_sha256": hashlib.sha256(split_path.read_bytes()).hexdigest(),
             "ajcc_rows_checked": len(patients), "ajcc_rule_violations": 0,
             "braf_ones": counters["braf_ones"], "mmr_ones": counters["mmr_ones"],
             "kras_by_nras": [[counters[(k, n)] for n in range(2)] for k in range(2)]}
    return cohorts, audit


def metrics(labels, probabilities, decisions=None):
    """Tie-aware AUROC, average precision, accuracy, Brier and equal-width ECE5."""
    if decisions is None:
        decisions = [int(p >= 0.5) for p in probabilities]
    n = len(labels)
    require(n and len(probabilities) == n and len(decisions) == n
            and all(y in (0, 1) for y in labels)
            and all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities), "Invalid metric inputs.")
    positives = sum(labels)
    negatives = n - positives
    bins = [[0, 0.0, 0] for _ in range(5)]
    for y, p in zip(labels, probabilities):
        bucket = bins[min(4, int(5 * p))]
        bucket[0] += 1
        bucket[1] += p
        bucket[2] += y
    rank_sum = ap = 0.0
    seen = seen_pos = 0
    for _, group in itertools.groupby(sorted(zip(probabilities, labels), reverse=True), key=lambda pair: pair[0]):
        group_labels = [y for _, y in group]
        group_pos = sum(group_labels)
        group_neg = len(group_labels) - group_pos
        rank_sum += group_pos * (negatives - (seen - seen_pos) - 0.5 * group_neg)
        seen += len(group_labels)
        seen_pos += group_pos
        ap += group_pos * seen_pos / seen
    return {
        "auroc": rank_sum / (positives * negatives) if positives and negatives else None,
        "auprc": ap / positives if positives else None,
        "accuracy": sum(y == d for y, d in zip(labels, decisions)) / n,
        "brier": sum((p - y) ** 2 for y, p in zip(labels, probabilities)) / n,
        "ece5": sum(abs(sum_p - sum_y) for _, sum_p, sum_y in bins) / n,
    }


def observation_ledger(case):
    return ObservationLedger(OS, case.live_key, set(BASE + ATOMIC), set(EXCLUDED))


def reveal(ledger, case, field, source):
    require(field in ledger.allowed_fields and field not in ledger.observations, "Invalid atomic reveal.")
    ledger.record(field, case.values[field], source=source,
                  acquisition_time="UNKNOWN", semantic_verified=field in VERIFIED)


def initial_ledger(case, full=False):
    ledger = observation_ledger(case)
    for field in BASE + (ATOMIC if full else TEMPLATES[case.template]):
        reveal(ledger, case, field, "full_reference" if full else "initial_record")
    return ledger


SYSTEM_PROMPT = """Estimate P(death within 60 months) in this retrospective colorectal cancer study.
Use only the observed values supplied for this case. Hidden fields can be requested individually.
TNM is overall AJCC stage I–IV, pN is pathologic nodal category N0/N1/N2, pM is M0/M1.
Lymph-node status is 0 negative or 1 positive. Tumor deposits is a nonnegative count.
In this dataset, TNM IV iff pM1. TNM I/II implies pN0, pM0 and lymph-node negative.
pN0 implies lymph-node negative and zero tumor deposits.
If lymph-node negative and pN1, there is at least one tumor deposit, with exact count still unknown.
Slide count counts indexed slides. Other raw codes retain unverified polarity or meaning.
When queries remain, decide whether the context is already sufficient for the risk decision.
If sufficient, return action SUFFICIENT_STOP. Otherwise choose the one logically non-redundant
hidden field most likely to change the risk decision and return action ACQUIRE:<exact field name>.
Give one sentence of reason. When asked to finalize, return risk_probability as P(death within
60 months), and decision HIGH_RISK_60M for p >= 0.5 or LOW_RISK_60M for p < 0.5, with one sentence.
The 0.5 boundary is an experimental convention. Do not issue treatment advice. Respond in JSON."""


class LiveClient:
    def __init__(self):
        # Load only the shared read-only transport, without modifying its module directory.
        import importlib.util

        path = Path("/home/hedongze/CHIMERA-agent/experiments/thesis/transport.py")
        spec = importlib.util.spec_from_file_location("task04_readonly_transport", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.backend = module.Backend(MODEL.copy())

    def ask(self, ledger, remaining, finalize, usage):
        visible = ledger.observed_values()
        hidden = [f for f in ATOMIC if f not in visible]
        actions = ["SUFFICIENT_STOP", *(f"ACQUIRE:{f}" for f in hidden)]
        if finalize:
            properties = {"risk_probability": {"type": "number", "minimum": 0, "maximum": 1},
                          "decision": {"enum": [HIGH, LOW]}}
        else:
            properties = {"action": {"enum": actions}}
        properties["reason"] = {"type": "string", "minLength": 1, "maxLength": 450}
        schema = {"type": "object", "properties": properties, "required": list(properties),
                  "additionalProperties": False}
        view = {"observed_values": visible, "hidden_fields": hidden, "queries_remaining": remaining,
                "instruction": "Give the final probability and decision now." if finalize
                               else "Choose one field or stop with one sentence of reason."}
        request = {"model": MODEL["id"], "temperature": 0, "seed": SEED, "stream": False,
                   "chat_template_kwargs": {"enable_thinking": False}, "reasoning_budget_tokens": 0,
                   "response_format": {"type": "json_object", "schema": schema},
                   "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                {"role": "user", "content": encode(view)}]}
        for limit in (320, 640):
            request["max_tokens"] = limit
            usage["requests"] += 1
            try:
                receipt = self.backend.count(request)
                require(receipt["fits"], "Live request exceeds context window.")
                response = self.backend.send("/v1/chat/completions", request)
                stats = response["usage"]
                usage["input_tokens"] += int(stats["prompt_tokens"])
                usage["output_tokens"] += int(stats["completion_tokens"])
                require(stats["prompt_tokens"] == receipt["input_tokens"], "Live token receipt mismatch.")
                choice = response["choices"][0]
                if choice["finish_reason"] == "length":
                    raise ValueError
                content = choice["message"]["content"]
                require(not search_private_response(content), "Identifier-like model text was suppressed.")
                result = json.loads(content)
                reason = result["reason"]
                if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 450:
                    raise ValueError
                if finalize:
                    p = result["risk_probability"]
                    decision = result["decision"]
                    if type(p) not in (int, float) or not 0 <= p <= 1 or decision not in (HIGH, LOW):
                        raise ValueError
                    return {"probability": float(p), "decision": decision, "reason": reason,
                            "decision_probability_consistent": decision == (HIGH if p >= 0.5 else LOW)}
                if result["action"] not in actions:
                    raise ValueError
                return {"action": result["action"], "reason": reason}
            except Exception:
                # Raw transport errors and rejected model content never reach stdout or disk.
                usage["failed_requests"] += 1
        return None


def search_private_response(content):
    return isinstance(content, str) and RAW_ID.search(content) is not None


class MockClient:
    """Deterministic protocol fixture used solely by --dry-run."""

    def ask(self, ledger, remaining, finalize, usage):
        usage["requests"] += 1
        visible = ledger.observed_values()
        if not finalize:
            candidates = [f for f in (PM, TNM, PN, PNI, *ATOMIC)
                          if f not in visible and f not in implied_fields(visible)]
            if candidates and visible.get(TNM) != 4:
                return {"action": f"ACQUIRE:{candidates[0]}", "reason": "Dry-run fixture query."}
            return {"action": "SUFFICIENT_STOP", "reason": "Dry-run fixture stop."}
        p = 0.20 + 0.45 * (visible.get(TNM) == 4 or visible.get(PM) == 1)
        return {"probability": p, "decision": HIGH if p >= 0.5 else LOW,
                "reason": "Dry-run fixture probability.", "decision_probability_consistent": True}


def live_episode(client, case, budget):
    start = time.monotonic()
    full = budget == "full"
    ledger = initial_ledger(case, full)
    initial = ledger.observed_values()
    usage = Counter(requests=0, failed_requests=0, input_tokens=0, output_tokens=0)
    steps = []
    stopped = "full_reference" if full else "budget_exhausted"
    limit = 0 if full else budget
    for remaining in range(limit, 0, -1):
        reply = client.ask(ledger, remaining, False, usage)
        if reply is None:
            stopped = "invalid_selection"
            break
        action = reply["action"]
        if action == "SUFFICIENT_STOP":
            steps.append(reply)
            stopped = "sufficient_stop"
            break
        field = action.removeprefix("ACQUIRE:")
        redundant = field in implied_fields(ledger.observed_values())
        reveal(ledger, case, field, "live_atomic_query")
        steps.append({**reply, "field": field, "returned_value": case.values[field],
                      "logically_implied_before_query": redundant})
    final = client.ask(ledger, 0, True, usage)
    return {"case_id": case.live_key, "template": case.template,
            "policy": "live_35b_mediq_autonomous", "budget": budget,
            "initial_observations": initial, "steps": steps, "stop_status": stopped,
            "observation_ledger": ledger.observed_values(), "provenance": ledger.provenance(),
            "queries_used": sum("field" in step for step in steps),
            "redundant_queries": sum(step.get("logically_implied_before_query", False) for step in steps),
            "final": final, "outcome": case.label, "usage": dict(usage),
            "seconds": round(time.monotonic() - start, 4) if not isinstance(client, MockClient) else 0.0}


def run_live(cases):
    client = LiveClient()
    # Run each case's independent budget episodes on the same server.
    def run_case(case):
        return [live_episode(client, case, b) for b in (0, 1, 2, "full")]

    traces = []
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for index, rows in enumerate(pool.map(run_case, cases), 1):
                traces.extend(rows)
                if index % 10 == 0 or index == len(cases):
                    print(f"Live Fold 0 cases completed: {index}/{len(cases)}.", flush=True)
        client.backend.verify()
        return traces, {k: v for k, v in client.backend.identity.items() if k != "reported_model_path"}
    finally:
        client.backend.client.close()


@dataclass
class Curve:
    # Dimensions are repetitions, nominal budget, patient.
    probabilities: object
    queries: object
    redundant: object
    decisions: object = None
    selected: object = None

    def subset(self, indices):
        return Curve(self.probabilities[..., indices], self.queries[..., indices],
                     self.redundant[..., indices],
                     None if self.decisions is None else self.decisions[..., indices])


def load_science():
    global np, fit_estimator, predict_pos, logit_col, LogisticRegression, StratifiedGroupKFold
    global roc_auc_score, threadpool_limits
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedGroupKFold
    from threadpoolctl import threadpool_limits

    from run_predictor_baselines import fit_estimator, logit_col, predict_pos


class Predictor:
    def __init__(self, schema, estimator, calibrator=None):
        self.schema = list(schema)
        self.estimator = estimator
        self.calibrator = calibrator

    def __call__(self, masked_values):
        p = predict_pos(self.estimator, self.schema, masked_values, np.isfinite(masked_values))
        return p if self.calibrator is None else self.calibrator.predict_proba(logit_col(p))[:, 1]


def array_for(cohort):
    return np.array([[case.values[field] for field in cohort.schema] for case in cohort.cases], dtype=float)


def initial_mask(cohort, indices, recovery):
    mask = np.zeros((len(indices), len(cohort.schema)), dtype=bool)
    mask[:, :len(BASE)] = True
    if recovery:
        for row, index in enumerate(indices):
            for field in TEMPLATES[cohort.cases[index].template]:
                mask[row, cohort.schema.index(field)] = True
    return mask


def augment_training(x, y, patient_indices, cohort, train, held):
    check_disjoint(train, held)
    require(set(patient_indices) <= set(train), "Mask augmentation received a held-out patient.")
    f = len(BASE)
    k = len(cohort.fields)
    samples, targets, groups = [], [], []
    for row, group in enumerate(patient_indices):
        rng = random.Random(SEED + 997 * int(group))
        randomized = rng.sample(range(f, f + k), k)
        masks = {tuple(range(f, f + b)) for b in range(k + 1)}
        masks.update(tuple(sorted(randomized[:b])) for b in range(k + 1))
        if cohort.task == OS:
            for template in TEMPLATES.values():
                present = tuple(cohort.schema.index(field) for field in template)
                rest = [j for j in range(f, f + k) if j not in present]
                extras = rng.sample(rest, 2)
                masks.update(tuple(sorted(present + tuple(extras[:b]))) for b in range(3))
        for cols in sorted(masks):
            visible = np.full(x.shape[1], np.nan)
            columns = [*range(f), *cols]
            visible[columns] = x[row, columns]
            samples.append(visible)
            targets.append(y[row])
            groups.append(group)
    return np.array(samples), np.array(targets), np.array(groups)


def train_models(cohort, x, y, train, held):
    train, held = np.asarray(train), np.asarray(held)
    check_disjoint(train, held)
    xx, yy, groups = augment_training(x[train], y[train], train, cohort, train, held)
    splitter = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED)
    # Split unique patients, then apply the same partition to every augmented view.
    partitions = []
    for it, iv in splitter.split(x[train], y[train], groups=train):
        inner_train, inner_valid = train[it], train[iv]
        check_disjoint(inner_train, inner_valid)
        check_disjoint(np.concatenate([inner_train, inner_valid]), held)
        partitions.append((inner_train, inner_valid, np.isin(groups, inner_train), np.isin(groups, inner_valid)))
    require(sum(int(valid_mask.sum()) for _, _, _, valid_mask in partitions) == len(yy)
            and np.all(np.sum([valid_mask for _, _, _, valid_mask in partitions], axis=0) == 1),
            "Each training view must have exactly one inner OOF score.")
    result = {}
    schema = list(cohort.schema)
    for arm in MODELS:
        raw = np.empty(len(yy))
        predictors = []
        for inner_train, inner_valid, train_rows, valid_rows in partitions:
            part_x, part_y = xx[train_rows], yy[train_rows]
            estimator = fit_estimator(arm, schema, part_x, np.isfinite(part_x), part_y)
            inner = Predictor(schema, estimator)
            raw[valid_rows] = inner(xx[valid_rows])
            predictors.append((inner_train, inner_valid, inner))
        platt = LogisticRegression(C=1.0, max_iter=500, random_state=SEED).fit(logit_col(raw), yy)
        estimator = fit_estimator(arm, schema, xx, np.isfinite(xx), yy)
        result[arm] = (Predictor(schema, estimator, platt),
                       [(it, iv, Predictor(schema, inner.estimator, platt))
                        for it, iv, inner in predictors])
    return result, [{"train": len(it), "validation": len(iv)} for it, iv, _, _ in partitions]


def learned_order(cohort, x, y, inner):
    """Greedy marginal AUROC gain, measured only on held-inner-split patients."""
    order, steps = [], []
    remaining = list(range(len(BASE), len(cohort.schema)))
    while remaining:
        scores = np.zeros(len(remaining) + 1)
        for _, valid, predictor in inner:
            baseline = np.full_like(x[valid], np.nan)
            columns = [*range(len(BASE)), *order]
            baseline[:, columns] = x[valid][:, columns]
            scenarios = np.repeat(baseline[None, :, :], len(remaining) + 1, axis=0)
            for index, field in enumerate(remaining, 1):
                scenarios[index, :, field] = x[valid, field]
            probs = predictor(scenarios.reshape(-1, len(cohort.schema))).reshape(len(scenarios), -1)
            scores += [roc_auc_score(y[valid], row) for row in probs]
        scores /= len(inner)
        best = max(range(len(remaining)), key=lambda index: round(float(scores[index + 1]), 12))
        steps.append({cohort.schema[f]: float(gain - scores[0])
                      for f, gain in zip(remaining, scores[1:])})
        order.append(remaining.pop(best))
    return order, steps


def named(row, schema):
    return {f: float(v) for f, v in zip(schema, row) if np.isfinite(v)}


def mask_path(x, init, order, schema, predictor, budget, dedup=False):
    states = np.where(init, x, np.nan)
    queries = np.zeros((budget + 1, len(x)), dtype=int)
    waste = np.zeros_like(queries)
    selected = np.full_like(queries, -1)
    history = [states.copy()]
    for step in range(1, budget + 1):
        queries[step] = queries[step - 1]
        waste[step] = waste[step - 1]
        for i, row in enumerate(states):
            implied = implied_fields(named(row, schema))
            for field in order[i]:
                if np.isfinite(row[field]) or (dedup and schema[field] in implied):
                    continue
                row[field] = x[i, field]
                queries[step, i] += 1
                waste[step, i] += schema[field] in implied
                selected[step, i] = field
                break
        history.append(states.copy())
    p = predictor(np.array(history).reshape(-1, x.shape[1])).reshape(queries.shape)
    return Curve(p[None, ...], queries[None, ...], waste[None, ...], selected=selected[None, ...])


class ConditionalPolicy:
    def __init__(self, schema, train_x, train_keys, held_keys):
        check_disjoint(train_keys, held_keys)
        require(len(train_x) == len(train_keys), "Conditional pool does not match training patients.")
        self.schema = schema
        self.train = train_x
        self.scales = np.maximum(np.ptp(train_x, axis=0), 1)
        self.struct = [schema.index(f) for f in STRUCTURE]

    def candidates(self, row):
        evidence = named(row, self.schema)
        observed = np.isfinite(row)
        implied = implied_fields(evidence)
        missing = [j for j in range(len(BASE), len(row))
                   if not observed[j] and self.schema[j] not in implied]
        if not missing:
            return
        cols = np.flatnonzero(observed)
        delta = (self.train[:, cols] != row[cols]).astype(float)
        for field in (TD, SLIDE):
            if field in evidence:
                j = self.schema.index(field)
                delta[:, cols == j] = (np.abs(self.train[:, j:j + 1] - row[j]) / self.scales[j])
        weights = np.where(cols < len(BASE), 0.25, 1.0)
        distance = delta @ weights
        nearest = np.argsort(distance, kind="stable")
        # Include distance ties at the Kth neighbor, so row ordering is immaterial.
        # Exclude hypothetical values inconsistent with the known staging facts.
        possible = compatible_worlds(evidence)
        for j in missing:
            field = self.schema[j]
            compatible = nearest
            if j in self.struct:
                i = self.struct.index(j)
                valid = {world[i] for world in possible}
                values = self.train[nearest, j]
                if field == TD:
                    values = values > 0
                compatible = nearest[np.isin(values, list(valid))]
            if len(compatible) == 0:
                continue
            distances = distance[compatible]
            cutoff = distances[min(len(distances), K_NEIGHBORS) - 1]
            neighbors = compatible[distances <= cutoff]
            levels, counts = np.unique(self.train[neighbors, j], return_counts=True)
            variants = np.repeat(row[None, :], len(levels), axis=0)
            variants[:, j] = levels
            yield j, variants, counts / counts.sum()


def entropy(p):
    clipped = np.clip(p, 1e-8, 1 - 1e-8)
    return -clipped * np.log(clipped) - (1 - clipped) * np.log1p(-clipped)


def voi_path(x, init, policy, predictor, budget):
    shape = (budget + 1, len(x))
    p = np.empty(shape)
    queries = np.zeros(shape, dtype=int)
    selected = np.full(shape, -1, dtype=int)
    step_utility = np.full((budget, len(x)), -np.inf)
    states = np.where(init, x, np.nan)
    for b in range(budget + 1):
        p[b] = predictor(states)
        if b == budget:
            break
        variants, recipes = [], []
        cursor = 0
        for i, row in enumerate(states):
            for j, options, weights in policy.candidates(row):
                recipes.append((i, j, weights, slice(cursor, cursor + len(options))))
                cursor += len(options)
                variants.extend(options)
        queries[b + 1] = queries[b]
        if not variants:
            continue
        hypothetical = predictor(np.asarray(variants))
        best_tie = np.full(len(x), -np.inf)
        for i, j, weights, span in recipes:
            p0, p1 = p[b, i], hypothetical[span]
            effect = float(weights @ (np.abs(p1 - p0) + FLIP_WEIGHT * ((p1 >= 0.5) != (p0 >= 0.5))))
            tie_break = float(entropy(p0) - weights @ entropy(p1))
            if ((round(effect, 12), round(tie_break, 12))
                    > (round(float(step_utility[b, i]), 12), round(float(best_tie[i]), 12))):
                step_utility[b, i] = effect
                best_tie[i] = tie_break
                selected[b + 1, i] = j
        take = np.flatnonzero(selected[b + 1] >= 0)
        columns = selected[b + 1, take]
        states[take, columns] = x[take, columns]
        queries[b + 1, take] += 1
    return Curve(p[None, ...], queries[None, ...], np.zeros_like(queries)[None, ...],
                 selected=selected[None, ...]), step_utility


def stop_curve(path, utility, threshold):
    last = np.full(utility.shape[1], utility.shape[0], dtype=int)
    rows, cols = np.nonzero(utility < threshold)
    np.minimum.at(last, cols, rows)
    step = np.minimum(np.arange(utility.shape[0] + 1)[:, None], last)
    patient = np.arange(utility.shape[1])[None, :]
    selected = path.selected[:, step, patient].copy()
    selected[:, np.arange(utility.shape[0] + 1)[:, None] > last] = -1
    return Curve(path.probabilities[:, step, patient], path.queries[:, step, patient],
                 path.redundant[:, step, patient], selected=selected)


def fit_thresholds(cohort, x, inner, recovery, budget):
    scores = []
    for train, valid, predictor in inner:
        policy = ConditionalPolicy(cohort.schema, x[train], train, valid)
        _, utility = voi_path(x[valid], initial_mask(cohort, valid, recovery), policy, predictor, budget)
        scores.extend(utility[np.isfinite(utility)])
    require(scores, "No finite training utility for early-stop thresholds.")
    return dict(zip(QUANTILES, map(float, np.percentile(scores, QUANTILES))))


def concat_repetitions(curves):
    return Curve(*(np.concatenate([getattr(c, attr) for c in curves], axis=0)
                   for attr in ("probabilities", "queries", "redundant")),
                 selected=np.concatenate([c.selected for c in curves], axis=0))


def evaluate_paths(cohort, x, held, predictor, trained_order, policy, thresholds, recovery):
    names = RECOVERY_POLICIES if recovery else COLD_POLICIES
    budget = 2 if recovery else len(cohort.fields)
    init = initial_mask(cohort, held, recovery)
    xe = x[held]
    clinical = list(range(len(BASE), len(cohort.schema)))

    def fixed_path(order, dedup=False):
        return mask_path(xe, init, [order] * len(held), cohort.schema, predictor, budget, dedup)

    def random_orders(seed):
        rng = random.Random(seed)
        return [rng.sample(clinical, len(clinical)) for _ in held]

    curves = {
        names["random"]: concat_repetitions([
            mask_path(xe, init, random_orders(seed), cohort.schema, predictor, budget)
            for seed in RANDOM_SEEDS
        ]),
        names["clinical"]: fixed_path(clinical),
        names["global"]: fixed_path(trained_order),
        names["dedup"]: fixed_path(trained_order, True),
    }
    adaptive, utility = voi_path(xe, init, policy, predictor, budget)
    curves[names["adaptive"]] = adaptive
    for q, tau in thresholds.items():
        name = names["stop"] if q == 50 else f"{names['stop']}_q{q}"
        curves[name] = stop_curve(adaptive, utility, tau)
    if cohort.name == "nras_sequential_kras":
        kras = cohort.schema.index(KRAS)
        curves["kras_first_control"] = fixed_path([kras] + [j for j in clinical if j != kras])
    if recovery:
        full = predictor(xe)
        curves["full_reference"] = Curve(full[None, None, :],
                                         np.full((1, 1, len(held)), len(cohort.fields) - 3),
                                         np.zeros((1, 1, len(held)), dtype=int))
    return curves


def merge_curves(destination, batch, held, n):
    for name, curve in batch.items():
        if name not in destination:
            shape = (*curve.probabilities.shape[:2], n)
            destination[name] = Curve(np.full(shape, np.nan), np.zeros(shape, dtype=int),
                                      np.zeros(shape, dtype=int),
                                      selected=None if curve.selected is None else np.full(shape, -1))
        merged = destination[name]
        for attr in ("probabilities", "queries", "redundant", "selected"):
            values = getattr(curve, attr)
            if values is not None:
                getattr(merged, attr)[..., held] = values


def fit_baseline(x, y, train, held, schema, name):
    check_disjoint(train, held)
    prior = float(np.mean(y[train]))
    if name == "majority_prior":
        return np.full(len(held), prior)
    values = x[:, schema.index(name)]
    probabilities = []
    for value in values[held]:
        group = train[values[train] == value]
        probabilities.append((y[group].sum() + 4 * prior) / (len(group) + 4))
    return np.asarray(probabilities)


def held_reference(cohort, x, predictor, held):
    scores = {"initial": predictor(np.where(initial_mask(cohort, held, False), x[held], np.nan)),
              "full": predictor(x[held])}
    if cohort.name == "nras_sequential_kras":
        j = cohort.schema.index(KRAS)
        base = np.where(initial_mask(cohort, held, False), x[held], np.nan)
        base[:, j] = x[held, j]
        scores["initial_plus_kras"] = predictor(base)
        only_other = x[held].copy()
        only_other[:, j] = np.nan
        scores["all_except_kras"] = predictor(only_other)
    return scores


def score_cohort(cohort):
    x = array_for(cohort)
    y = np.asarray([c.label for c in cohort.cases])
    n = len(y)
    cold, recovery, references = ({model: {} for model in MODELS} for _ in range(3))
    baseline_names = ["majority_prior", TNM if cohort.task == OS else PNI]
    if KRAS in cohort.fields and cohort.task == NRAS:
        baseline_names.append(KRAS)
    baselines = {name: np.full(n, np.nan) for name in baseline_names}
    fold_audit = []
    live_fold_models = {}
    for fold in range(5):
        train, held = map(np.asarray, cohort.split(fold))
        fitted, inner_audit = train_models(cohort, x, y, train, held)
        details = {"fold": fold, "train": len(train), "evaluation": len(held),
                   "evaluation_positives": int(y[held].sum()), "disjoint": True,
                   "inner_group_splits": inner_audit, "models": {}}
        if cohort.task == OS:
            details["templates"] = dict(Counter(cohort.cases[i].template for i in held))
        for name in baseline_names:
            baselines[name][held] = fit_baseline(x, y, train, held, cohort.schema, name)
        for model, (predictor, inner) in fitted.items():
            if cohort.name == OS and fold == 0:
                live_fold_models[model] = predictor
            order, gains = learned_order(cohort, x, y, inner)
            policy = ConditionalPolicy(cohort.schema, x[train], train, held)
            tau = fit_thresholds(cohort, x, inner, False, len(cohort.fields))
            detail = {"importance_order": [cohort.schema[j] for j in order], "inner_marginal_auroc_gain": gains,
                      "cold_stop_thresholds": tau}
            merge_curves(cold[model], evaluate_paths(cohort, x, held, predictor, order, policy, tau, False), held, n)
            if cohort.name == OS:
                tau = fit_thresholds(cohort, x, inner, True, 2)
                detail["recovery_stop_thresholds"] = tau
                merge_curves(recovery[model],
                             evaluate_paths(cohort, x, held, predictor, order, policy, tau, True), held, n)
            for name, scores in held_reference(cohort, x, predictor, held).items():
                references[model].setdefault(name, np.full(n, np.nan))[held] = scores
            details["models"][model] = detail
        fold_audit.append(details)
        print(f"Completed {cohort.name} CV fold {fold + 1}/5.", flush=True)
    for curves in (*cold.values(), *recovery.values()):
        require(all(np.isfinite(item.probabilities).all() for item in curves.values()),
                "A locked evaluation patient did not receive an OOF score.")
    info = {"n": n, "positives": int(y.sum()), "base_fields": BASE, "atomic_fields": cohort.fields,
            "folds": fold_audit,
            "baselines": {name: metrics(y, p) for name, p in baselines.items()},
            "model_endpoints": {model: {name: metrics(y, p) for name, p in stages.items()}
                                for model, stages in references.items()}}
    if cohort.name == "nras_sequential_kras":
        info["kras_step_diagnostics"] = {
            model: {arm: acquisition_deltas(cold[model][arm], cohort.schema.index(KRAS), y)
                    for arm in (COLD_POLICIES["random"], COLD_POLICIES["clinical"], COLD_POLICIES["global"],
                                COLD_POLICIES["adaptive"], "kras_first_control")}
            for model in MODELS
        }
    return info, cold, recovery, references, live_fold_models


def acquisition_deltas(curve, field, labels):
    selection = curve.selected[:, 1:, :]
    decisions = curve.probabilities >= 0.5
    delta = np.diff(curve.probabilities, axis=1)
    gains = -np.diff((curve.probabilities - labels) ** 2, axis=1)
    flips = np.diff(decisions, axis=1)
    result = {}
    for tag, mask in (("kras", selection == field), ("other", (selection >= 0) & (selection != field))):
        result[tag] = {"n_steps_across_repetitions": int(mask.sum()),
                       "mean_abs_probability_shift": float(np.mean(np.abs(delta[mask]))) if mask.any() else None,
                       "mean_brier_improvement": float(np.mean(gains[mask])) if mask.any() else None,
                       "flip_fraction": float(np.mean(flips[mask])) if mask.any() else None}
    result["kras_acquired_fraction_by_step"] = (selection == field).mean(axis=(0, 2)).tolist()
    return result


def curve_rows(study, model, arm, curve, labels):
    rows = []
    budgets = ("full",) if arm == "full_reference" else range(curve.probabilities.shape[1])
    for j, budget in enumerate(budgets):
        p = curve.probabilities[:, j, :]
        d = curve.decisions
        measured = [metrics(labels, values, None if d is None else d[r, j])
                    for r, values in enumerate(p)]
        queried, redundant = curve.queries[:, j, :], curve.redundant[:, j, :]
        row = {"study": study, "model": model, "policy": arm, "budget": budget,
               "n": len(labels), "repetitions": len(p),
               "average_queries": float(queried.mean()),
               "redundancy_waste_rate": float(redundant.sum() / queried.sum())
               if queried.sum() and arm != "full_reference" else None}
        for metric in measured[0]:
            samples = [value[metric] for value in measured]
            row[metric] = float(np.mean(samples))
            row[f"{metric}_sd"] = float(np.std(samples, ddof=1)) if len(samples) > 1 else 0.0
        rows.append(row)
    return rows


class PairedBootstrap:
    """Resample whole patients, matched across policies, within locked fold and label."""

    def __init__(self, cases):
        self.y = np.asarray([case.label for case in cases])
        groups = {}
        for i, case in enumerate(cases):
            groups.setdefault((case.fold, case.label), []).append(i)
        rng = np.random.default_rng(SEED)
        self.weights = np.zeros((BOOTSTRAPS + 1, len(cases)), dtype=np.float64)
        self.weights[0] = 1
        for group in groups.values():
            sizes = rng.multinomial(len(group), np.full(len(group), 1 / len(group)), size=BOOTSTRAPS)
            self.weights[1:, group] = sizes
        self.scale = (self.weights @ self.y) * (self.weights @ (1 - self.y))

    def auc(self, p):
        order = np.argsort(p, kind="stable")
        scores = p[order]
        start = np.searchsorted(scores, scores, side="left")
        end = np.searchsorted(scores, scores, side="right")
        positive = self.y[order]
        result = np.empty(len(self.weights))
        for i in range(0, len(result), 256):
            rows = slice(i, i + 256)
            weights = self.weights[rows, :][:, order]
            cneg = np.pad(np.cumsum(weights * (1 - positive), axis=1), ((0, 0), (1, 0)))
            product = (weights * positive) * (cneg[:, start] + cneg[:, end])
            result[rows] = 0.5 * product.sum(axis=1) / self.scale[rows]
        return result

    def profile(self, curve, initial_auc, full_auc):
        p, queries, waste = curve.probabilities, curve.queries, curve.redundant
        auc = np.array([np.mean([self.auc(row) for row in p[:, j]], axis=0) for j in range(p.shape[1])])
        query = queries.mean(axis=0) @ self.weights.T
        waste_counts = waste.mean(axis=0) @ self.weights.T
        rate = np.divide(waste_counts, query, out=np.full_like(waste_counts, np.nan), where=query > 0)
        cost = query / len(self.y)
        areas = (auc[0] + 2 * auc[1:-1].sum(axis=0) + auc[-1]) / (2 * (len(auc) - 1))
        full_target = 0.95 * full_auc
        gain_target = initial_auc + 0.95 * (full_auc - initial_auc)
        return {
            "auroc": auc, "brier": ((p - self.y) ** 2).mean(axis=0) @ self.weights.T / len(self.y),
            "redundancy_waste_rate": rate, "average_queries": cost, "auac": areas,
            "queries_to_95pct_full": crossing(auc, cost, full_target),
            "queries_to_95pct_gain": crossing(auc, cost, gain_target, full_auc > initial_auc),
        }


def crossing(auc, cost, target, defined=True):
    # Right-censored at maximum nominal budget. The cap is a comparison statistic.
    pass_target = auc >= target
    attained = np.any(pass_target, axis=0)
    first = np.argmax(pass_target, axis=0)
    observed_cost = cost[first, np.arange(len(target))]
    return np.where(defined, np.where(attained, observed_cost, np.nan), np.nan), np.where(
        defined, np.where(attained, observed_cost, len(auc)), np.nan)


def interval(samples):
    point = float(samples[0]) if np.isfinite(samples[0]) else None
    draws = samples[1:][np.isfinite(samples[1:])]
    low, high = map(float, np.percentile(draws, [2.5, 97.5])) if len(draws) else (None, None)
    return {"estimate": point, "ci95": [low, high], "valid_replicates": len(draws)}


def comparison(a, b):
    diff = a - b
    result = interval(diff)
    draws = diff[1:][np.isfinite(diff[1:])]
    point = result["estimate"]
    result["p_two_sided"] = (float((1 + np.sum(np.abs(draws - point) >= abs(point) - 1e-12)) / (len(draws) + 1))
                             if point is not None and len(draws) else None)
    return result


def summarize_profiles(profiles):
    result = {}
    for name, values in profiles.items():
        summary = {"auac": interval(values["auac"])}
        for key in ("queries_to_95pct_full", "queries_to_95pct_gain"):
            actual, capped = values[key]
            summary[key] = {"attained": bool(np.isfinite(actual[0])),
                            "average_queries_at_first_crossing": float(actual[0]) if np.isfinite(actual[0]) else None,
                            "capped": interval(capped),
                            "bootstrap_attainment_fraction": float(np.isfinite(actual[1:]).mean())}
        result[name] = summary
    return result


def paired_profiles(bootstrap, curves, full_probabilities, pairs):
    full_auc = bootstrap.auc(full_probabilities)
    profiles = {}
    for name, curve in curves.items():
        if name == "full_reference":
            continue
        initial_auc = bootstrap.auc(curve.probabilities[0, 0])
        profiles[name] = bootstrap.profile(curve, initial_auc, full_auc)
    comparisons = {}
    for arm, control in pairs:
        a, b = profiles[arm], profiles[control]
        differences = {"auac": comparison(a["auac"], b["auac"])}
        for key in ("queries_to_95pct_full", "queries_to_95pct_gain"):
            differences[key + "_capped"] = comparison(a[key][1], b[key][1])
        differences["by_budget"] = {
            str(j): {key: comparison(a[key][j], b[key][j])
                     for key in ("auroc", "brier", "redundancy_waste_rate", "average_queries")}
            for j in range(a["auroc"].shape[0])
        }
        comparisons[f"{arm}_vs_{control}"] = differences
    return {"full_auroc": interval(full_auc), "policies": summarize_profiles(profiles), "comparisons": comparisons}


def policy_pairs(names):
    return [(names["adaptive"], names[control]) for control in ("global", "random", "dedup")] + [
        (names["dedup"], names["global"]), (names["stop"], names["adaptive"]),
        (names["stop"], names["global"]), (names["global"], names["clinical"]),
    ]


def pareto_points(rows):
    candidates = [row for row in rows if row["policy"].startswith("conditional_voi")
                  and row["budget"] != "full"]
    criteria = {"auroc": -1, "brier": 1}
    result = {}
    for key, sign in criteria.items():
        points = {(row["average_queries"], row[key]) for row in candidates}
        frontier = []
        best = math.inf
        for cost, score in sorted(points, key=lambda item: (item[0], item[1] * sign)):
            if score * sign < best - 1e-12:
                frontier.append({"average_queries": cost, key: score})
                best = score * sign
        result[key] = frontier
    return result


def nras_contrast(cases, references):
    bootstrap = PairedBootstrap(cases)
    result = {}
    for name, p in references.items():
        result[name] = {}
        for arm, control in (("initial_plus_kras", "initial"), ("full", "all_except_kras"),
                             ("full", "initial_plus_kras"), ("all_except_kras", "initial")):
            gain = (p[arm] - bootstrap.y) ** 2 - (p[control] - bootstrap.y) ** 2
            result[name][f"{arm}_vs_{control}"] = {
                "auroc": comparison(bootstrap.auc(p[arm]), bootstrap.auc(p[control])),
                "brier": comparison((bootstrap.weights @ gain) / len(cases), np.zeros(BOOTSTRAPS + 1)),
            }
    return result


def analyze_cohorts(cohorts):
    summary, rows, fold0_bundle = {}, [], None
    for cohort in cohorts:
        info, cold, recovery, references, live_models = score_cohort(cohort)
        summary[cohort.name] = info
        if cohort.name == "nras_sequential_kras":
            info["paired_kras_controls"] = nras_contrast(cohort.cases, references)
        labels = [case.label for case in cohort.cases]
        bootstrap = PairedBootstrap(cohort.cases)
        info["cold_start"] = {}
        for model, curves in cold.items():
            model_rows = [r for name, c in curves.items()
                          for r in curve_rows(cohort.name + "_cold", model, name, c, labels)]
            analysis = paired_profiles(bootstrap, curves, references[model]["full"], policy_pairs(COLD_POLICIES))
            info["cold_start"][model] = {**analysis, "pareto_frontier": pareto_points(model_rows)}
            rows.extend(model_rows)
        if cohort.name == OS:
            info["partial_recovery"] = {}
            for model, curves in recovery.items():
                model_rows = [r for name, c in curves.items()
                              for r in curve_rows("os_partial_cv", model, name, c, labels)]
                analysis = paired_profiles(bootstrap, curves, references[model]["full"],
                                           policy_pairs(RECOVERY_POLICIES))
                info["partial_recovery"][model] = {**analysis, "pareto_frontier": pareto_points(model_rows)}
                rows.extend(model_rows)
            fold0_bundle = (cohort, recovery, live_models)
        print(f"Paired inference completed for {cohort.name}.", flush=True)
    return summary, rows, fold0_bundle


def live_curves(bundle, traces):
    cohort, recovery, live_models = bundle
    _, held = cohort.split(0)
    cases = [cohort.cases[i] for i in held]
    labels = [case.label for case in cases]
    by_key = {(r["case_id"], r["budget"]): r for r in traces}
    require(len(by_key) == len(traces) == len(cases) * 4, "Live budget episodes missing or duplicated.")
    ledger = [[by_key[(case.live_key, b)] for case in cases] for b in (0, 1, 2, "full")]
    count = np.asarray([[trace["queries_used"] for trace in level] for level in ledger])
    redundant = np.asarray([[trace["redundant_queries"] for trace in level] for level in ledger])
    prob = np.asarray([[trace["final"]["probability"] if trace["final"] else 0.5 for trace in level]
                       for level in ledger])
    decisions = np.asarray([[int(trace["final"]["decision"] == HIGH) if trace["final"] else -1
                             for trace in level] for level in ledger])
    direct = Curve(prob[None, :3], count[None, :3], redundant[None, :3], decisions[None, :3])
    bootstrap = PairedBootstrap(cases)
    rows, bootstrap_results = [], {}
    for model, predictor in live_models.items():
        curves = {arm: curve.subset(held) for arm, curve in recovery[model].items()}
        masked = np.asarray([[trace["observation_ledger"].get(f, np.nan) for f in cohort.schema]
                             for level in ledger for trace in level])
        selected_p = predictor(masked).reshape(4, len(cases))
        for j, level in enumerate(ledger):
            for i, trace in enumerate(level):
                trace.setdefault("calibrated_predictor_probabilities", {})[model] = float(selected_p[j, i])
        for b in (0, 3):
            reference = (curves[RECOVERY_POLICIES["global"]].probabilities[0, 0] if b == 0
                         else curves["full_reference"].probabilities[0, 0])
            require(np.allclose(reference, selected_p[b], atol=1e-12, rtol=0),
                    "Live and offline reference ledgers disagree.")
        curves[LIVE_SELECT] = Curve(selected_p[None, :3], count[None, :3], redundant[None, :3])
        rows.extend(r for name, curve in curves.items() for r in curve_rows("os_partial_fold0", model, name, curve, labels))
        curves[LIVE_DIRECT] = direct
        comparisons = [(LIVE_SELECT, RECOVERY_POLICIES[key]) for key in ("random", "global", "adaptive", "dedup")]
        comparisons.extend((LIVE_DIRECT, arm) for arm in (LIVE_SELECT, *(RECOVERY_POLICIES[k]
                            for k in ("random", "global", "adaptive"))))
        bootstrap_results[model] = paired_profiles(bootstrap, curves, selected_p[3], comparisons)
    rows.extend(curve_rows("os_partial_fold0", "qwen35b", LIVE_DIRECT, direct, labels))
    # A separate direct-model full-information reference with no acquisition charges.
    direct_full = Curve(prob[None, 3:], np.zeros((1, 1, len(cases))), np.zeros((1, 1, len(cases))),
                        decisions[None, 3:])
    rows.extend(curve_rows("os_partial_fold0", "qwen35b", "full_reference", direct_full, labels))
    diagnostics = {}
    for b in (0, 1, 2, "full"):
        level = [trace for trace in traces if trace["budget"] == b]
        diagnostics[str(b)] = {
            "queries_used": sum(r["queries_used"] for r in level),
            "redundant_queries": sum(r["redundant_queries"] for r in level),
            "selected_fields": dict(Counter(step["field"] for r in level for step in r["steps"] if "field" in step)),
            "actions_by_query_step": [
                dict(Counter(r["steps"][i]["action"] for r in level if len(r["steps"]) > i)) for i in range(2)
            ],
            "stop_status": dict(Counter(r["stop_status"] for r in level)),
            "missing_final": sum(r["final"] is None for r in level),
            "probability_decision_mismatch": sum(r["final"] is not None
                                                and not r["final"]["decision_probability_consistent"] for r in level),
            "requests": sum(r["usage"]["requests"] for r in level),
            "failed_requests": sum(r["usage"]["failed_requests"] for r in level),
            "input_tokens": sum(r["usage"]["input_tokens"] for r in level),
            "output_tokens": sum(r["usage"]["output_tokens"] for r in level),
        }
    require(any(row["final"] is not None for row in traces), "Live endpoint returned no valid final risk judgments.")
    return {"n": len(cases), "train_n": len(cohort.cases) - len(cases), "positives": int(sum(labels)),
            "diagnostics": diagnostics, "paired": bootstrap_results}, rows


def csv_content(rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return privacy_check(buffer.getvalue())


def dry_run():
    cohorts, audit = load_study()
    os_cohort = cohorts[0]
    _, held = os_cohort.split(0)
    cases = [os_cohort.cases[i] for i in held]
    traces = [live_episode(MockClient(), case, budget) for case in cases for budget in (0, 1, 2, "full")]
    labels = [c.label for c in cases]
    p = [trace["final"]["probability"] for trace in traces if trace["budget"] == 2]
    summary = {"mode": "stdlib_dry_run_mock", "audit": audit,
               "cohorts": {c.name: {"n": len(c.cases), "positives": sum(a.label for a in c.cases),
                                     "schema": c.schema} for c in cohorts},
               "live_fixture_n": len(cases), "fixture_episodes": len(traces), "metrics": metrics(labels, p)}
    rows = [{"budget": 2, "n": len(cases), **summary["metrics"]}]
    # Exercise the same output privacy gates, without writing mock study files.
    return {"summary": encode(summary), "curves": csv_content(rows),
            "traces": "\n".join(encode(trace) for trace in traces) + "\n"}


def number(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def estimate_text(stat):
    return f"{number(stat['estimate'])} [{', '.join(number(v) for v in stat['ci95'])}]"


def report_table(lines, columns, values):
    lines.extend(["", "| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"])
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in values)
    lines.append("")


def render_report(summary, rows):
    contents = summary["cohorts"]
    audit = summary["audit"]
    live = summary["live_fold0"]
    indexed = {(r["study"], r["model"], r["policy"], r["budget"]): r for r in rows}
    lines = [
        "# Task 04｜NRAS 数据研究适用性与选择性取证",
        "",
        "## 一、目标任务、字段可得性与泄露风险最终核定",
        "",
        "研究以锁定 seed42 五折交叉验证为主。OS 定义为观察起点后 60 月内死亡，"
        "60 月前删失者不进入二分类。主分析 242 例、69 例死亡事件（28.5%）；排除两例日历异常后"
        "使用原折号重新训练及评价，纳入 240 例、69 例事件（28.8%）。两例标记异常均为地标阴性，其中一例在 60 月以后死亡。NRAS 为 323 例，"
        "原始编码 1 与 0 分别为 165 与 158。时间起点、事件口径和分子检测时序尚待书面确认。",
        "",
        "起始始终公开年龄二值标记、性别代码、肿瘤部位代码和 EMR 标记，"
        "部位按名义变量编码。OS 原子池包含切片数、神经周侵犯、淋巴结阳性、癌结节数、"
        "pN、pM、TNM、KRAS 和 NRAS。NRAS 预测始终隔离 NRAS 标签，分析分别使用 7 个"
        "临床病理字段和加入 KRAS 的 8 字段。切片数是索引数据，分子原始代码保留其极性不确定性。"
        "KRAS 若和 NRAS 来自同一同步 panel，序贯实验的预测解释失效。",
        "",
        f"字段清单隔离身份与切片标识、器官转移后验标记、所有 OS/DFS 结局字段及其派生信息。"
        f"BRAF 和 MMR/MSI 分别有 {audit['braf_ones']}/323 和 {audit['mmr_ones']}/323 个编码为 1，"
        "极性及检测含义未知，尤其无法将 BRAF=1 解释为突变。预先将两者排除，未做加入敏感性。"
        "AJCC 指定规则在 323 例中逐行核查，违规为 0。已知癌结节数至少为 1 时，"
        "精确计数仍可查询。近一半 NRAS 阳性的富集比例限制了对常规人群的外推。",
        "",
        "`guideline_decision`、`multimodal_wsi_agent` 均为 **BLOCKED**。"
        "缺少 pT、切缘、治疗史、体能状态、影像、医生选治标签及 WSI 图像或嵌入。"
        "少量日历排除仅用于敏感性分析，病例表无法构造可核验的时间线矛盾。",
        "",
        "## 二、简单预测基线与信息上界",
        "",
        "多数类参照使用各外折训练事件比例。病例级合并时不同折的常量概率可有差异。"
        "单变量参照按数据代码计算条件比例，并用"
        "相当于 4 例的训练先验收缩。LR 和 HGB 行来自同一个缺失感知模型的不同可见状态；"
        "零查询仍公开四个起始标记。AUROC 为病例级汇总折外排序，AUPRC 用平均精确率。",
    ]
    base_rows = []
    endpoints = {"initial": "零查询", "full": "完整", "initial_plus_kras": "起始＋KRAS",
                 "all_except_kras": "除 KRAS 外完整"}
    for cohort, result in contents.items():
        for model, m in result["baselines"].items():
            base_rows.append((cohort, model, "单变量" if model != "majority_prior" else "常量",
                              *(number(m[k]) for k in ("auroc", "auprc", "accuracy", "brier", "ece5"))))
        for model, stages in result["model_endpoints"].items():
            for name, m in stages.items():
                base_rows.append((cohort, model, endpoints[name],
                                  *(number(m[k]) for k in ("auroc", "auprc", "accuracy", "brier", "ece5"))))
    report_table(lines, ["队列", "模型或字段", "状态", "AUROC", "AUPRC", "准确率", "Brier", "ECE5"], base_rows)
    _clinic = [r for r in rows if r["study"] == "nras_clinicopathology_cold"]
    best = max(_clinic, key=lambda row: row["auroc"])
    lines.append(f"无分子时全部预算和政策中最高观测 AUROC 为 {best['auroc']:.3f}"
                 f"（{best['model']}，{best['policy']}，k={best['budget']}）。"
                 "该最大值经过多次比较，仅描述本数据的搜索结果。")
    lines.append("完整临床病理输入的 AUROC［95% CI］分别为 "
                 + "、".join(f"{model} {estimate_text(contents['nras_clinicopathology']['cold_start'][model]['full_auroc'])}"
                            for model in MODELS) + "。")
    lines.append("")
    seq = contents["nras_sequential_kras"]
    lines.append("KRAS=0、1 分别有 "
                 f"{audit['kras_by_nras'][0][1]}/{sum(audit['kras_by_nras'][0])}、"
                 f"{audit['kras_by_nras'][1][1]}/{sum(audit['kras_by_nras'][1])} 个 NRAS=1。"
                 "两个模型分别比较仅公开 KRAS、只遮蔽 KRAS，以及完整输入，"
                 "以区分 KRAS 关联与其余字段叠加后的排序变化。")
    kras_rows = [(model, name, estimate_text(stat["auroc"]), estimate_text(stat["brier"]))
                 for model, contrasts in seq["paired_kras_controls"].items() for name, stat in contrasts.items()]
    report_table(lines, ["模型", "同病例对照 A−B", "ΔAUROC［95% CI］", "ΔBrier［95% CI］"], kras_rows)
    kras_only = seq["baselines"][KRAS]
    lines.append(f"只使用 KRAS 代码的频率参照 AUROC 为 {kras_only['auroc']:.3f}，"
                 f"Brier 为 {kras_only['brier']:.3f}。")
    signal = seq["paired_kras_controls"]
    if all(signal[m]["initial_plus_kras_vs_initial"]["auroc"]["ci95"][0] > 0
           and signal[m]["full_vs_initial_plus_kras"]["auroc"]["ci95"][0] <= 0 <=
           signal[m]["full_vs_initial_plus_kras"]["auroc"]["ci95"][1] for m in MODELS):
        lines.append("两模型的主要排序增益都出现在 KRAS 变为可见时。公开 KRAS 后再加其余字段，"
                     "配对 AUROC 差的区间均含 0。与单变量参照合看，序贯臂主要反映一个分子字段的关联。")
    krad = seq["kras_step_diagnostics"]
    report_table(lines, ["模型", "随机顺序下该步查询", "次数（20 种子）", "平均 |Δp|", "平均 Brier 改善", "跨过 0.5 比例"],
                 [(model, group, krad[model][COLD_POLICIES["random"]][group]["n_steps_across_repetitions"],
                   *(number(krad[model][COLD_POLICIES["random"]][group][key])
                     for key in ("mean_abs_probability_shift", "mean_brier_improvement", "flip_fraction")))
                  for model in MODELS for group in ("kras", "other")])
    lines.extend([
        "## 三、实验 4A｜冷启动原子级取证",
        "",
        "外折训练病例生成每个预算的随机掩码、临床顺序前缀和 OS 部分病历掩码。"
        "预处理与模型拟合在各拟合分区完成；内三折按病例分组，"
        "同一病例的所有掩码同行划分，Platt 用内折 OOF 输出拟合。"
        "随机顺序每人每种子产生一个均匀排列，SD 反映 20 个种子间差异。",
        "",
        "全局固定顺序逐步选择内折验证 AUROC 边际增益最高的字段；"
        "结构去冗余臂在同一顺序中跳过已被观测值精确推出的字段。"
        "条件 VoI 用外折训练病例的近邻频数估计下一字段候选值，"
        "病例的分期病理匹配权重大于起始标记。取位于第 30 名距离以内的邻居，"
        "包含同距离项且去除与已观测结构冲突的候选值。效用为平均绝对概率变化加"
        " 0.20 倍的跨 0.5 概率，平手看预测熵的期望下降。"
        "早停使用内折验证轨迹中最大效用的第 25、50、75 百分位作为各外折阈值，"
        "主早停臂使用第 50 百分位，同一名义预算下允许少用查询。",
        "",
        "下表给出 AUROC。随机格为均值 ± SD；名义预算与实际查询数可能不同。"
        "CSV 提供每一预算的 AUPRC、准确率、Brier、ECE5、实际查询数和冗余比例，"
        "JSON 提供按实际成本排列的早停 Pareto 前沿。",
    ])
    condensed = {"random_acquisition": "随机", "clinical_routine_fixed": "临床", "global_fi_fixed": "全局",
                 "structural_dedup_fixed": "去冗余", "conditional_voi_adaptive": "VoI",
                 "conditional_voi_sufficient_stop": "早停", "kras_first_control": "KRAS 优先"}
    for cohort in contents:
        for model in MODELS:
            sub = [r for r in rows if r["study"] == cohort + "_cold" and r["model"] == model]
            groups = {(r["policy"], r["budget"]): r for r in sub}
            lines.extend(["", f"### {cohort} · {model}"])
            arms = [a for a in condensed if (a, 0) in groups]
            tab = []
            for b in range(len(contents[cohort]["atomic_fields"]) + 1):
                cells = []
                for a in arms:
                    r = groups[a, b]
                    cell = number(r["auroc"])
                    cells.append(f"{cell} ± {number(r['auroc_sd'])}" if a == "random_acquisition" else cell)
                tab.append([b, *cells])
            report_table(lines, ["k", *(condensed[a] for a in arms)], tab)

    key = f"{COLD_POLICIES['adaptive']}_vs_{COLD_POLICIES['global']}"
    cold_comparison = []
    for cohort, info in contents.items():
        for model, data in info["cold_start"].items():
            a = data["comparisons"][key]["auac"]
            d = data["comparisons"][key]["by_budget"]["2"]
            c = data["comparisons"][key]["queries_to_95pct_full_capped"]
            cold_comparison.append((cohort, model, estimate_text(a), number(a["p_two_sided"]),
                                    estimate_text(d["auroc"]), estimate_text(c)))
    report_table(lines, ["队列", "模型", "VoI−全局 ΔAUAC［95% CI］", "p", "k=2 ΔAUROC［95% CI］",
                         "达 95% 完整 AUROC 查询数差的截尾比较［95% CI］"], cold_comparison)
    os_ci = {m: contents[OS]["cold_start"][m]["comparisons"][key]["auac"] for m in MODELS}
    for model, stat in os_ci.items():
        low, high = stat["ci95"]
        effect = ("较高" if low > 0 else "较低" if high < 0 else "差值区间包含 0")
        lines.append(f"- OS 冷启动 {model} 的 VoI 相对全局固定顺序，整体曲线面积{effect}。")
    report_table(lines, ["OS 模型", "k", "固定 AUROC / 查询", "VoI AUROC / 查询", "早停 AUROC / 查询"],
                 [(model, b, *(f"{r['auroc']:.3f} / {r['average_queries']:.2f}" for r in
                               (indexed[(OS + "_cold", model, COLD_POLICIES[a], b)]
                                for a in ("global", "adaptive", "stop"))))
                  for model in MODELS for b in (2, 9)])
    lines.extend([
        "",
        "推断采用 2,000 次在原折内按标签分层的病例级配对 bootstrap，所有种子及预算随病例共同重采样，"
        "不重新拟合模型。AUAC 为按名义预算梯形积分后除以最大预算。95% 查询数指首次达到"
        "该队列同预测器完整 AUROC 的 95% 时的平均实际查询；未达到记为右截尾，"
        "做差时赋值为最大名义预算加一。JSON 同时报告达标比例和相对初始状态的 95% 增益口径。"
        "区间为百分位区间，p 为中心化配对 bootstrap 双侧尾概率。多个模型、预算及指标的"
        "差异均为探索性、未校正，阈值穿越也不构成非劣效检验。",
        "完整输入是信息参照。有限样本和模型误差可使个别部分输入获得更高的观测指标。",
        "",
        "## 四、实验 4B｜异质部分病历补证和 Fold 0 本地 35B 实测",
        "",
        "四种模板用 seed319 在各折内均衡轮派，分配时不看结局。"
        "每病例起始提供四个统一标记及三个模板字段，原子池隐藏 6/9（66.7%）。"
        "A 公开 TNM、神经周侵犯和切片数；B 公开淋巴结、pM 和神经周侵犯；"
        "C 公开 pN、KRAS 和切片数；D 公开癌结节数、切片数和神经周侵犯。"
        "C 属于 KRAS 已记录的受控情形。Full 一次性公开全部字段以作信息参照。",
        "",
        f"Fold 0 有 {live['n']} 例合格病例、{live['positives']} 例 60 月事件，预测器和近邻池仅使用"
        f"其余四折 {live['train_n']} 例。35B 按 B=0/1/2 和完整参考独立运行，"
        "停止后或耗尽预算时单独输出概率与二元判断。校准预测器只读取这次真实运行的"
        "ObservationLedger，复用完全相同的字段和用量。冗余率分母为所有已执行查询，"
        "分子为取值已被查询前的可见 AJCC 事实精确蕴涵的查询次数。",
    ])
    short = {name: alias for name, alias in zip(RECOVERY_POLICIES.values(), ("随机", "临床固定", "全局固定",
                  "结构去冗余", "条件 VoI", "VoI 早停"))}
    short.update({LIVE_SELECT: "35B 选择＋预测器", LIVE_DIRECT: "35B 独立输出", "full_reference": "完整参考"})
    for study, heading in (("os_partial_cv", "OS 五折"), ("os_partial_fold0", "OS Fold 0 实测")):
        lines.extend(["", f"### {heading}"])
        rr = [r for r in rows if r["study"] == study and r["policy"] in short]
        report_table(lines, ["模型", "策略", "B", "AUROC", "AUPRC", "准确率", "Brier", "ECE5", "平均查询", "冗余率"],
                     [(r["model"], short[r["policy"]], r["budget"],
                       *(number(r[k]) for k in ("auroc", "auprc", "accuracy", "brier", "ece5",
                                               "average_queries", "redundancy_waste_rate")))
                      for r in rr if r["budget"] != 0 or r["policy"] in
                     (RECOVERY_POLICIES["global"], LIVE_DIRECT, LIVE_SELECT)])
    diagnostic_rows = []
    for b, d in live["diagnostics"].items():
        diagnostic_rows.append((b, d["queries_used"], d["redundant_queries"],
                                d["stop_status"].get("sufficient_stop", 0), d["missing_final"],
                                d["probability_decision_mismatch"], d["failed_requests"],
                                "、".join(f"`{f}`×{n}" for f, n in d["selected_fields"].items()) or "—"))
    report_table(lines, ["B", "查询数", "冗余数", "主动停止", "缺终判", "概率与二元不一致", "失败请求", "查询字段"],
                 diagnostic_rows)
    lines.append("若终判失败，准确率计作未正确分类，概率指标代入 0.5。若模型二元判断"
                 "与概率阈值不一致，准确率仍用返回的二元判断，概率指标仍用返回的概率。"
                 "Full 的 35B 参考直接公开全量字段，因而没有按次查询成本。")
    pairs = [
        (RECOVERY_POLICIES["adaptive"], RECOVERY_POLICIES["global"]),
        (RECOVERY_POLICIES["adaptive"], RECOVERY_POLICIES["dedup"]),
        (RECOVERY_POLICIES["stop"], RECOVERY_POLICIES["global"]),
    ]
    live_pairs = [(LIVE_SELECT, RECOVERY_POLICIES[k]) for k in ("global", "random", "adaptive", "dedup")]
    live_pairs.append((LIVE_DIRECT, LIVE_SELECT))
    paired_rows = []
    for population, collection, selected_pairs in (
        ("CV", contents[OS]["partial_recovery"], pairs), ("Fold 0", live["paired"], live_pairs),
    ):
        for model, analyses in collection.items():
            for a, b in selected_pairs:
                data = analyses["comparisons"][f"{a}_vs_{b}"]
                for budget in (1, 2):
                    d = data["by_budget"][str(budget)]
                    paired_rows.append((population, model, f"{short[a]}−{short[b]}", budget,
                                        estimate_text(d["auroc"]), number(d["auroc"]["p_two_sided"]),
                                        estimate_text(d["brier"]), number(d["brier"]["p_two_sided"]),
                                        estimate_text(d["redundancy_waste_rate"]), estimate_text(d["average_queries"])))
    report_table(lines, ["队列", "模型", "A−B", "B", "ΔAUROC［95% CI］", "p", "ΔBrier［95% CI］", "p",
                         "Δ冗余率［95% CI］", "Δ平均查询［95% CI］"], paired_rows)
    lines.extend(["", *recovery_findings(contents[OS]["partial_recovery"], live, indexed), ""])

    lines.extend(["## 五、毕设纳入裁定", ""])
    lines.extend(thesis_conclusions(summary))
    lines.extend([
        "",
        "交互式问询、显式分支和充分性停止分别受 MediQ、CPGPrompt、Sufficient Context 启发。"
        "这里的动作、停止规则与结局定义为本实验的操作化。"
        "[MediQ](https://arxiv.org/abs/2406.00922) · "
        "[CPGPrompt](https://arxiv.org/abs/2601.03475) · "
        "[Sufficient Context](https://arxiv.org/abs/2411.06037)",
        "",
        "附随材料包括逐预算指标、bootstrap 结果和一行一预算病例的匿名实测轨迹。"
        "[曲线 CSV](../experiments/task04_nras_applicability/task04_curves.csv) · "
        "[汇总 JSON](../experiments/task04_nras_applicability/task04_summary.json) · "
        "[实测 JSONL](../experiments/task04_nras_applicability/task04_live35b_traces.jsonl)",
        "",
    ])
    return privacy_check("\n".join(lines))


def recovery_findings(partial, live, indexed):
    adaptive = RECOVERY_POLICIES["adaptive"]
    global_fixed = RECOVERY_POLICIES["global"]
    dedup = RECOVERY_POLICIES["dedup"]
    stop = RECOVERY_POLICIES["stop"]
    b2 = live["diagnostics"]["2"]
    lines = [f"- **35B 的查询行为。** B=2 时有 {b2['stop_status'].get('sufficient_stop', 0)}/{live['n']} 例"
             f"主动停止，共查询 {b2['queries_used']} 次，涉及 {len(b2['selected_fields'])} 种字段。"
             f"其中 {b2['redundant_queries']} 次可从账本精确推出。"
             "可见字段和候选列表随模板变化，查询分布的变化本身无法判定病例级选择质量。"]
    for model in MODELS:
        def row(study, arm, predictor=model):
            return indexed[(study, predictor, arm, 2)]

        fixed = row("os_partial_cv", global_fixed)
        structural = row("os_partial_cv", dedup)
        early = row("os_partial_cv", stop)
        voi = row("os_partial_cv", adaptive)
        stats = partial[model]["comparisons"]
        adaptive_auroc = stats[f"{adaptive}_vs_{global_fixed}"]["by_budget"]["2"]["auroc"]
        early_auroc = stats[f"{stop}_vs_{global_fixed}"]["by_budget"]["2"]["auroc"]
        lines.append(f"- **{model}，五折 B=2。** 全局固定查询中 {fixed['redundancy_waste_rate']:.1%} 为"
                     f"冗余项，结构去冗余和 VoI 的比例分别为 {structural['redundancy_waste_rate']:.1%}、"
                     f"{voi['redundancy_waste_rate']:.1%}。VoI 相对全局固定的 ΔAUROC 为 "
                     f"{estimate_text(adaptive_auroc)}。早停平均用 {early['average_queries']:.2f} 次查询，"
                     f"全局固定为 {fixed['average_queries']:.2f} 次，两者 ΔAUROC 为 {estimate_text(early_auroc)}。"
                     "预测器只接收显式观测，省略结构蕴涵的字段仍可能改变模型得分。")
        selected = row("os_partial_fold0", LIVE_SELECT)
        direct = row("os_partial_fold0", LIVE_DIRECT, "qwen35b")
        vs_fixed = live["paired"][model]["comparisons"][f"{LIVE_SELECT}_vs_{global_fixed}"]["by_budget"]["2"]
        vs_random = live["paired"][model]["comparisons"][f"{LIVE_SELECT}_vs_{RECOVERY_POLICIES['random']}"]["by_budget"]["2"]
        vs_direct = live["paired"][model]["comparisons"][f"{LIVE_DIRECT}_vs_{LIVE_SELECT}"]["by_budget"]["2"]
        lines.append(f"- **{model}，Fold 0 B=2。** 35B 选择经校准后 AUROC 为 {selected['auroc']:.3f}，"
                     f"相对全局固定的配对差为 {estimate_text(vs_fixed['auroc'])}，"
                     f"相对随机为 {estimate_text(vs_random['auroc'])}。在同一真实账本上，"
                     f"35B 直接输出的 Brier 为 {direct['brier']:.3f}，校准预测器为 {selected['brier']:.3f}，"
                     f"直接输出减去校准预测器的差值为 {estimate_text(vs_direct['brier'])}。")
    lines.append("- Fold 0 的 35B 配对仅有 46 例及 10 个死亡事件，区间反映固定模型下的病例抽样变异。"
                 "结果对本地权重、提示及受控掩码设计有条件。")
    return lines


def thesis_conclusions(summary):
    contents = summary["cohorts"]
    primary = contents[OS]["partial_recovery"]
    a, g, d = (RECOVERY_POLICIES[i] for i in ("adaptive", "global", "dedup"))
    consistent = all(
        primary[m]["comparisons"][f"{a}_vs_{control}"]["by_budget"]["2"]["auroc"]["ci95"][0] > 0
        for m in MODELS for control in (g, d)
    )
    if consistent:
        evidence = ("**将 NRAS 队列纳入第二癌种的 OS 受控缺失补证验证。** "
                    "两种预测器在 B=2 均支持 VoI 对全局固定和结构去冗余固定的探索性 AUROC 改善，"
                    "仍需独立验证。")
    else:
        evidence = ("**NRAS 队列不纳入毕设主线作为自适应取证有效性的正证据。** "
                    "B=2 的配对结果未在两种预测器上同时建立条件 VoI 对全局固定和结构去冗余固定的 AUROC 优势。"
                    "OS 可作为第二癌种的受控边界验证并在附录呈现。")
    return [
        evidence + "可检验不同可见病历状态下的性能恢复、已知结构造成的查询浪费，"
                   "以及同一选择经校准预测器重评分后的效果。",
        "",
        "**NRAS 标签预测只作对照。** 临床病理臂用于核查结构化信号的上限；"
        "KRAS 序贯臂用于隔离单项分子信息的贡献。两臂均缺乏支持临床取证的独立时序和外部病例验证。",
        "",
        "**不纳入指南多分支治疗决策、时间线矛盾修复及 WSI 推理。** "
        "本研究的遮蔽来自完成表格后的控制干预，任务成本按字段同价计，"
        "真实病历缺失机制、检查依赖、临床成本和决策后果均超出本数据的验证范围。",
    ]


def write_full(summary, rows, traces):
    files = {
        OUT / "task04_summary.json": encode(summary, indent=2) + "\n",
        OUT / "task04_curves.csv": csv_content(rows),
        OUT / "task04_live35b_traces.jsonl": "\n".join(encode(row) for row in traces) + "\n",
        REPORT: render_report(summary, rows),
    }
    OUT.mkdir(exist_ok=True)
    for path, content in files.items():
        path.write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Check cohort and protocol with stdlib fixtures on stdout.")
    args = parser.parse_args()
    try:
        if args.dry_run:
            print(dry_run()["summary"])
            return 0
        cohorts, audit = load_study()
        load_science()
        fold0_cases = [case for case in cohorts[0].cases if case.fold == 0]
        with ThreadPoolExecutor(max_workers=1) as executor, threadpool_limits(limits=1):
            future = executor.submit(run_live, fold0_cases)
            results, rows, fold0_bundle = analyze_cohorts(cohorts)
            traces, identity = future.result()
            live, live_rows = live_curves(fold0_bundle, traces)
        summary = {"schema_version": "1.0", "mode": "full_live", "seed": SEED,
                   "audit": audit, "cohorts": results, "live_fold0": live,
                   "protocol": {"templates": TEMPLATES, "random_seeds": RANDOM_SEEDS,
                                "bootstrap_replicates": BOOTSTRAPS, "conditional_k": K_NEIGHBORS,
                                "boundary_flip_weight": FLIP_WEIGHT, "stop_quantiles": QUANTILES,
                                "direct_missing_probability": 0.5, "direct_missing_decision": "incorrect",
                                "confidence_intervals": "paired patient bootstrap within fold and label",
                                "live_server": {**MODEL, **identity, "temperature": 0, "seed": SEED,
                                                "enable_thinking": False}}}
        write_full(summary, rows + live_rows, traces)
        print(f"Saved {len(rows) + len(live_rows)} curve rows and {len(traces)} anonymized live episodes.")
    except StudyError as error:
        print(f"Task 04 halted. {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"Task 04 halted ({type(error).__name__}). Exception text suppressed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
