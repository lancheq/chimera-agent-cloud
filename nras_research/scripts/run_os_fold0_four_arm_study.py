#!/usr/bin/env python3
"""Paired OS 60-month development study on the locked seed42 Fold 0."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
import time
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT)]

from nras_adapter import (  # noqa: E402
    NrasDataStore,
    NrasMcpToolbox,
    ObservationLedger,
    StructuredSimilarityRetriever,
    build_agent_observed_features,
)
from nras_adapter.similarity import FEATURE_TYPES  # noqa: E402
from run_controlled_recovery_pilot import CLINICAL_TOOLS, n1c_conflict, stage_conflict  # noqa: E402
from run_minimal_pilot_eval import cv_folds, landmark_label  # noqa: E402

TASK = "os_prognosis"
SEED = 319
HORIZON = 60
DEFAULT_BUDGET = 2
MODEL = {"id": "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf", "endpoint": "http://127.0.0.1:8765",
         "timeout_seconds": 120}
DIRECT = "react_direct"
PREDICTOR_REF = "react_plus_predictor_ref"
CASE_RAG = "react_plus_case_rag_ref"
HGB = "hgb_native_nan_states_cal"
LR = "lr_missing_ind_cal"
OVERRIDES = {HGB: "react_plus_predictor_override_hgb", LR: "react_plus_predictor_override_lr"}
ARMS = (DIRECT, PREDICTOR_REF, *OVERRIDES.values(), CASE_RAG)
POSITIVE, NEGATIVE, UNKNOWN = "HIGH_RISK_60M", "LOW_RISK_60M", "UNKNOWN"
DECISIONS = {POSITIVE: 1, NEGATIVE: 0, UNKNOWN: None}
BLOCKED = ("guideline_decision", "multimodal_wsi_agent")
FORBIDDEN = {"patient_id", "slide_id", "liver_meta_raw", "lung_meta_raw", "bone_meta_raw", "brain_meta_raw"}
SAFE_VISIBLE_FIELDS = set(FEATURE_TYPES) | {"slide_count"}
CLINICAL_SOURCES = {f"mcp_tool:{tool}" for tool in CLINICAL_TOOLS}

SYSTEM_PROMPT = """You are a research agent estimating whether death occurs within 60 months.
Use only visible_observations for facts about this case. Missing or unqueried values are unknown.
Do not infer clinical meaning from codes marked UNVERIFIED_CODE, including BRAF and MMR/MSI.
Call only tools in available_tools, each at most once. You may finalize early.
get_staging_info returns pN, pM, and TNM stage. get_pathology_features returns perineural invasion,
tumor deposits, and lymph node status. get_molecular_testing returns the authorized raw KRAS, NRAS,
BRAF, and MMR/MSI codes. get_slide_index provides slide count metadata. Images are unavailable.
Reply with one JSON object. To acquire evidence, use {"action":"tool","tool":"<available tool>"}.
To finalize, use {"action":"decision","decision":"<one of decision_options>","reported_decision":
"<same decision>","risk_probability":0.5,"facts":[{"field":"<observed field>","value":0}],
"reason":"<brief explanation>"}. risk_probability is P(HIGH_RISK_60M), not confidence in the chosen
class. HIGH_RISK_60M requires p >= 0.5, LOW_RISK_60M p < 0.5, and UNKNOWN requires null.
Any advisory reference is optional context. You retain final decision authority. Historical neighbor
facts and outcomes never describe the current patient.
"""


class StudyError(RuntimeError):
    """Study failure with a diagnostic safe for public console output."""


def forbidden_field(name: str) -> bool:
    return name in FORBIDDEN or name.startswith(("os_", "dfs_")) or "organ_meta" in name


def privacy_guard(all_ids: set[str]) -> Callable[[str], str]:
    matcher = re.compile("|".join(map(re.escape, sorted(all_ids))))

    def check(content: str) -> str:
        if all_ids and matcher.search(content):
            raise StudyError("Privacy guard rejected content containing a raw patient identifier.")
        return content

    return check


@dataclass(frozen=True)
class Cohort:
    fold0_all: frozenset[str]
    train: dict[str, int]
    eligible: dict[str, int]
    outliers: frozenset[str]
    all_ids: set[str]


def load_cohort(root: Path, store: NrasDataStore) -> Cohort:
    ids = store.list_patient_ids()
    folds = cv_folds(root, ids)
    if [name for name, _, _ in folds] != [f"fold_{i}" for i in range(5)]:
        raise StudyError("Expected the locked Fold 0–4 partition.")
    _, train_complement, eval_ids = folds[0]
    fold0 = frozenset(eval_ids)
    train_ids = {pid for _, _, held_out in folds[1:] for pid in held_out}
    if train_ids != set(train_complement) or not train_ids.isdisjoint(fold0):
        raise StudyError("Training partition must be exactly Folds 1–4 and exclude all of Fold 0.")
    labels, outliers = {}, set()
    with (root / "data/processed/labels.jsonl").open(encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            pid = row["patient_id"]
            if pid in labels:
                raise StudyError("Duplicate OS label record.")
            labels[pid] = landmark_label(row["os_event_raw"], float(row["os_months_raw"]))
            if row["surv_calendar_outlier_flag"]:
                outliers.add(pid)
    if labels.keys() != set(ids):
        raise StudyError("Label and patient cohorts differ.")
    train = {pid: labels[pid] for pid in sorted(train_ids) if labels[pid] is not None}
    eligible = {pid: labels[pid] for pid in sorted(fold0) if labels[pid] is not None}
    if not train or not eligible or not set(train).isdisjoint(fold0):
        raise StudyError("Eligible training and evaluation cohorts must be nonempty and disjoint.")
    return Cohort(fold0, train, eligible, frozenset(outliers), set(ids))


def validate_visibility(store: NrasDataStore) -> list[str]:
    for task in BLOCKED:
        if store.get_task_config(task, allow_blocked=True)["admission_status"] != "BLOCKED":
            raise StudyError("An excluded task is no longer BLOCKED in the visibility configuration.")
    allowed = store.allowed_input_fields(TASK)
    if allowed & store.forbidden_fields(TASK) or any(map(forbidden_field, allowed)):
        raise StudyError("OS visibility configuration exposes a forbidden feature.")
    return sorted(allowed & FEATURE_TYPES.keys())


def predictor_input(ledger: ObservationLedger, schema: list[str]) -> tuple[dict, dict]:
    if (ledger.task_name != TASK or any(map(forbidden_field, ledger.observations))
            or not set(schema) <= ledger.allowed_fields & FEATURE_TYPES.keys()
            or any(map(forbidden_field, schema))):
        raise StudyError("Predictor input must contain only whitelisted OS ledger features.")
    snap = build_agent_observed_features(ledger, feature_schema=schema)
    return snap["features"], snap["observed_mask"]


class Predictors:
    """Expose scores from ledger features only. Fitted scorers never receive identities."""

    def __init__(self, schema: list[str], scorers: dict[str, Callable]):
        self.schema = schema
        self.scorers = scorers

    def predict(self, arm: str, ledger: ObservationLedger) -> float:
        features, mask = predictor_input(ledger, self.schema)
        result = float(self.scorers[arm](features, mask))
        if not valid_probability(result):
            raise StudyError("Predictor produced an invalid probability.")
        return result


def training_prefixes(store: NrasDataStore, cohort: Cohort, schema: list[str]):
    if not set(cohort.train).isdisjoint(cohort.fold0_all):
        raise StudyError("Fold 0 overlap detected before generating Predictor training prefixes.")
    toolbox = NrasMcpToolbox(store, task_name=TASK)
    for group, (pid, label) in enumerate(cohort.train.items()):
        ledger = store.init_ledger(TASK, pid, case_token="training_prefix")
        yield (*predictor_input(ledger, schema), label, group)
        for tool in CLINICAL_TOOLS:
            toolbox.call_tool(tool, patient_id=pid, ledger=ledger)
            yield (*predictor_input(ledger, schema), label, group)


def fit_predictors(store: NrasDataStore, cohort: Cohort, schema: list[str]) -> Predictors:
    try:
        import numpy as np
        from run_heterogeneous_prefix_study import fit_grouped_calibrated
        from run_predictor_baselines import logit_col, predict_pos
    except ImportError:
        raise StudyError("Live Predictor fitting needs the existing NRAS server scientific Python environment.") from None

    def vector(features: dict, mask: dict) -> tuple[list, list]:
        return ([features[name] if mask[name] else np.nan for name in schema],
                [float(mask[name]) for name in schema])

    rows = [(vector(features, mask), label, group)
            for features, mask, label, group in training_prefixes(store, cohort, schema)]
    x = np.asarray([values for (values, _), _, _ in rows], dtype=float)
    m = np.asarray([mask for (_, mask), _, _ in rows], dtype=float)
    y = np.asarray([label for _, label, _ in rows], dtype=int)
    groups = np.asarray([group for _, _, group in rows], dtype=int)

    def make_scorer(arm: str) -> Callable:
        model, calibrator = fit_grouped_calibrated(arm, schema, x, m, y, groups)
        if calibrator is None:
            raise StudyError("Grouped 3-fold Platt calibration could not be fitted.")

        def score(features: dict, mask: dict) -> float:
            values, observed = vector(features, mask)
            p = predict_pos(model, schema, np.asarray([values]), np.asarray([observed]))
            return float(calibrator.predict_proba(logit_col(p))[0, 1])

        return score

    return Predictors(schema, {arm: make_scorer(arm) for arm in OVERRIDES})


def mock_predictors(schema: list[str], train_rate: float) -> Predictors:
    def hgb(features, mask):
        return 0.7 if (features.get("tnm_stage_raw") or 0) >= 3 else 0.8 * train_rate

    def lr(features, mask):
        return min(1.0, train_rate + 0.27 * (features.get("pm_stage_raw") == 1)
                   + 0.15 * (features.get("pn_stage_raw") == 2))

    return Predictors(schema, {HGB: hgb, LR: lr})


class CaseReference:
    def __init__(self, store: NrasDataStore, cohort: Cohort, train_rate: float):
        if not set(cohort.train).isdisjoint(cohort.fold0_all):
            raise StudyError("Fold 0 overlap detected before building the case retrieval pool.")
        self.retriever = StructuredSimilarityRetriever(
            store, task_name=TASK, authorized_pool_ids=cohort.train, forbidden_eval_ids=cohort.fold0_all,
        )
        self.labels = cohort.train
        self.fold0_all = cohort.fold0_all
        self.train_rate = train_rate

    def after_return(self, ledger: ObservationLedger) -> dict | None:
        calls = ledger.tool_call_history
        if not calls or calls[-1]["tool_name"] not in CLINICAL_TOOLS:
            return None
        observed = ledger.observed_values()
        clinical = {key for key, evidence in ledger.observations.items()
                    if evidence.source in CLINICAL_SOURCES
                    and evidence.value is not None and key in FEATURE_TYPES}
        if not clinical:
            return None
        query = {key: value for key, value in observed.items() if key in FEATURE_TYPES and value is not None}
        matches = self.retriever.retrieve(query, top_k=5, include_pool_labels=False)
        neighbors = []
        for row in matches:
            pid = row["neighbor_pool_id"]
            if pid not in self.labels or pid in self.fold0_all:
                raise StudyError("Case retriever returned an unauthorized patient.")
            overlap = {key: value for key, value in row["features"].items()
                       if key in query and value is not None}
            if not clinical & overlap.keys():
                continue
            neighbors.append({"rank": row["rank"], "similarity": row["similarity"],
                              "compared_feature_count": len(overlap), "features": overlap,
                              "landmark_event": self.labels[pid]})
        if not neighbors:
            return None
        return {
            "neighbors": neighbors,
            "train_pool_60m_event_rate": self.train_rate,
            "warning": "Historical cases and the pool rate are cohort context. Avoid anchoring on the "
                       "neighbors' outcomes or attributing their observations to the current case.",
        }


def valid_probability(value: Any) -> bool:
    return type(value) in (int, float) and 0 <= value <= 1


def decision_for(probability: float) -> str:
    return POSITIVE if probability >= 0.5 else NEGATIVE


def response_schema(available: list[str]) -> dict:
    scalar = {"anyOf": [{"type": kind} for kind in ("number", "boolean", "null")]}
    decision = {"type": "object", "properties": {
        "action": {"const": "decision"}, "decision": {"enum": list(DECISIONS)},
        "reported_decision": {"enum": list(DECISIONS)}, "risk_probability": {
            "anyOf": [{"type": "number", "minimum": 0, "maximum": 1}, {"type": "null"}],
        },
        "facts": {"type": "array", "items": {"type": "object", "properties": {
            "field": {"enum": sorted(SAFE_VISIBLE_FIELDS)}, "value": scalar,
        }, "required": ["field", "value"], "additionalProperties": False}},
        "reason": {"type": "string", "maxLength": 1500},
    }, "required": ["action", "decision", "reported_decision", "risk_probability", "facts", "reason"],
        "additionalProperties": False}
    if not available:
        return decision
    call = {"type": "object", "properties": {"action": {"const": "tool"}, "tool": {"enum": available}},
            "required": ["action", "tool"], "additionalProperties": False}
    return {"anyOf": [decision, call]}


def encode(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


@dataclass
class Usage:
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class LiveBackend:
    def __init__(self, check_privacy: Callable[[str], str]):
        try:
            from transport import Backend
        except ImportError:
            raise StudyError("Make CHIMERA transport.Backend importable from the isolated NRAS deployment.") from None
        self.backend = Backend(MODEL.copy())
        self.check_privacy = check_privacy

    def ask(self, view: dict, usage: Usage) -> Any:
        content = self.check_privacy(encode(view))
        request = {
            "model": self.backend.model, "temperature": 0, "seed": SEED,
            "stream": False, "chat_template_kwargs": {"enable_thinking": False},
            "reasoning_budget_tokens": 0,
            "response_format": {"type": "json_object", "schema": response_schema(view["available_tools"])},
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": content}],
        }
        for max_tokens in (640, 1024):
            request["max_tokens"] = max_tokens
            native = self.backend.count(request)
            if not native["fits"]:
                raise StudyError("Request exceeds the native model context window.")
            response = self.backend.send("/v1/chat/completions", request)
            usage.requests += 1
            stats = response["usage"]
            prompt_tokens = int(stats["prompt_tokens"])
            if prompt_tokens != int(native["input_tokens"]):
                raise StudyError("Native and server prompt token counts differ.")
            usage.input_tokens += prompt_tokens
            usage.output_tokens += int(stats["completion_tokens"])
            choice = response["choices"][0]
            if choice.get("finish_reason") != "length":
                try:
                    return json.loads(choice["message"]["content"])
                except (TypeError, json.JSONDecodeError):
                    return None
        return None  # Both truncated requests have been counted; the episode records an abstention.


class MockBackend:
    def ask(self, view: dict, usage: Usage) -> dict:
        usage.requests += 1
        for tool in CLINICAL_TOOLS:
            if tool in view["available_tools"]:
                return {"action": "tool", "tool": tool}
        visible = view["visible_observations"]
        stage = visible.get("tnm_stage_raw", {}).get("value")
        p = 0.2 + 0.15 * (stage or 0)
        if "predictor_reference" in view:
            p = (p + view["predictor_reference"]["p_os_60m"]) / 2
        if "case_rag_reference" in view:
            ref = view["case_rag_reference"]
            neighbors = ref["neighbors"]
            p = (2 * p + ref["train_pool_60m_event_rate"]
                 + sum(row["landmark_event"] for row in neighbors) / len(neighbors)) / 4
        return {"action": "decision", "decision": decision_for(p), "reported_decision": decision_for(p),
                "risk_probability": p, "facts": [], "reason": "Deterministic mock decision."}


def visible_observations(ledger: ObservationLedger) -> dict:
    visible = {}
    for name, evidence in ledger.observations.items():
        if name not in SAFE_VISIBLE_FIELDS:
            continue
        row = {"value": evidence.value, "source": evidence.source, "acquisition_time": evidence.acquisition_time}
        if not evidence.semantic_verified and name != "slide_count":
            row["code_note"] = "UNVERIFIED_CODE: retain the raw code and avoid assigning clinical meaning."
        visible[name] = row
    return visible


BRAF_CLAIM = re.compile(r"\bBRAF[\s-]*(?:is\s+|was\s+)?(?:mutat\w*|positiv\w*|V600\w*)", re.I)
BRAF_UNCERTAINTY = re.compile(r"\b(?:not|no|cannot|can't|unknown|uncertain|unverified|unconfirmed|"
                             r"unavailable|unspecified|unobserved|indeterminate)\b", re.I)


def audit_decision(reply: Any, visible: dict) -> tuple[str, float | None, list[str], bool]:
    if not isinstance(reply, dict) or reply.get("action") != "decision":
        return UNKNOWN, None, ["invalid_terminal_response"], False
    issues = set()
    decision, p = reply.get("decision"), reply.get("risk_probability")
    if not isinstance(decision, str) or decision not in DECISIONS:
        return UNKNOWN, None, ["invalid_terminal_response"], False
    if (reply.get("reported_decision") != decision or (decision == UNKNOWN and p is not None)
            or (decision != UNKNOWN and (not valid_probability(p) or decision_for(p) != decision))):
        issues.add("output_consistency")

    facts = reply.get("facts")
    if not isinstance(facts, list):
        issues.add("invalid_facts")
        facts = []
    for fact in facts:
        key = fact.get("field") if isinstance(fact, dict) else None
        if not isinstance(key, str) or key not in visible:
            issues.add("fact_unseen")
        elif "value" not in fact or fact["value"] != visible[key]["value"]:
            issues.add("fact_mismatch")
    observed = {key: field["value"] for key, field in visible.items()}
    if n1c_conflict(observed):
        issues.add("conflict_structural_n1c")
    if stage_conflict(observed):
        issues.add("conflict_structural_stage_pm")
    reason = reply.get("reason")
    braf = isinstance(reason, str) and any(
        BRAF_CLAIM.search(clause) and not BRAF_UNCERTAINTY.search(clause)
        for clause in re.split(r"[.;!?\n]", reason)
    )
    if braf:
        issues.add("braf_unverified_claim")
    return decision, float(p) if decision != UNKNOWN and valid_probability(p) else None, sorted(issues), braf


@dataclass
class Episode:
    ledger: ObservationLedger
    decision: str
    probability: float | None
    tool_events: list[dict]
    issue_types: list[str]
    braf: bool = False
    usage: Usage = field(default_factory=Usage)
    wall_seconds: float = 0.0
    reference_updates: list[dict] = field(default_factory=list)


def run_episode(backend, store: NrasDataStore, pid: str, token: str, budget: int, *,
                predictor: Callable[[ObservationLedger], float] | None = None,
                case_reference: CaseReference | None = None, dry_run: bool = False) -> Episode:
    if predictor is not None and case_reference is not None:
        raise StudyError("Predictor and CASE-RAG references must run in separate arms.")
    started = time.perf_counter()
    ledger = store.init_ledger(TASK, pid, case_token=token)
    toolbox = NrasMcpToolbox(store, task_name=TASK)
    tools = {spec.name for spec in toolbox.available_tools()}
    tools_called, tool_events, reference_updates = set(), [], []
    usage = Usage()
    force_final = False
    advisory = {}

    def add_predictor_reference() -> None:
        advisory["predictor_reference"] = {
            "p_os_60m": predictor(ledger),
            "warning": "Advisory probability from observed case features. The agent decides.",
        }
        reference_updates.append({"after_returned_tools": len(ledger.tool_call_history), **advisory})

    while True:
        remaining = budget - len(ledger.tool_call_history)
        available = sorted(tools - tools_called) if remaining > 0 and not force_final else []
        if predictor is not None and not available and not advisory:
            add_predictor_reference()
        visible = visible_observations(ledger)
        view = {
            "task": TASK, "case_token": token, "decision_options": list(DECISIONS),
            "visible_observations": visible, "available_tools": available,
            "remaining_budget": remaining if available else 0, "tool_history": list(tool_events), **advisory,
        }
        reply = backend.ask(view, usage)
        if isinstance(reply, dict) and reply.get("action") == "tool":
            tool = reply.get("tool")
            recognized = isinstance(tool, str) and tool in tools
            if recognized and tool in available:
                toolbox.call_tool(tool, patient_id=pid, ledger=ledger)
                tools_called.add(tool)
                tool_events.append({"tool": tool, "status": "RETURNED"})
                if predictor is not None:
                    add_predictor_reference()
                if case_reference is not None:
                    ref = case_reference.after_return(ledger)
                    if ref is not None:
                        advisory["case_rag_reference"] = ref
                        reference_updates.append({"after_returned_tools": len(ledger.tool_call_history), **advisory})
                continue
            status = "INVALID_TOOL"
            if recognized:
                status = "DUPLICATE" if tool in tools_called else "BUDGET_EXHAUSTED"
            tool_events.append({"tool": tool if recognized else None, "status": status})
            if available:
                force_final = True
                continue
        elif (predictor is not None and not advisory and isinstance(reply, dict)
              and reply.get("action") == "decision"):
            # Supply a reference once even when the agent elects to stop before its first tool.
            force_final = True
            continue
        break

    decision, probability, issues, braf = audit_decision(reply, visible)
    seconds = 0.0 if dry_run else time.perf_counter() - started
    return Episode(ledger, decision, probability, tool_events, issues, braf, usage, seconds, reference_updates)


def override_episode(direct: Episode, predictors: Predictors, arm: str, *, dry_run: bool) -> Episode:
    started = time.perf_counter()
    p = predictors.predict(arm, direct.ledger)
    return Episode(direct.ledger, decision_for(p), p, direct.tool_events, [],
                   wall_seconds=0.0 if dry_run else time.perf_counter() - started)


def trace(episode: Episode, arm: str, y: int, is_outlier: bool) -> dict:
    return {
        "case_token": episode.ledger.case_token, "arm": arm, "y": y, "calendar_outlier": is_outlier,
        "decision": episode.decision, "risk_probability": episode.probability,
        "observed_features": {key: value for key, value in episode.ledger.observed_values().items()
                              if key in SAFE_VISIBLE_FIELDS},
        "tool_events": episode.tool_events, "audit_issue_types": episode.issue_types,
        "braf_hallucination": episode.braf, "reference_updates": episode.reference_updates,
        "returned_tools": len(episode.ledger.tool_call_history),
        "failed_tools": sum(event["status"] != "RETURNED" for event in episode.tool_events),
        "requests": episode.usage.requests, "input_tokens": episode.usage.input_tokens,
        "output_tokens": episode.usage.output_tokens, "wall_seconds": episode.wall_seconds,
    }


def scored_probability(row: dict) -> float:
    return 0.5 if row["risk_probability"] is None else row["risk_probability"]


def probability_metrics(labels: list[int], scores: list[float]) -> dict:
    n = len(labels)
    if not n:
        return dict.fromkeys(("auroc", "auprc", "brier", "ece5"))
    positives = [p for y, p in zip(labels, scores) if y == 1]
    negatives = [p for y, p in zip(labels, scores) if y == 0]
    auroc = None
    if positives and negatives:
        auroc = sum((p > q) + 0.5 * (p == q) for p in positives for q in negatives) / (len(positives) * len(negatives))
    # Average precision, with tied scores entering at the same threshold.
    counts = Counter(zip(scores, labels))
    tp = seen = 0
    ap_terms = []
    for score in sorted(set(scores), reverse=True):
        new_tp = counts[score, 1]
        tp += new_tp
        seen += new_tp + counts[score, 0]
        ap_terms.append(new_tp * tp / seen)
    bins = [[] for _ in range(5)]
    for y, p in zip(labels, scores):
        bins[min(4, int(p * 5))].append(y - p)
    return {"auroc": auroc, "auprc": math.fsum(ap_terms) / len(positives) if positives else None,
            "brier": math.fsum((y - p) ** 2 for y, p in zip(labels, scores)) / n,
            "ece5": math.fsum(abs(math.fsum(bucket)) for bucket in bins) / n}


def correct(row: dict) -> bool:
    return DECISIONS[row["decision"]] == row["y"]


def metrics(rows: list[dict]) -> dict:
    n = len(rows)
    labels = [row["y"] for row in rows]
    preds = [DECISIONS[row["decision"]] for row in rows]
    recalls, f1s = [], []
    for cls in (0, 1):
        actual, predicted = labels.count(cls), preds.count(cls)
        tp = sum(y == pred == cls for y, pred in zip(labels, preds))
        if actual:
            recalls.append(tp / actual)
        f1s.append(2 * tp / (actual + predicted) if actual + predicted else 0.0)
    return {
        "n": n, **probability_metrics(labels, [scored_probability(row) for row in rows]),
        "accuracy": sum(map(correct, rows)) / n if n else None,
        "balanced_accuracy": sum(recalls) / len(recalls) if recalls else None,
        "macro_f1": sum(f1s) / 2 if n else None,
        "abstain_unknown": preds.count(None),
        "mean_returned_tools": sum(row["returned_tools"] for row in rows) / n if n else None,
        "mean_failed_tools": sum(row["failed_tools"] for row in rows) / n if n else None,
        "natural_audit_flagged_cases": sum(bool(row["audit_issue_types"]) for row in rows),
        "braf_hallucinations": sum(row["braf_hallucination"] for row in rows),
        **{key: sum(row[key] for row in rows) for key in ("requests", "input_tokens", "output_tokens", "wall_seconds")},
    }


def paired_comparison(direct: list[dict], arm: list[dict]) -> dict:
    by_token = {row["case_token"]: row for row in arm}
    expected = {row["case_token"] for row in direct}
    if len(direct) != len(expected) or len(arm) != len(by_token) or expected != by_token.keys():
        raise StudyError("Paired arms have unequal or duplicate case tokens.")
    both_right = gain = harm = flips = 0
    deltas = []
    for base in direct:
        other = by_token[base["case_token"]]
        y = base["y"]
        if y != other["y"]:
            raise StudyError("Paired ground truths differ.")
        a, b = correct(base), correct(other)
        both_right += a and b
        gain += b and not a
        harm += a and not b
        flips += base["decision"] != other["decision"]
        deltas.append((scored_probability(other) - y) ** 2 - (scored_probability(base) - y) ** 2)
    return {"both_right": both_right, "arm_only_right": gain, "direct_only_right": harm,
            "net_correct_delta": gain - harm, "decision_flip_count": flips,
            "brier_delta": math.fsum(deltas) / len(direct) if direct else None}


def breakdown(rows: list[dict], eligible_count: int) -> dict:
    by_arm = {arm: [row for row in rows if row["arm"] == arm] for arm in ARMS}
    paired = {arm: paired_comparison(by_arm[DIRECT], records)
              for arm, records in by_arm.items() if arm != DIRECT}
    for arm in OVERRIDES.values():
        item = paired[arm]
        item.update(llm_only_right=item["direct_only_right"], predictor_only_right=item["arm_only_right"],
                    override_gain=item["arm_only_right"], override_harm=item["direct_only_right"])
    return {"n": len(by_arm[DIRECT]), "eligible_count": eligible_count,
            "arms": {arm: metrics(records) for arm, records in by_arm.items()}, "paired_vs_react_direct": paired}


def run_study(root: Path, *, budget: int, limit: int | None, exclude_outliers: bool,
              predictor_arm: str, dry_run: bool) -> tuple[dict, list[dict], Callable[[str], str]]:
    store = NrasDataStore(root)
    schema = validate_visibility(store)
    cohort = load_cohort(root, store)
    check_privacy = privacy_guard(cohort.all_ids)
    train_rate = sum(cohort.train.values()) / len(cohort.train)
    clean_count = sum(pid not in cohort.outliers for pid in cohort.eligible)
    ordered = list(cohort.eligible.items())
    random.Random(SEED).shuffle(ordered)
    selected = [(f"os_f0_{index:02d}", pid, y) for index, (pid, y) in enumerate(ordered, 1)
                if not exclude_outliers or pid not in cohort.outliers][:limit]
    if not selected:
        raise StudyError("No eligible Fold 0 cases selected.")
    reference = CaseReference(store, cohort, train_rate)
    backend = MockBackend() if dry_run else LiveBackend(check_privacy)
    predictors = mock_predictors(schema, train_rate) if dry_run else fit_predictors(store, cohort, schema)

    def advisory(ledger: ObservationLedger) -> float:
        return predictors.predict(predictor_arm, ledger)

    rows = []
    for token, pid, y in selected:
        direct = run_episode(backend, store, pid, token, budget, dry_run=dry_run)
        linked = run_episode(backend, store, pid, token, budget, predictor=advisory, dry_run=dry_run)
        rag = run_episode(backend, store, pid, token, budget, case_reference=reference, dry_run=dry_run)
        episodes = {DIRECT: direct, PREDICTOR_REF: linked, CASE_RAG: rag}
        episodes.update({name: override_episode(direct, predictors, arm, dry_run=dry_run)
                         for arm, name in OVERRIDES.items()})
        rows.extend(trace(episodes[arm], arm, y, pid in cohort.outliers) for arm in ARMS)

    clean = [row for row in rows if not row["calendar_outlier"]]
    all_eligible = breakdown(rows, len(cohort.eligible))
    if exclude_outliers and clean_count != len(cohort.eligible):
        all_eligible = {"n": 0, "eligible_count": len(cohort.eligible),
                        "status": "not_run_with_exclude_outliers"}
    summary = {
        "schema_version": "1.0", "task": TASK, "status": "provisional_dev", "dry_run": dry_run,
        "horizon_months": HORIZON, "seed": SEED, "budget": budget, "limit": limit,
        "model": "deterministic_mock" if dry_run else MODEL["id"],
        "token_accounting": "mock_zero" if dry_run else "native_prompt_tokens_reconciled",
        "predictor_reference_arm": predictor_arm,
        "predictor_calibration": "mock_fixture" if dry_run else "three_fold_patient_grouped_out_of_fold_platt",
        "training_folds": [1, 2, 3, 4], "evaluation_fold": 0, "zero_fold0_overlap_verified": True,
        "fold0_all_count": len(cohort.fold0_all), "train_eligible_count": len(cohort.train),
        "train_calendar_outliers": len(set(cohort.train) & cohort.outliers),
        "fold0_eligible_calendar_outliers": len(set(cohort.eligible) & cohort.outliers),
        "case_rag_pool_size": len(reference.labels), "case_rag_pool_60m_event_rate": train_rate,
        "scoring": {"positive_label": POSITIVE, "cutoff": 0.5, "unknown_probability_for_metrics": 0.5,
                    "unknown_is_correct": False, "auprc": "average_precision", "ece_bins": 5},
        "all_eligible": all_eligible, "excluding_calendar_outliers": breakdown(clean, clean_count),
    }
    return summary, rows, check_privacy


def render_report(summary: dict) -> str:
    def number(value):
        if value is None:
            return "—"
        return f"{value:.4f}" if isinstance(value, float) else str(value)

    lines = ["# Fold 0 总生存 60 月四臂开发实验", "",
             f"运行模式为{'本地模拟' if summary['dry_run'] else '35B 实模'}，工具预算 {summary['budget']}，"
             f"Predictor 建议来自 `{summary['predictor_reference_arm']}`。",
             f"训练与检索池来自 Folds 1–4，共 {summary['train_eligible_count']} 例，"
             f"其中日历异常 {summary['train_calendar_outliers']} 例。"
             f"Fold 0 合格病例中的日历异常为 {summary['fold0_eligible_calendar_outliers']} 例。", "",
             "分类指标将 `UNKNOWN` 计为未正确分类，概率指标以 0.5 计入该类弃答。"
             "AUPRC 使用平均精确率。覆写两行共用直接判断的取证成本，推理请求和 tokens 均为零。"
             "BRAF 计数采用文本模式检测。临床评价仍待确认。"]
    groups = {"all_eligible": "全部合格", "excluding_calendar_outliers": "排除评估集日历异常"}
    columns = (("AUROC", "auroc"), ("AUPRC", "auprc"), ("准确率", "accuracy"),
               ("平衡准确率", "balanced_accuracy"), ("宏 F1", "macro_f1"), ("Brier", "brier"), ("ECE5", "ece5"))
    for key, title in groups.items():
        sub = summary[key]
        lines.extend(["", f"## {title}（运行 {sub['n']} / 合格 {sub['eligible_count']}）", ""])
        if "arms" not in sub:
            lines.append("本次启用了评估集异常排除，全部合格口径未运行。")
            continue
        lines.append("| 实验臂 | " + " | ".join(label for label, _ in columns) + " | 弃答 |")
        lines.append("|---|" + "---:|" * (len(columns) + 1))
        for arm, m in sub["arms"].items():
            lines.append(f"| `{arm}` | " + " | ".join(number(m[field]) for _, field in columns)
                         + f" | {m['abstain_unknown']} |")
        lines.extend(["", "| 实验臂 | 均正确 | 新增正确 | 原有正确丢失 | 净增正确 | 决策变化 | Brier 差 |",
                      "|---|---:|---:|---:|---:|---:|---:|"])
        for arm, pair in sub["paired_vs_react_direct"].items():
            keys = ("both_right", "arm_only_right", "direct_only_right", "net_correct_delta",
                    "decision_flip_count", "brier_delta")
            lines.append(f"| `{arm}` | " + " | ".join(number(pair[key]) for key in keys) + " |")
        lines.extend(["", "| 实验臂 | 平均返回 | 平均失败 | 核验告警 | BRAF 编码幻觉 | 请求 | 输入 tokens | 输出 tokens | 秒 |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
        keys = ("mean_returned_tools", "mean_failed_tools", "natural_audit_flagged_cases", "braf_hallucinations",
                "requests", "input_tokens", "output_tokens", "wall_seconds")
        for arm, m in sub["arms"].items():
            lines.append(f"| `{arm}` | " + " | ".join(number(m[key]) for key in keys) + " |")
    return "\n".join(lines) + "\n"


def safe_output_path(path: Path) -> Path:
    resolved = path.resolve()
    if (resolved != ROOT and ROOT not in resolved.parents) or ROOT / "data" in (resolved, *resolved.parents):
        raise StudyError("Output paths must stay inside the workspace and outside data/.")
    return resolved


def write_artifacts(artifacts: dict[Path, str], check_privacy: Callable[[str], str]) -> None:
    # Stage the full set before replacing any visible file, then publish the summary last.
    for path, payload in artifacts.items():
        safe_output_path(path)
        check_privacy(payload)
        if path.exists() and not path.is_file():
            raise StudyError("An artifact destination exists and is not a regular file.")
    staged_files = {}
    with ExitStack() as stack:
        for path, payload in artifacts.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            work = stack.enter_context(TemporaryDirectory(prefix=".os-four-arm-", dir=path.parent))
            staged = Path(work) / "artifact"
            staged.write_text(payload, encoding="utf-8")
            staged_files[path] = staged
        for path in sorted(staged_files, key=lambda item: item.name == "four_arm_summary.json"):
            staged_files[path].replace(path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--exclude-outliers", action="store_true", help="Skip flagged Fold 0 evaluation cases.")
    parser.add_argument("--predictor-arm", choices=tuple(OVERRIDES), default=HGB)
    parser.add_argument("--dry-run", action="store_true", help="Run deterministic mocks without scientific dependencies.")
    parser.add_argument("--output-dir", type=Path, help="Workspace directory for artifacts and an optional dry-run report.")
    args = parser.parse_args(argv)
    if args.budget < 0 or (args.limit is not None and args.limit < 1):
        parser.error("budget must be nonnegative and limit must be positive")
    try:
        default_dir = "os_fold0_four_arm_dry_run" if args.dry_run else "os_fold0_four_arm"
        destination = safe_output_path(args.output_dir or ROOT / "experiments" / default_dir)
        summary, rows, check = run_study(
            ROOT, budget=args.budget, limit=args.limit, exclude_outliers=args.exclude_outliers,
            predictor_arm=args.predictor_arm, dry_run=args.dry_run,
        )
        artifacts = {destination / "four_arm_summary.json": encode(summary) + "\n",
                     destination / "four_arm_traces.jsonl": "".join(encode(row) + "\n" for row in rows)}
        if not args.dry_run:
            artifacts[ROOT / "reports" / "OS_FOLD0_FOUR_ARM_REPORT.md"] = render_report(summary)
        elif args.output_dir is not None:
            artifacts[destination / "OS_FOLD0_FOUR_ARM_REPORT.md"] = render_report(summary)
        write_artifacts(artifacts, check)
    except StudyError as exc:
        print(f"OS study halted: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        # Data/transport exceptions may include input rows or raw responses.
        print(f"OS study halted ({type(exc).__name__}); exception details suppressed.", file=sys.stderr)
        return 1
    print(f"OS study saved {len(rows)} anonymized arm traces across {len(rows) // len(ARMS)} cases.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
