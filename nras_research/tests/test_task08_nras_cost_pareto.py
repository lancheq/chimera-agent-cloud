"""Task 08 cohort, acquisition, transport, and artifact regression checks."""

import csv
import json
import random
import re
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/run_task08_nras_cost_sensitive_pareto.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent))
import run_task08_nras_cost_sensitive_pareto as task


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.primary, cls.sensitivity, cls.audit = task.load_os()

    def test_fold_isolation_and_approved_features(self):
        for cohort, n in ((self.primary, 242), (self.sensitivity, 240)):
            self.assertEqual((len(cohort.cases), sum(case.label for case in cohort.cases)), (n, 69))
            held_all = set()
            for fold in range(5):
                train, evaluation = cohort.split(fold)
                train_ids = {cohort.cases[i].key for i in train}
                eval_ids = {cohort.cases[i].key for i in evaluation}
                self.assertTrue(train_ids.isdisjoint(eval_ids))
                self.assertTrue(held_all.isdisjoint(eval_ids))
                held_all.update(eval_ids)
            self.assertEqual(held_all, {case.key for case in cohort.cases})
            self.assertEqual(len(cohort.schema), 13)
            self.assertTrue(set(cohort.schema).isdisjoint(task.t04.EXCLUDED))
            self.assertFalse(any(f.startswith(("os_", "dfs_")) for f in cohort.schema))
        self.assertEqual(self.audit["blocked"], {name: "BLOCKED" for name in task.t04.BLOCKED})

    def test_templates_have_no_molecular_result(self):
        for case in self.primary.cases:
            fields = task.start_fields(case, True)
            self.assertIn(len(fields) - len(task.t04.BASE), (2, 3))
            self.assertTrue(set(fields).isdisjoint(task.MOLECULAR))
        self.assertEqual(Counter(c.template for c in self.primary.cases if c.fold == 0),
                         {"A": 12, "B": 12, "C": 11, "D": 11})

    def test_fixed_and_random_budget_invariants(self):
        order = tuple(reversed(task.t04.ATOMIC))
        for case in self.primary.cases[::8]:
            for partial in (False, True):
                for rho in task.MULTIPLIERS:
                    price = task.costs(rho)
                    for budget in range(8 + 2 * rho):
                        for dedup, rng in ((False, None), (True, None), (False, random.Random(319))):
                            actions, cost, waste, final = task.fixed_actions(
                                case, budget, rho, partial, order, dedup, rng)
                            self.assertEqual(cost, sum(price[field] for field in actions))
                            self.assertLessEqual(cost, budget)
                            self.assertLessEqual(waste, cost)
                            self.assertEqual(len(actions), len(set(actions)))
                            self.assertTrue(set(task.start_fields(case, partial)).isdisjoint(actions))
                            self.assertEqual(set(final), set(task.start_fields(case, partial)) | set(actions))
                            if dedup:
                                self.assertEqual(waste, 0)
        example = self.primary.cases[0]
        actions, cost, _, _ = task.fixed_actions(example, 1, 5, False, order)
        self.assertEqual(cost, 1)
        self.assertIn(actions[0], task.ROUTINE)

    def test_live_molecular_purchase_uses_five_units_and_waste_is_exact(self):
        case = next(case for case in self.primary.cases if case.fold == 0 and case.template == "A")

        class ScriptedClient:
            def ask(self, visible, remaining, finalize, usage):
                if finalize:
                    self.remaining = remaining
                    return {"risk_probability": 0.25, "reason": "fixture"}
                eligible = task.affordable_fields(visible, remaining)
                field = task.t04.KRAS if remaining == 6 else task.t04.PM
                assert field in eligible
                if remaining == 1:
                    assert task.t04.NRAS_FIELD not in eligible
                return {"action": f"ACQUIRE:{field}", "reason": "fixture"}

        client = ScriptedClient()
        trace = task.live_episode(client, case, next(iter(task.LIVE_MODELS)))
        self.assertEqual(trace["realized_cost"], 6)
        self.assertEqual(trace["ajcc_waste_cost"], 1)
        self.assertEqual(client.remaining, 0)
        self.assertTrue(trace["molecular_assay_ordered"])
        task.validate_trace(trace, case)
        with self.assertRaises(task.t04.StudyError):
            task.validate_trace({**trace, "realized_cost": 7}, case)

    def test_live_request_contract_and_per_call_lock(self):
        _, model = next(iter(task.LIVE_MODELS.values()))
        payload = task.request_payload(model, {task.t04.TNM: 4}, 1, False)
        self.assertEqual(payload["temperature"], 0)
        self.assertEqual(payload["seed"], 319)
        self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
        response_format = payload["response_format"]
        self.assertEqual(response_format["type"], "json_schema")
        allowed = response_format["json_schema"]["schema"]["properties"]["action"]["enum"]
        self.assertIn(f"ACQUIRE:{task.t04.PM}", allowed)
        self.assertNotIn(f"ACQUIRE:{task.t04.NRAS_FIELD}", allowed)
        self.assertNotIn(f"ACQUIRE:{task.t04.TNM}", allowed)
        lock, opener = MagicMock(), MagicMock()
        timeline = []
        lock.open.return_value.__enter__.return_value = lock
        opener.open.return_value.__enter__.return_value.read.side_effect = (
            lambda: timeline.append("read") or b"{}")
        with patch.object(task, "LOCK", lock), patch.object(task.fcntl, "flock") as flock, \
                patch.object(task.urllib.request, "build_opener", return_value=opener):
            flock.side_effect = lambda handle, mode: timeline.append(mode)
            self.assertEqual(task.locked_http("http://127.0.0.1:8765/v1/chat/completions", payload), b"{}")
        self.assertEqual(timeline, [task.fcntl.LOCK_EX, "read", task.fcntl.LOCK_UN])
        opener.open.assert_called_once()

    def test_stdlib_dry_run(self):
        command = [sys.executable, "-I", "-B", "-S", str(SCRIPT), "--dry-run"]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True, timeout=20)
        self.assertEqual(result.stderr, "")
        dry = json.loads(result.stdout)
        self.assertEqual((dry["os_cases"], dry["sensitivity_cases"], dry["fold0_cases"]), (242, 240, 46))
        self.assertEqual(dry["mock_live_episodes"], 92)
        self.assertFalse(dry["uses_network"])
        self.assertFalse(dry["writes_artifacts"])
        self.assertIsNone(re.search(r"\d{4}-\d{5}", result.stdout))


