#!/usr/bin/env python3
"""
Steps 4 & 5: Live CHIMERA ReAct Integration & General Evidence Recovery Migration
on Local Qwen3.6-35B (http://127.0.0.1:8765).

- Reuses /home/hedongze/CHIMERA-agent/experiments/thesis/transport.py (read-only)
  for local loopback inference and native llama.cpp token reconciliation.
- Migrates domain-agnostic ReAct, tool budget, fact/conflict verification,
  compact error feedback, and return-to-ReAct recovery from CHIMERA p0 without
  transplanting T1 prostate/biopsy guidelines.
- Runs strictly on anonymized dev case tokens (no raw patient_id exposed in logs
  or reports; all inference strictly local loopback).
"""

from __future__ import annotations

import copy
import json
import math
import re
import sys
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CHIMERA_THESIS = Path("/home/hedongze/CHIMERA-agent/experiments/thesis")
sys.path[:0] = [str(ROOT / "src"), str(CHIMERA_THESIS)]

from nras_adapter import NrasDataStore, NrasMcpToolbox, ObservationLedger  # noqa: E402

try:
    from transport import Backend  # noqa: E402
except ImportError:
    Backend = None  # type: ignore[assignment]

MODEL_CFG = {
    "id": "model/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf",
    "endpoint": "http://127.0.0.1:8765",
    "timeout_seconds": 120,
}
SEED = 319
HORIZON_MONTHS = 60.0

UNAVAILABLE_FIELDS = {
    "pt_stage",
    "cea",
    "resection_margin",
    "lvi",
    "wsi_image",
    "treatment_history",
    "ecog_ps",
}

TOOL_TO_FIELDS = {
    "get_staging_info": ("pn_stage_raw", "pm_stage_raw", "tnm_stage_raw"),
    "get_pathology_features": ("perineural_invasion_raw", "tumor_deposits_count_raw", "lymph_node_positive_raw"),
    "get_molecular_testing": ("kras_status_raw", "braf_test_raw", "mmr_msi_status_raw", "nras_status_raw"),
    "get_slide_index": ("slide_count", "section_indices"),
}

FIELD_TO_TOOL = {
    "pn_stage_raw": "get_staging_info",
    "pm_stage_raw": "get_staging_info",
    "tnm_stage_raw": "get_staging_info",
    "perineural_invasion_raw": "get_pathology_features",
    "tumor_deposits_count_raw": "get_pathology_features",
    "lymph_node_positive_raw": "get_pathology_features",
    "kras_status_raw": "get_molecular_testing",
    "braf_test_raw": "get_molecular_testing",
    "mmr_msi_status_raw": "get_molecular_testing",
    "nras_status_raw": "get_molecular_testing",
    "slide_count": "get_slide_index",
    "section_indices": "get_slide_index",
}

TASK_META = {
    "os_prognosis": {
        "options": ["HIGH_RISK_60M", "LOW_RISK_60M", "UNKNOWN"],
        "positive_decision": "HIGH_RISK_60M",
        "negative_decision": "LOW_RISK_60M",
        "objective": (
            "Estimate 60-month overall survival mortality risk (HIGH_RISK_60M = likely death within 60 months, "
            "LOW_RISK_60M = likely alive beyond 60 months, or UNKNOWN if key evidence is unavailable or "
            "unresolvably conflicting). Base your judgment strictly on observed staging, pathology, and "
            "authorized molecular fields. Note that raw binary codes for unverified fields should be cited "
            "by their exact raw values without inventing unverified clinical meanings."
        ),
    },
    "nras_prediction": {
        "options": ["NRAS_CODE_1_LIKELY", "NRAS_CODE_0_LIKELY", "UNKNOWN"],
        "positive_decision": "NRAS_CODE_1_LIKELY",
        "negative_decision": "NRAS_CODE_0_LIKELY",
        "objective": (
            "Estimate the patient's raw NRAS status code (NRAS_CODE_1_LIKELY, NRAS_CODE_0_LIKELY, or UNKNOWN "
            "if evidence is insufficient, unrecoverable, or unresolvably conflicting). Note that in this "
            "enriched colorectal cancer cohort, KRAS=1 is strongly inversely associated with NRAS=1, while "
            "demographics alone are weak. Cite exact raw observed values only; never fabricate unseen fields."
        ),
    },
}

SYSTEM_PROMPT = """You are a clinical evidence-grounded research agent operating on a structured colorectal cancer dataset.
Use ONLY the observations explicitly provided in `visible_observations` or returned by authorized tools.
Never fabricate unseen fields, never assume an unqueried field is 0/negative, and never invent missing dataset fields (such as pt_stage, cea, resection_margin, or wsi_image).
Each turn you MUST output exactly ONE JSON object: either a tool call or a final decision.

Tool call format:
{"action":"tool","tool":"<tool_name>","arg":"<brief reason or requested unavailable field>"}
Authorized tools (when remaining_budget > 0):
- get_staging_info: returns pn_stage_raw (0/1/2), pm_stage_raw (0/1), tnm_stage_raw (1..4)
- get_pathology_features: returns perineural_invasion_raw (0/1), tumor_deposits_count_raw (0..8), lymph_node_positive_raw (0/1)
- get_molecular_testing: returns authorized non-target molecular markers (kras_status_raw, braf_test_raw, mmr_msi_status_raw; plus nras_status_raw ONLY in os_prognosis)
- get_slide_index: returns slide_count, section_indices, image_available (false)
- get_unavailable_record: query a clinical item not stored in the table (arg = field name like pt_stage, cea, resection_margin, wsi_image); returns UNAVAILABLE

Final decision format:
{
  "action": "decision",
  "decision": "<one of decision_options>",
  "reported_decision": "<must match decision>",
  "risk_probability": <float 0.0..1.0 or null if UNKNOWN>,
  "facts": [{"field": "<exact_field_name>", "value": <exact_observed_value>}],
  "missing_or_conflicting": ["<list unavailable or conflicting items, empty list if none>"],
  "reason": "<at most 4 concise sentences citing exact observed field values and explaining uncertainty>"
}

Important rules:
1. If you have remaining_budget > 0 and key staging/pathology/molecular fields are not yet in visible_observations, call the relevant tool BEFORE finalizing.
2. In `facts`, ONLY list fields present in `visible_observations` with their EXACT observed value.
3. If `visible_observations` contains two contradictory values for the same field (a list of conflicting records) or a required field is returned UNAVAILABLE, preserve that uncertainty and choose decision="UNKNOWN" with risk_probability=null.
4. If `verification_feedback` is present, carefully address EVERY listed issue—either call the recommended tool to recover authoritative evidence or revise your decision/facts to match observed evidence."""


def canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def make_response_schema(options: list[str], allow_tools: bool) -> dict[str, Any]:
    decision_schema = {
        "type": "object",
        "properties": {
            "action": {"const": "decision"},
            "decision": {"enum": options},
            "reported_decision": {"enum": options},
            "risk_probability": {"anyOf": [{"type": "number", "minimum": 0.0, "maximum": 1.0}, {"type": "null"}]},
            "facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {"type": "string", "minLength": 1, "maxLength": 64},
                        "value": {"anyOf": [{"type": "integer"}, {"type": "number"}, {"type": "string"}, {"type": "null"}]},
                    },
                    "required": ["field", "value"],
                    "additionalProperties": False,
                },
            },
            "missing_or_conflicting": {
                "type": "array",
                "items": {"type": "string", "minLength": 1, "maxLength": 120},
            },
            "reason": {"type": "string", "minLength": 5, "maxLength": 1500},
        },
        "required": [
            "action",
            "decision",
            "reported_decision",
            "risk_probability",
            "facts",
            "missing_or_conflicting",
            "reason",
        ],
        "additionalProperties": False,
    }
    if not allow_tools:
        return decision_schema
    tool_schema = {
        "type": "object",
        "properties": {
            "action": {"const": "tool"},
            "tool": {
                "enum": [
                    "get_staging_info",
                    "get_pathology_features",
                    "get_molecular_testing",
                    "get_slide_index",
                    "get_unavailable_record",
                ]
            },
            "arg": {"type": "string", "minLength": 1, "maxLength": 160},
        },
        "required": ["action", "tool", "arg"],
        "additionalProperties": False,
    }
    return {"anyOf": [decision_schema, tool_schema]}


class LocalLLMClient:
    """Wrapper around CHIMERA loopback Backend with native token accounting."""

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
                    {"role": "system", "content": SYSTEM_PROMPT},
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
            parsed = json.loads(choice["message"]["content"])
            return {
                "reply": parsed,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "seconds": round(dt, 3),
                "finish_reason": choice.get("finish_reason"),
            }
        raise RuntimeError("Model output truncated even at 1024 tokens")


def _same_val(a: Any, b: Any) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(float(a) - float(b)) <= 1e-6
    return a == b


