#!/usr/bin/env python3
"""
Gap-Closure V2 Live Qwen3.6-35B Experiment:
1. Fixes the 3 natural failure modes observed in v1 live trajectories:
   - Unverified molecular code hallucination (braf_test_raw=1 / mmr_msi_status_raw=1)
   - Duplicate tool thrashing trying to query withheld target nras_status_raw
   - Probability-direction ambiguity (output_consistency: 6/8 in v1 NRAS)
2. Runs paired v2 verification on the exact same n=8 Fold-0 NRAS cases for honest
   v1-vs-v2 before/after comparison (natural errors measured BEFORE feedback).
3. Runs an expanded Fold-0 OS 60m budget sweep (n=20: 10 pos + 10 neg, budget=1,2,3)
   to harvest real heterogeneous ReAct ObservationLedger prefixes for downstream
   missingness-aware Predictor and similarity-retrieval evaluation (zero raw patient_id).
"""

from __future__ import annotations

import copy
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CHIMERA_THESIS = Path("/home/hedongze/CHIMERA-agent/experiments/thesis")
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(CHIMERA_THESIS)]

from nras_adapter import NrasDataStore, NrasMcpToolbox  # noqa: E402
from run_chimera_live_agent_pilot import (  # noqa: E402
    HORIZON_MONTHS,
    MODEL_CFG,
    SEED,
    TASK_META,
    canonical,
    evaluate_live_arm,
    general_audit,
    make_response_schema,
)
from transport import Backend  # noqa: E402

UNVERIFIED_COHORT_NOTES = {
    "braf_test_raw": "UNVERIFIED_CODE (99.4% of cohort has value 1; do NOT assume code 1 means BRAF mutated).",
    "mmr_msi_status_raw": "UNVERIFIED_CODE (98.8% of cohort has value 1; do NOT assume code 1 means dMMR/MSI-H).",
    "emr_flag_raw": "UNVERIFIED_CODE (99.4% of cohort has value 0).",
    "tumor_location_code_raw": "UNVERIFIED_NOMINAL_CODE (1/2/3 anatomical mapping unconfirmed).",
    "age_ge_50_flag_raw": "UNVERIFIED_BOUNDARY (likely 1>=50y, 0<50y).",
    "gender_raw": "UNVERIFIED_MAPPING (0/1 sex mapping unconfirmed).",
}

SYSTEM_PROMPT_V2 = """You are a clinical evidence-grounded research agent operating on a structured colorectal cancer dataset.
Use ONLY observations explicitly present in `visible_observations` or returned by authorized tools.
Never fabricate unseen fields and never assume an unqueried field is 0/negative.
CRITICAL DATA GOVERNANCE RULES:
1. If an observation includes a `code_note` saying `UNVERIFIED_CODE`, you MUST NOT guess its clinical polarity (for example, NEVER assume `braf_test_raw=1` means BRAF-mutated or `mmr_msi_status_raw=1` means MSI-H). Treat unverified sparse codes as non-informative unless confirmed.
2. Each authorized tool may be called AT MOST ONCE. Never re-call a tool already listed in `tool_history`. In `nras_prediction`, `nras_status_raw` is the prediction target and is intentionally withheld from all tools.
3. `risk_probability` MUST ALWAYS be the probability of the POSITIVE class:
   - In `os_prognosis`: P(HIGH_RISK_60M). Use >= 0.50 if decision is HIGH_RISK_60M, < 0.50 if decision is LOW_RISK_60M, null if UNKNOWN.
   - In `nras_prediction`: P(NRAS_CODE_1_LIKELY). Use >= 0.50 if decision is NRAS_CODE_1_LIKELY, < 0.50 if decision is NRAS_CODE_0_LIKELY, null if UNKNOWN.
   NEVER put confidence in the negative class (e.g. 0.85 for NRAS_CODE_0_LIKELY -> MUST be 0.15!).

Each turn output exactly ONE JSON object: either a tool call or a final decision.
Tool call format:
{"action":"tool","tool":"<tool_name>","arg":"<brief reason>"}
Authorized tools (when remaining_budget > 0, each callable once):
- get_staging_info: pn_stage_raw (0/1/2), pm_stage_raw (0/1), tnm_stage_raw (1..4)
- get_pathology_features: perineural_invasion_raw (0/1), tumor_deposits_count_raw (0..8), lymph_node_positive_raw (0/1)
- get_molecular_testing: authorized non-target markers (kras_status_raw, braf_test_raw, mmr_msi_status_raw; plus nras_status_raw ONLY in os_prognosis)
- get_slide_index: slide_count, section_indices, image_available (false)

Final decision format:
{
  "action": "decision",
  "decision": "<one of decision_options>",
  "reported_decision": "<must match decision>",
  "risk_probability": <float P(positive_class) in 0.0..1.0 or null if UNKNOWN>,
  "facts": [{"field": "<exact_field_name>", "value": <exact_observed_value>}],
  "missing_or_conflicting": ["<list unavailable or conflicting items, empty list if none>"],
  "reason": "<at most 4 concise sentences citing exact observed field values without fabricating unverified meanings>"
}"""


