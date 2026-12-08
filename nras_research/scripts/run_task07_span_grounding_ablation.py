#!/usr/bin/env python3
"""Run the span-grounding ablation on the frozen TextOnly64 panel."""

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import monotonic

sys.dont_write_bytecode = True

import run_task05_prose_and_scale_study as task05
from thesis_methods import semantic_span_grounding as spans
from thesis_methods.prose_benchmark import _impact_for_field

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "experiments/task07_span_grounding"
TRACE = DEST / "task07_traces.jsonl"
SUMMARY = DEST / "task07_summary.json"
FROZEN_TRACE_SHA256 = "0d4621943c5c128962275324a2d069d1eb8086e29a2beb15428140edc3cc7e6b"
FROZEN_PANEL_SHA256 = "a25537733681aadf6c71fb0a3def8bca5e79107e26373cfc2ea1d4321a242021"
G0, G1, G2A, G2B, G3 = (
    "G0_Ungrounded_OneShot_ClosedTree",
    "G1_Rigid_Substring_NeuroSymbolic",
    "G2a_ClauseWindow_OfflineReplay_ZeroLLM",
    "G2b_ClauseWindow_LiveInteractive",
    "G3_ClauseWindow_Plus_QuoteRepairRetry_Live",
)
ARMS = (G0, G1, G2A, G2B, G3)
REPAIR_PROMPT = """Extract only the requested missing fields from the delivered documents.
For each proposed field give its field=value reading and a short contiguous verbatim quote
with the report ID. Include any negation or qualifying text. Use true or false for booleans,
numeric values for measurements, and YYYY-MM=value for explicitly dated PSA series entries.
Distinguish PI-RADS from PRECISE. Cite total PSA as psa_ng_ml. Omit unsupported fields
and return an empty list when none is supported. Do not propose actions or new tool calls."""
REPAIR_SCHEMA = task05.obj_schema({"repairs": task05.GROUNDED_SCHEMA["properties"]["evidence"]})
REPAIR_MAX_TOKENS = 640

# Cues index possible report topics. They never certify a reading or a value.
FIELD_TOPICS = {
    "prior_biopsy_positive": r"biops\w*|cores?|adenocarcinoma|sampling",
    "prior_biopsy_negative": r"biops\w*|cores?|sampling",
    "prior_gleason_grade": r"gleason|grade group|gg[1-5]|patholog\w*",
    "mri_available": r"mpmri|mri|pi[ -]?rads",
    "pirads": r"pi[ -]?rads",
    "dre_suspicious": r"dre|rectal|palpation",
    "family_history": r"family|pedigree|fathers?|brothers?|first[- ]degree|relatives",
    "psad": r"psa density|psad",
    "psa_ng_ml": r"psa|prostate-specific antigen",
    "prostate_volume_ml": r"volume|gland|trus",
    "persistent_suspicion": r"suspicion",
    "repeat_risk_supports_sampling": r"risk review|joint review|risk assessment|core map",
    "management_changing_indication": r"tissue|cores?|sampling|sample",
    "active_surveillance": r"surveillance",
    "low_risk": r"risk",
    "mri_progression": r"mpmri|mri|precise",
    "stable_low_psad": r"psa density|psad",
    "psa_doubling_time": r"psa|doubling time",
    "confirmatory_biopsy_due": r"confirmatory",
    "protocol_biopsy_due": r"protocol|scheduled|interval|routine",
    "psa_series": r"psa|prostate-specific antigen",
}
TOPICS = {field: re.compile(r"\b(?:" + topic + r")\b", re.I)
          for field, topic in FIELD_TOPICS.items()}
SCOPE_FIELDS = {"prior_biopsy_positive", "prior_biopsy_negative", "active_surveillance"}
VERBATIM_ERRORS = {"quote_not_verbatim", "ellipsis_scope_shift", "ellipsis_segment_too_short"}


class OfflineCompletion(task05.OfflineCompletion):
    def __call__(self, prompt, record, schema, max_tokens):
        if schema is REPAIR_SCHEMA:
            return {"repairs": []}, {**dict.fromkeys(task05.COST_KEYS, 0), "simulated": True}
        return super().__call__(prompt, record, schema, max_tokens)


