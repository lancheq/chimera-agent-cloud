"""Attribute existing hard-gate losses and replay the corrected diagnostic classification."""
import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "experiments/full_integrate"), str(ROOT)]
from continue_t1 import OLD, UPSTREAM, Journal, load_fields, load_library, atomic, read, require
from checks import expected_decision
from policy import condition_state
from reasoning_policy import GroundedReasoningReact, grounded_audit

BASE = ROOT / "output/research_continuation_20261206"
PAIR = ROOT / "output/full_integrate_20261206/natural_pair"

def inspect(out):
    load_fields(UPSTREAM)
    folder = OLD / "kb_v2"
    kb = load_library(folder / "sources.json", folder / "catalog.json")
    index = {r["case"]: Path(r["source"]) for r in read(PAIR / "manifest.json")["cohorts"]}
    rows, labels = {}, {}
    for d in (OLD / "cases", ROOT / "output/continuous_research_20261206/case_build"):
        rows.update((r["case"], r) for r in read(d / "runtime.json"))
        labels.update(read(d / "references.json"))
    paired = [r for r in read(BASE / "components/evaluation.json")["cases"]
              if r["category"] == "reasoning" and r["arm"] == "feedback"]
    results = []
    preserved = 0
    for q in paired:
        cid = q["case"]
        original = read(index[cid] / cid / "baseline/result.json")
        row = rows[cid]
        edition = row["corpus"]
        entries = kb.groups[edition["source"], edition["version"]]
        returned = {rid for event in original["tool_events"] for rid in event.get("returned_units", [])}
        visible = original["visible_reports"]
        retrieved = {rid: entry for (rid, _), entry in entries.items() if rid in returned}
        allowed = set(row["allowed_fields"]) - set(original["unavailable"]) - visible.keys() if original["remaining"]["fact"] else set()
        source_left = bool(original["remaining"]["source"])
        corrected, _ = grounded_audit(row, original["first_draft"], visible, retrieved, allowed, source_left, ("reasoning",))
        prior = [a for a in q["issues"] if a["necessary_correction"].get("support_from_retrieved_evidence") not in (None, "UNKNOWN")
                 ] if q["issues"] and all(isinstance(a["necessary_correction"], dict) for a in q["issues"]) else []
        require(all(a in corrected for a in prior), "A genuine determinate discrepancy was removed")
        preserved += len(prior)
        if not (q["first"] == q["reference"] and q["reference"] != "UNKNOWN" and q["decision"] == "UNKNOWN"):
            continue
        target = labels[cid]["target_unit"]
        entry = next(e for (rid, _), e in entries.items() if rid == target)
        support, table = condition_state(entry["parsed"]["expression"], visible, entry["unit"]["binding"],
                                         allowed, original["remaining"]["fact"])
        aligned = expected_decision(row, target, support, table, visible)
        final, _ = grounded_audit(row, q["last_draft"], visible, retrieved, allowed, source_left, ("reasoning",))
        results.append({"case": cid, "target_returned": target in returned,
                        "first_unit_matches": original["first_draft"]["unit"] == target,
                        "last_unit_matches": q["last_draft"]["unit"] == target,
                        "target_and_same_evidence_support_reference": aligned == q["reference"],
                        "decisive_unknown_fields": [i["fact_key"] for i in table if i["decision_relevant"]],
                        "label_after_feedback": q["last_draft"]["decision"],
                        "same_label_after_feedback": q["last_draft"]["decision"] == q["first"],
                        "model_abstained": q["last_draft"]["decision"] == "UNKNOWN",
                        "gate_abstained": q["gated"], "extra_tool_calls": q["new_calls"],
                        "source_budget_remaining": original["remaining"]["source"],
                        "diagnostic_routes": [{"type": i["type"], "route": i["recovery"], "field": i["patient_field"]} for i in final],
                        "misclassified_as_reasoning_after_fix": any(i["type"] == "reasoning" for i in final)})
    require(len(results) == 12 and all(r["diagnostic_routes"] for r in results), "Loss replay changed")
    require(not any(r["misclassified_as_reasoning_after_fix"] for r in results), "Unresolved evidence still called reasoning mismatch")
    flags = ("target_returned", "first_unit_matches", "last_unit_matches", "target_and_same_evidence_support_reference",
             "same_label_after_feedback", "model_abstained", "gate_abstained")
    summary = {k: sum(r[k] for r in results) for k in flags}
    first_case = results[0]["case"]
    original = read(index[first_case] / first_case / "baseline/result.json")
    draft = read(BASE / "source_repair" / first_case / "result.json")["last_draft"]
    unit = draft["unit"]
    local = kb.groups["EAU", "2025"]
    target = next(e for (rid, _), e in local.items() if rid == unit)
    checker = GroundedReasoningReact(rows[first_case], lambda _: None, kb, "intercept",
                                    Journal(out.with_name("reasoning_direction_readback.jsonl")),
                                    settings={"checks": ("reasoning",)})
    checker.visible = original["visible_reports"]
    checker.retrieved = {unit: target}
    contrary = {**draft, "decision": "CONSIDER_BIOPSY", "reported_decision": "CONSIDER_BIOPSY"}
    require(not checker.check(draft) and any(
        s["type"] == "reasoning" and s["necessary_correction"]["support_from_retrieved_evidence"] == draft["decision"]
        for s in checker.check(contrary)), "A known direction error was lost during routing")
    summary.update(new_model_requests=0, determinate_reasoning_signals_preserved=preserved,
                   direction_control_passed=True,
                   unresolved_fields=dict(Counter(f for r in results for f in r["decisive_unknown_fields"])),
                   primary_routes=dict(Counter(r["diagnostic_routes"][0]["type"] for r in results)))
    atomic(out, {"summary": summary, "cases": results})
    print(summary)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    inspect(p.parse_args().out)