class LocalLLMClientV2:
    def __init__(self, cfg: dict[str, Any] = MODEL_CFG):
        self.backend = Backend(cfg)
        self.total_requests = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_seconds = 0.0

    def ask(self, view: dict[str, Any], options: list[str], allow_tools: bool) -> dict[str, Any]:
        schema = make_response_schema(options, allow_tools)
        for max_tok in (640, 1024):
            req = {
                "model": self.backend.model,
                "temperature": 0,
                "seed": SEED,
                "stream": False,
                "max_tokens": max_tok,
                "response_format": {"type": "json_object", "schema": schema},
                "chat_template_kwargs": {"enable_thinking": False},
                "reasoning_budget_tokens": 0,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT_V2},
                    {"role": "user", "content": canonical(view)},
                ],
            }
            t0 = time.monotonic()
            native = self.backend.count(req)
            if not native["fits"]:
                raise RuntimeError("Request exceeds native context window")
            resp = self.backend.send("/v1/chat/completions", req)
            dt = time.monotonic() - t0
            usage = resp["usage"]
            in_tok = int(usage["prompt_tokens"])
            out_tok = int(usage["completion_tokens"])
            if in_tok != int(native["input_tokens"]):
                raise RuntimeError(f"Native token mismatch: {in_tok} != {native['input_tokens']}")
            self.total_requests += 1
            self.total_input_tokens += in_tok
            self.total_output_tokens += out_tok
            self.total_seconds += dt
            choice = resp["choices"][0]
            if choice.get("finish_reason") == "length" and max_tok < 1024:
                continue
            return {
                "reply": json.loads(choice["message"]["content"]),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "seconds": round(dt, 3),
            }
        raise RuntimeError("Truncated at 1024 tokens")