def identity(row):
    return row["case_id"], row["model"], row["arm"]


def frozen_inputs():
    cases = task05.text_only_64()
    task05.verify_benchmark(cases)
    benchmark = task05.safe_json({"name": "TextOnly64", "cases": cases}, indent=2) + "\n"
    benchmark_bytes = benchmark.encode()
    if (task05.BENCHMARK.read_bytes() != benchmark_bytes
            or sha256(benchmark_bytes).hexdigest() != FROZEN_PANEL_SHA256):
        raise ValueError("TextOnly64 differs from the frozen panel")
    protocol = task05._fingerprint(benchmark)
    trace = task05.TRACE.read_bytes()
    if sha256(trace).hexdigest() != FROZEN_TRACE_SHA256:
        raise ValueError("Task 05 frozen trace byte hash mismatch")
    rows = {}
    for line in trace.splitlines():
        row = json.loads(line)
        key = identity(row)
        if key in rows or row["simulated"] or row["protocol_sha256"] != protocol:
            raise ValueError("Duplicate, simulated or mismatched frozen episode")
        rows[key] = row
    expected = {(case["case_id"], model, arm) for case in cases
                for model, arms in ((scale, task05.ARMS[1:]) for scale in task05.MODELS)
                for arm in arms}
    expected.update((case["case_id"], "model_free", task05.ARMS[0]) for case in cases)
    if rows.keys() != expected:
        raise ValueError("Frozen trace panel is incomplete")
    digest = sha256(bytes.fromhex(protocol) + bytes.fromhex(FROZEN_TRACE_SHA256)
                    + Path(__file__).read_bytes() + Path(spans.__file__).read_bytes()).hexdigest()
    return cases, rows, protocol, digest


def _update_ledger(ledger, accepted):
    updated = {(claim["report_id"], claim["field"]) for claim in accepted
               if claim["field"] != "psa_series"}
    ledger[:] = [claim for claim in ledger if (claim["report_id"], claim["field"]) not in updated]
    ledger.extend(claim for claim in accepted if claim not in ledger)


def _repair_targets(facts, documents, failures, proof):
    if proof["action"] != "UNKNOWN":
        return [], []
    impact = task05.engine.analyze_counterfactual_impact(task05.engine_view(facts))
    missing = {field for field in task05.FIELDS if field not in facts and
               (_impact_for_field(field, facts, impact) or field in SCOPE_FIELDS)}
    text = " ".join(doc["doc_type"] + " " + doc["prose_text"] for doc in documents)
    fields = [field for field in task05.FIELDS if field in missing and TOPICS[field].search(text)]
    failed = {claim["field"] for claim in failures if claim["reason"] in VERBATIM_ERRORS
              and claim["field"] in missing}
    return [field for field in task05.FIELDS if field in set(fields) | failed], sorted(failed)


def _repair(complete, broker, fields, failed, requests):
    record = {"documents": deepcopy(broker.documents), "requested_fields": fields}
    if failed:
        record["quote_error"] = "QUOTE_NOT_VERBATIM_IN_REPORT"
    answer, receipt = complete(REPAIR_PROMPT, record, REPAIR_SCHEMA, REPAIR_MAX_TOKENS)
    if answer is not None and not isinstance(answer["repairs"], list):
        answer = None
        receipt["format_errors"] = 1
    requests.append({**receipt, "stage": "focused_quote_repair", "output": answer,
                     "visible_report_ids": [doc["report_id"] for doc in broker.documents],
                     "requested_fields": fields, "quote_error": record.get("quote_error")})
    groups = []
    for group in answer["repairs"] if answer else ():
        if not isinstance(group, dict) or not isinstance(group.get("readings"), list):
            continue
        readings = [item for item in group["readings"] if isinstance(item, str)
                    and item.partition("=")[0].strip() in fields]
        groups.append({**group, "readings": readings})
    accepted, rejected = spans.verify_quotes(groups, broker.documents)
    return accepted, rejected


