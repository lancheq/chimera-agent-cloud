"""Offline checks for the frozen Task 01 research artifacts."""

from collections import Counter
import csv
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "experiments/task01_t1_error_attribution"
TABLE = DIR / "t1_error_attribution_table.json"
CSV = DIR / "t1_error_attribution_table.csv"
SUMMARY = DIR / "t1_error_attribution_summary.json"
REPORT = ROOT / "reports/TASK01_T1_REAL_ERROR_ATTRIBUTION.md"
SCRIPT = ROOT / "scripts/run_task01_t1_error_attribution.py"
ARMS = ("fixed", "adaptive", "react")
CATEGORIES = {
    "E1_DECISION_IMPACTING_MISSING_EVIDENCE",
    "E2_GUIDELINE_RETRIEVAL_OR_APPLICABILITY_MISMATCH",
    "E3_CONDITION_MISUSE_OR_UNKNOWN_AS_SATISFIED",
    "E4_TEMPORAL_OR_MULTISOURCE_CONTRADICTION",
    "E5_POST_EVIDENCE_REASONING_OR_ANCHORING_FAILURE",
}
SECTIONS = {
    "radiology_report", "psa_trend", "laboratory_results",
    "previous_notes", "family_history", "prior_pathology_detail",
}
EXPECTED = {
    "fixed": {"TP": 55, "FN": 1, "FP": 26, "TN": 9},
    "adaptive": {"TP": 55, "FN": 1, "FP": 26, "TN": 9},
    "react": {"TP": 56, "FN": 0, "FP": 28, "TN": 7},
}


