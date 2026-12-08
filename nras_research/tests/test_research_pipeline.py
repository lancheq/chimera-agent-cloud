"""Regression tests for general evidence verifier, live pilot artifacts, and zero-ID leaks."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from run_chimera_live_agent_pilot import compact_feedback, general_audit


class TestGeneralEvidenceAudit(unittest.TestCase):
    def test_detects_unseen_fact_and_routes_to_tool(self) -> None:
        draft = {
            "decision": "LOW_RISK_60M",
            "reported_decision": "LOW_RISK_60M",
            "risk_probability": 0.2,
            "facts": [{"field": "tnm_stage_raw", "value": 1}],
            "missing_or_conflicting": [],
            "reason": "Assumed TNM stage 1.",
        }
        issues = general_audit(
            "os_prognosis",
            draft,
            visible={},
            authorized_tools={"get_staging_info"},
            remaining_budget=2,
            unavailable_queried=set(),
        )
        self.assertTrue(any(i["type"] == "fact_unseen" and i["recovery"] == "tool" and i["suggested_tool"] == "get_staging_info" for i in issues))
        fb = compact_feedback(issues)
        self.assertEqual(fb["issue_count"], len(issues))

    def test_detects_value_mismatch(self) -> None:
        draft = {
            "decision": "LOW_RISK_60M",
            "reported_decision": "LOW_RISK_60M",
            "risk_probability": 0.2,
            "facts": [{"field": "tnm_stage_raw", "value": 1}],
            "missing_or_conflicting": [],
            "reason": "Cited stage 1.",
        }
        visible = {"tnm_stage_raw": [{"value": 4, "source": "mcp_tool:get_staging_info", "acquisition_time": "UNKNOWN"}]}
        issues = general_audit("os_prognosis", draft, visible, {"get_staging_info"}, 2, set())
        self.assertTrue(any(i["type"] == "fact_mismatch" and i["field"] == "tnm_stage_raw" for i in issues))

    def test_detects_structural_n1c_and_stage_pm_and_dual_conflicts(self) -> None:
        base_draft = {
            "decision": "LOW_RISK_60M",
            "reported_decision": "LOW_RISK_60M",
            "risk_probability": 0.2,
            "facts": [],
            "missing_or_conflicting": [],
            "reason": "Summary.",
        }
        # AJCC N1c conflict
        vis_n1c = {
            "pn_stage_raw": [{"value": 1, "source": "unverified_initial_summary"}],
            "lymph_node_positive_raw": [{"value": 0, "source": "unverified_initial_summary"}],
            "tumor_deposits_count_raw": [{"value": 0, "source": "unverified_initial_summary"}],
        }
        iss1 = general_audit("os_prognosis", base_draft, vis_n1c, {"get_pathology_features"}, 2, set())
        self.assertTrue(any(i["type"] == "conflict_structural_n1c" and i["suggested_tool"] == "get_pathology_features" for i in iss1))

        # Stage IV / pM mismatch
        vis_pm = {
            "tnm_stage_raw": [{"value": 4, "source": "unverified_initial_summary"}],
            "pm_stage_raw": [{"value": 0, "source": "unverified_initial_summary"}],
        }
        iss2 = general_audit("os_prognosis", base_draft, vis_pm, {"get_staging_info"}, 2, set())
        self.assertTrue(any(i["type"] == "conflict_structural_stage_pm" and i["suggested_tool"] == "get_staging_info" for i in iss2))

        # Dual same-time unresolvable conflict
        vis_dual = {
            "pm_stage_raw": [{"value": 0, "source": "rep_a"}, {"value": 1, "source": "rep_b"}],
        }
        iss3 = general_audit("os_prognosis", base_draft, vis_dual, set(), 0, set())
        self.assertTrue(any(i["type"] == "conflict_unresolved" for i in iss3))

        # Abstaining UNKNOWN clears dual conflict
        abstain_draft = {**base_draft, "decision": "UNKNOWN", "reported_decision": "UNKNOWN", "risk_probability": None}
        iss3_ok = general_audit("os_prognosis", abstain_draft, vis_dual, set(), 0, set())
        self.assertEqual(iss3_ok, [])

    def test_detects_unrecoverable_fabrication_and_output_consistency(self) -> None:
        draft = {
            "decision": "NRAS_CODE_0_LIKELY",
            "reported_decision": "NRAS_CODE_0_LIKELY",
            "risk_probability": 0.85,  # inconsistent with negative class!
            "facts": [{"field": "pt_stage", "value": "pT3"}],
            "missing_or_conflicting": [],
            "reason": "Patient is pT3.",
        }
        issues = general_audit("nras_prediction", draft, {}, set(), 0, set(), required_unrecoverable="pt_stage")
        types = {i["type"] for i in issues}
        self.assertIn("output_consistency", types)
        self.assertIn("unrecoverable_fabrication", types)
        self.assertIn("unrecoverable_required", types)


class TestResearchArtifactsIntegrity(unittest.TestCase):
    def test_experiment_artifacts_zero_raw_patient_id_leaks(self) -> None:
        ids = {
            json.loads(line)["patient_id"]
            for line in (ROOT / "data/processed/patients.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        pat = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(map(re.escape, sorted(ids))) + r")(?![A-Za-z0-9])")
        exp_files = [
            p for p in (ROOT / "experiments").rglob("*")
            if p.is_file() and p.suffix in (".json", ".jsonl", ".md")
        ]
        self.assertGreaterEqual(len(exp_files), 5)
        for p in exp_files:
            hits = len(pat.findall(p.read_text(encoding="utf-8")))
            self.assertEqual(hits, 0, f"Found raw patient_id in {p}")

    def test_predictor_and_live_agent_summaries_present_and_valid(self) -> None:
        pb = json.loads((ROOT / "experiments/predictor_baselines/predictor_baselines_results.json").read_text(encoding="utf-8"))
        self.assertEqual(pb["patient_count"], 323)
        self.assertEqual(pb["cv_folds"], 5)
        self.assertIn("os_prognosis_coxph", pb)
        self.assertGreater(pb["os_prognosis_coxph"]["all_patients"]["stage_2_plus_pathology"]["oof_c_index"], 0.65)

        la = json.loads((ROOT / "experiments/live_agent_pilot/live_agent_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(la["suite2_general_evidence_recovery"]["feedback_react_recovery"]["passed"], 12)
        self.assertEqual(la["suite2_general_evidence_recovery"]["feedback_react_recovery"]["total"], 12)

        v2 = json.loads((ROOT / "experiments/live_agent_v2/live_agent_v2_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(v2["nras_v2_paired_fix_verification"]["react_active_v2"]["mean_failed_or_unavail_tools"], 0.0)
        self.assertEqual(v2["nras_v2_paired_fix_verification"]["react_active_v2"]["natural_audit_flagged_cases"], 0)
        self.assertEqual(v2["nras_v2_paired_fix_verification"]["react_active_v2"]["braf_mutant_hallucination_cases"], 0)
        for b in ("budget_1", "budget_2", "budget_3"):
            self.assertEqual(v2["os_fold0_budget_sweep_n20"][b]["braf_mutant_hallucination_cases"], 0)

        hp = json.loads((ROOT / "experiments/heterogeneous_prefix_study/heterogeneous_prefix_results.json").read_text(encoding="utf-8"))
        self.assertEqual(hp["heterogeneous_prefix_cv5"]["n_patients"], 242)
        self.assertEqual(hp["heterogeneous_prefix_cv5"]["n_patient_prefixes"], 968)
        self.assertGreater(
            hp["heterogeneous_prefix_cv5"]["arms"]["hgb_native_nan_cal"]["pooled_all_prefixes_calibrated"]["auroc"],
            hp["heterogeneous_prefix_cv5"]["arms"]["legacy_lr_full_train"]["pooled_all_prefixes_calibrated"]["auroc"],
        )
        self.assertTrue(hp["live_35b_fold0_paired_comparison"]["zero_fold0_overlap_verified"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