def run_v2_episode(
    llm: LocalLLMClientV2,
    store: NrasDataStore,
    task_name: str,
    patient_id: str,
    case_token: str,
    *,
    tool_budget: int,
    upfront_full_legal: bool = False,
) -> dict[str, Any]:
    meta = TASK_META[task_name]
    options = meta["options"]
    cfg = store.get_task_config(task_name)
    authorized_tools = set(cfg.get("tool_gated_fields", {}).keys())
    toolbox = NrasMcpToolbox(store, task_name=task_name)
    ledger = store.init_ledger(task_name, patient_id, case_token=case_token)

    visible: dict[str, list[dict[str, Any]]] = {}
    for fname, ev in ledger.observations.items():
        entry = {"value": ev.value, "source": ev.source, "acquisition_time": ev.acquisition_time}
        if fname in UNVERIFIED_COHORT_NOTES:
            entry["code_note"] = UNVERIFIED_COHORT_NOTES[fname]
        visible[fname] = [entry]

    if upfront_full_legal:
        full = store.get_full_allowed_baseline(task_name, patient_id)
        for fname, val in full.items():
            if fname == "section_indices":
                continue
            entry = {"value": val, "source": "full_legal_baseline", "acquisition_time": "UNKNOWN"}
            if fname in UNVERIFIED_COHORT_NOTES:
                entry["code_note"] = UNVERIFIED_COHORT_NOTES[fname]
            visible[fname] = [entry]

    remaining = tool_budget
    tool_events: list[dict[str, Any]] = []
    called_tools: set[str] = set()
    force_decision_only = False

    ep_in_tok = 0
    ep_out_tok = 0
    ep_reqs = 0
    ep_sec = 0.0
    draft: dict[str, Any] | None = None

    def build_view(allow_tools_now: bool) -> dict[str, Any]:
        remaining_tools = sorted(authorized_tools - called_tools) if (allow_tools_now and remaining > 0) else []
        return {
            "case_token": case_token,
            "task": task_name,
            "objective": meta["objective"],
            "decision_options": options,
            "visible_observations": visible,
            "available_tools": remaining_tools,
            "remaining_budget": remaining if remaining_tools else 0,
            "tool_history": tool_events,
        }

    for turn in range(6):
        remaining_tools = authorized_tools - called_tools
        allow_tools_now = (not force_decision_only) and (remaining > 0) and bool(remaining_tools)
        res = llm.ask(build_view(allow_tools_now), options, allow_tools_now)
        ep_in_tok += res["input_tokens"]
        ep_out_tok += res["output_tokens"]
        ep_reqs += 1
        ep_sec += res["seconds"]
        reply = res["reply"]

        if reply["action"] == "tool":
            tname = reply["tool"]
            arg = reply["arg"]
            if remaining <= 0 or not allow_tools_now:
                tool_events.append({"turn": turn, "tool": tname, "arg": arg, "status": "BUDGET_EXHAUSTED", "info_cost": 0})
                force_decision_only = True
                continue
            remaining -= 1
            if tname not in authorized_tools or tname in called_tools:
                status = "DUPLICATE" if tname in called_tools else "INVALID_TOOL"
                tool_events.append({
                    "turn": turn,
                    "tool": tname,
                    "arg": arg,
                    "status": status,
                    "note": "Already retrieved or unavailable. Do not retry; finalize decision now.",
                    "info_cost": 0,
                })
                force_decision_only = True
                continue
            called_tools.add(tname)
            payload = json.loads(toolbox.call_tool(tname, patient_id=patient_id, ledger=ledger))
            returned_fields = payload["fields"]
            for fname, val in returned_fields.items():
                if fname == "section_indices":
                    continue
                entry = {"value": val, "source": f"mcp_tool:{tname}", "acquisition_time": "UNKNOWN"}
                if fname in UNVERIFIED_COHORT_NOTES:
                    entry["code_note"] = UNVERIFIED_COHORT_NOTES[fname]
                visible[fname] = [entry]
            note = (
                "All authorized non-target molecular markers returned. Target nras_status_raw is withheld by design; do NOT re-call get_molecular_testing."
                if (task_name == "nras_prediction" and tname == "get_molecular_testing")
                else "Authoritative fields returned."
            )
            tool_events.append({
                "turn": turn,
                "tool": tname,
                "arg": arg,
                "status": "RETURNED",
                "revealed_fields": sorted(returned_fields.keys()),
                "note": note,
                "info_cost": 1,
            })
            continue

        draft = reply
        break

    if draft is None:
        res = llm.ask(build_view(False), options, False)
        ep_in_tok += res["input_tokens"]
        ep_out_tok += res["output_tokens"]
        ep_reqs += 1
        ep_sec += res["seconds"]
        draft = res["reply"]

    issues = general_audit(task_name, draft, visible, authorized_tools, remaining, set())
    tool_returned_fields = {
        fname
        for ev in tool_events
        if ev["status"] == "RETURNED"
        for fname in ev.get("revealed_fields", [])
        if fname != "section_indices"
    }
    cited_fields = {item["field"] for item in (draft.get("facts") or [])}
    cited_tool_fields = sorted(tool_returned_fields & cited_fields)
    reason_lc = str(draft.get("reason", "")).lower()
    braf_mutant_hallucination = bool(re.search(r"braf\s*(mutat|positive|v600)", reason_lc))

    # Build clean observed feature & mask dict (strictly scalar allowed features, zero patient_id)
    allowed_scalars = sorted(f for f in store.allowed_input_fields(task_name) if f != "section_indices")
    obs_values = ledger.observed_values()
    obs_features = {f: obs_values.get(f, None) for f in allowed_scalars}
    obs_mask = {f: (f in obs_values and obs_values[f] is not None) for f in allowed_scalars}

    return {
        "case_token": case_token,
        "task": task_name,
        "tool_budget": tool_budget,
        "final_decision": draft.get("decision"),
        "final_risk_probability": draft.get("risk_probability"),
        "final_facts": draft.get("facts"),
        "final_reason": draft.get("reason"),
        "final_issue_count": len(issues),
        "final_issues": issues,
        "braf_mutant_hallucination": braf_mutant_hallucination,
        "tool_events": tool_events,
        "returned_tool_count": sum(1 for ev in tool_events if ev["status"] == "RETURNED"),
        "failed_or_unavail_tool_count": sum(1 for ev in tool_events if ev["status"] != "RETURNED"),
        "information_cost": sum(ev.get("info_cost", 0) for ev in tool_events),
        "tool_returned_fields": sorted(tool_returned_fields),
        "cited_tool_fields": cited_tool_fields,
        "tool_evidence_entered_reasoning": bool(cited_tool_fields),
        "observed_features": obs_features,
        "observed_mask": obs_mask,
        "requests": ep_reqs,
        "input_tokens": ep_in_tok,
        "output_tokens": ep_out_tok,
        "seconds": round(ep_sec, 3),
    }


