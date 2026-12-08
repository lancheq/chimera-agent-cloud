import ast
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts/run_task06_proof_loop_and_t1_counterfactual.py"
MODULE = ROOT / "src/thesis_methods/neurosymbolic_loop.py"
DEST = ROOT / "experiments/task06_proof_and_t1_counterfactual"
TRACES = DEST / "task06_proof_ablation_traces.jsonl"
HISTORICAL = DEST / "task06_real_t1_91_counterfactual.json"
SUMMARY = DEST / "task06_summary.json"
REPORT = ROOT / "reports/TASK06_PROOF_SELF_CORRECTION_AND_REAL_T1_COUNTERFACTUAL_REPORT.md"

sys.path.insert(0, str(ROOT / "src"))
from thesis_methods import neurosymbolic_loop as loop


class ProofContractTests(unittest.TestCase):
    def test_feedback_does_not_contain_any_decision_label(self):
        for count in range(len(loop.FEEDBACK) + 1):
            for subset in itertools.combinations(loop.FEEDBACK, count):
                feedback = loop.counterexample_feedback(subset)
                for label in loop.ACTIONS:
                    self.assertNotIn(label, feedback)
        view = {"context": "INITIAL_DIAGNOSTIC", "facts": {"pirads": 5}}
        expected = loop.expectations(view)["proof"]
        candidate = dict(expected, decision="MRI_FIRST", reason_direction="workup")
        self.assertEqual(expected["decision"], "BIOPSY")
        codes = loop.violations(candidate, expected)
        self.assertIn("A1", codes)
        self.assertNotIn(expected["decision"], loop.counterexample_feedback(codes))

    def test_proof_first_places_decision_last(self):
        required = [
            "mri_status_in_ledger",
            "population_pathway",
            "pro_sampling_branch_state",
            "recommendation_strength",
            "non_sampling_or_omission_branch_state",
            "has_unrecoverable_blocking_unknown_or_conflict",
            "reason_direction",
            "decision",
        ]
        first = loop.schema()
        decision_first = loop.schema(False)
        self.assertEqual(list(first["properties"]), required)
        self.assertEqual(first["required"], required)
        self.assertEqual(list(decision_first["properties"]), ["decision", *required[:-1]])
        prove = loop.expectations({"context": "INITIAL_DIAGNOSTIC", "facts": {"pirads": 4}})["proof"]
        self.assertEqual(loop.violations(prove, prove), [])
        wrong_order = {field: prove[field] for field in decision_first["required"]}
        self.assertIn("A0", loop.violations(wrong_order, prove))

    def test_strength_and_management_preconditions(self):
        positive = {"context": "INITIAL_DIAGNOSTIC", "facts": {"pirads": 4}}
        self.assertEqual(loop.expectations(positive)["proof"]["decision"], "BIOPSY")
        self.assertEqual(loop.expectations(positive, literal=True)["proof"]["decision"], "CONSIDER_BIOPSY")
        weak = {"context": "INITIAL_DIAGNOSTIC", "facts": {"pirads": 3, "psad": 0.10}}
        self.assertEqual(loop.expectations(weak)["proof"]["recommendation_strength"], "WEAK_DISCRETIONARY")
        low = {"context": "INITIAL_DIAGNOSTIC", "facts": {"pirads": 3, "psad": 0.09,
                                                         "dre_suspicious": False}}
        self.assertEqual(loop.expectations(low)["proof"]["decision"], "UNKNOWN")
        management = {"context": "known_cancer", "facts": {"prior_gleason_grade": 4}}
        self.assertEqual(loop.expectations(management)["proof"]["decision"], "UNKNOWN")
        management["facts"]["management_changing_indication"] = False
        self.assertEqual(loop.expectations(management)["proof"]["decision"], "NO_REPEAT_DIAGNOSTIC_BIOPSY")

    def test_only_residual_endpoint_is_replaced(self):
        view = {"context": "INITIAL_DIAGNOSTIC", "facts": {"pirads": 5}}
        audit = loop.expectations(view)
        expected = audit["proof"]
        bad = dict(expected, decision="MRI_FIRST", reason_direction="workup")
        queries = []

        def model(messages, proof_first):
            queries.append(messages)
            return (bad if len(queries) == 1 else expected), {"simulated": True}

        history = loop.run_loop(model, view, audit, rounds=2)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["response"]["decision"], "MRI_FIRST")
        self.assertFalse(loop.endpoints(history, expected)["fallback"])
        self.assertNotIn(expected["decision"], queries[1][-1]["content"])
        residual = loop.run_loop(lambda *_: (bad, {}), view, audit, rounds=2)
        self.assertEqual(len(residual), 3)
        self.assertEqual(loop.endpoints(residual, expected), {
            "raw": "MRI_FIRST", "with_safety_net": "BIOPSY", "converged": False,
            "fallback": True, "action_changed": True,
        })


