"""Offline and artifact checks for Task 05."""

import fcntl
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
CLI = ROOT / "scripts/run_task05_prose_and_scale_study.py"
SPEC = importlib.util.spec_from_file_location("task05_runner", CLI)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)

from thesis_methods.defect_detectors import MRN, RAW_ID
from thesis_methods.guideline_engine import BIOPSY, CONSIDER, DEFER
from thesis_methods.prose_benchmark import (
    FIELDS, REPORT_KEYS, STRATA, ProseBroker, agent_case, eligible_tools,
    engine_view, grounded_facts, safe_json, text_only_64, verify_benchmark, verify_quotes,
)
from thesis_methods.recovery_redecision import branch_proof


class TextOnly64Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = text_only_64()

    def test_reference_reproduces_all_64(self):
        self.assertEqual(verify_benchmark(self.cases), 64)
        self.assertEqual([sum(row["stratum"] == label for row in self.cases) for label in STRATA],
                         [16, 16, 16, 16])
        for case in self.cases:
            for report in (*case["initial_notes"], *case["retrievable_reports"].values()):
                if case["stratum"] == STRATA[0]:
                    self.assertIsNone(re.search(r"\b(?:PSAD|PSA density)\b", report["prose_text"], re.I))

    def test_public_projection_and_every_arm_prompt_are_prose_only(self):
        seen = []

        def complete(prompt, record, schema, max_tokens):
            seen.append(json.loads(safe_json(record)))
            self.assertNotIn("eval_ground_truth", prompt)
            return runner.OfflineCompletion()(prompt, record, schema, max_tokens)

        for case in self.cases:
            public = agent_case(case)
            self.assertEqual(set(public), {"initial_notes", "retrievable_reports"})
            broker = ProseBroker(public)
            permitted = broker.options()
            self.assertFalse(broker.fetch("tool_outside_permissions"))
            self.assertEqual(broker.model_view()["documents"], public["initial_notes"])
            if permitted:
                self.assertNotIn(public["retrievable_reports"][permitted[0]], broker.documents)
                self.assertTrue(broker.fetch(permitted[0]))
                self.assertEqual(broker.documents[-1], public["retrievable_reports"][permitted[0]])
                self.assertFalse(broker.fetch(permitted[0]))
            runner.fixed_tree(public)
            plain = runner.react(public, complete)
            runner.react(public, complete, plain)
            runner.fixed_tree(public, complete)
            runner.proposed(public, complete)
        self.assertGreater(len(seen), 256)
        for record in seen:
            self.assertTrue(set(record) <= {"documents", "authorized_tools", "slot_vocabulary",
                                            "branch_vocabulary", "prior_judgment"})
            self.assertEqual(record["slot_vocabulary"], list(FIELDS))
            for document in record["documents"]:
                self.assertEqual(set(document), set(REPORT_KEYS))
                self.assertTrue(all(type(item) is str for item in document.values()))
            if "prior_judgment" in record:
                self.assertEqual(set(record["prior_judgment"]), {"decision", "reason"})

    def test_quote_grounding_rejects_absent_fabricated_and_negated_claims(self):
        documents = [
            {"report_id": "R1", "doc_type": "laboratory", "observed_date": "2026-02-10",
             "prose_text": "Total serum PSA measured at 7.9 ug/L."},
            {"report_id": "R2", "doc_type": "family interview", "observed_date": "2026-02-12",
             "prose_text": "No family history of prostate cancer. He denies his brother had prostate cancer."},
            {"report_id": "R3", "doc_type": "clinic", "observed_date": "2026-02-12",
             "prose_text": "Outside GP queried asymmetry. Today's rectal examination: smooth gland, no nodule."},
            {"report_id": "R4", "doc_type": "clinical background", "observed_date": "2026-02-12",
             "prose_text": "Biological father's prostate cancer history is unobtainable due to closed adoption."},
        ]
        groups = [
            {"report_id": "R1", "evidence_quote": documents[0]["prose_text"], "readings": ["psa_ng_ml=7.9", "psa_ng_ml=9.7"]},
            {"report_id": "R1", "evidence_quote": "Total PSA was 7.9 ug/L", "readings": ["psa_ng_ml=7.9"]},
            {"report_id": "R2", "evidence_quote": "No family history of prostate cancer", "readings": ["family_history=true", "family_history=false"]},
            {"report_id": "R2", "evidence_quote": "his brother had prostate cancer", "readings": ["family_history=true"]},
            {"report_id": "R3", "evidence_quote": "Outside GP queried asymmetry", "readings": ["dre_suspicious=true"]},
            {"report_id": "R4", "evidence_quote": documents[3]["prose_text"], "readings": ["family_history=false"]},
            {"report_id": "HIDDEN", "evidence_quote": "Whole-gland volume 38 cc.", "readings": ["prostate_volume_ml=38"]},
        ]
        valid, rejected = verify_quotes(groups, documents)
        self.assertEqual([(item["field"], item["reading"]) for item in valid],
                         [("psa_ng_ml", 7.9), ("family_history", False)])
        self.assertCountEqual([row["reason"] for row in rejected],
                              ["reading_not_supported_by_quote"] * 5
                              + ["quote_not_verbatim", "report_not_delivered"])
        self.assertNotIn("psad", grounded_facts(valid, documents)[0])

    def test_arithmetic_threshold_and_component_impact(self):
        public = agent_case(self.cases[0])
        broker = ProseBroker(public)
        base = {"pirads": 2, "mri_available": True, "dre_suspicious": False,
                "family_history": False, "psa_ng_ml": 6.84}
        options, details = eligible_tools(base, broker.options())
        self.assertEqual(options, ["get_volume_worksheet"])
        self.assertEqual(details[options[0]], ["prostate_volume_ml"])
        self.assertEqual(eligible_tools({**base, "pirads": 5}, broker.options()), ([], {}))
        self.assertTrue(broker.fetch(options[0]))
        by_id = {doc["doc_type"]: doc for doc in broker.documents}
        lab, worksheet = by_id["chemistry laboratory"], by_id["prostate measurement worksheet"]
        accepted, rejected = verify_quotes([
            {"report_id": lab["report_id"], "evidence_quote": "Total serum PSA measured at 6.84 ng/mL.",
             "readings": ["psa_ng_ml=6.84"]},
            {"report_id": worksheet["report_id"], "evidence_quote": "Ellipsoid prostate volume estimated at 64 mL.",
             "readings": ["prostate_volume_ml=64"]},
        ], broker.documents)
        self.assertEqual(rejected, [])
        facts, derived = grounded_facts(accepted, broker.documents)
        self.assertEqual(facts["psad"], .1069)
        self.assertEqual(derived["psad"], .1069)
        self.assertEqual(branch_proof(engine_view({**base, **facts}))["action"], DEFER)
        self.assertEqual(branch_proof(engine_view({**base, "psad": .20}))["action"], CONSIDER)
        self.assertEqual(branch_proof(engine_view({**base, "pirads": 5}))["action"], BIOPSY)

    def test_contemporaneous_conflict_and_dated_series(self):
        p4 = agent_case(self.cases[48])
        documents = p4["initial_notes"]
        radiology = [doc for doc in documents if "radiology" in doc["doc_type"]]
        accepted, rejected = verify_quotes([
            {"report_id": radiology[0]["report_id"], "evidence_quote": "Overall PI-RADS v2.1 score 2.",
             "readings": ["pirads=2"]},
            {"report_id": radiology[1]["report_id"], "evidence_quote": "upgraded to PI-RADS 4.",
             "readings": ["pirads=4"]},
        ], documents)
        self.assertEqual(rejected, [])
        facts, _ = grounded_facts(accepted, documents)
        self.assertEqual(facts["pirads"], [2, 4])
        proof = branch_proof(engine_view({**facts, "psad": .084, "dre_suspicious": False,
                                          "family_history": False}))
        self.assertEqual(proof["action"], "UNKNOWN")
        self.assertIn("pirads", proof["conflicts"])
        series = {"report_id": "S1", "doc_type": "lab", "observed_date": "2026-02-12",
                  "prose_text": "Total PSA on Jan 2025 was 23.5 ng/mL, and on Jan 2026 was 21.0 ng/mL."}
        accepted, rejected = verify_quotes([
            {"report_id": "S1", "evidence_quote": series["prose_text"],
             "readings": ["psa_series=2025-01=23.5", "psa_series=2026-01=21", "psa_ng_ml=23.5"]},
        ], [series])
        facts, derived = grounded_facts(accepted, [series])
        self.assertEqual(len(rejected), 1)
        self.assertEqual(facts["psa_series"], ["2025-01=23.5", "2026-01=21"])
        self.assertEqual(derived["psa_doubling_time"], 3)
        self.assertEqual(derived["psa_ng_ml"], 21)

    def test_local_transport_locks_each_http_call_and_pins_configuration(self):
        with TemporaryDirectory(dir="/tmp") as directory:
            lock_path = Path(directory) / "gpu.lock"
            for scale, (address, model) in runner.MODELS.items():
                completion = runner.LocalCompletion(scale)

                def response(request, timeout):
                    del timeout
                    self.assertEqual(request.full_url, address + "/v1/chat/completions")
                    payload = json.loads(request.data)
                    self.assertEqual(payload["model"], model)
                    self.assertEqual(payload["temperature"], 0)
                    self.assertEqual(payload["seed"], 319)
                    self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
                    self.assertEqual(payload["response_format"]["type"], "json_schema")
                    with lock_path.open("a+b") as second_descriptor:
                        with self.assertRaises(BlockingIOError):
                            fcntl.flock(second_descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return io.BytesIO(json.dumps({
                        "model": model, "usage": {"prompt_tokens": 8, "completion_tokens": 3},
                        "choices": [{"finish_reason": "stop", "message": {"content": '{"facts":{}}'}}],
                    }).encode())

                with patch.object(runner, "LOCK", lock_path), patch.object(completion.opener, "open", response):
                    answer, charge = completion(runner.TREE, {"documents": []}, runner.TREE_SCHEMA, 32)
                with lock_path.open("a+b") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(lock, fcntl.LOCK_UN)
                self.assertEqual(answer, {"facts": {}})
                self.assertEqual((charge["requests"], charge["input_tokens"], charge["output_tokens"]), (1, 8, 3))

    def test_cli_dry_run_uses_stdlib_and_checks_full_factorial(self):
        call = subprocess.run([sys.executable, "-S", str(CLI), "--dry-run"], cwd=ROOT,
                              check=True, capture_output=True, text=True, timeout=30)
        result = json.loads(call.stdout)
        self.assertTrue(result["simulated"])
        self.assertEqual(result["reference_consistency"], {"matched": 64, "total": 64})
        self.assertEqual(result["episodes"], {"model_free": 64, "llm": 512, "total": 576})
        self.assertEqual(result["distinct_live_cost"]["requests"], 0)

    def test_synthetic_ids_and_privacy_scan(self):
        pattern = re.compile(r"PROSE-P[1-4]-(?:0[1-9]|1[0-6])")
        self.assertTrue(all(pattern.fullmatch(case["case_id"]) for case in self.cases))
        serialized = safe_json(self.cases)
        self.assertIsNone(RAW_ID.search(serialized))
        self.assertIsNone(MRN.search(serialized))
        for path in (runner.BENCHMARK, runner.TRACE, runner.SUMMARY,
                     ROOT / "reports/TASK05_UNSTRUCTURED_PROSE_AND_MODEL_SCALE_REPORT.md"):
            if path.exists():
                data = path.read_text(encoding="utf-8")
                self.assertIsNone(RAW_ID.search(data), path.name)
                self.assertIsNone(MRN.search(data), path.name)


if __name__ == "__main__":
    unittest.main()