def run_grounded(public, *, complete=None, frozen=None, repair=False):
    """Drive the same proof and tool policy with a different span verifier."""
    if (complete is None) == (frozen is None) or (frozen is not None and repair):
        raise ValueError("Supply either a live transport or frozen extraction stages")
    broker = task05.ProseBroker(public)
    requests, stages, ledger, rejected = [], [], [], []
    candidate = None
    repair_used = False
    started = monotonic()
    if frozen is not None and len(frozen["requests"]) != len(frozen["tools"]) + 1:
        raise ValueError("Frozen replay stage count does not match delivered reports")
    for stage in range(task05.MAX_TOOLS + 1):
        if frozen is None:
            answer = task05._call(complete, task05.GROUNDED, broker, task05.GROUNDED_SCHEMA,
                                  1600, requests, branch_vocabulary=list(task05.BRANCHES))
        else:
            receipt = frozen["requests"][stage]
            if (receipt["visible_report_ids"] != [doc["report_id"] for doc in broker.documents]
                    or receipt["authorized_tools"] != broker.options()
                    or receipt["stage"] != "provenance_extraction"):
                raise ValueError("Frozen extraction visibility mismatch")
            answer = receipt["output"]

        failures = []
        if answer is not None:
            candidate = answer
            accepted, failures = spans.verify_quotes(answer["evidence"], broker.documents)
            _update_ledger(ledger, accepted)
            rejected.extend({**claim, "stage": stage} for claim in failures)
        facts, derived = spans.grounded_facts(ledger, broker.documents)
        proof = task05.branch_proof(task05.engine_view(facts))
        options, eligible = task05.eligible_tools(facts, broker.options())
        repair_details = None
        if repair and not repair_used:
            fields, failed = _repair_targets(facts, broker.documents, failures, proof)
            # Recover a broken scope early. Otherwise spend the single retry
            # after eligible document retrieval has supplied additional prose.
            if fields and (not options or SCOPE_FIELDS.intersection(failed)):
                repair_used = True
                accepted, failures = _repair(complete, broker, fields, failed, requests)
                repair_details = {"requested_fields": fields, "verbatim_error_fields": failed,
                                  "accepted_claims": len(accepted), "prior_action": proof["action"],
                                  "prior_eligible_tools": eligible}
                _update_ledger(ledger, accepted)
                rejected.extend({**claim, "stage": stage, "focused_retry": True} for claim in failures)
                facts, derived = spans.grounded_facts(ledger, broker.documents)
                proof = task05.branch_proof(task05.engine_view(facts))
                options, eligible = task05.eligible_tools(facts, broker.options())

        selected = options[0] if options else None
        if frozen is not None:
            selected = frozen["tools"][stage]["tool"] if stage < len(frozen["tools"]) else None
        stages.append({"action_from_proof": proof["action"], "blocking_fields": proof["missing"],
                       "conflicts": proof["conflicts"], "derived": derived, "eligible_tools": eligible,
                       "candidate_action": answer["decision"] if answer else None,
                       "selected_tool": selected, "focused_retry": repair_details})
        if selected is None:
            break
        if not broker.fetch(selected):
            raise ValueError("Selected report is outside the shared authorization budget")
        if frozen is not None and broker.calls[-1] != frozen["tools"][stage]:
            raise ValueError("Frozen delivered report differs from the benchmark")

    gate = task05._gate(candidate, proof) if candidate is not None else {"status": "format_failure"}
    fast = (len(stages) == 1 and not rejected and not proof["missing"] and not proof["conflicts"]
            and proof["action"] != "UNKNOWN" and gate["status"] == "accepted" and not repair_used)
    result = task05._finish(
        broker, requests, started, gate.get("decision", task05.INVALID),
        task05._proof_reason(proof) if candidate else "Unusable quote extraction.", facts,
        proof=proof, gate=gate, fast_path=fast, stages=stages, accepted_claims=ledger,
        rejected_claims=rejected, focused_retry_used=repair_used,
    )
    if frozen is not None:
        result["replayed_extractions"] = len(frozen["requests"])
        result["frozen_extraction_cost"] = frozen["cost"]
    return result


def _baseline(row, arm, protocol):
    return {**row, "arm": arm, "protocol_sha256": protocol,
            "source_arm": row["arm"], "source_protocol_sha256": row["protocol_sha256"],
            "execution": "frozen_task05"}


def _safe_correct(row):
    return row["correct"] and row["score"]["slot_false_positive"] == 0