class ReproductionTests(unittest.TestCase):
    def test_dry_run_on_python39_standard_library_without_history(self):
        for path in (MODULE, RUNNER, Path(__file__)):
            ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 9))
        python = (os.environ.get("TASK06_PYTHON39") or shutil.which("python3.9") or sys.executable)
        with tempfile.TemporaryDirectory() as directory:
            # Only the new digests and runtime source needed by the runner are
            # present. Existing historical scripts and experiment files are absent.
            sandbox = Path(directory)
            runner = sandbox / "scripts" / RUNNER.name
            runner.parent.mkdir()
            shutil.copy2(RUNNER, runner)
            shutil.copytree(ROOT / "src/thesis_methods", sandbox / "src/thesis_methods",
                            ignore=shutil.ignore_patterns("__pycache__"))
            data = sandbox / "experiments" / DEST.name
            data.mkdir(parents=True)
            for artifact in (TRACES, HISTORICAL):
                shutil.copy2(artifact, data / artifact.name)
            missing_history = sandbox / "no-historical-mount"
            completed = subprocess.run(
                [python, "-B", "-S", str(runner), "--dry-run", "--history-root", str(missing_history)],
                cwd=sandbox, text=True, encoding="utf-8", capture_output=True, timeout=30, check=True,
            )
            self.assertEqual(json.loads(completed.stdout), {
                "mode": "dry-run", "simulated": True, "proof_cases": 75,
                "historical_cases": 91, "network_requests": 0,
            })
            self.assertFalse(missing_history.exists())

    def test_no_privacy_patterns_in_any_task06_artifact(self):
        private = re.compile(r"\d{4}-\d{5}|\bM[\s._-]*R[\s._-]*N\b", re.I)
        for path in (MODULE, RUNNER, TRACES, HISTORICAL, SUMMARY, REPORT, Path(__file__)):
            with self.subTest(artifact=path.name):
                self.assertFalse(bool(private.search(path.read_text(encoding="utf-8"))),
                                 "Identifier pattern detected")

    def test_completed_panels_live_receipts_and_certificate_boundary(self):
        traces = [json.loads(line) for line in TRACES.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(traces), 150)
        self.assertEqual(len({(row["case"]["case_id"], row["model"]) for row in traces}), 150)
        for row in traces:
            self.assertEqual(row["mode"], "live")
            results = row["result"]
            self.assertFalse(any(results["arms"][arm]["fallback"] for arm in loop.ARMS[:4]))
            for attempt in results["proof_first_rounds"]:
                self.assertIn("prompt_tokens", attempt["receipt"])
                if attempt["response"] is not None:
                    self.assertEqual(next(reversed(attempt["response"])), "decision")
        historical = json.loads(HISTORICAL.read_text(encoding="utf-8"))
        self.assertEqual(historical["mode"], "live")
        self.assertEqual(len(historical["cases"]), 91)
        self.assertEqual(sum(row["digest"]["union_error_case"] for row in historical["cases"]), 32)
        self.assertEqual(sum(row["digest"]["historical_E1"] for row in historical["cases"]), 9)
        for row in historical["cases"]:
            self.assertEqual(set(row["models"]), set(loop.MODELS))
            digest = row["digest"]
            restricted, targeted, full = digest["views"].values()
            self.assertEqual(restricted["archive_queries"], {})
            self.assertTrue(set(restricted["present_sections"]) <= {
                "radiology_report", "psa_trend", "laboratory_results",
            })
            self.assertEqual(set(targeted["archive_queries"]), set(digest["m3_certificates"]))
            self.assertEqual(set(full["archive_queries"]), {"N", "B", "L"})
            for code, acquisition in targeted["archive_queries"].items():
                self.assertEqual(acquisition, full["archive_queries"][code])
            for certificate in digest["m3_certificates"].values():
                self.assertEqual(certificate["classification"], "DECISION_IMPACTING_MISSING")
                self.assertEqual(set(certificate["fields"]), set(certificate["counterfactual_witnesses"]))


if __name__ == "__main__":
    unittest.main()