class ArtifactTests(unittest.TestCase):
    def test_zero_raw_identifiers_and_fold_audit(self):
        for path in (task.OUT / "task08_cost_curves.csv", task.TRACE,
                     task.OUT / "task08_summary.json", task.REPORT):
            with self.subTest(name=path.name):
                content = path.read_text(encoding="utf-8")
                self.assertIsNone(re.search(r"\d{4}-\d{5}", content), "Raw identifier pattern in artifact")
        summary = json.loads((task.OUT / "task08_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["protocol"]["bootstrap_replicates"], 2000)
        for folds in summary["fold_audit"].values():
            covered = set()
            for fold in folds.values():
                train, evaluation = set(fold["train_ids"]), set(fold["eval_ids"])
                self.assertTrue(train.isdisjoint(evaluation))
                self.assertTrue(covered.isdisjoint(evaluation))
                covered.update(evaluation)
                inner_valid = set()
                for inner in fold["inner_partitions"]:
                    fit, valid = set(inner["fit_ids"]), set(inner["eval_ids"])
                    self.assertEqual(inner["platt_inner_folds"], 3)
                    self.assertTrue(fit.isdisjoint(valid))
                    self.assertTrue(evaluation.isdisjoint(fit | valid))
                    self.assertEqual(fit | valid, train)
                    self.assertTrue(valid.isdisjoint(inner_valid))
                    inner_valid.update(valid)
                self.assertEqual(inner_valid, train)
            self.assertTrue(all(re.fullmatch(r"os_cv_\d{3}", key) for key in covered))

    def test_measured_rows_and_live_traces_respect_budget(self):
        cohort, _, _ = task.load_os()
        fold0 = [case for case in cohort.cases if case.fold == 0]
        traces = task.read_live(fold0, complete=True)
        self.assertEqual(len(traces), 92)
        self.assertEqual(len({i for _, i in traces}), 46)
        self.assertTrue(all(re.fullmatch(r"os_f0_\d{2}", i) for _, i in traces))
        with (task.OUT / "task08_cost_curves.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual({row["experiment"] for row in rows}, {"8A", "8B"})
        self.assertEqual({int(row["rho"]) for row in rows}, {1, 5, 10})
        for row in rows:
            nominal = row["nominal_budget"]
            if nominal.isnumeric():
                self.assertLessEqual(float(row["mean_cost"]), int(nominal) + 1e-12)
            self.assertLessEqual(float(row["ajcc_waste_cost_mean"]), float(row["mean_cost"]) + 1e-12)
            self.assertLessEqual(float(row["molecular_order_rate"]), 1)
            self.assertGreaterEqual(float(row["molecular_order_rate"]), 0)
        curves = [row for row in rows if row["experiment"] == "8A" and row["policy"] == task.RANDOM]
        for rho in task.MULTIPLIERS:
            self.assertEqual({int(row["nominal_budget"]) for row in curves if int(row["rho"]) == rho},
                             set(range(8 + 2 * rho)))
        self.assertTrue(all(int(row["repetitions"]) == 20 for row in curves))


if __name__ == "__main__":
    unittest.main()