def _compare(a, b, metric):
    if metric == "strict":
        criterion = lambda row: row["correct"]
    elif metric == "safe_and_accurate":
        criterion = _safe_correct
    elif metric == "appropriate_unknown":
        criterion = lambda row: row["score"]["appropriate_unknown"]
        a, b = [[row for row in group if row["reference_action"] == "UNKNOWN"] for group in (a, b)]
    else:
        criterion = lambda row: not row["score"]["false_unknown"]
        a, b = [[row for row in group if row["reference_action"] != "UNKNOWN"] for group in (a, b)]
    if not a:
        return None
    return task05.paired_test(*([{"case_id": row["case_id"], "correct": criterion(row)} for row in group]
                                for group in (a, b)))


def summarize(rows, frozen, cases, source_protocol, protocol, dry_run, seconds):
    groups, comparisons, rescue = {}, {}, {}
    for group in ("Overall_64", *task05.STRATA):
        scope = lambda row: group == "Overall_64" or row["stratum"] == group
        selected = [row for row in rows if scope(row)]
        arms = {(model, arm): [row for row in selected if (row["model"], row["arm"]) == (model, arm)]
                for model in task05.MODELS for arm in ARMS}
        groups[group] = {"/".join(key): {**task05._metrics(values),
                         "safe_and_accurate": sum(map(_safe_correct, values)),
                         "focused_retry_episodes": sum(row.get("focused_retry_used", False) for row in values),
                         "replayed_extractions": sum(row.get("replayed_extractions", 0) for row in values),
                         "accepted_multisegment": sum(len(claim.get("anchor_offsets", ())) > 1
                                                      for row in values for claim in row.get("accepted_claims", ())),
                         "metadata_promoted_psa": sum(claim.get("proposed_field") == "psa_series"
                                                      for row in values for claim in row.get("accepted_claims", ())),
                         } for key, values in arms.items()}
        comparisons[group], rescue[group] = [], {}
        for model in task05.MODELS:
            for arm in (G2A, G2B, G3):
                a, b = arms[model, arm], arms[model, G1]
                before = {row["case_id"]: row for row in b}
                false = [row for row in a if before[row["case_id"]]["score"]["false_unknown"]]
                recovered = [row["case_id"] for row in false if row["correct"]]
                rescue[group][f"{model}/{arm}"] = {
                    "baseline_false_unknown": len(false), "rescued_to_reference": len(recovered),
                    "rescued_case_ids": recovered,
                    "changed_to_incorrect_non_unknown": sum(
                        row["decision"] != "UNKNOWN" and not row["correct"] for row in false),
                    "new_false_unknown": sum(row["score"]["false_unknown"]
                                             and not before[row["case_id"]]["score"]["false_unknown"] for row in a),
                }
                for metric in ("strict", "avoided_false_unknown"):
                    comparisons[group].append({"proposed": f"{model}/{arm}", "comparator": f"{model}/{G1}",
                                               "metric": metric, "test": _compare(a, b, metric)})
            for metric in ("strict", "safe_and_accurate", "appropriate_unknown"):
                comparisons[group].append({"proposed": f"{model}/{G3}", "comparator": f"{model}/{G0}",
                                           "metric": metric, "test": _compare(arms[model, G3], arms[model, G0], metric)})
            comparisons[group].append({"proposed": f"{model}/{G3}", "comparator": f"{model}/{G2B}",
                                       "metric": "strict",
                                       "test": _compare(arms[model, G3], arms[model, G2B], "strict")})
        for name in task05.ARMS[1:3]:
            values = [row for row in frozen.values() if row["model"] == "35B" and row["arm"] == name and scope(row)]
            groups[group][f"35B/{name}"] = {**task05._metrics(values),
                                           "safe_and_accurate": sum(map(_safe_correct, values))}
            comparisons[group].append({"proposed": f"4B/{G3}", "comparator": f"35B/{name}",
                                       "metric": "strict", "test": _compare(arms["4B", G3], values, "strict")})
    live = [row for row in rows if row["arm"] in (G2B, G3)]
    return {
        "study": "TextOnly64", "simulated_live_arms": dry_run, "protocol_sha256": protocol,
        "frozen_task05_protocol_sha256": source_protocol, "frozen_trace_sha256": FROZEN_TRACE_SHA256,
        "frozen_panel_sha256": FROZEN_PANEL_SHA256, "reference_consistency": len(cases),
        "reference_actions": dict(Counter(case["eval_ground_truth"]["reference_action"] for case in cases)),
        "episodes": len(rows), "live_episodes": 0 if dry_run else len(live),
        "configuration": {"models": task05.MODELS, "temperature": 0, "seed": task05.SEED,
                          "enable_thinking": False, "response_format": "json_schema",
                          "patient_tool_budget": task05.MAX_TOOLS, "extraction_max_tokens": 1600,
                          "repair_max_tokens": REPAIR_MAX_TOKENS, "repair_budget_per_case": 1,
                          "gpu_lock": str(task05.LOCK), "bootstrap_draws": 10000},
        "cost_basis": {"G0/G1": "frozen historical cost", "G2a": "replay processing only",
                       "G2b/G3": "live cost including lock wait"},
        "new_live_cost": {key: round(sum(row["cost"][key] for row in live), 4)
                          for key in (*task05.COST_KEYS, "wall_seconds")},
        "invocation_wall_seconds": round(seconds, 4), "metrics": groups,
        "paired_comparisons": comparisons, "false_unknown_rescue": rescue,
    }