class Task01AttributionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(TABLE.read_text(encoding="utf-8"))
        cls.summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
        with CSV.open(encoding="utf-8", newline="") as stream:
            cls.csv = list(csv.DictReader(stream))
        cls.report = REPORT.read_text(encoding="utf-8")

    def test_union_and_all91_confusion_matrices(self):
        self.assertEqual(len(self.rows), 32)
        self.assertEqual(len({r["case_id"] for r in self.rows}), 32)
        self.assertEqual(self.summary["cohort_size"], 91)
        self.assertEqual(self.summary["error_union_cases"], 32)
        self.assertEqual(self.summary["fixed_adaptive_error_union_cases"], 30)
        self.assertEqual(self.summary["error_instances"], 82)
        self.assertEqual(self.summary["union_labels"], {"yes": 2, "no": 30})
        within_union = Counter(row["ground_truth"] for row in self.rows)
        self.assertEqual(within_union, Counter({"yes": 2, "no": 30}))
        patterns = Counter(
            "+".join(short for arm, short in zip(ARMS, "FAR")
                     if not r["runs"][arm]["correct"])
            for r in self.rows
        )
        self.assertEqual(patterns, {"F+A+R": 24, "F": 2, "A": 2, "R": 2, "F+R": 1, "A+R": 1})
        self.assertEqual(dict(patterns, none=59), self.summary["case_error_memberships"])
        self.assertEqual({r["case_id"] for r in self.rows
                          if r["runs"]["fixed"]["correct"] and r["runs"]["adaptive"]["correct"]},
                         {"PT-pseudo_c9d31197c533", "PT-pseudo_d7d26761c714"})
        for arm in ARMS:
            with self.subTest(arm=arm):
                cells = Counter((r["ground_truth"], r["runs"][arm]["prediction"]) for r in self.rows)
                full = {
                    "TP": cells["yes", "yes"] + 56 - within_union["yes"],
                    "FN": cells["yes", "no"],
                    "FP": cells["no", "yes"],
                    "TN": cells["no", "no"] + 35 - within_union["no"],
                }
                self.assertEqual(full, EXPECTED[arm])
                self.assertEqual(full, self.summary["confusion_matrices"][arm])
                self.assertEqual(sum(full.values()), 91)
                self.assertEqual(full["TP"] + full["TN"], self.summary["accuracy"][arm])
        self.assertEqual(self.summary["accuracy"], {"fixed": 64, "adaptive": 64, "react": 63})
        self.assertEqual(self.summary["final_profile_reflection_control"],
                         {"not_triggered": 91, "internal_changed_cases": 0})

    def test_taxonomy_and_nonempty_grounding(self):
        errors = []
        for row in self.rows:
            with self.subTest(case=row["case_id"]):
                self.assertEqual(set(row["runs"]), set(ARMS))
                self.assertTrue(row["clinical_mechanism"])
                self.assertTrue(row["applicable_guideline"]["reference"])
                self.assertTrue(row["applicable_guideline"]["conditions"])
                self.assertEqual(set(row["source_section_facts"]), SECTIONS)
                self.assertTrue(row["source_section_facts"]["previous_notes"]["digest"])
                self.assertRegex(row["source_fingerprints"]["full_structured"], r"^[a-f0-9]{64}$")
                for version in ("s4", "final"):
                    self.assertEqual(len(row["source_fingerprints"][version]), 2)
                    for digest in row["source_fingerprints"][version].values():
                        self.assertRegex(digest, r"^[a-f0-9]{64}$")
                self.assertEqual(row["label_or_intent_borderline_flag"],
                                 bool(row["label_or_intent_borderline_reason"]))
                rep = row["case_attribution"]
                rep_run = row["runs"][rep["representative_arm"]]["error_attribution"]
                self.assertEqual(rep_run, {key: rep[key] for key in ("primary", "secondary")})
                for arm, run in row["runs"].items():
                    self.assertEqual(run["correct"], row["ground_truth"] == run["prediction"])
                    self.assertTrue(run["upfront"]["bx"])
                    self.assertTrue(run["reasoning"].strip())
                    self.assertTrue(run["tool_sequence"])
                    self.assertTrue(run["retrieved_sections"])
                    self.assertTrue(set(run["retrieved_sections"]).issubset(SECTIONS))
                    self.assertFalse(run["retrieved_sections"].keys() & run["unretrieved_sections"].keys())
                    searches = run["guideline_delivery"]["searches"]
                    self.assertEqual(len(searches), sum(t["tool"] == "search_guidelines"
                                                        for t in run["tool_sequence"]))
                    for search in searches:
                        for hit in search["chunks"]:
                            self.assertTrue(hit["record_id"])
                            self.assertRegex(hit["text_sha256"], r"^[a-f0-9]{64}$")
                            self.assertTrue(hit["excerpt"])
                    self.assertEqual(run["diagnosis_observation_verification"],
                                     "wire_attempt" if arm == "react" else "recorded_model_request")
                    if run["correct"]:
                        self.assertIsNone(run["error_attribution"])
                        continue
                    attribution = run["error_attribution"]
                    self.assertIn(attribution["primary"], CATEGORIES)
                    self.assertIn(attribution["secondary"], CATEGORIES | {None})
                    self.assertNotEqual(attribution["primary"], attribution["secondary"])
                    errors.append(attribution)
        self.assertEqual(len(errors), 82)
        self.assertEqual({r["primary"] for r in errors}, CATEGORIES)
        total = self.summary["taxonomy"]["all_error_instances"]
        for field in ("primary", "secondary"):
            computed = Counter(r[field] for r in errors)
            self.assertEqual({k: computed[k] for k in CATEGORIES}, total[field])
        for arm in ARMS:
            entries = [row["runs"][arm]["error_attribution"] for row in self.rows
                       if not row["runs"][arm]["correct"]]
            for field in ("primary", "secondary"):
                arm_counts = Counter(r[field] for r in entries)
                self.assertEqual({k: arm_counts[k] for k in CATEGORIES},
                                 self.summary["taxonomy"]["per_arm"][arm][field])

    def test_unretrieved_evidence_matches_primary_e1(self):
        critical_cases = set()
        counts = Counter()
        routes = Counter()
        eligible = 0
        for row in self.rows:
            for run in row["runs"].values():
                if run["correct"]:
                    continue
                missing = run["unretrieved_sections"]
                critical = [check for check in missing.values()
                            if check["fact_check"] == "decision_impacting"]
                self.assertEqual(bool(critical), run["error_attribution"]["primary"].startswith("E1_"))
                expected_eligible = {section for section, item in missing.items()
                                     if item["status"] != "scope_excluded"}
                self.assertEqual(expected_eligible, set(run["eligible_unretrieved_sections"]))
                eligible += bool(expected_eligible)
                for check in missing.values():
                    counts[check["fact_check"]] += 1
                    self.assertEqual(bool(check["check_basis"]),
                                     check["fact_check"] != "no_substantive_report")
                for check in critical:
                    self.assertTrue(check["check_basis"])
                    self.assertEqual(run["unretrieved_check"], "decision_impacting")
                    critical_cases.add(row["case_id"])
                    routes[check["status"]] += 1
        self.assertEqual(len(critical_cases), 9)
        s = self.summary["unretrieved_evidence"]
        self.assertEqual(s["union_cases_with_impacting_evidence_in_any_erroneous_arm"], 9)
        self.assertEqual(s["union_cases_without_impacting_evidence"], 23)
        total = s["all_error_instances"]
        self.assertEqual(total["non_impacting_unretrieved"], 69)
        self.assertEqual(total["audited_section_arm_pairs"], counts)
        self.assertEqual(total["critical_section_routes"], routes)
        self.assertEqual(routes, {"scope_excluded": 13})
        self.assertEqual(total["with_any_eligible_section_unretrieved"], eligible)
        self.assertEqual(total["with_eligible_impacting_section_unretrieved"], 0)

    def test_reflection_p0_and_c_line(self):
        reflection = self.summary["reflection"]
        exp = reflection["exploratory"]
        redo = reflection["redecision"]
        self.assertEqual((len(exp["cases"]), len(redo["cases"]), redo["j0_wrong"]), (3, 10, 5))
        self.assertEqual(len({r["case_id"] for r in exp["cases"] + redo["cases"]}), 13)
        self.assertTrue(all(r["ground_truth"] != r["final"] for r in exp["cases"]))
        self.assertEqual(exp["corrected"], 0)
        for name, stats in redo["counts"].items():
            self.assertEqual((stats["correct"], stats["corrected"], stats["introduced_error"]), (5, 0, 0))
            self.assertEqual(sum(r["arms"][name]["correct"] for r in redo["cases"]), 5)
        control = reflection["grounding_controls"]
        self.assertEqual(control["expanded_original"]["introduced_errors"], 1)
        self.assertEqual(control["expanded_grounded"]["introduced_errors"], 0)
        p0 = self.summary["p0"]
        self.assertEqual((p0["n"], p0["correct"], p0["errors"], len(p0["cases"])), (42, 24, 18, 18))
        self.assertEqual(len({r["case_id"] for r in p0["cases"]}), 18)
        for row in p0["cases"]:
            self.assertRegex(row["case_id"], r"^P0B-\d{3}$")
            self.assertNotEqual(row["reference"], row["prediction"])
            self.assertTrue(row["offline_finding_types"])
        self.assertEqual(p0["reference_distribution_in_errors"]["UNKNOWN"], 13)
        self.assertEqual(p0["target_source_returned_in_errors"], 12)
        self.assertEqual(self.summary["c_line_archived_comparison"],
                         {"pairs": 30, "both_right": 22, "both_wrong": 8, "same_decision": 30})

    def test_csv_matches_every_json_field_and_report_lists_all_cases(self):
        self.assertEqual(len(self.csv), len(self.rows))
        for row, flat in zip(self.rows, self.csv):
            values = {key: value for key, value in row.items() if key != "runs"}
            values.update({f"{arm}_{k}": v for arm, run in row["runs"].items() for k, v in run.items()})
            self.assertEqual(set(flat), set(values))
            for key, value in values.items():
                if isinstance(value, (list, dict, bool)):
                    self.assertEqual(json.loads(flat[key]), value)
                else:
                    self.assertEqual(flat[key], "" if value is None else str(value))
            self.assertIn(f'| {row["case_id"]} |', self.report)

    def test_public_outputs_use_anonymous_ids_only(self):
        for path in (TABLE, CSV, SUMMARY, REPORT, SCRIPT, Path(__file__)):
            with self.subTest(path=path.name):
                content = path.read_text(encoding="utf-8")
                self.assertNotRegex(content, r"\d{4}-\d{5}")
                self.assertNotRegex(content, r'(?i)\b(?:MRN|patient[_ ]id)["\x27]?\s*[:=#]\s*["\x27]?[\w-]+')
        for row in self.rows:
            self.assertRegex(row["case_id"], r"^PT-pseudo_[a-f0-9]{12}$")


if __name__ == "__main__":
    unittest.main()