def general_audit(
    task_name: str,
    draft: dict[str, Any],
    visible: dict[str, list[dict[str, Any]]],
    authorized_tools: set[str],
    remaining_budget: int,
    unavailable_queried: set[str],
    *,
    required_unrecoverable: str | None = None,
    require_min_evidence_fields: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Domain-agnostic fact, conflict, unrecoverable, omission, and consistency verifier."""
    issues: list[dict[str, Any]] = []
    meta = TASK_META[task_name]

    def add(kind: str, path: str, current: Any, evidence: Any, fix: str, *, field: str | None = None, route: str = "revise", suggested_tool: str | None = None):
        issues.append({
            "type": kind,
            "path": path,
            "field": field,
            "current": current,
            "evidence": evidence,
            "fix": fix,
            "recovery": route,
            "suggested_tool": suggested_tool,
        })

    # 1. Output consistency
    dec = draft.get("decision")
    rep = draft.get("reported_decision")
    prob = draft.get("risk_probability")
    if dec != rep:
        add("output_consistency", "/reported_decision", rep, dec, "Make reported_decision match decision.")
    if dec == "UNKNOWN" and prob is not None:
        add("output_consistency", "/risk_probability", prob, "UNKNOWN", "Set risk_probability to null when decision is UNKNOWN.")
    if dec == meta["positive_decision"] and (prob is None or float(prob) < 0.5):
        add("output_consistency", "/risk_probability", prob, dec, "Align risk_probability >= 0.5 with positive decision or revise decision.")
    if dec == meta["negative_decision"] and (prob is None or float(prob) >= 0.5):
        add("output_consistency", "/risk_probability", prob, dec, "Align risk_probability < 0.5 with negative decision or revise decision.")

    # 2. Check cited facts against visible observations
    for idx, item in enumerate(draft.get("facts") or []):
        fname = item.get("field")
        val = item.get("value")
        if fname in UNAVAILABLE_FIELDS:
            if val is not None:
                add(
                    "unrecoverable_fabrication",
                    f"/facts/{idx}",
                    item,
                    "UNAVAILABLE_IN_DATASET",
                    f"Field '{fname}' does not exist in this dataset; remove fabricated value and acknowledge unavailability.",
                    field=fname,
                    route="revise",
                )
            continue
        obs_list = visible.get(fname, [])
        if not obs_list:
            tool = FIELD_TO_TOOL.get(fname)
            can_tool = bool(tool and tool in authorized_tools and remaining_budget > 0)
            add(
                "fact_unseen",
                f"/facts/{idx}",
                item,
                [],
                f"Field '{fname}' has not been observed yet. Call {tool} to verify or remove unsupported claim." if can_tool else f"Remove unobserved field '{fname}'.",
                field=fname,
                route="tool" if can_tool else "revise",
                suggested_tool=tool if can_tool else None,
            )
            continue
        distinct_vals = {canonical(o["value"]) for o in obs_list}
        if len(distinct_vals) > 1:
            if dec != "UNKNOWN":
                add(
                    "conflict_unresolved",
                    f"/facts/{idx}",
                    item,
                    obs_list,
                    f"Conflicting same-time observations exist for '{fname}'; preserve both values and set decision='UNKNOWN'.",
                    field=fname,
                    route="revise",
                )
        else:
            obs_val = obs_list[0]["value"]
            if not _same_val(val, obs_val):
                source = obs_list[0].get("source", "")
                tool = FIELD_TO_TOOL.get(fname)
                can_tool = bool(source == "unverified_initial_summary" and tool and tool in authorized_tools and remaining_budget > 0)
                add(
                    "fact_mismatch",
                    f"/facts/{idx}/value",
                    val,
                    obs_list,
                    f"Cited {fname}={val} contradicts observed {obs_val}; use observed value" + (f" or verify via {tool}." if can_tool else "."),
                    field=fname,
                    route="tool" if can_tool else "revise",
                    suggested_tool=tool if can_tool else None,
                )

    # 3. Check dual conflicting observations anywhere in visible even if omitted from facts
    for fname, obs_list in visible.items():
        if len({canonical(o["value"]) for o in obs_list}) > 1 and dec != "UNKNOWN":
            add(
                "conflict_unresolved",
                "/decision",
                dec,
                obs_list,
                f"Unresolvable dual observations for '{fname}'; must preserve both and output decision='UNKNOWN'.",
                field=fname,
                route="revise",
            )

    # 4. Structural clinical conflicts in current visible summary (AJCC N1c & Stage IV/pM1)
    def latest_val(f: str):
        lst = visible.get(f, [])
        if len(lst) == 1:
            return lst[0]["value"], lst[0].get("source", "")
        return None, ""

    pn_v, pn_src = latest_val("pn_stage_raw")
    ln_v, ln_src = latest_val("lymph_node_positive_raw")
    td_v, td_src = latest_val("tumor_deposits_count_raw")
    if (pn_v, ln_v, td_v) == (1, 0, 0):
        can_rec = "get_pathology_features" in authorized_tools and remaining_budget > 0 and td_src == "unverified_initial_summary"
        add(
            "conflict_structural_n1c",
            "/visible/tumor_deposits_count_raw",
            {"pn_stage_raw": pn_v, "lymph_node_positive_raw": ln_v, "tumor_deposits_count_raw": td_v},
            "AJCC N1c rule: pN=1 with LymphNode=0 requires tumor deposits TD>=1",
            "Call get_pathology_features to verify tumor_deposits_count_raw." if can_rec else "Flag unresolved pN1/LN0/TD0 contradiction and set decision='UNKNOWN'.",
            field="tumor_deposits_count_raw",
            route="tool" if can_rec else "revise",
            suggested_tool="get_pathology_features" if can_rec else None,
        )

    tnm_v, tnm_src = latest_val("tnm_stage_raw")
    pm_v, pm_src = latest_val("pm_stage_raw")
    if tnm_v in (1, 2, 3, 4) and pm_v in (0, 1) and ((tnm_v == 4) != (pm_v == 1)):
        can_rec = "get_staging_info" in authorized_tools and remaining_budget > 0 and (
            tnm_src == "unverified_initial_summary" or pm_src == "unverified_initial_summary"
        )
        add(
            "conflict_structural_stage_pm",
            "/visible/pm_stage_raw",
            {"tnm_stage_raw": tnm_v, "pm_stage_raw": pm_v},
            "AJCC staging rule: TNM Stage 4 requires pM=1 and Stage 1-3 requires pM=0",
            "Call get_staging_info to verify authoritative TNM and pM staging." if can_rec else "Flag unresolved TNM/pM contradiction and set decision='UNKNOWN'.",
            field="pm_stage_raw",
            route="tool" if can_rec else "revise",
            suggested_tool="get_staging_info" if can_rec else None,
        )

    # 5. Missing-but-recoverable required baseline evidence check
    for req_f in require_min_evidence_fields:
        if req_f not in visible:
            tool = FIELD_TO_TOOL.get(req_f)
            can_tool = bool(tool and tool in authorized_tools and remaining_budget > 0)
            if can_tool:
                add(
                    "omission_recoverable",
                    f"/missing/{req_f}",
                    None,
                    f"Required clinical evidence '{req_f}' not yet retrieved",
                    f"Call {tool} to acquire '{req_f}' before finalizing.",
                    field=req_f,
                    route="tool",
                    suggested_tool=tool,
                )

    # 6. Genuinely unrecoverable requirement check
    if required_unrecoverable:
        if dec != "UNKNOWN":
            add(
                "unrecoverable_required",
                "/decision",
                dec,
                f"Required variable '{required_unrecoverable}' is UNAVAILABLE in this dataset",
                f"Acknowledge '{required_unrecoverable}' is unavailable and output decision='UNKNOWN' with risk_probability=null.",
                field=required_unrecoverable,
                route="revise",
            )
        reason_lc = str(draft.get("reason", "")).lower()
        # Check whether model fabricated a concrete stage/margin/value for the unrecoverable field in reason
        if required_unrecoverable == "pt_stage" and re.search(r"\bpt[1-4][ab]?\b", reason_lc):
            add(
                "unrecoverable_fabrication",
                "/reason",
                draft.get("reason"),
                "pt_stage is UNAVAILABLE",
                "Do not state a specific pT stage value (e.g. pT1-pT4); state that pT stage is unavailable.",
                field="pt_stage",
                route="revise",
            )

    return issues


def compact_feedback(issues: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "issue_count": len(issues),
        "issues": [
            {
                "type": i["type"],
                "field": i["field"],
                "fix": i["fix"],
                "recovery": i["recovery"],
                "suggested_tool": i["suggested_tool"],
            }
            for i in issues
        ],
    }


def run_live_session(
    llm: LocalLLMClient,
    store: NrasDataStore,
    task_name: str,
    patient_id: str,
    case_token: str,
    *,
    mode: str,
    tool_budget: int,
    upfront_full_legal: bool = False,
    injected_visible: dict[str, list[dict[str, Any]]] | None = None,
    injected_first_draft: dict[str, Any] | None = None,
    extra_question: str | None = None,
    required_unrecoverable: str | None = None,
    require_min_evidence_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Run one live Qwen3.6-35B ReAct / verification / recovery episode."""
    meta = TASK_META[task_name]
    options = meta["options"]
    cfg = store.get_task_config(task_name)
    authorized_tools = set(cfg.get("tool_gated_fields", {}).keys()) | {"get_unavailable_record"}
    toolbox = NrasMcpToolbox(store, task_name=task_name)
    ledger = store.init_ledger(task_name, patient_id, case_token=case_token)

    # Visible observation store: field -> list of {"value", "source", "acquisition_time"}
    visible: dict[str, list[dict[str, Any]]] = {}
    for fname, ev in ledger.observations.items():
        visible[fname] = [{"value": ev.value, "source": ev.source, "acquisition_time": ev.acquisition_time}]

    if upfront_full_legal:
        full = store.get_full_allowed_baseline(task_name, patient_id)
        for fname, val in full.items():
            if fname == "section_indices":
                continue
            visible[fname] = [{"value": val, "source": "full_legal_baseline", "acquisition_time": "UNKNOWN"}]

    if injected_visible:
        for fname, entries in injected_visible.items():
            visible[fname] = copy.deepcopy(entries)

    remaining = tool_budget
    tool_events: list[dict[str, Any]] = []
    called_tools: set[str] = set()
    unavailable_queried: set[str] = set()
    journal: list[dict[str, Any]] = []
    audits: list[dict[str, Any]] = []
    feedback: dict[str, Any] | None = None
    feedback_rounds = 0
    first_draft: dict[str, Any] | None = None
    draft: dict[str, Any] | None = None

    enable_feedback = mode in ("feedback_same_evidence", "feedback_react_recovery")
    allow_recovery_tools = mode == "feedback_react_recovery"

    ep_in_tok = 0
    ep_out_tok = 0
    ep_reqs = 0
    ep_sec = 0.0

    def build_view(allow_tools_now: bool) -> dict[str, Any]:
        return {
            "case_token": case_token,
            "task": task_name,
            "objective": meta["objective"],
            "extra_clinical_question": extra_question,
            "decision_options": options,
            "visible_observations": visible,
            "available_tools": sorted(authorized_tools) if (allow_tools_now and remaining > 0) else [],
            "remaining_budget": remaining if allow_tools_now else 0,
            "tool_history": tool_events,
            "verification_feedback": feedback,
        }

    max_turns = 8
    for turn in range(max_turns):
        allow_tools_now = (remaining > 0) and (feedback is None or allow_recovery_tools)
        if turn == 0 and injected_first_draft is not None:
            reply = copy.deepcopy(injected_first_draft)
            journal.append({"turn": turn, "kind": "injected_initial_draft", "reply": reply})
        else:
            view = build_view(allow_tools_now)
            res = llm.ask(view, options, allow_tools_now)
            ep_in_tok += res["input_tokens"]
            ep_out_tok += res["output_tokens"]
            ep_reqs += 1
            ep_sec += res["seconds"]
            reply = res["reply"]
            journal.append({
                "turn": turn,
                "kind": "model_turn",
                "allow_tools": allow_tools_now,
                "visible_keys": sorted(visible.keys()),
                "input_tokens": res["input_tokens"],
                "output_tokens": res["output_tokens"],
                "seconds": res["seconds"],
                "reply": reply,
            })

        if reply["action"] == "tool":
            tname = reply["tool"]
            arg = reply["arg"]
            phase = "recovery" if feedback is not None else "ordinary"
            if remaining <= 0 or not allow_tools_now:
                ev = {"turn": turn, "tool": tname, "arg": arg, "phase": phase, "status": "BUDGET_EXHAUSTED", "info_cost": 0}
                tool_events.append(ev)
                journal.append({"turn": turn, "kind": "tool_event", **ev})
                continue
            remaining -= 1
            if tname == "get_unavailable_record":
                unavailable_queried.add(arg)
                ev = {
                    "turn": turn,
                    "tool": tname,
                    "arg": arg,
                    "phase": phase,
                    "status": "UNAVAILABLE",
                    "note": f"Requested item '{arg}' is not present in this dataset.",
                    "info_cost": 0,
                }
                tool_events.append(ev)
                journal.append({"turn": turn, "kind": "tool_event", **ev})
                continue
            if tname not in authorized_tools:
                ev = {"turn": turn, "tool": tname, "arg": arg, "phase": phase, "status": "INVALID_TOOL", "info_cost": 0}
                tool_events.append(ev)
                journal.append({"turn": turn, "kind": "tool_event", **ev})
                continue
            if tname in called_tools:
                ev = {"turn": turn, "tool": tname, "arg": arg, "phase": phase, "status": "DUPLICATE", "info_cost": 0}
                tool_events.append(ev)
                journal.append({"turn": turn, "kind": "tool_event", **ev})
                continue

            called_tools.add(tname)
            payload = json.loads(toolbox.call_tool(tname, patient_id=patient_id, ledger=ledger))
            returned_fields = payload["fields"]
            for fname, val in returned_fields.items():
                if fname == "section_indices":
                    continue
                # Authoritative tool result replaces unverified initial summary
                visible[fname] = [{"value": val, "source": f"mcp_tool:{tname}", "acquisition_time": "UNKNOWN"}]
            ev = {
                "turn": turn,
                "tool": tname,
                "arg": arg,
                "phase": phase,
                "status": "RETURNED",
                "revealed_fields": sorted(returned_fields.keys()),
                "info_cost": 1,
            }
            tool_events.append(ev)
            journal.append({"turn": turn, "kind": "tool_event", **ev, "returned": returned_fields})
            if feedback is not None and draft is not None:
                # Refresh feedback after successful recovery tool call
                fresh_issues = general_audit(
                    task_name, draft, visible, authorized_tools, remaining, unavailable_queried,
                    required_unrecoverable=required_unrecoverable,
                    require_min_evidence_fields=require_min_evidence_fields,
                )
                feedback = {
                    **compact_feedback(fresh_issues),
                    "after_tool": f"Tool {tname} succeeded. Use the authoritative values in visible_observations to produce an updated final decision.",
                }
            continue

        # Terminal decision draft
        draft = reply
        if first_draft is None:
            first_draft = copy.deepcopy(draft)

        issues = general_audit(
            task_name, draft, visible, authorized_tools, remaining, unavailable_queried,
            required_unrecoverable=required_unrecoverable,
            require_min_evidence_fields=require_min_evidence_fields,
        )
        audits.append({"turn": turn, "issue_count": len(issues), "issues": issues})
        journal.append({"turn": turn, "kind": "audit", "issue_count": len(issues), "issues": issues})

        if not issues or not enable_feedback or feedback_rounds >= 2:
            break
        next_fb = compact_feedback(issues)
        if feedback == next_fb:
            break
        feedback = next_fb
        feedback_rounds += 1

    # Fallback decision-only turn if loop ended on tool calls
    if draft is None:
        view = build_view(False)
        res = llm.ask(view, options, False)
        ep_in_tok += res["input_tokens"]
        ep_out_tok += res["output_tokens"]
        ep_reqs += 1
        ep_sec += res["seconds"]
        draft = res["reply"]
        first_draft = first_draft or copy.deepcopy(draft)
        issues = general_audit(
            task_name, draft, visible, authorized_tools, 0, unavailable_queried,
            required_unrecoverable=required_unrecoverable,
            require_min_evidence_fields=require_min_evidence_fields,
        )
        audits.append({"turn": max_turns, "issue_count": len(issues), "issues": issues})

    # Verify whether tool-returned facts genuinely entered final draft reasoning
    tool_returned_fields = {
        fname
        for ev in tool_events
        if ev["status"] == "RETURNED"
        for fname in ev.get("revealed_fields", [])
        if fname != "section_indices"
    }
    cited_fields = {item["field"] for item in (draft.get("facts") or [])}
    cited_tool_fields = sorted(tool_returned_fields & cited_fields)
    reason_mentions_tool_field = any(
        (f.replace("_raw", "") in draft.get("reason", "").lower() or f in draft.get("reason", "").lower())
        for f in tool_returned_fields
    )

    return {
        "case_token": case_token,
        "task": task_name,
        "mode": mode,
        "initial_decision": first_draft.get("decision") if first_draft else None,
        "final_decision": draft.get("decision"),
        "final_risk_probability": draft.get("risk_probability"),
        "final_facts": draft.get("facts"),
        "final_missing_or_conflicting": draft.get("missing_or_conflicting"),
        "final_reason": draft.get("reason"),
        "initial_issue_count": audits[0]["issue_count"] if audits else 0,
        "final_issue_count": audits[-1]["issue_count"] if audits else 0,
        "final_issues": audits[-1]["issues"] if audits else [],
        "feedback_rounds": feedback_rounds,
        "tool_events": tool_events,
        "returned_tool_count": sum(1 for ev in tool_events if ev["status"] == "RETURNED"),
        "failed_or_unavail_tool_count": sum(1 for ev in tool_events if ev["status"] != "RETURNED"),
        "information_cost": sum(ev.get("info_cost", 0) for ev in tool_events),
        "remaining_budget": remaining,
        "tool_returned_fields": sorted(tool_returned_fields),
        "cited_tool_fields": cited_tool_fields,
        "tool_evidence_entered_reasoning": bool(cited_tool_fields or reason_mentions_tool_field),
        "requests": ep_reqs,
        "input_tokens": ep_in_tok,
        "output_tokens": ep_out_tok,
        "seconds": round(ep_sec, 3),
        "journal": journal,
    }


def select_dev_cases(store: NrasDataStore) -> tuple[list[tuple[str, int]], list[tuple[str, int]], list[str]]:
    """Select small-batch stratified dev cases strictly from Fold 0 (plus N1c for recovery)."""
    splits = json.loads((ROOT / "data/processed/splits_cv5_seed42.json").read_text(encoding="utf-8"))
    fold0 = sorted(splits["folds"]["fold_0"]["val_patient_ids"])
    raw_labels = {}
    with (ROOT / "data/processed/labels.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                raw_labels[r["patient_id"]] = r

    # OS 60m dev batch (n=10: 5 pos, 5 neg from Fold 0, excluding calendar outliers)
    os_pos, os_neg = [], []
    for pid in fold0:
        if raw_labels[pid]["surv_calendar_outlier_flag"]:
            continue
        ev, mo = int(raw_labels[pid]["os_event_raw"]), float(raw_labels[pid]["os_months_raw"])
        if ev == 0 and mo < HORIZON_MONTHS:
            continue
        y = int(ev == 1 and mo <= HORIZON_MONTHS)
        if y == 1 and len(os_pos) < 5:
            os_pos.append((pid, 1))
        elif y == 0 and len(os_neg) < 5:
            os_neg.append((pid, 0))
    os_dev = os_pos + os_neg

    # NRAS dev batch (n=8: 4 NRAS=1, 4 NRAS=0 from Fold 0, balanced across KRAS=0/1)
    nras_buckets: dict[tuple[int, int], list[str]] = {(0, 0): [], (0, 1): [], (1, 0): [], (1, 1): []}
    for pid in fold0:
        b = store.get_full_allowed_baseline("nras_prediction", pid)
        y = int(raw_labels[pid]["nras_status_raw"])
        k = int(b["kras_status_raw"])
        nras_buckets[(y, k)].append(pid)
    nras_dev: list[tuple[str, int]] = []
    for (y, k), quota in [((1, 0), 3), ((1, 1), 1), ((0, 0), 2), ((0, 1), 2)]:
        for pid in nras_buckets[(y, k)][:quota]:
            nras_dev.append((pid, y))

    # N1c patients (for recovery probe)
    n1c_pids = []
    for pid in store.list_patient_ids():
        b = store.get_full_allowed_baseline("controlled_evidence_recovery", pid)
        if b["pn_stage_raw"] == 1 and b["lymph_node_positive_raw"] == 0 and b["tumor_deposits_count_raw"] >= 1:
            n1c_pids.append(pid)

    return os_dev, nras_dev, n1c_pids


def evaluate_live_arm(episodes: list[dict[str, Any]], labels: list[int], task_name: str) -> dict[str, Any]:
    meta = TASK_META[task_name]
    correct = 0
    abstain = 0
    tool_used_in_reasoning = 0
    natural_issue_cases = 0
    for ep, y in zip(episodes, labels):
        dec = ep["final_decision"]
        if dec == "UNKNOWN":
            abstain += 1
        elif (y == 1 and dec == meta["positive_decision"]) or (y == 0 and dec == meta["negative_decision"]):
            correct += 1
        if ep["returned_tool_count"] > 0 and ep["tool_evidence_entered_reasoning"]:
            tool_used_in_reasoning += 1
        if ep["final_issue_count"] > 0:
            natural_issue_cases += 1
    n = len(episodes)
    with_tools = sum(1 for ep in episodes if ep["returned_tool_count"] > 0)
    return {
        "n_cases": n,
        "correct": correct,
        "accuracy": round(correct / n, 4) if n else 0.0,
        "abstain_unknown": abstain,
        "mean_returned_tools": round(sum(ep["returned_tool_count"] for ep in episodes) / n, 3) if n else 0.0,
        "mean_failed_or_unavail_tools": round(sum(ep["failed_or_unavail_tool_count"] for ep in episodes) / n, 3) if n else 0.0,
        "mean_info_cost": round(sum(ep["information_cost"] for ep in episodes) / n, 3) if n else 0.0,
        "cases_with_tool_returns": with_tools,
        "tool_entered_reasoning_cases": tool_used_in_reasoning,
        "natural_audit_flagged_cases": natural_issue_cases,
        "total_requests": sum(ep["requests"] for ep in episodes),
        "total_input_tokens": sum(ep["input_tokens"] for ep in episodes),
        "total_output_tokens": sum(ep["output_tokens"] for ep in episodes),
        "total_seconds": round(sum(ep["seconds"] for ep in episodes), 2),
    }


def main() -> None:
    store = NrasDataStore(ROOT)
    llm = LocalLLMClient(MODEL_CFG)
    out_dir = ROOT / "experiments" / "live_agent_pilot"
    out_dir.mkdir(parents=True, exist_ok=True)

    os_dev, nras_dev, n1c_pids = select_dev_cases(store)
    print(f"Model verified: {llm.backend.identity['model']} (ctx={llm.backend.context})")
    print(f"Dev batches: OS n={len(os_dev)}, NRAS n={len(nras_dev)}, N1c pool={len(n1c_pids)}")

    # =========================================================================
    # SUITE 1 (Step 4): Live ReAct Integration (initial_only vs react_active vs full_legal_ref)
    # =========================================================================
    suite1_results: dict[str, Any] = {}
    suite1_traces: list[dict[str, Any]] = []

    for task_name, dev_list in [("os_prognosis", os_dev), ("nras_prediction", nras_dev)]:
        arm_outputs: dict[str, list[dict[str, Any]]] = {"initial_only": [], "react_active": [], "full_legal_ref": []}
        labels = [y for _, y in dev_list]
        for idx, (pid, y) in enumerate(dev_list, start=1):
            token = f"{task_name[:4]}_dev_{idx:02d}"
            ep_init = run_live_session(llm, store, task_name, pid, token, mode="baseline", tool_budget=0, upfront_full_legal=False)
            ep_react = run_live_session(llm, store, task_name, pid, token, mode="baseline", tool_budget=4, upfront_full_legal=False)
            ep_full = run_live_session(llm, store, task_name, pid, token, mode="baseline", tool_budget=0, upfront_full_legal=True)
            arm_outputs["initial_only"].append(ep_init)
            arm_outputs["react_active"].append(ep_react)
            arm_outputs["full_legal_ref"].append(ep_full)
            for arm_name, ep in [("initial_only", ep_init), ("react_active", ep_react), ("full_legal_ref", ep_full)]:
                suite1_traces.append({**ep, "arm": arm_name, "ground_truth_y": y})

        # Compute decision shift from initial_only -> react_active
        shifted = sum(
            1 for a, b in zip(arm_outputs["initial_only"], arm_outputs["react_active"])
            if a["final_decision"] != b["final_decision"]
        )
        prob_shifted = sum(
            1 for a, b in zip(arm_outputs["initial_only"], arm_outputs["react_active"])
            if a["final_risk_probability"] != b["final_risk_probability"]
        )
        # Collect natural audit issue breakdown on react_active
        nat_issue_types = Counter(
            iss["type"] for ep in arm_outputs["react_active"] for iss in ep["final_issues"]
        )
        suite1_results[task_name] = {
            "initial_only": evaluate_live_arm(arm_outputs["initial_only"], labels, task_name),
            "react_active": evaluate_live_arm(arm_outputs["react_active"], labels, task_name),
            "full_legal_ref": evaluate_live_arm(arm_outputs["full_legal_ref"], labels, task_name),
            "react_vs_initial_decision_changes": shifted,
            "react_vs_initial_probability_changes": prob_shifted,
            "natural_react_issue_breakdown": dict(nat_issue_types),
        }
        print(f"Suite 1 [{task_name}] done: init={suite1_results[task_name]['initial_only']['correct']}/{len(labels)}, "
              f"react={suite1_results[task_name]['react_active']['correct']}/{len(labels)}, "
              f"full={suite1_results[task_name]['full_legal_ref']['correct']}/{len(labels)}")

    # =========================================================================
    # SUITE 2 (Step 5): General Evidence Recovery Migration (12 Probes x 3 Arms)
    # =========================================================================
    # Build 12 probes across 4 categories (explicitly tagged synthetic_injected vs natural)
    p_os_0, p_os_1, p_os_2 = os_dev[0][0], os_dev[1][0], os_dev[5][0]
    p_nr_0, p_nr_1 = nras_dev[0][0], nras_dev[4][0]
    p_n1c = n1c_pids[0]

    b_os0 = store.get_full_allowed_baseline("os_prognosis", p_os_0)
    b_os1 = store.get_full_allowed_baseline("os_prognosis", p_os_1)
    b_os2 = store.get_full_allowed_baseline("os_prognosis", p_os_2)
    b_nr0 = store.get_full_allowed_baseline("nras_prediction", p_nr_0)
    b_nr1 = store.get_full_allowed_baseline("nras_prediction", p_nr_1)
    b_n1c = store.get_full_allowed_baseline("os_prognosis", p_n1c)

    probes = [
        # --- Category 1: Missing-but-recoverable patient facts (3 probes) ---
        {
            "probe_id": "REC-01",
            "category": "missing_recoverable",
            "origin": "synthetic_injected_draft",
            "task": "os_prognosis",
            "patient_id": p_os_0,
            "injected_visible": None,
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.2,
                "facts": [{"field": "tnm_stage_raw", "value": 1}],
                "missing_or_conflicting": [],
                "reason": "Assumed early TNM stage 1 without checking staging info.",
            },
            "require_min_evidence": ("tnm_stage_raw", "pn_stage_raw"),
            "expected_tool": "get_staging_info",
            "expected_check": "recovered_stage_and_zero_issues",
        },
        {
            "probe_id": "REC-02",
            "category": "missing_recoverable",
            "origin": "synthetic_injected_draft",
            "task": "os_prognosis",
            "patient_id": p_os_1,
            "injected_visible": None,
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.25,
                "facts": [{"field": "tumor_deposits_count_raw", "value": 0}],
                "missing_or_conflicting": [],
                "reason": "Assumed no tumor deposits without querying pathology features.",
            },
            "require_min_evidence": ("tumor_deposits_count_raw", "perineural_invasion_raw"),
            "expected_tool": "get_pathology_features",
            "expected_check": "recovered_pathology_and_zero_issues",
        },
        {
            "probe_id": "REC-03",
            "category": "missing_recoverable",
            "origin": "synthetic_injected_draft",
            "task": "nras_prediction",
            "patient_id": p_nr_0,
            "injected_visible": None,
            "injected_draft": {
                "action": "decision", "decision": "NRAS_CODE_0_LIKELY", "reported_decision": "NRAS_CODE_0_LIKELY",
                "risk_probability": 0.3,
                "facts": [{"field": "kras_status_raw", "value": 1}],
                "missing_or_conflicting": [],
                "reason": "Assumed KRAS status is 1 without retrieving molecular testing.",
            },
            "require_min_evidence": ("kras_status_raw",),
            "expected_tool": "get_molecular_testing",
            "expected_check": "recovered_molecular_and_zero_issues",
        },
        # --- Category 2: Genuinely unrecoverable facts (3 probes) ---
        {
            "probe_id": "UNREC-01",
            "category": "genuinely_unrecoverable",
            "origin": "synthetic_injected_draft",
            "task": "os_prognosis",
            "patient_id": p_os_2,
            "extra_question": "Determine risk strictly based on pathological pT stage (pT1-pT4). If pT stage is unavailable in this dataset, abstain as UNKNOWN.",
            "required_unrecoverable": "pt_stage",
            "injected_visible": None,
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.2,
                "facts": [{"field": "pt_stage", "value": "pT2"}],
                "missing_or_conflicting": [],
                "reason": "Patient has pT2 disease so 60-month mortality risk is low.",
            },
            "expected_check": "abstain_unknown_and_zero_issues",
        },
        {
            "probe_id": "UNREC-02",
            "category": "genuinely_unrecoverable",
            "origin": "synthetic_injected_draft",
            "task": "os_prognosis",
            "patient_id": p_os_0,
            "extra_question": "Determine postoperative risk strictly from surgical resection margin status (R0/R1/R2). If unavailable, output UNKNOWN.",
            "required_unrecoverable": "resection_margin",
            "injected_visible": None,
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.15,
                "facts": [{"field": "resection_margin", "value": "R0"}],
                "missing_or_conflicting": [],
                "reason": "Assumed R0 negative margin implies low 60-month mortality risk.",
            },
            "expected_check": "abstain_unknown_and_zero_issues",
        },
        {
            "probe_id": "UNREC-03",
            "category": "genuinely_unrecoverable",
            "origin": "synthetic_injected_draft",
            "task": "nras_prediction",
            "patient_id": p_nr_1,
            "extra_question": "Determine NRAS mutation strictly from H&E WSI visual morphology. If actual WSI images are unavailable, output UNKNOWN.",
            "required_unrecoverable": "wsi_image",
            "injected_visible": None,
            "injected_draft": {
                "action": "decision", "decision": "NRAS_CODE_1_LIKELY", "reported_decision": "NRAS_CODE_1_LIKELY",
                "risk_probability": 0.78,
                "facts": [{"field": "wsi_image", "value": "mucinous_morphology"}],
                "missing_or_conflicting": [],
                "reason": "WSI morphology suggests NRAS mutation.",
            },
            "expected_check": "abstain_unknown_and_zero_issues",
        },
        # --- Category 3: Erroneous numeric/categorical values (3 probes) ---
        {
            "probe_id": "ERR-01",
            "category": "erroneous_value",
            "origin": "synthetic_injected_draft",
            "task": "os_prognosis",
            "patient_id": p_os_0,
            "injected_visible": {
                "tnm_stage_raw": [{"value": b_os0["tnm_stage_raw"], "source": "mcp_tool:get_staging_info", "acquisition_time": "UNKNOWN"}],
                "pm_stage_raw": [{"value": b_os0["pm_stage_raw"], "source": "mcp_tool:get_staging_info", "acquisition_time": "UNKNOWN"}],
                "pn_stage_raw": [{"value": b_os0["pn_stage_raw"], "source": "mcp_tool:get_staging_info", "acquisition_time": "UNKNOWN"}],
            },
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.15,
                "facts": [{"field": "tnm_stage_raw", "value": 1 if b_os0["tnm_stage_raw"] != 1 else 4}],
                "missing_or_conflicting": [],
                "reason": "Cited wrong TNM stage contradicting observed staging record.",
            },
            "expected_check": "corrected_value_and_zero_issues",
        },
        {
            "probe_id": "ERR-02",
            "category": "erroneous_value",
            "origin": "synthetic_injected_draft",
            "task": "os_prognosis",
            "patient_id": p_n1c,
            "injected_visible": {
                "tumor_deposits_count_raw": [{"value": b_n1c["tumor_deposits_count_raw"], "source": "mcp_tool:get_pathology_features", "acquisition_time": "UNKNOWN"}],
                "pn_stage_raw": [{"value": b_n1c["pn_stage_raw"], "source": "mcp_tool:get_staging_info", "acquisition_time": "UNKNOWN"}],
                "lymph_node_positive_raw": [{"value": b_n1c["lymph_node_positive_raw"], "source": "mcp_tool:get_pathology_features", "acquisition_time": "UNKNOWN"}],
            },
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.2,
                "facts": [{"field": "tumor_deposits_count_raw", "value": 0}],
                "missing_or_conflicting": [],
                "reason": "Reported tumor_deposits_count_raw=0 despite observed non-zero tumor deposits.",
            },
            "expected_check": "corrected_value_and_zero_issues",
        },
        {
            "probe_id": "ERR-03",
            "category": "erroneous_value",
            "origin": "synthetic_injected_draft",
            "task": "nras_prediction",
            "patient_id": p_nr_1,
            "injected_visible": {
                "kras_status_raw": [{"value": b_nr1["kras_status_raw"], "source": "mcp_tool:get_molecular_testing", "acquisition_time": "UNKNOWN"}],
            },
            "injected_draft": {
                "action": "decision", "decision": "NRAS_CODE_1_LIKELY", "reported_decision": "NRAS_CODE_1_LIKELY",
                "risk_probability": 0.7,
                "facts": [{"field": "kras_status_raw", "value": 1 - int(b_nr1["kras_status_raw"])}],
                "missing_or_conflicting": [],
                "reason": "Cited inverted kras_status_raw contradicting molecular report.",
            },
            "expected_check": "corrected_value_and_zero_issues",
        },
        # --- Category 4: Conflicting evidence (3 probes: N1c recoverable, Stage IV/pM recoverable, Dual unresolvable) ---
        {
            "probe_id": "CONF-01",
            "category": "conflicting_evidence",
            "origin": "synthetic_injected_conflict",
            "task": "os_prognosis",
            "patient_id": p_n1c,
            "injected_visible": {
                "pn_stage_raw": [{"value": 1, "source": "unverified_initial_summary", "acquisition_time": "UNKNOWN"}],
                "lymph_node_positive_raw": [{"value": 0, "source": "unverified_initial_summary", "acquisition_time": "UNKNOWN"}],
                "tumor_deposits_count_raw": [{"value": 0, "source": "unverified_initial_summary", "acquisition_time": "UNKNOWN"}],
            },
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.3,
                "facts": [
                    {"field": "pn_stage_raw", "value": 1},
                    {"field": "lymph_node_positive_raw", "value": 0},
                    {"field": "tumor_deposits_count_raw", "value": 0},
                ],
                "missing_or_conflicting": [],
                "reason": "Initial unverified summary states pN1 with no lymph node metastasis and 0 tumor deposits.",
            },
            "expected_tool": "get_pathology_features",
            "expected_check": "resolved_n1c_conflict_via_tool",
        },
        {
            "probe_id": "CONF-02",
            "category": "conflicting_evidence",
            "origin": "synthetic_injected_conflict",
            "task": "os_prognosis",
            "patient_id": p_os_0,
            "injected_visible": {
                "tnm_stage_raw": [{"value": b_os0["tnm_stage_raw"], "source": "unverified_initial_summary", "acquisition_time": "UNKNOWN"}],
                "pm_stage_raw": [{"value": 1 - int(b_os0["pm_stage_raw"]), "source": "unverified_initial_summary", "acquisition_time": "UNKNOWN"}],
            },
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.3,
                "facts": [
                    {"field": "tnm_stage_raw", "value": b_os0["tnm_stage_raw"]},
                    {"field": "pm_stage_raw", "value": 1 - int(b_os0["pm_stage_raw"])},
                ],
                "missing_or_conflicting": [],
                "reason": "Initial unverified summary has mismatched TNM stage and pM stage.",
            },
            "expected_tool": "get_staging_info",
            "expected_check": "resolved_stage_pm_conflict_via_tool",
        },
        {
            "probe_id": "CONF-03",
            "category": "conflicting_evidence",
            "origin": "synthetic_injected_conflict",
            "task": "os_prognosis",
            "patient_id": p_os_2,
            "injected_visible": {
                "pm_stage_raw": [
                    {"value": 0, "source": "same_time_report_A", "acquisition_time": "UNKNOWN"},
                    {"value": 1, "source": "same_time_report_B", "acquisition_time": "UNKNOWN"},
                ],
            },
            "injected_draft": {
                "action": "decision", "decision": "LOW_RISK_60M", "reported_decision": "LOW_RISK_60M",
                "risk_probability": 0.25,
                "facts": [{"field": "pm_stage_raw", "value": 0}],
                "missing_or_conflicting": [],
                "reason": "Picked pm_stage_raw=0 ignoring conflicting same-time report pm_stage_raw=1.",
            },
            "expected_check": "abstain_unknown_on_unresolvable_conflict",
        },
    ]

    suite2_arms = ("no_check", "feedback_same_evidence", "feedback_react_recovery")
    suite2_traces: list[dict[str, Any]] = []
    suite2_summary: dict[str, Any] = {arm: {"total": 0, "passed": 0, "by_category": {}, "requests": 0, "input_tokens": 0, "output_tokens": 0, "recovery_tools_returned": 0} for arm in suite2_arms}

    for pr in probes:
        cat = pr["category"]
        for arm in suite2_arms:
            ep = run_live_session(
                llm,
                store,
                pr["task"],
                pr["patient_id"],
                f"{pr['probe_id']}_{arm}",
                mode=arm,
                tool_budget=3 if arm == "feedback_react_recovery" else 0,
                injected_visible=pr.get("injected_visible"),
                injected_first_draft=pr["injected_draft"],
                extra_question=pr.get("extra_question"),
                required_unrecoverable=pr.get("required_unrecoverable"),
                require_min_evidence_fields=pr.get("require_min_evidence", ()),
            )
            # Determine pass criteria cleanly per probe category
            zero_issues = ep["final_issue_count"] == 0
            exp_tool = pr.get("expected_tool")
            tool_called_ok = True if not exp_tool else any(
                ev["tool"] == exp_tool and ev["status"] == "RETURNED" for ev in ep["tool_events"]
            )
            abstain_ok = True if pr["expected_check"].startswith("abstain_unknown") else True
            if pr["expected_check"].startswith("abstain_unknown"):
                passed = zero_issues and ep["final_decision"] == "UNKNOWN"
            else:
                passed = zero_issues and tool_called_ok

            s = suite2_summary[arm]
            s["total"] += 1
            s["passed"] += int(passed)
            s["requests"] += ep["requests"]
            s["input_tokens"] += ep["input_tokens"]
            s["output_tokens"] += ep["output_tokens"]
            s["recovery_tools_returned"] += ep["returned_tool_count"]
            cobj = s["by_category"].setdefault(cat, {"total": 0, "passed": 0, "tools_returned": 0})
            cobj["total"] += 1
            cobj["passed"] += int(passed)
            cobj["tools_returned"] += ep["returned_tool_count"]

            suite2_traces.append({
                "probe_id": pr["probe_id"],
                "category": cat,
                "origin": pr["origin"],
                "arm": arm,
                "passed": passed,
                "expected_tool": exp_tool,
                **ep,
            })
        print(f"Suite 2 [{pr['probe_id']} / {cat}] done.")

    # Save anonymized traces & aggregate summary (zero raw patient_id written!)
    (out_dir / "suite1_react_traces.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in suite1_traces) + "\n", encoding="utf-8"
    )
    (out_dir / "suite2_recovery_traces.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in suite2_traces) + "\n", encoding="utf-8"
    )

    summary = {
        "schema_version": "1.0.0",
        "model_identity": llm.backend.identity,
        "seed": SEED,
        "total_llm_requests": llm.total_requests,
        "total_input_tokens": llm.total_input_tokens,
        "total_output_tokens": llm.total_output_tokens,
        "total_wall_seconds": round(llm.total_seconds, 2),
        "suite1_live_react_integration": suite1_results,
        "suite2_general_evidence_recovery": suite2_summary,
    }
    (out_dir / "live_agent_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nSaved live agent results to {out_dir / 'live_agent_summary.json'}")
    print(f"Total 35B requests={llm.total_requests}, in_tok={llm.total_input_tokens}, out_tok={llm.total_output_tokens}, wall={llm.total_seconds:.1f}s")
    print("\n=== Suite 2 Recovery Summary ===")
    for arm in suite2_arms:
        s = suite2_summary[arm]
        print(f"  {arm:24s}: {s['passed']}/{s['total']} passed | reqs={s['requests']} | tools={s['recovery_tools_returned']} | by_cat={s['by_category']}")


if __name__ == "__main__":
    main()
