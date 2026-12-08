"""Task 04 protocol checks requiring only Python 3.9 standard library."""

import csv
import importlib.util
import io
import json
import re
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/run_task04_nras_selective_acquisition.py"
ARTIFACTS = ROOT / "experiments/task04_nras_applicability"

SPEC = importlib.util.spec_from_file_location("task04_selective_acquisition", SCRIPT)
task = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = task
SPEC.loader.exec_module(task)


class CohortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohorts, cls.audit = task.load_study(ROOT)

    def test_locked_folds_and_case_ids(self):
        expected = [(242, 69), (323, 165), (323, 165), (240, 69)]
        for cohort, (size, positives) in zip(self.cohorts, expected):
            with self.subTest(cohort=cohort.name):
                eval_once = set()
                self.assertEqual((len(cohort.cases), sum(c.label for c in cohort.cases)), (size, positives))
                for fold in range(5):
                    train, held = cohort.split(fold)
                    self.assertTrue(set(train).isdisjoint(held))
                    self.assertTrue(eval_once.isdisjoint(held))
                    self.assertEqual(set(train) | set(held), set(range(size)))
                    self.assertTrue(all(cohort.cases[i].fold == fold for i in held))
                    eval_once.update(held)
                self.assertEqual(eval_once, set(range(size)))
                prefix = "os_cv" if cohort.task == task.OS else "nras_cv"
                self.assertTrue(all(re.fullmatch(prefix + r"_\d{3}", c.key) for c in cohort.cases))
        with self.assertRaises(task.StudyError):
            task.check_disjoint(["a", "b"], ["b", "c"])

    def test_allowlist_and_blocked_tasks(self):
        self.assertEqual(self.audit["blocked"], {name: "BLOCKED" for name in task.BLOCKED})
        self.assertEqual(self.audit["ajcc_rule_violations"], 0)
        self.assertEqual(self.audit["ajcc_rows_checked"], 323)
        for cohort in self.cohorts:
            self.assertFalse(set(cohort.schema) & task.EXCLUDED)
            self.assertTrue(all(not f.startswith(("os_", "dfs_")) for f in cohort.schema))
            for case in cohort.cases:
                self.assertEqual(set(case.values), set(cohort.schema))
                if cohort.task == task.NRAS:
                    self.assertNotIn(task.NRAS_FIELD, case.values)
        self.assertNotIn(task.KRAS, self.cohorts[1].schema)
        with self.assertRaises(task.StudyError):
            task.allowed_schema(task.NRAS, (task.NRAS_FIELD,))
        with self.assertRaises(task.StudyError):
            task.allowed_schema(task.OS, ("os_months_raw",))

    def test_templates_balance_and_mask(self):
        cohort = self.cohorts[0]
        for fold in range(5):
            _, held = cohort.split(fold)
            counts = Counter(cohort.cases[i].template for i in held)
            self.assertEqual(set(counts), set(task.TEMPLATES))
            self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)
            for i in held:
                case = cohort.cases[i]
                snapshot = task.initial_ledger(case).observed_values()
                self.assertEqual(set(snapshot), set(task.BASE + task.TEMPLATES[case.template]))
                self.assertEqual(len(set(task.ATOMIC) - snapshot.keys()), 6)

    def test_landmark_boundaries(self):
        self.assertIsNone(task.landmark(0, 59.999))
        self.assertEqual(task.landmark(0, 60), 0)
        self.assertEqual(task.landmark(1, 60), 1)
        self.assertEqual(task.landmark(1, 60.001), 0)
        with self.assertRaises(task.StudyError):
            task.landmark(2, 59)


class AjccTests(unittest.TestCase):
    def test_stage_and_m_are_reciprocal_where_exact(self):
        self.assertEqual(task.implied_fields({task.TNM: 4}), {task.PM: 1})
        self.assertEqual(task.implied_fields({task.PM: 1}), {task.TNM: 4})
        self.assertNotIn(task.TNM, task.implied_fields({task.PM: 0}))
        self.assertEqual(task.implied_fields({task.TNM: 3}), {task.PM: 0})

    def test_node_and_deposit_implications(self):
        for stage in (1, 2):
            self.assertEqual(task.implied_fields({task.TNM: stage}),
                             {task.PN: 0, task.PM: 0, task.LN: 0, task.TD: 0})
        self.assertEqual(task.implied_fields({task.PN: 0}), {task.LN: 0, task.TD: 0})
        self.assertNotIn(task.TD, task.implied_fields({task.PN: 1, task.LN: 0}))
        self.assertFalse(task.compatible_worlds({task.PN: 1, task.LN: 0, task.TD: 0}))
        self.assertTrue(task.compatible_worlds({task.PN: 1, task.LN: 0, task.TD: 8}))
        with self.assertRaises(task.StudyError):
            task.implied_fields({task.PM: 1, task.TNM: 2})

    def test_live_redundant_access_is_counted_and_ledger_is_exact(self):
        cohort = task.load_study(ROOT)[0][0]
        case = next(c for c in cohort.cases if c.fold == 0 and c.template == "A")

        class ScriptedClient:
            def ask(self, ledger, remaining, finalize, usage):
                if finalize:
                    return {"probability": 0.25, "decision": task.LOW, "reason": "Test fixture.",
                            "decision_probability_consistent": True}
                self.assert_hidden(ledger, remaining)
                return {"action": f"ACQUIRE:{task.PM}", "reason": "Test fixture."}

            @staticmethod
            def assert_hidden(ledger, remaining):
                assert remaining == 1
                assert task.PM not in ledger.observed_values()

        trace = task.live_episode(ScriptedClient(), case, 1)
        self.assertEqual(trace["redundant_queries"], 1)
        self.assertEqual(trace["queries_used"], 1)
        self.assertEqual(set(trace["observation_ledger"]),
                         set(trace["initial_observations"]) | {task.PM})
        self.assertEqual(trace["provenance"][task.PM]["source"], "live_atomic_query")