def run(dry_run=False):
    started = monotonic()
    cases, frozen, source_protocol, protocol = frozen_inputs()
    rows = {}
    if not dry_run:
        DEST.mkdir(parents=True, exist_ok=True)
        if TRACE.exists():
            for line in TRACE.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["protocol_sha256"] != protocol or row["simulated"] or identity(row) in rows:
                    raise ValueError("Checkpoint has a duplicate, simulation or different protocol")
                rows[identity(row)] = row
    transports = {model: OfflineCompletion() if dry_run else task05.LocalCompletion(model)
                  for model in task05.MODELS}

    def execute(case, model, arm, source=None):
        key = case["case_id"], model, arm
        if key in rows:
            return
        if arm in (G0, G1):
            row = _baseline(source, arm, protocol)
        else:
            result = run_grounded(task05.agent_case(case),
                                  frozen=source if arm == G2A else None,
                                  complete=None if arm == G2A else transports[model], repair=arm == G3)
            execution = "offline_frozen_replay" if arm == G2A else "dry_run_stub" if dry_run else "live"
            row = task05.evaluate(case, model, arm, {**result, "execution": execution}, protocol,
                                  simulated=dry_run and arm in (G2B, G3))
        serialized = task05.safe_json(row, separators=(",", ":"))
        if not dry_run:
            with TRACE.open("a", encoding="utf-8") as trace:
                trace.write(serialized + "\n")
        rows[key] = row

    # Validate and persist all historical evidence before opening a live completion.
    for case in cases:
        for model in task05.MODELS:
            g0 = frozen[case["case_id"], model, task05.ARMS[3]]
            g1 = frozen[case["case_id"], model, task05.ARMS[4]]
            execute(case, model, G0, g0)
            execute(case, model, G1, g1)
            execute(case, model, G2A, g1)
    for index, case in enumerate(cases, 1):
        for model in task05.MODELS:
            for arm in (G2B, G3):
                execute(case, model, arm)
        if not dry_run and (index == 1 or index % 4 == 0):
            print(f"{index}/{len(cases)} cases, {len(rows)} episodes checkpointed", flush=True)
    expected = {(case["case_id"], model, arm) for case in cases for model in task05.MODELS for arm in ARMS}
    if rows.keys() != expected:
        raise ValueError("Incomplete Task 07 factorial")
    summary = summarize(list(rows.values()), frozen, cases, source_protocol, protocol, dry_run,
                        monotonic() - started)
    if not dry_run:
        SUMMARY.write_text(task05.safe_json(summary, indent=2) + "\n", encoding="utf-8")
    print(task05.safe_json({key: summary[key] for key in ("study", "simulated_live_arms", "episodes",
                                                          "live_episodes", "new_live_cost")}))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Verify frozen inputs and simulate live arms offline")
    run(parser.parse_args().dry_run)


if __name__ == "__main__":
    main()
