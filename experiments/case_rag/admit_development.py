"""Bind a CASE-RAG development cohort to reviewed cases and guide actions."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", nargs=2, type=Path, action="append", required=True, metavar=("AUDIT_SET", "CASES"))
    parser.add_argument("--case-audit", type=Path, required=True)
    parser.add_argument("--guide-audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    case_audit = args.case_audit.resolve()
    guide_audit = args.guide_audit.resolve()
    inputs = {}
    rows = {}
    lookup_by_set = {}
    for cohort, directory in args.source:
        directory = directory.resolve()
        for name in ("runtime.json", "broker.json", "references.json"):
            path = directory / name
            inputs[str(path)] = pin(path)
        rows[str(cohort)] = {row["case"]: row for row in read(directory / "runtime.json")}
        lookup_by_set[str(cohort)] = read(directory / "broker.json")
    receipt_path = case_audit / "handoff.json"
    receipt = read(receipt_path)
    if receipt["status"] != "ENGINEERING_ACCEPTANCE_COMPLETE_WITH_RECORDED_DEFECTS":
        raise ValueError("Case audit has no applicable engineering disposition")
    audited_names = ("case_dispositions.json", "issues.json", "additional_proxy_review.json")
    if any(receipt["reports"].get(name) != pin(case_audit / name) for name in audited_names):
        raise ValueError("Case audit evidence changed")
    inventory_path = case_audit / "inventory.json"
    if receipt["reports"].get(inventory_path.name) != pin(inventory_path):
        raise ValueError("Case audit inventory changed")
    inventory = read(inventory_path)
    for cohort, directory in args.source:
        witnesses = inventory[str(cohort)]["pins"]
        for name in ("runtime.json", "broker.json"):
            if pin(directory.resolve() / name) != witnesses[name]:
                raise ValueError("Case audit and run source differ")
    problems = {(r["set"], r["case"]) for n in audited_names[1:] for r in read(case_audit / n)}
    build_receipt_path = guide_audit / "build_receipt.json"
    build = read(build_receipt_path)
    rules_path = guide_audit / "rules32.json"
    rules = {r["id"]: r for r in read(rules_path)}
    kb = {name: pin(guide_audit / "candidate" / name) for name in ("catalog.json", "sources.json")}
    if (build["candidate"]["catalog_sha256"] != kb["catalog.json"] or
            build["candidate"]["source_bundle_sha256"] != kb["sources.json"]):
        raise ValueError("Guide candidate differs from the audited build")
    accepted = {}
    omitted = {}
    for entry in read(case_audit / audited_names[0]):
        cohort, cid = entry["set"], entry["case"]
        if cohort not in rows or entry["task"] != "patient":
            continue
        chart = rows[cohort][cid]
        if chart["split"] != "engineering_development":
            raise ValueError("Frozen subject in a development cohort")
        rule = rules[entry["target"]]
        decision = entry["reviewed"]
        # Negative/equivocal MRI omission predicates were verified individually.
        # Cases relying on the unresolved alternate action remain out of scope.
        approved_scope = rule["classification"] == "COMPLETE" or (
            rule["candidate"] == "ACTION_ONLY" and entry["target"] in ("v2-00271", "v2-00272") and
            decision in ("UNKNOWN", "DEFER_AND_MONITOR")
        )
        if not entry["same"] or entry["engineering_disposition"] != "agree":
            omitted[cid] = "reference discrepancy or insufficient witness"
        elif (cohort, cid) in problems:
            omitted[cid] = "potential hidden-fact cue flagged by independent review"
        elif not approved_scope:
            omitted[cid] = "decision may require an action not accepted in guide audit"
        else:
            necessary = entry["needed_tool_path"]
            if not set(necessary) <= lookup_by_set[cohort][cid].keys():
                raise ValueError("Reviewed required field outside the case's tool scope")
            accepted[cid] = {"decision": decision, "required_tool_fields": necessary}
    result = {
        "scope": "accepted synthetic development situations and independently verified guide actions",
        "inputs_sha256": inputs, "kb_sha256": kb, "accepted_cases": accepted, "excluded_cases": omitted,
        "quality_evidence_sha256": {str(path): pin(path) for path in (receipt_path, build_receipt_path, rules_path)},
    }
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
