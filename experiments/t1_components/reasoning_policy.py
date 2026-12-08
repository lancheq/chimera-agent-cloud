"""Keep source-scope or missing-evidence findings out of the reasoning error category."""
from dataclasses import asdict

from agent import React, draft_artifact
from checks import audit, issue
from common import UNKNOWN, digest


def grounded_audit(row, draft, visible, retrieved, allowed, source_available, switches):
    if "reasoning" not in switches:
        return audit(row, draft, visible, retrieved, allowed, source_available, switches)
    checks = set(switches) | {"applicability", "omission", "conflict"}
    raw, table = audit(row, draft, visible, retrieved, allowed, source_available, checks)
    selected = [entry for entry in raw if entry["type"] in switches]
    for signal in raw:
        correction = signal["necessary_correction"]
        if (signal["type"] != "reasoning" or not isinstance(correction, dict) or
                correction.get("support_from_retrieved_evidence") != UNKNOWN):
            continue
        cause = next((entry for entry in raw if entry["type"] == "applicability" and
                      entry["location"] in {"/unit", "/decision"} and entry["recovery"] in {"source", "revise"}), None)
        if cause is None:
            cause = next((entry for entry in raw if entry["location"] == "/decision" and
                          entry["type"] in {"conflict", "omission"}), None)
        if cause is None:
            # The cited unit may leave the action unresolved even with a true
            # branch predicate. That is an evidence limitation, not a contrary verdict.
            basis = signal["original_evidence"]
            missing = next((item for item in basis["condition_table"] if item["decision_relevant"]), None)
            cause = issue("omission" if missing else "applicability", "/decision", basis, signal["current_content"],
                          "The delivered evidence does not determine an action. Resolve the binding or missing evidence.",
                          field=missing["fact_key"] if missing else None)
        selected.remove(signal)
        if cause not in selected:
            selected.append(cause)
    return selected, table


class GroundedReasoningReact(React):
    """Optional existing ReAct profile with cause-specific routing on unresolved evidence."""

    def check(self, draft):
        issues, table = grounded_audit(self.row, draft, self.visible, self.retrieved, self.fact_candidates(),
                                       bool(self.left["source"]), self.settings["checks"])
        binding = draft_artifact({"reports": self.visible, "sources": self.source_view,
                                  "tool_receipts": self.history}, draft["reason"])
        event = {"draft_sha256": digest(draft), "reflection_binding": asdict(binding),
                 "issues": issues, "condition_table": table}
        self.audits.append(event)
        self.journal.add({"kind": "audit", **event})
        return issues
