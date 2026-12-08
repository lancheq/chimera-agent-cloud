"""Stdlib-only checks for the paired OS Fold 0 development harness."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import run_os_fold0_four_arm_study as study  # noqa: E402


class TestFourArmStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = study.NrasDataStore(ROOT)
        cls.cohort = study.load_cohort(ROOT, cls.store)
        cls.schema = study.validate_visibility(cls.store)
        cls.pid = next(iter(cls.cohort.eligible))
        cls.token = "os_f0_01"

    def ledger(self):
        return self.store.init_ledger(study.TASK, self.pid, case_token=self.token)

    def test_import_and_full_dry_run_with_site_packages_disabled(self):
        command = [sys.executable, "-B", "-S", "-c", (
            "import sys; from scripts import run_os_fold0_four_arm_study as study; "
            "assert not {'numpy', 'sklearn', 'transport'}.intersection(sys.modules); "
            "raise SystemExit(study.main(sys.argv[1:]))"
        )]
        with TemporaryDirectory(dir=ROOT) as path:
            result = subprocess.run([*command, "--dry-run", "--output-dir", path], cwd=ROOT,
                                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, "Dry pipeline failed")
            artifacts = {file.name: file.read_text(encoding="utf-8") for file in Path(path).iterdir()}
        self.assertEqual(set(artifacts), {"four_arm_summary.json", "four_arm_traces.jsonl", "OS_FOLD0_FOUR_ARM_REPORT.md"})
        texts = [*artifacts.values(), result.stdout, result.stderr]
        self.assertFalse(any(pid in text for text in texts for pid in self.cohort.all_ids))
        summary = json.loads(artifacts["four_arm_summary.json"])
        traces = [json.loads(line) for line in artifacts["four_arm_traces.jsonl"].splitlines()]
        self.assertTrue(summary["dry_run"])
        self.assertEqual(summary["budget"], 2)
        self.assertEqual(summary["predictor_reference_arm"], study.HGB)
        self.assertEqual(summary["all_eligible"]["n"], 46)
        self.assertEqual(summary["excluding_calendar_outliers"]["n"], 46)
        self.assertEqual(summary["train_calendar_outliers"], 2)
        self.assertEqual(len(traces), 230)
        self.assertEqual({row["case_token"] for row in traces}, {f"os_f0_{i:02d}" for i in range(1, 47)})
        self.assertTrue(all(row["returned_tools"] == 2 for row in traces))
        for token in {row["case_token"] for row in traces}:
            by_arm = {row["arm"]: row for row in traces if row["case_token"] == token}
            self.assertEqual(by_arm.keys(), set(study.ARMS))
            for arm in study.OVERRIDES.values():
                self.assertEqual(by_arm[arm]["requests"], 0)
                self.assertEqual(by_arm[arm]["observed_features"], by_arm[study.DIRECT]["observed_features"])
                self.assertEqual(by_arm[arm]["tool_events"], by_arm[study.DIRECT]["tool_events"])
            advisory = by_arm[study.PREDICTOR_REF]["reference_updates"]
            self.assertEqual([item["after_returned_tools"] for item in advisory], [1, 2])
            self.assertTrue(all("case_rag_reference" not in item for item in advisory))
            case_refs = by_arm[study.CASE_RAG]["reference_updates"]
            self.assertEqual([item["after_returned_tools"] for item in case_refs], [1, 2])
            self.assertTrue(all("predictor_reference" not in item for item in case_refs))
            self.assertTrue(all(len(item["case_rag_reference"]["neighbors"]) == 5 for item in case_refs))

    def test_default_dry_run_cannot_replace_live_artifacts(self):
        with patch.object(study, "write_artifacts") as write, patch("builtins.print"):
            self.assertEqual(study.main(["--dry-run", "--limit", "1"]), 0)
        outputs = write.call_args.args[0]
        self.assertTrue(all(path.parent.name == "os_fold0_four_arm_dry_run" for path in outputs))
        self.assertTrue(all(path.suffix != ".md" for path in outputs))

    def test_fold_partition_and_training_prefix_group_isolation(self):
        fold0 = self.cohort.fold0_all
        train = set(self.cohort.train)
        self.assertEqual(len(fold0), 65)
        self.assertEqual(len(train), 196)
        self.assertTrue(train.isdisjoint(fold0))
        self.assertTrue(set(self.cohort.eligible) <= fold0)
        self.assertTrue(self.cohort.outliers <= train)
        folds = study.cv_folds(ROOT, self.store.list_patient_ids())
        self.assertTrue(train <= {pid for _, _, ids in folds[1:] for pid in ids})
        with patch.object(self.store, "init_ledger", wraps=self.store.init_ledger) as init:
            rows = list(study.training_prefixes(self.store, self.cohort, self.schema))
            called_ids = {call.args[1] for call in init.call_args_list}
            self.assertTrue(called_ids == train)
        self.assertEqual(len(rows), 4 * len(train))
        for i in range(0, len(rows), 4):
            group = rows[i:i + 4]
            self.assertEqual(len({(y, index) for _, _, y, index in group}), 1)
            self.assertEqual([mask["tnm_stage_raw"] for _, mask, _, _ in group], [False, True, True, True])
            self.assertEqual([mask["braf_test_raw"] for _, mask, _, _ in group], [False, False, False, True])
        poisoned = replace(self.cohort, train={**self.cohort.train, self.pid: 1})
        with self.assertRaises(study.StudyError):
            list(study.training_prefixes(self.store, poisoned, self.schema))
        with self.assertRaises(study.StudyError):
            study.CaseReference(self.store, poisoned, 0.5)

    def test_predictor_receives_only_the_observed_scalar_ledger(self):
        score = Mock(return_value=0.3)
        predictors = study.Predictors(self.schema, {study.HGB: score})
        ledger = self.ledger()
        self.assertEqual(predictors.predict(study.HGB, ledger), 0.3)
        features, mask = score.call_args.args
        self.assertIsNone(features["tnm_stage_raw"])
        self.assertFalse(mask["tnm_stage_raw"])
        self.assertSetEqual({key for key, value in mask.items() if value}, set(ledger.observed_values()))
        self.assertTrue(all(not study.forbidden_field(key) for key in features))
        tools = study.NrasMcpToolbox(self.store, task_name=study.TASK)
        tools.call_tool("get_staging_info", patient_id=self.pid, ledger=ledger)
        predictors.predict(study.HGB, ledger)
        features, mask = score.call_args.args
        self.assertEqual(features["tnm_stage_raw"], ledger.observed_values()["tnm_stage_raw"])
        self.assertTrue(mask["tnm_stage_raw"])
        self.assertIsNone(features["braf_test_raw"])
        for key in (*study.FORBIDDEN, "os_future", "dfs_future", "organ_meta"):
            with self.subTest(field=key), self.assertRaises(study.StudyError):
                study.predictor_input(ledger, [*self.schema, key])
        ledger.observations["os_future"] = next(iter(ledger.observations.values()))
        with self.assertRaises(study.StudyError):
            predictors.predict(study.HGB, ledger)

    def test_case_rag_waits_for_clinical_return_and_uses_train_pool_only(self):
        ref = study.CaseReference(self.store, self.cohort, 0.3)
        self.assertTrue(set(ref.retriever.pool_ids) == set(self.cohort.train))
        self.assertTrue(ref.retriever.forbidden_eval_ids == self.cohort.fold0_all)
        calls = []
        retrieve = ref.retriever.retrieve

        def check_neighbors(*args, **kwargs):
            cases = retrieve(*args, **kwargs)
            self.assertTrue(all(row["neighbor_pool_id"] in self.cohort.train for row in cases))
            self.assertTrue(all(row["neighbor_pool_id"] not in self.cohort.fold0_all for row in cases))
            calls.append(1)
            return cases

        ref.retriever.retrieve = check_neighbors
        ledger = self.ledger()
        self.assertIsNone(ref.after_return(ledger))
        tools = study.NrasMcpToolbox(self.store, task_name=study.TASK)
        tools.call_tool("get_slide_index", patient_id=self.pid, ledger=ledger)
        self.assertIsNone(ref.after_return(ledger))
        self.assertEqual(calls, [])
        tools.call_tool("get_staging_info", patient_id=self.pid, ledger=ledger)
        result = ref.after_return(ledger)
        self.assertEqual(calls, [1])
        self.assertEqual(result["train_pool_60m_event_rate"], 0.3)
        self.assertEqual(len(result["neighbors"]), 5)
        for item in result["neighbors"]:
            self.assertIn("tnm_stage_raw", item["features"])
            self.assertNotIn("neighbor_pool_id", item)
            self.assertNotIn("perineural_invasion_raw", item["features"])
        ref.retriever.retrieve = Mock(return_value=[{"neighbor_pool_id": self.pid}])
        with self.assertRaises(study.StudyError):
            ref.after_return(ledger)

    def test_predictor_advisory_preserves_decision_authority_even_at_budget_zero(self):
        choice = {"action": "decision", "decision": study.NEGATIVE, "reported_decision": study.NEGATIVE,
                  "risk_probability": 0.2, "facts": []}
        backend = Mock()
        backend.ask.return_value = choice
        predictor = Mock(return_value=0.9)
        for budget in (0, 2):
            with self.subTest(budget=budget):
                backend.reset_mock()
                ep = study.run_episode(backend, self.store, self.pid, self.token, budget,
                                       predictor=predictor, dry_run=True)
                self.assertEqual(ep.decision, study.NEGATIVE)
                self.assertEqual(ep.probability, 0.2)
                self.assertEqual(backend.ask.call_count, 1 if budget == 0 else 2)
                view = backend.ask.call_args.args[0]
                self.assertEqual(view["predictor_reference"]["p_os_60m"], 0.9)
                self.assertEqual(view["available_tools"], [])
                self.assertIs(predictor.call_args.args[0], ep.ledger)

    def test_duplicate_guard_transitions_to_decision_without_dispatch(self):
        calls = [{"action": "tool", "tool": "get_staging_info"}] * 3
        backend = Mock()
        backend.ask.side_effect = calls
        ep = study.run_episode(backend, self.store, self.pid, self.token, 2, dry_run=True)
        self.assertEqual(backend.ask.call_count, 3)
        self.assertEqual(len(ep.ledger.tool_call_history), 1)
        self.assertEqual([event["status"] for event in ep.tool_events], ["RETURNED", "DUPLICATE", "DUPLICATE"])
        self.assertEqual(backend.ask.call_args.args[0]["available_tools"], [])
        self.assertEqual(ep.decision, study.UNKNOWN)
        self.assertEqual(ep.issue_types, ["invalid_terminal_response"])

    def test_mock_variant_selects_lr_and_skips_prompt_only_retrieval(self):
        summary, traces, _ = study.run_study(ROOT, budget=0, limit=2, exclude_outliers=True,
                                              predictor_arm=study.LR, dry_run=True)
        self.assertEqual(summary["predictor_reference_arm"], study.LR)
        self.assertEqual(summary["all_eligible"]["n"], 2)
        self.assertEqual(summary["excluding_calendar_outliers"]["n"], 2)
        rag = [row for row in traces if row["arm"] == study.CASE_RAG]
        self.assertTrue(all(row["reference_updates"] == [] for row in rag))

    def test_eval_outlier_filter_does_not_touch_fit_pool_or_renumber_tokens(self):
        cohort = replace(self.cohort, outliers=self.cohort.outliers | {self.pid})
        with patch.object(study, "load_cohort", return_value=cohort):
            options = {"budget": 0, "limit": None, "predictor_arm": study.HGB, "dry_run": True}
            all_summary, all_traces, _ = study.run_study(ROOT, exclude_outliers=False, **options)
            filtered, rows, _ = study.run_study(ROOT, exclude_outliers=True, **options)
        self.assertEqual(all_summary["all_eligible"]["n"], 46)
        self.assertEqual(all_summary["excluding_calendar_outliers"]["n"], 45)
        self.assertEqual(filtered["excluding_calendar_outliers"]["n"], 45)
        self.assertEqual(filtered["all_eligible"]["status"], "not_run_with_exclude_outliers")
        self.assertEqual(filtered["case_rag_pool_size"], all_summary["case_rag_pool_size"])
        self.assertEqual(rows, [row for row in all_traces if not row["calendar_outlier"]])

    def test_probability_and_paired_metrics(self):
        result = study.probability_metrics([0, 1, 0, 1], [0.1, 0.4, 0.4, 0.9])
        self.assertAlmostEqual(result["auroc"], 0.875)
        self.assertAlmostEqual(result["auprc"], 5 / 6)
        self.assertAlmostEqual(result["brier"], 0.135)
        self.assertAlmostEqual(result["ece5"], 0.1)
        edge_bins = study.probability_metrics([0, 1], [0.0, 1.0])
        self.assertEqual(edge_bins, {"auroc": 1.0, "auprc": 1.0, "brier": 0.0, "ece5": 0.0})
        self.assertIsNone(study.probability_metrics([1], [0.6])["auroc"])

        def row(i, y, decision, p):
            return {"case_token": f"os_f0_{i:02d}", "y": y, "decision": decision, "risk_probability": p,
                    "returned_tools": 1, "failed_tools": 0, "audit_issue_types": [],
                    "braf_hallucination": False, "requests": 1, "input_tokens": 2, "output_tokens": 3,
                    "wall_seconds": 0}

        direct = [row(1, 1, study.POSITIVE, 0.8), row(2, 1, study.NEGATIVE, 0.4),
                  row(3, 0, study.NEGATIVE, 0.2), row(4, 0, study.UNKNOWN, None)]
        arm = [row(1, 1, study.POSITIVE, 0.9), row(2, 1, study.POSITIVE, 0.7),
               row(3, 0, study.POSITIVE, 0.6), row(4, 0, study.UNKNOWN, None)]
        paired = study.paired_comparison(direct, list(reversed(arm)))
        self.assertEqual({k: v for k, v in paired.items() if k != "brier_delta"}, {
            "both_right": 1, "arm_only_right": 1, "direct_only_right": 1,
            "net_correct_delta": 0, "decision_flip_count": 2,
        })
        self.assertAlmostEqual(paired["brier_delta"], 0.005)
        with self.assertRaises(study.StudyError):
            study.paired_comparison(direct, [*arm[:-1], arm[0]])
        direct_metrics = study.metrics(direct)
        self.assertEqual(direct_metrics["abstain_unknown"], 1)
        self.assertEqual(direct_metrics["accuracy"], 0.5)
        self.assertEqual(direct_metrics["balanced_accuracy"], 0.5)
        self.assertAlmostEqual(direct_metrics["macro_f1"], (2 / 3 + 1 / 2) / 2)

    def test_model_controlled_identifiers_never_reach_trace_or_followup_view(self):
        tool = {"action": "tool", "tool": self.pid}
        final = {"action": "decision", "decision": study.NEGATIVE, "reported_decision": study.NEGATIVE,
                 "risk_probability": 0.2, "facts": [{"field": "patient_id", "value": self.pid}],
                 "reason": f"{self.pid} is BRAF mutated."}
        backend = Mock()
        backend.ask.side_effect = [tool, final]
        episode = study.run_episode(backend, self.store, self.pid, self.token, 2, dry_run=True)
        self.assertTrue(episode.braf)
        self.assertIn("fact_unseen", episode.issue_types)
        check_privacy = study.privacy_guard(self.cohort.all_ids)
        check_privacy(study.encode(study.trace(episode, study.DIRECT, 0, False)))
        check_privacy(study.encode(backend.ask.call_args.args[0]))
        with TemporaryDirectory(dir=ROOT) as output:
            path = Path(output) / "trace.jsonl"
            safe = Path(output) / "summary.json"
            with self.assertRaises(study.StudyError):
                study.write_artifacts({safe: "{}", path: study.encode(final)}, check_privacy)
            self.assertFalse(safe.exists())
            self.assertFalse(path.exists())

    def test_live_transport_contract_and_retry_accounting_with_stub(self):
        backend = Mock(model=study.MODEL["id"])
        backend.count.return_value = {"fits": True, "input_tokens": 12}
        response = {"usage": {"prompt_tokens": 12, "completion_tokens": 4}}
        backend.send.side_effect = [
            {**response, "choices": [{"finish_reason": "length"}]},
            {**response, "choices": [{"finish_reason": "stop", "message": {"content": '{"action":"decision"}'}}]},
        ]
        factory = Mock(return_value=backend)
        with patch.dict(sys.modules, {"transport": SimpleNamespace(Backend=factory)}):
            client = study.LiveBackend(study.privacy_guard(self.cohort.all_ids))
        usage = study.Usage()
        self.assertEqual(client.ask({"available_tools": []}, usage), {"action": "decision"})
        factory.assert_called_once_with(study.MODEL)
        request = backend.send.call_args.args[1]
        self.assertEqual(backend.send.call_args.args[0], "/v1/chat/completions")
        self.assertEqual(request["seed"], 319)
        self.assertEqual(request["temperature"], 0)
        self.assertFalse(request["chat_template_kwargs"]["enable_thinking"])
        self.assertEqual(request["max_tokens"], 1024)
        self.assertEqual(usage, study.Usage(requests=2, input_tokens=24, output_tokens=8))


if __name__ == "__main__":
    unittest.main()