def main() -> None:
    store = NrasDataStore(ROOT)
    llm = LocalLLMClientV2(MODEL_CFG)
    splits = json.loads((ROOT / "data/processed/splits_cv5_seed42.json").read_text(encoding="utf-8"))
    fold0 = sorted(splits["folds"]["fold_0"]["val_patient_ids"])
    raw_labels = {}
    with (ROOT / "data/processed/labels.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                raw_labels[r["patient_id"]] = r

    # 1. Exact same n=8 Fold-0 NRAS cases as v1
    nras_buckets: dict[tuple[int, int], list[str]] = {(0, 0): [], (0, 1): [], (1, 0): [], (1, 1): []}
    for pid in fold0:
        b = store.get_full_allowed_baseline("nras_prediction", pid)
        nras_buckets[(int(raw_labels[pid]["nras_status_raw"]), int(b["kras_status_raw"]))].append(pid)
    nras_dev = []
    for (y, k), q in [((1, 0), 3), ((1, 1), 1), ((0, 0), 2), ((0, 1), 2)]:
        for pid in nras_buckets[(y, k)][:q]:
            nras_dev.append((pid, y))

    # 2. Expanded n=20 Fold-0 OS 60m eligible cases (10 pos + 10 neg, excl. calendar outliers)
    os_pos, os_neg = [], []
    for pid in fold0:
        if raw_labels[pid]["surv_calendar_outlier_flag"]:
            continue
        ev, mo = int(raw_labels[pid]["os_event_raw"]), float(raw_labels[pid]["os_months_raw"])
        if ev == 0 and mo < HORIZON_MONTHS:
            continue
        y = int(ev == 1 and mo <= HORIZON_MONTHS)
        if y == 1 and len(os_pos) < 10:
            os_pos.append((pid, 1))
        elif y == 0 and len(os_neg) < 10:
            os_neg.append((pid, 0))
    os_dev20 = os_pos + os_neg
    print(f"V2 Live Pilot: NRAS n={len(nras_dev)}, OS Fold-0 budget sweep n={len(os_dev20)} (pos={len(os_pos)}, neg={len(os_neg)})")

    out_dir = ROOT / "experiments/live_agent_v2"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Batch 1: NRAS v2 paired verification
    nras_react_eps, nras_full_eps = [], []
    nras_labels = [y for _, y in nras_dev]
    for idx, (pid, y) in enumerate(nras_dev, start=1):
        tok = f"nras_v2_{idx:02d}"
        ep_r = run_v2_episode(llm, store, "nras_prediction", pid, tok, tool_budget=4, upfront_full_legal=False)
        ep_f = run_v2_episode(llm, store, "nras_prediction", pid, tok, tool_budget=0, upfront_full_legal=True)
        nras_react_eps.append({**ep_r, "arm": "react_active_v2", "ground_truth_y": y})
        nras_full_eps.append({**ep_f, "arm": "full_legal_ref_v2", "ground_truth_y": y})

    nras_v2_summary = {
        "react_active_v2": {
            **evaluate_live_arm(nras_react_eps, nras_labels, "nras_prediction"),
            "braf_mutant_hallucination_cases": sum(1 for e in nras_react_eps if e["braf_mutant_hallucination"]),
            "natural_issue_breakdown": dict(Counter(i["type"] for e in nras_react_eps for i in e["final_issues"])),
        },
        "full_legal_ref_v2": {
            **evaluate_live_arm(nras_full_eps, nras_labels, "nras_prediction"),
            "braf_mutant_hallucination_cases": sum(1 for e in nras_full_eps if e["braf_mutant_hallucination"]),
            "natural_issue_breakdown": dict(Counter(i["type"] for e in nras_full_eps for i in e["final_issues"])),
        },
    }
    print(
        f"NRAS v2 done: react={nras_v2_summary['react_active_v2']['correct']}/{len(nras_labels)} "
        f"(failed_tools={nras_v2_summary['react_active_v2']['mean_failed_or_unavail_tools']}, "
        f"nat_issues={nras_v2_summary['react_active_v2']['natural_audit_flagged_cases']}, "
        f"braf_halluc={nras_v2_summary['react_active_v2']['braf_mutant_hallucination_cases']}); "
        f"full={nras_v2_summary['full_legal_ref_v2']['correct']}/{len(nras_labels)}"
    )

    # Batch 2: OS Fold-0 n=20 across budgets 1, 2, 3
    os_sweep_summary: dict[str, Any] = {}
    os_prefix_records: list[dict[str, Any]] = []
    os_labels = [y for _, y in os_dev20]
    for budget in (1, 2, 3):
        eps = []
        for idx, (pid, y) in enumerate(os_dev20, start=1):
            tok = f"os_f0_b{budget}_{idx:02d}"
            ep = run_v2_episode(llm, store, "os_prognosis", pid, tok, tool_budget=budget, upfront_full_legal=False)
            rec = {**ep, "arm": f"react_budget_{budget}", "ground_truth_y": y}
            eps.append(rec)
            os_prefix_records.append(rec)
        tool_subsets = Counter(
            " + ".join(sorted(ev["tool"] for ev in e["tool_events"] if ev["status"] == "RETURNED")) or "none"
            for e in eps
        )
        os_sweep_summary[f"budget_{budget}"] = {
            **evaluate_live_arm(eps, os_labels, "os_prognosis"),
            "braf_mutant_hallucination_cases": sum(1 for e in eps if e["braf_mutant_hallucination"]),
            "tool_subset_distribution": dict(tool_subsets),
        }
        print(
            f"OS budget={budget} done: correct={os_sweep_summary[f'budget_{budget}']['correct']}/{len(os_labels)}, "
            f"mean_tools={os_sweep_summary[f'budget_{budget}']['mean_returned_tools']}, "
            f"braf_halluc={os_sweep_summary[f'budget_{budget}']['braf_mutant_hallucination_cases']}, "
            f"subsets={dict(tool_subsets)}"
        )

    (out_dir / "nras_v2_traces.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in (nras_react_eps + nras_full_eps)) + "\n", encoding="utf-8"
    )
    (out_dir / "os_fold0_budget_prefixes.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in os_prefix_records) + "\n", encoding="utf-8"
    )
    summary = {
        "schema_version": "2.0.0",
        "model_identity": llm.backend.identity,
        "seed": SEED,
        "total_requests": llm.total_requests,
        "total_input_tokens": llm.total_input_tokens,
        "total_output_tokens": llm.total_output_tokens,
        "total_wall_seconds": round(llm.total_seconds, 2),
        "nras_v2_paired_fix_verification": nras_v2_summary,
        "os_fold0_budget_sweep_n20": os_sweep_summary,
    }
    (out_dir / "live_agent_v2_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Saved V2 results: reqs={llm.total_requests}, in_tok={llm.total_input_tokens}, out_tok={llm.total_output_tokens}, wall={llm.total_seconds:.1f}s")


if __name__ == "__main__":
    main()
