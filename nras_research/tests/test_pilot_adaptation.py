"""Verify pilot isolation, recovery, and patient-level evaluation."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from nras_adapter import NrasDataStore, TaskBlockedError, VisibilityViolationError
from nras_adapter import chimera_compat
from nras_adapter.chimera_compat import ChimeraPilotCaseStore, ChimeraPilotToolRunner
from run_controlled_recovery_pilot import (
    OUTPUT, processed_hashes, run_recovery, n1c_conflict, stage_conflict,
)
from run_minimal_pilot_eval import (
    COSTS, FULL, LOCATION, NO_MOL, NRAS, OS, STAGES, WITH_MOL,
    FoldEncoder, binary_metrics, cv_folds, fit_and_score, landmark_label, stage_features,
)

BLOCKED_TASKS = ("guideline_decision", "multimodal_wsi_agent")
ORGAN_FIELDS = {"liver_meta_raw", "lung_meta_raw", "bone_meta_raw", "brain_meta_raw", "organ_meta"}
IDENTITIES = {"patient_id", "slide_id"}


def check_visible(test, record, *, block_nras: bool = True) -> None:
    forbidden = IDENTITIES | ORGAN_FIELDS
    if block_nras:
        forbidden.add("nras_status_raw")
    if isinstance(record, dict):
        test.assertTrue(forbidden.isdisjoint(record) and all(
            not key.startswith(("os_", "dfs_")) for key in record
        ), "Found an unauthorized field")
        for value in record.values():
            check_visible(test, value, block_nras=block_nras)
    if isinstance(record, list):
        for item in record:
            check_visible(test, item, block_nras=block_nras)


class TestChimeraCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = ChimeraPilotCaseStore(ROOT)
        cls.case = cls.store.list_patient_ids()[0]

    def test_prompt_clinical_tools_and_evaluation_are_isolated(self):
        with patch.object(self.store, "load_ground_truth", side_effect=AssertionError("Label file opened")):
            prompt = self.store.load_prompt(self.case)
            clinical = self.store.load_clinical(self.case)
            check_visible(self, prompt)
            check_visible(self, clinical)
            runner = ChimeraPilotToolRunner(self.store, self.case)
            self.assertTrue(set(runner.ledger.observed_values()) == set(chimera_compat.PROMPT_FIELDS))
            self.assertEqual(len(runner.available_tools()), 4)
            for spec in runner.available_tools():
                payload = json.loads(runner.call_tool(spec.name))
                section = chimera_compat.TOOL_SECTIONS[spec.name]
                self.assertTrue(set(payload["fields"]) == set(spec.fields))
                self.assertTrue(all(payload["fields"][key] == clinical[section][key] for key in spec.fields))
                check_visible(self, payload)
            self.assertEqual(len(runner.ledger.tool_call_history), 4)
        self.assertEqual(set(self.store.get_target_labels(NRAS, self.case)), {"nras_status_raw"})

    def test_rejects_nested_leaks_and_unexpected_fields(self):
        original = chimera_compat._read_json
        for field in (*sorted(ORGAN_FIELDS), "nras_status_raw", "os_months_raw", "dfs_event_raw"):
            for filename in ("prompt.json", "clinical.json"):
                with self.subTest(field=field, filename=filename):
                    def inject(path):
                        record = original(path)
                        if path.name == filename:
                            target = record if filename == "prompt.json" else record["molecular_testing"]
                            target[field] = 1
                        return record
                    with patch.object(chimera_compat, "_read_json", side_effect=inject):
                        with self.assertRaises(VisibilityViolationError):
                            if filename == "prompt.json":
                                ChimeraPilotToolRunner(self.store, self.case)
                            else:
                                runner = ChimeraPilotToolRunner(self.store, self.case)
                                runner.call_tool("get_molecular_testing")

    def test_rejects_forbidden_tasks_tools_and_path_traversal(self):
        for task in BLOCKED_TASKS:
            with self.assertRaises(TaskBlockedError):
                ChimeraPilotCaseStore(ROOT, task_name=task)
            with self.assertRaises(TaskBlockedError):
                ChimeraPilotToolRunner(self.store, self.case, task_name=task)
            with self.assertRaises(TaskBlockedError):
                self.store.get_task_config(task, allow_blocked=True)
        for case in ("../ground_truth", "/outside"):
            with self.assertRaises(VisibilityViolationError):
                self.store.load_prompt(case)
        runner = ChimeraPilotToolRunner(self.store, self.case)
        with self.assertRaises(VisibilityViolationError):
            runner.call_tool("get_ground_truth")

    def test_os_pilot_contract_and_top_level_exports(self):
        from nras_adapter import (
            ChimeraPilotCaseStore as ExportedStore,
            ChimeraPilotToolRunner as ExportedRunner,
            audit_chimera_contract as exported_audit,
        )

        os_store = ExportedStore(ROOT, task_name=OS)
        case = os_store.list_patient_ids()[0]
        with patch.object(os_store, "load_ground_truth", side_effect=AssertionError("Label file opened")):
            prompt = os_store.load_prompt(case)
            clinical = os_store.load_clinical(case)
            check_visible(self, prompt, block_nras=True)
            check_visible(self, clinical, block_nras=False)
            runner = ExportedRunner(os_store, case)
            mol = json.loads(runner.call_tool("get_molecular_testing"))
            self.assertIn("nras_status_raw", mol["fields"])
            check_visible(self, mol, block_nras=False)

        stats = exported_audit(ROOT, task_name=OS)
        self.assertEqual(
            stats,
            {"case_count": 323, "isolated_label_count": 323, "tool_calls": 1292, "blocked_tasks_rejected": 2},
        )
        gt = os_store.load_ground_truth()
        self.assertEqual(sum(row["os_60m_landmark_label"] is not None for row in gt.values()), 242)
        self.assertEqual(sum(row["surv_calendar_outlier_flag"] for row in gt.values()), 2)


class TestControlledRecovery(unittest.TestCase):
    def test_isolated_synthetic_copy_and_regeneration(self):
        before = processed_hashes(ROOT)
        regenerated, results = run_recovery()
        self.assertTrue(before == processed_hashes(ROOT), "Processed input hashes changed")
        output = ROOT / OUTPUT
        self.assertFalse((ROOT / "data/processed").resolve() in output.resolve().parents)
        with (output / "pilot_cases.jsonl").open(encoding="utf-8") as source:
            recorded = list(map(json.loads, source))
        self.assertTrue(recorded == regenerated, "Persisted synthetic copy differs from regenerated copy")
        self.assertTrue(all(row["synthetic_injected"] is True for row in recorded))
        tokens = {row["case_token"] for row in recorded}
        self.assertEqual(len(tokens), 73)
        self.assertTrue(all(re.fullmatch(r"synthetic_\d{3}", token) for token in tokens))
        check_visible(self, recorded)
        saved = json.loads((output / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(saved.pop("processed_files_sha256_unchanged"), len(before))
        self.assertEqual(saved, results)

    def test_targeted_vs_blind_and_no_recovery(self):
        summary = json.loads((ROOT / OUTPUT / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["A2"]["case_count"], 10)
        self.assertEqual(summary["A3"]["case_count"], 73)
        for scenario in ("A2", "A3"):
            result = summary[scenario]
            for metric in ("conflict_detection_rate", "exact_recovery_rate",
                           "blind_exact_recovery_rate", "resolved_conflict_rate", "recovered_field_agreement"):
                self.assertEqual(result[metric], 1.0)
            self.assertEqual(result["no_recovery_exact_rate"], 0.0)
            self.assertEqual(result["mean_targeted_calls"], 1.0)
            self.assertEqual(result["mean_blind_calls"], 4.0)
        stages = summary["A1"]["stages"]
        self.assertEqual([stage["tool_calls_per_case"] for stage in stages], [0, 1, 2, 3])
        self.assertEqual([stage["mean_observed_fields"] for stage in stages], [4, 7, 10, 13])

    def test_checkers_distinguish_conflicts_from_clean_or_missing_values(self):
        for deposits, expected in ((0, True), (2, False), (None, False)):
            self.assertEqual(n1c_conflict({
                "pn_stage_raw": 1, "lymph_node_positive_raw": 0, "tumor_deposits_count_raw": deposits,
            }), expected)
        for stage, pm, expected in ((4, 0, True), (3, 1, True), (4, 1, False), (1, 0, False), (4, None, False)):
            self.assertEqual(stage_conflict({"tnm_stage_raw": stage, "pm_stage_raw": pm}), expected)


class TestMinimalEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = NrasDataStore(ROOT)
        cls.metrics = json.loads((ROOT / "reports/pilot_metrics.json").read_text(encoding="utf-8"))

    def test_metrics_schema_fold_membership_and_ablation(self):
        report = self.metrics
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["cv"]["patient_count"], 323)
        self.assertEqual(report["cv"]["fold_count"], 5)
        tested = set()
        folds = cv_folds(ROOT, self.store.list_patient_ids())
        for fold, (name, train, test) in zip(report["cv"]["folds"], folds):
            self.assertTrue(tested.isdisjoint(test) and set(train).isdisjoint(test), "CV overlap")
            tested.update(test)
            self.assertEqual(fold, {"fold": name, "train_count": len(train),
                                    "test_count": len(test), "train_test_overlap": 0})
        self.assertEqual(len(tested), 323)
        logistic = report[NRAS]["logistic_regression"]
        knn = report[NRAS]["similarity_knn_k5"]
        self.assertEqual(set(logistic), {*STAGES, FULL})
        self.assertEqual(set(knn), {"no_molecular", "with_molecular_seq"})
        self.assertGreater(logistic[WITH_MOL]["mean"]["auroc"], logistic[NO_MOL]["mean"]["auroc"])
        self.assertGreater(knn["with_molecular_seq"]["mean"]["auroc"], knn["no_molecular"]["mean"]["auroc"])
        os_results = report[OS]
        self.assertEqual(os_results["landmark_months"], 60)
        self.assertEqual(os_results["flagged_calendar_outlier_count"], 2)
        c = report["track_c"]
        self.assertEqual(c, {"case_count": 323, "isolated_label_count": 323, "tool_calls": 1292,
                             "blocked_tasks_rejected": 2})
        for group, n in ((logistic, 323), (knn, 323), (os_results["all_eligible"], 242),
                         (os_results["excluding_calendar_outliers"], 240)):
            for stage, result in group.items():
                self.assertEqual(result["n_evaluated"], n)
                self.assertEqual(len(result["folds"]), 5)
                if stage in COSTS:
                    self.assertEqual(result["tool_calls_per_case"], COSTS[stage])
                self.assertEqual(set(result["mean"]), {"auroc", "accuracy", "balanced_accuracy"})
                for metric, value in result["mean"].items():
                    self.assertTrue(0.0 <= value <= 1.0)
                    self.assertAlmostEqual(value, sum(
                        fold[metric] for fold in result["folds"].values()) / 5)
        self.assertEqual(knn["no_molecular"]["tool_calls_per_case"], 3)
        self.assertEqual(knn["with_molecular_seq"]["tool_calls_per_case"], 4)

    def test_unobserved_zero_and_unseen_nominal_are_distinct(self):
        field = "pm_stage_raw"
        encoder = FoldEncoder([{LOCATION: 1, field: 0}, {LOCATION: 3, field: 1}])
        self.assertNotEqual(encoder.encode({LOCATION: 1, field: None}),
                            encoder.encode({LOCATION: 1, field: 0}))
        self.assertNotEqual(encoder.encode({LOCATION: None, field: 0}),
                            encoder.encode({LOCATION: 2, field: 0}))
        self.assertEqual(encoder.levels, [1, 3])
        self.assertEqual(encoder.encode({LOCATION: 2, field: 0})[-4:], [0, 0, 1, 0])
        with self.assertRaises(VisibilityViolationError):
            fit_and_score({}, {"test": 1}, ["test"])

    def test_fit_uses_training_rows_only(self):
        rows = {
            "train_a": {LOCATION: 1, "pm_stage_raw": 0},
            "train_b": {LOCATION: 3, "pm_stage_raw": 1},
            "test_a": {LOCATION: 8, "pm_stage_raw": 99},
        }
        with patch("run_minimal_pilot_eval.FoldEncoder", wraps=FoldEncoder) as encoder:
            fit_and_score(rows, {"train_a": 0, "train_b": 1}, ["test_a"])
            encoder.assert_called_once_with([rows["train_a"], rows["train_b"]])

    def test_exact_metrics_and_os_censoring_boundary(self):
        result = binary_metrics([0, 0, 1, 1], [0.1, 0.5, 0.5, 0.7])
        self.assertEqual((result["auroc"], result["accuracy"], result["balanced_accuracy"]), (0.875, 0.75, 0.75))
        imbalanced = binary_metrics([0, 0, 0, 1], [0.2, 0.2, 0.2, 0.4])
        self.assertEqual((imbalanced["auroc"], imbalanced["accuracy"], imbalanced["balanced_accuracy"]),
                         (1.0, 0.75, 0.5))
        for event, months, expected in ((0, 59.9, None), (0, 60, 0), (1, 60, 1), (1, 60.1, 0)):
            self.assertIs(landmark_label(event, months), expected)

    def test_stage_visibility(self):
        case = self.store.list_patient_ids()[0]
        for task in (NRAS, OS):
            stages = stage_features(self.store, task, [case])
            for rows in stages.values():
                check_visible(self, rows[case], block_nras=task == NRAS)
            self.assertIsNone(stages[STAGES[0]][case]["pm_stage_raw"])
            self.assertIsNotNone(stages[STAGES[1]][case]["pm_stage_raw"])
            self.assertIsNone(stages[NO_MOL][case]["kras_status_raw"])
            self.assertIsNotNone(stages[WITH_MOL][case]["kras_status_raw"])


if __name__ == "__main__":
    unittest.main()
