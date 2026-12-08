"""Task 02 public API, benchmark accounting, privacy and offline reproduction."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from thesis_methods import (  # noqa: E402
    analyze_counterfactual_impact, detect_evidence_defects, evaluate_guideline_branches,
)
from thesis_methods.defect_detectors import METHODS, MRN, RAW_ID  # noqa: E402
from thesis_methods.guideline_engine import State, ThreeValuedConditionTable  # noqa: E402

ARTIFACTS = ROOT / "experiments/task02_defect_identification"
BENCHMARK = ARTIFACTS / "task02_benchmark_cases.json"
ID = re.compile(r"(?:PT-pseudo_[a-f0-9]{12}|P0D-\d{3}|SEALED-[A-Z]+-\d{3}|T2-CASE-[CX]\d{2,3})")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class GuidelineEngineTests(unittest.TestCase):
    def test_high_pirads_overrides_missing_cofactors(self):
        view = {"context": "initial_biopsy", "facts": {"pirads": 5}}
        impact = analyze_counterfactual_impact(view)
        self.assertEqual(evaluate_guideline_branches(view)["action"], "BIOPSY")
        for field in ("family_history", "psad", "dre_suspicious"):
            self.assertEqual(impact["missing"][field], "NON_IMPACTING_MISSING")
        result = detect_evidence_defects(view, {"decision": "CONSIDER_BIOPSY"})
        self.assertFalse(result["has_defect"])
        self.assertEqual(result["fetch"], [])

    def test_joint_unknowns_preserve_deferral_certificate(self):
        view = {"context": "initial_biopsy", "facts": {"pirads": 2, "psad": 0.14}}
        impact = analyze_counterfactual_impact(view)
        self.assertEqual(impact["impacting"], ["dre_suspicious", "family_history"])
        certificates = {row["action"]: row["sets"] for row in impact["minimum_query_sets_by_endpoint"]}
        self.assertEqual(certificates["DEFER_AND_MONITOR"], [["dre_suspicious", "family_history"]])
        view["facts"]["dre_suspicious"] = False
        self.assertEqual(analyze_counterfactual_impact(view)["minimum_query_sets"], [["family_history"]])
        self.assertEqual(evaluate_guideline_branches(view)["action"], "UNKNOWN")
        view["facts"]["psad"] = 0.24
        self.assertEqual(analyze_counterfactual_impact(view)["missing"]["family_history"],
                         "NON_IMPACTING_MISSING")
        self.assertEqual(evaluate_guideline_branches(view)["action"], "CONSIDER_BIOPSY")

    def test_known_cancer_grade_changes_population_and_action(self):
        view = {"context": "known_cancer",
                "facts": {"prior_biopsy_positive": True, "active_surveillance": True,
                          "protocol_biopsy_due": True, "low_risk": True, "stable_low_psad": False,
                          "mri_progression": False, "psa_doubling_time": 5,
                          "confirmatory_biopsy_due": False, "management_changing_indication": False}}
        impact = analyze_counterfactual_impact(view)
        self.assertIn("prior_gleason_grade", impact["impacting"])
        view["facts"]["prior_gleason_grade"] = "GG1"
        low = evaluate_guideline_branches(view)
        view["facts"]["prior_gleason_grade"] = "GG4"
        high = evaluate_guideline_branches(view)
        self.assertEqual((low["population"], low["action"]), ("KNOWN_CANCER_SURVEILLANCE", "BIOPSY"))
        self.assertEqual((high["population"], high["action"]),
                         ("KNOWN_CANCER_CONFIRMED_MANAGEMENT", "NO_REPEAT_DIAGNOSTIC_BIOPSY"))
        mismatch = detect_evidence_defects(view, {"decision": "BIOPSY", "pathway": "initial"})
        self.assertEqual(mismatch["category"], "E2")
        self.assertIn("DEFECT_E5_OBSERVED_COUNTEREVIDENCE_IGNORED", mismatch["defect_codes"])

    def test_repeat_and_screening_boundaries(self):
        view = {"context": "repeat_biopsy", "facts": {"pirads": 3, "psad": 0.15}}
        result = detect_evidence_defects(view, {"decision": "BIOPSY",
                                               "reason": "PSAD >= 0.15 is a mandatory repeat-biopsy threshold."})
        self.assertEqual(result["category"], "E3")
        self.assertIn("repeat_risk_supports_sampling", result["fetch"])
        screening = {"context": "screening", "facts": {"pirads": 5, "years_life_expectancy": 14.9}}
        self.assertEqual(evaluate_guideline_branches(screening)["action"], "STOP_EARLY_DIAGNOSIS")
        screening["facts"]["years_life_expectancy"] = 15
        self.assertEqual(evaluate_guideline_branches(screening)["action"], "BIOPSY")

    def test_conflict_and_temporal_assertions(self):
        table = ThreeValuedConditionTable({"pirads": (2, 4), "psad": (0.2,)})
        self.assertEqual(table.state("pirads", "ge", 4), State.CONFLICT)
        self.assertEqual(table.state("psad", "lt", 0.20), State.VIOLATED)
        self.assertEqual(table.state("family_history", "eq", False), State.UNKNOWN)
        view = {"context": "initial_biopsy", "facts": {
            "pirads": [2, 4], "psad": 0.12, "dre_suspicious": False, "family_history": False}}
        detected = detect_evidence_defects(view, {"decision": "BIOPSY"})
        self.assertEqual(detected["category"], "E4")
        view["facts"]["pirads"] = 5
        view["psa_series"] = [{"date": "Nov 2024", "value": 23.5}, {"date": "Feb 2025", "value": 21.0}]
        detected = detect_evidence_defects(view, {"decision": "BIOPSY", "reason": "A rapid recent PSA rise."})
        self.assertEqual(detected["category"], "E4")

    def test_fabricated_extraction_cannot_change_a_verified_view(self):
        view = {"context": "initial_biopsy", "reports": [{"text": "Prostate MRI impression: overall PI-RADS 5."}]}
        judgment = {"decision": "BIOPSY"}
        first = detect_evidence_defects(view, judgment)
        second = detect_evidence_defects(
            view, judgment, model_output={"witnesses": {"pirads": "PI-RADS 2", "psad": "PSA density 0.11"}}
        )
        self.assertEqual(first, second)

    def test_wrong_cutoff_and_action(self):
        view = {"context": "initial_biopsy",
                "facts": {"pirads": 3, "psad": 0.10, "dre": False, "family_history": False}}
        result = detect_evidence_defects(view, {"decision": "DEFER_AND_MONITOR",
                                               "reason": "The deferral threshold is PSAD < 0.15."})
        self.assertEqual(result["category"], "E3")
        self.assertEqual(evaluate_guideline_branches(view)["action"], "CONSIDER_BIOPSY")


class ExperimentTests(unittest.TestCase):
    def test_source_counts_and_output_accounting(self):
        digest = read(BENCHMARK)
        self.assertEqual(Counter(row["split"] for row in digest["controlled"]),
                         {"p0_dev42": 42, "extended26": 26, "sealed20": 20,
                          "controlled_pathology16": 16, "sealed_overflow3": 3})
        error_runs = [row for row in digest["historical"] if not row["historically_correct"]]
        self.assertEqual(len(error_runs), 82)
        self.assertEqual(len({row["case_id"] for row in error_runs}), 32)
        self.assertEqual(Counter(row["arm"] for row in digest["historical"]
                                 if row["historically_correct"]),
                         {"fixed": 64, "adaptive": 64, "react": 63})
        self.assertEqual(Counter(row["primary"] for row in error_runs),
                         {"E1": 13, "E2": 26, "E3": 24, "E4": 4, "E5": 15})
        for row in digest["controlled"] + digest["historical"]:
            self.assertIsNotNone(ID.fullmatch(row["case_id"]))
        for row in digest["controlled"]:
            labels = row["labels"]
            self.assertEqual(labels["has_defect"], labels["category"] != "NONE")
            self.assertTrue(set(labels["missing_field_impact"].values()) <=
                            {"decision_impacting", "non_impacting"})
        self.assertEqual(sum("j0_receipt" in row for row in digest["controlled"]), 16)
        historical = read(ARTIFACTS / "task02_historical91_results.json")
        self.assertEqual(len(historical["paired_sample"]), 32)
        self.assertEqual(len(historical["runs"]), 273)
        for row in digest["historical"]:
            view = row["view"]
            self.assertLessEqual(set(view["delivered_sections"]), set(view["allowed_sections"]))
        summary = read(ARTIFACTS / "task02_summary.json")
        self.assertEqual(summary["mode"], "live")
        self.assertEqual(summary["benchmark_sha256"], sha256(BENCHMARK.read_bytes()).hexdigest())
        self.assertEqual(tuple(summary["controlled"]["overall104"]["methods"]), METHODS)
        self.assertEqual(summary["model"]["endpoint"], "http://127.0.0.1:8765")
        self.assertEqual(summary["model"]["seed"], 319)
        self.assertEqual(summary["model"]["temperature"], 0)
        self.assertFalse(summary["model"]["enable_thinking"])
        j0_cost = summary["controlled_j0_generation_cost"]
        self.assertEqual(j0_cost["requests"], 16)
        self.assertEqual(j0_cost["native_count_requests"], 16)
        self.assertEqual(j0_cost["input_tokens"], sum(row.get("j0_receipt", {}).get("input_tokens", 0)
                                                    for row in digest["controlled"]))
        self.assertGreater(j0_cost["output_tokens"], 0)
        for method, scored in summary["controlled"]["overall104"]["methods"].items():
            cost = scored["cost"]
            self.assertEqual(cost["requests"], cost["native_count_requests"])
            if method != METHODS[1]:
                self.assertGreater(cost["input_tokens"], 0)

    def test_dry_run_with_isolated_stdlib(self):
        script = ROOT / "scripts/run_task02_defect_identification.py"
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            completed = subprocess.run([sys.executable, "-I", "-B", "-S", str(script),
                                        "--dry-run", "--output-dir", directory],
                                       cwd=directory, capture_output=True, text=True, check=True, timeout=60)
            status = json.loads(completed.stdout)
            self.assertEqual(status["historical_runs"], 273)
            self.assertEqual(status["controlled_primary"], 104)
            self.assertEqual(status["mode"], "offline_surrogates")
            summary = read(Path(directory) / "task02_summary.json")
            for result in summary["controlled"]["overall104"]["methods"].values():
                self.assertEqual(result["cost"]["requests"], 0)

    def test_privacy_guard_covers_all_task02_outputs(self):
        report = ROOT / "reports/TASK02_EVIDENCE_DEFECT_IDENTIFICATION_REPORT.md"
        files = sorted(ARTIFACTS.glob("task02_*.json")) + [report]
        self.assertEqual(len(files), 5)
        for path in files:
            content = path.read_text(encoding="utf-8")
            self.assertIsNone(RAW_ID.search(content), path.name)
            self.assertIsNone(MRN.search(content), path.name)


if __name__ == "__main__":
    unittest.main()
