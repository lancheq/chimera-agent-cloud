"""Offline regression coverage for the Task 03 experiment and privacy boundary."""

from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from thesis_methods.defect_detectors import MRN, RAW_ID, detect_evidence_defects
from thesis_methods.recovery_redecision import (
    ARMS, RecoveryTools, arm_results, branch_proof, consistency_gate, decision_prompt,
    failure_stage, paired_test, safe_json,
)
from run_task03_recovery_and_redecision import controlled_cases, historical_cases


def vignette(score=2):
    return {
        "case_id": "T3-TEST", "cohort": "Test", "split": "synthetic",
        "defect": "E1", "reference": "DEFER_AND_MONITOR", "reference_basis": "test fixture",
        "impacting": ["family_history"],
        "view": {"context": "initial_biopsy", "facts": {"pirads": score, "psad": 0.08,
                                                        "dre_suspicious": False}},
        "j0": {"decision": "BIOPSY", "reason": "Distinct previous rationale marker."},
        "permissions": ["family_history", "psa"],
        "broker": {"family_history": {"field": "family_history", "value": False},
                   "psa": {"field": "psa", "value": 10}},
        "budgets": {"patient": 2, "guideline": 1},
    }


class Task03Tests(unittest.TestCase):
    def test_masked_prompt_invariant_under_j0_label_and_rationale_changes(self):
        case = vignette()
        j0_changed = deepcopy(case)
        j0_changed["j0"] = {"decision": "MRI_FIRST", "reason": "Unrelated alternate prior rationale."}
        received = []

        def model(prompt, record, _):
            if prompt.startswith("Evaluate the branches") and "prior_judgment" not in record:
                received.append(prompt + safe_json(record))
            return {}, {"requests": 1, "native_count_requests": 1, "input_tokens": 1, "output_tokens": 1,
                        "seconds": 0}

        for item in (case, j0_changed):
            arm_results(item, model)
        self.assertEqual(len(received), 2)
        self.assertEqual(received[0], received[1])
        for leaked in ("J0", "Distinct previous rationale", "Unrelated alternate prior rationale",
                       "prior_judgment", '"decision": "MRI_FIRST"', '"decision": "BIOPSY"'):
            self.assertNotIn(leaked, received[0])

        proof = branch_proof(case["view"])
        masked = decision_prompt(case["view"], proof, {})[1]
        visible = decision_prompt(case["view"], proof, {}, j0=case["j0"])[1]
        self.assertEqual(visible.pop("prior_judgment"), case["j0"])
        self.assertEqual(visible, masked)

    def test_fast_path_preserves_j0_for_zero_incremental_cost(self):
        case = vignette(score=5)
        case["j0"] = {"decision": "BIOPSY", "reason": "PI-RADS 5 supports targeted sampling."}
        case["reference"] = "BIOPSY"
        fast = arm_results(case)[-1]
        self.assertTrue(fast["fast_path"])
        self.assertEqual((fast["decision"], fast["reason"]), ("BIOPSY", case["j0"]["reason"]))
        self.assertEqual(fast["receipts"], [])
        self.assertEqual(fast["tool_events"], [])
        self.assertIsNone(fast["gate"])

    def test_recovery_skips_irrelevant_and_unpermitted_fields(self):
        case = vignette()
        case["view"]["facts"].pop("dre_suspicious")
        sandbox = RecoveryTools(case)
        sandbox.targeted(case["j0"], detect_evidence_defects(sandbox.view, case["j0"]))
        self.assertEqual([r["field"] for r in sandbox.events], ["family_history"])
        self.assertEqual(sandbox.blocking_status(["dre_suspicious"]), {"dre_suspicious": "outside_permission"})
        self.assertEqual(branch_proof(sandbox.view)["action"], "UNKNOWN")
        with self.assertRaisesRegex(ValueError, "permission"):
            sandbox.patient("dre_suspicious", {"dre_suspicious"})
        rows = arm_results(vignette())
        for arm in (ARMS[4], ARMS[5]):
            row = next(r for r in rows if r["arm"] == arm)
            self.assertEqual(row["recovered"], ["family_history"])
            self.assertEqual(len(row["tool_events"]), 1)
            self.assertFalse(row["tool_events"][0]["wasted"])

    def test_compound_threshold_short_circuits_additional_queries(self):
        case = vignette()
        case["view"]["facts"].pop("dre_suspicious")
        case["permissions"].append("dre_suspicious")
        case["broker"]["dre_suspicious"] = {"field": "dre_suspicious", "value": True}
        row = arm_results(case)[-1]
        self.assertEqual([event["field"] for event in row["tool_events"]], ["dre_suspicious"])
        self.assertEqual(row["decision"], "CONSIDER_BIOPSY")

    def test_three_valued_gate_handles_conflict_and_rationale_mismatch(self):
        case = vignette()
        case["view"]["facts"]["family_history"] = [True, False]
        proof = branch_proof(case["view"])
        self.assertEqual(proof["conflicts"], ["family_history"])
        self.assertEqual(proof["action"], "UNKNOWN")
        self.assertEqual(consistency_gate({"decision": "BIOPSY"}, proof, {})["decision"], "UNKNOWN")
        case["view"]["facts"]["family_history"] = False
        proof = branch_proof(case["view"])
        proposed = {"decision": "DEFER_AND_MONITOR", "reason": "Recommend targeted biopsy.",
                    "reason_direction": "no_sample", "proof_branches": ["negative_mri_defer"],
                    "branch_checks": {"sample": "VIOLATED", "no_sample": "SATISFIED", "workup": "VIOLATED"}}
        gate = consistency_gate(proposed, proof, {})
        self.assertEqual(gate["decision"], "DEFER_AND_MONITOR")
        self.assertIn("rationale_direction_unverified", gate["issues"])
        abstention = consistency_gate({"decision": "UNKNOWN", "reason": "Defer to review."}, proof, {})
        self.assertEqual(abstention["decision"], "DEFER_AND_MONITOR")
        weak = branch_proof(vignette(score=5)["view"])
        mandate = {"decision": "BIOPSY", "reason": "The MRI mandates biopsy.",
                   "reason_direction": "sample", "proof_branches": ["positive_mri"],
                   "branch_checks": {"sample": "SATISFIED", "no_sample": "VIOLATED", "workup": "VIOLATED"}}
        self.assertIn("recommendation_strength_overstated", consistency_gate(mandate, weak, {})["issues"])

    def test_at_most_one_failure_stage_and_complete_error_count(self):
        case = vignette()
        row = {"arm": ARMS[2], "decision": "BIOPSY", "j0_decision": "BIOPSY",
               "detector": {}, "proof": {"action": "UNKNOWN", "missing": ["family_history"], "conflicts": []},
               "recoverable": ["family_history"], "recovered": [], "fast_path": False}
        self.assertEqual(failure_stage(case, row)[0], "F1")
        row["detector"] = {"category": "E1", "fetch": ["family_history"]}
        self.assertEqual(failure_stage(case, row)[0], "F2")
        row.update(proof={"action": "DEFER_AND_MONITOR", "missing": [], "conflicts": []},
                   recovered=["family_history"])
        self.assertEqual(failure_stage(case, row)[0], "F3")
        row.update(arm=ARMS[1], extraction_scope_conflicts=["prior_biopsy_negative"])
        self.assertEqual(failure_stage(case, row)[0], "F2")
        row["decision"] = case["reference"]
        self.assertEqual(failure_stage(case, row), (None, None))

    def test_historical_projection_blocks_all_tools(self):
        for case in historical_cases():
            self.assertEqual(case["permissions"], [])
            self.assertEqual(case["budgets"], {"patient": 0, "guideline": 0})
            for row in arm_results(case):
                self.assertEqual(row["tool_events"], [])
                self.assertIsNotNone(row["projection_sha256"])

    def test_paired_statistics_on_discordant_cases(self):
        left = [{"case_id": "L", "correct": True}, {"case_id": "R", "correct": True}]
        right = [{"case_id": "R", "correct": False}, {"case_id": "L", "correct": False}]
        result = paired_test(left, right, draws=200)
        self.assertEqual(result["accuracy_delta_ci95"], [1.0, 1.0])
        self.assertEqual(result["net_gain_difference_ci95"], [2, 2])
        self.assertEqual(result["mcnemar_exact_p"], .5)

    def test_privacy_boundary_and_published_artifacts(self):
        protected = f"{2099}-{98231}"
        record = f"MRN: {'HX'}{8372453}"
        sanitized = safe_json({"patient_id": protected, "note": f"{record} and {protected}"})
        self.assertNotIn(protected, sanitized)
        self.assertNotIn(str(8372453), sanitized)
        for case in controlled_cases() + historical_cases():
            payload = safe_json(case["view"])
            self.assertIsNone(RAW_ID.search(payload))
            self.assertIsNone(MRN.search(payload))
        paths = [
            *(ROOT / "experiments/task03_recovery_redecision").glob("task03_*"),
            ROOT / "reports/TASK03_RECOVERY_AND_REDECISION_REPORT.md",
        ]
        for path in paths:
            if path.is_file():
                payload = path.read_text(encoding="utf-8")
                self.assertFalse(bool(RAW_ID.search(payload) or MRN.search(payload)), path.name)

    def test_dry_run_standard_library_cli(self):
        result = subprocess.run(
            [sys.executable, "-S", str(ROOT / "scripts/run_task03_recovery_and_redecision.py"), "--dry-run"],
            cwd=ROOT, capture_output=True, text=True, timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload, {"mode": "offline_surrogates", "cases": 120, "arm_results": 720,
                                   "primary_controlled": 104, "historical_fixed": 13, "sealed_supplemental": 3})


if __name__ == "__main__":
    unittest.main()