class MetricTests(unittest.TestCase):
    def test_perfect_and_tied_predictions(self):
        perfect = task.metrics([0, 1, 0, 1], [0, 1, 0, 1])
        self.assertEqual(perfect, {"auroc": 1, "auprc": 1, "accuracy": 1, "brier": 0, "ece5": 0})
        tied = task.metrics([0, 0, 1, 1], [0.5] * 4)
        self.assertEqual(tied, {"auroc": 0.5, "auprc": 0.5, "accuracy": 0.5, "brier": 0.25, "ece5": 0})
        reverse = task.metrics([0, 1], [1, 0], decisions=[-1, -1])
        self.assertEqual(reverse["auroc"], 0)
        self.assertEqual(reverse["accuracy"], 0)
        self.assertEqual(reverse["brier"], 1)
        self.assertEqual(reverse["auprc"], 0.5)

    def test_ece_grouping_and_invalid_probability(self):
        result = task.metrics([0, 1, 1, 0], [0.1, 0.2, 0.7, 0.7])
        self.assertAlmostEqual(result["ece5"], (0.1 + 0.8 + 0.4) / 4)
        with self.assertRaises(task.StudyError):
            task.metrics([0, 1], [float("nan"), 0.25])


class ArtifactsTests(unittest.TestCase):
    def test_stdlib_dry_run_and_generated_privacy(self):
        command = [sys.executable, "-B", "-S", str(SCRIPT), "--dry-run"]
        run = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=True, timeout=30)
        repeat = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=True, timeout=30)
        self.assertEqual(run.stdout, repeat.stdout)
        self.assertFalse(run.stderr)
        payload = task.dry_run()
        self.assertEqual(set(payload), {"summary", "curves", "traces"})
        for output in payload.values():
            self.assertIsNone(task.RAW_ID.search(output))
        self.assertEqual(run.stdout.strip(), payload["summary"])
        summary = json.loads(run.stdout)
        self.assertEqual(summary["mode"], "stdlib_dry_run_mock")
        self.assertEqual(summary["live_fixture_n"], 46)
        self.assertEqual(summary["fixture_episodes"], 184)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(payload["curves"])))), 1)
        traces = [json.loads(line) for line in payload["traces"].splitlines()]
        self.assertEqual(Counter(row["budget"] for row in traces), {0: 46, 1: 46, 2: 46, "full": 46})
        self.assertEqual({row["case_id"] for row in traces}, {f"os_f0_{i:02d}" for i in range(1, 47)})
        self.assertTrue(all(row["redundant_queries"] == 0 for row in traces))

    def test_privacy_guard_rejects_raw_id_shape(self):
        example = "-".join(("2000", "99999"))
        with self.assertRaises(task.StudyError):
            task.encode({"accidental": example})

    def test_full_artifact_privacy_and_consistency_if_present(self):
        paths = [ARTIFACTS / f for f in ("task04_summary.json", "task04_curves.csv", "task04_live35b_traces.jsonl")]
        paths.append(ROOT / "reports/TASK04_NRAS_SELECTIVE_ACQUISITION_REPORT.md")
        if not any(path.exists() for path in paths):
            return  # The mock test above exercises generated privacy on a clean checkout.
        self.assertTrue(all(path.is_file() for path in paths))
        payloads = [path.read_text(encoding="utf-8") for path in paths]
        for content in payloads:
            self.assertIsNone(task.RAW_ID.search(content))
        summary = json.loads(payloads[0])
        self.assertEqual(summary["mode"], "full_live")
        self.assertEqual(summary["live_fold0"]["n"], 46)
        self.assertEqual(summary["live_fold0"]["train_n"], 196)
        for cohort in summary["cohorts"].values():
            for fold in cohort["folds"]:
                self.assertTrue(fold["disjoint"])
                for inner in fold["inner_group_splits"]:
                    self.assertEqual(inner["train"] + inner["validation"], fold["train"])
                self.assertEqual(sum(s["validation"] for s in fold["inner_group_splits"]), fold["train"])
        rows = list(csv.DictReader(io.StringIO(payloads[1])))
        self.assertTrue(all(int(row["repetitions"]) == 20 for row in rows if row["policy"].startswith("random_")))
        for model in task.MODELS:
            cold = [r for r in rows if r["study"] == "os_prognosis_cold"
                    and r["model"] == model and r["policy"] == task.COLD_POLICIES["global"]]
            self.assertEqual({int(r["budget"]) for r in cold}, set(range(10)))
        traces = [json.loads(row) for row in payloads[2].splitlines()]
        self.assertEqual(Counter(t["budget"] for t in traces), {0: 46, 1: 46, 2: 46, "full": 46})
        for trace in traces:
            observed = set(trace["initial_observations"]) | {s["field"] for s in trace["steps"] if "field" in s}
            self.assertEqual(observed, set(trace["observation_ledger"]))
            self.assertEqual(set(trace["calibrated_predictor_probabilities"]), set(task.MODELS))
            self.assertLessEqual(trace["redundant_queries"], trace["queries_used"])


if __name__ == "__main__":
    unittest.main()
