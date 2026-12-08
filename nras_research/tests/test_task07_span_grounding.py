"""Task 07 span entailment, provenance and ablation boundary tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
import fcntl
import io
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import run_task07_span_grounding_ablation as runner
from thesis_methods import semantic_span_grounding as spans


def report(prose, ident="R1", kind="clinic", observed="2026-02-12"):
    return {"report_id": ident, "doc_type": kind, "observed_date": observed, "prose_text": prose}


def group(quote, *readings, ident="R1"):
    return {"report_id": ident, "evidence_quote": quote, "readings": list(readings)}


class TestSemanticSpans(unittest.TestCase):
    def assert_rejected(self, quote, reading, documents, reason=None):
        accepted, rejected = spans.verify_quotes([group(quote, reading)], documents)
        self.assertFalse(accepted)
        self.assertEqual(len(rejected), 1)
        if reason:
            self.assertEqual(rejected[0]["reason"], reason)

    def test_fabricated_quote_and_reading_are_rejected(self):
        documents = [report("Total serum PSA measured 6.2 ng/mL.")]
        self.assert_rejected("Total PSA measured 6.2 ng/mL.", "psa_ng_ml=6.2",
                             documents, "quote_not_verbatim")
        self.assert_rejected("Total serum PSA measured 6.2 ng/mL.", "psa_ng_ml=8.2",
                             documents, "reading_not_supported_by_quote")

    def test_ellipsis_cannot_cross_negation_or_reversal(self):
        first = "Biopsy-proven prostate adenocarcinoma"
        last = "The signed microscopy report was filed"
        for gap in (" was not confirmed. ", " was ruled out by review. ",
                    ". An amendment superseded the preliminary diagnosis. "):
            for mark in (" ... ", " … ", " . . . "):
                with self.subTest(gap=gap, mark=mark):
                    self.assert_rejected(first + mark + last, "prior_biopsy_positive=true",
                                         [report(first + gap + last + ".")], "ellipsis_scope_shift")
        self.assert_rejected(first, "prior_biopsy_positive=true",
                             [report("No " + first + " was identified.")])

    def test_ellipsis_preserves_order_nontrivial_anchors_and_field_binding(self):
        first = "Biopsy-proven prostate adenocarcinoma was documented"
        last = "A fresh prostate sample would change the planned treatment"
        document = report(first + ". Grade Group 3 was signed out. " + last + ".")
        for mark in (" ... ", " … ", " . . . "):
            with self.subTest(mark=mark):
                accepted, rejected = spans.verify_quotes([
                    group(first + mark + last, "prior_biopsy_positive=true",
                          "management_changing_indication=true", "prior_gleason_grade=3"),
                ], [document])
                self.assertEqual({claim["field"] for claim in accepted},
                                 {"prior_biopsy_positive", "management_changing_indication"})
                self.assertEqual([claim["field"] for claim in rejected], ["prior_gleason_grade"])
                for claim in accepted:
                    self.assertEqual([document["prose_text"][a:b] for a, b in claim["anchor_offsets"]],
                                     [first, last])
        self.assert_rejected(last + " ... " + first, "prior_biopsy_positive=true",
                             [document], "quote_not_verbatim")
        self.assert_rejected(first + " ... was", "prior_biopsy_positive=true",
                             [document], "ellipsis_segment_too_short")
        accepted, rejected = spans.verify_quotes([
            group(first + " ... Grade Group 3", "prior_gleason_grade=3")
        ], [document])
        self.assertFalse(rejected)
        self.assertEqual(accepted[0]["reading"], 3)

    def test_conflicting_mri_taxonomies_and_negated_category(self):
        prose = "The surveillance MRI shows PRECISE 2. A separate lesion is currently scored PI-RADS 4."
        self.assert_rejected(prose, "pirads=2", [report(prose)])
        accepted, rejected = spans.verify_quotes([
            group(prose, "pirads=4", "mri_progression=false"),
        ], [report(prose)])
        self.assertFalse(rejected)
        self.assertEqual({item["field"] for item in accepted}, {"pirads", "mri_progression"})
        self.assert_rejected("PI-RADS 2", "pirads=2", [report("The report explicitly ruled out PI-RADS 2.")])

    def test_family_negative_requires_negation_of_cancer_in_relevant_relatives(self):
        for prose in (
            "His brother has prostate cancer.",
            "His brother was treated for prostate cancer.",
            "He denies fever in his brother with prostate cancer.",
            "His brother was not treated for prostate cancer.",
            "No family history of prostate cancer, but his brother had prostate cancer.",
            "His biological father's prostate cancer history could not be obtained.",
        ):
            with self.subTest(prose=prose):
                self.assert_rejected(prose, "family_history=false", [report(prose)])
        accepted, rejected = spans.verify_quotes([
            group("His brother was treated for prostate cancer.", "family_history=true"),
        ], [report("His brother was treated for prostate cancer.")])
        self.assertFalse(rejected)
        self.assertEqual(accepted[0]["reading"], True)

    def test_two_sentence_binding_stays_local_and_subject_specific(self):
        quote = "She denies prostate cancer in these relatives."
        valid = report("Her father and two brothers were interviewed. " + quote)
        accepted, rejected = spans.verify_quotes([group(quote, "family_history=false")], [valid])
        self.assertFalse(rejected)
        self.assertEqual(accepted[0]["reading"], False)
        for prefix in ("Her father was interviewed. Consultation occurred by phone. ",
                       "Her uncle and two cousins were interviewed. ",
                       "Her brother was treated for prostate cancer. "):
            self.assert_rejected(quote, "family_history=false", [report(prefix + quote)])
        biopsy = "That biopsy showed benign cores."
        accepted, rejected = spans.verify_quotes([
            group(biopsy, "prior_biopsy_negative=true"),
        ], [report("Prostate needle biopsy was performed last year. " + biopsy)])
        self.assertFalse(rejected)
        self.assertEqual(accepted[0]["reading"], True)
        self.assert_rejected(biopsy, "prior_biopsy_negative=true",
                             [report("Cystoscopic bladder biopsy was performed last year. " + biopsy,
                                     kind="urology clinic")])

    def test_current_repeat_exam_qualifies_the_finding(self):
        initial = "Initial DRE found a firm apical nodule."
        repeat = "Repeat exam today found a smooth, symmetric gland."
        document = report(initial + " " + repeat)
        accepted, rejected = spans.verify_quotes([
            group(initial, "dre_suspicious=true"), group(repeat, "dre_suspicious=false"),
        ], [document])
        self.assertEqual([item["reading"] for item in accepted], [False])
        self.assertEqual([item["reading"] for item in rejected], [True])
        self.assert_rejected(repeat, "dre_suspicious=false",
                             [report("The shoulder was examined initially. " + repeat)])

    def test_ellipsis_never_stitches_two_reports(self):
        first = "Previously biopsy-proven prostate adenocarcinoma"
        second = "Existing prostate cores are sufficient for treatment planning."
        documents = [report(first + "."), report(second, ident="R2")]
        self.assert_rejected(first + " … " + second, "prior_biopsy_positive=true",
                             documents, "quote_not_verbatim")

    def test_single_total_psa_inherits_date_without_longitudinal_facts(self):
        psa = "Total serum PSA was 6.4 ng/mL."
        volume = "Ellipsoid prostate volume measured 40 mL."
        documents = [report(psa), report(volume, ident="R2")]
        accepted, rejected = spans.verify_quotes([
            group(psa, "psa_series=2026-02=6.4"),
            group(volume, "prostate_volume_ml=40", ident="R2"),
        ], documents)
        self.assertFalse(rejected)
        self.assertEqual(accepted[0]["date_source"], "report_metadata")
        self.assertEqual(accepted[0]["observation_date"], "2026-02-12")
        self.assertEqual(accepted[0]["proposed_field"], "psa_series")
        facts, derived = spans.grounded_facts(accepted, documents)
        self.assertEqual(facts["psa_ng_ml"], 6.4)
        self.assertEqual(derived["psad"], .16)
        self.assertTrue({"psa_series", "psa_doubling_time"}.isdisjoint(facts))

    def test_date_cannot_compensate_for_wrong_month_or_ambiguous_measurement(self):
        quote = "Total serum PSA was 6.4 ng/mL."
        self.assert_rejected(quote, "psa_series=2026-01=6.4", [report(quote)])
        self.assert_rejected(quote, "psa_series=2026-02=6.4",
                             [report(quote + " Repeat total PSA was 7.0 ng/mL.")])
        free = "Free PSA was 6.4 ng/mL."
        self.assert_rejected(free, "psa_series=2026-02=6.4", [report(free)])
        self.assert_rejected(free, "psa_ng_ml=6.4", [report(free)])
        self.assert_rejected(quote, "psa_series=2026-02=6.4", [report(quote, observed="2026-02-31")])

    def test_literal_words_do_not_certify_wrong_entities_or_hypotheses(self):
        for prose, reading, kind in (
            ("His father asked about prostate cancer screening.", "family_history=true", "clinic"),
            ("Total PSA is pending, free PSA was 6.4 ng/mL.", "psa_series=2026-02=6.4", "laboratory"),
            ("Total PSA is pending, free PSA was 6.4 ng/mL.", "psa_ng_ml=6.4", "laboratory"),
            ("Gastric adenocarcinoma was documented.", "prior_biopsy_positive=true", "pathology"),
            ("Prostate adenocarcinoma was excluded after review.", "prior_biopsy_positive=true", "clinic"),
            ("No indication for repeat prostate biopsy was recorded.", "prior_biopsy_positive=false", "clinic"),
            ("MRI would be PI-RADS 4 if the lesion were confirmed.", "pirads=4", "clinic"),
        ):
            with self.subTest(prose=prose, reading=reading):
                self.assert_rejected(prose, reading, [report(prose, kind=kind)])


class TestTask07Ablation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.frozen, cls.source_protocol, cls.protocol = runner.frozen_inputs()

    def case(self, ident):
        return next(case for case in self.cases if case["case_id"] == ident)

    def test_frozen_replay_does_not_fetch_newly_eligible_pathology(self):
        case = self.case("PROSE-P3-02")
        before = self.frozen[case["case_id"], "35B", runner.task05.ARMS[4]]
        replay = runner.run_grounded(runner.task05.agent_case(case), frozen=before)
        self.assertEqual(replay["tools"], before["tools"])
        self.assertIn("get_pathology_archive", replay["stages"][0]["eligible_tools"])
        self.assertEqual(replay["cost"]["requests"], 0)
        self.assertEqual(replay["replayed_extractions"], len(before["requests"]))
        self.assertEqual(replay["frozen_extraction_cost"], before["cost"])

    def test_live_grounding_unlocks_pathology_under_same_extraction_protocol(self):
        case = self.case("PROSE-P3-02")
        old = self.frozen[case["case_id"], "35B", runner.task05.ARMS[4]]
        prompts = []

        def transport(prompt, record, schema, max_tokens):
            prompts.append((prompt, record, schema, max_tokens))
            if len(prompts) == 1:
                answer = old["requests"][0]["output"]
            else:
                doc = record["documents"][-1]
                answer = {**old["requests"][0]["output"], "evidence": [
                    group(doc["prose_text"], "prior_gleason_grade=3", ident=doc["report_id"])
                ]}
            return answer, {"requests": 1}

        result = runner.run_grounded(runner.task05.agent_case(case), complete=transport)
        self.assertEqual(result["decision"], case["eval_ground_truth"]["reference_action"])
        self.assertEqual([event["tool"] for event in result["tools"]], ["get_pathology_archive"])
        self.assertEqual(len(prompts), 2)
        for prompt, record, schema, max_tokens in prompts:
            self.assertEqual(prompt, runner.task05.GROUNDED)
            self.assertIs(schema, runner.task05.GROUNDED_SCHEMA)
            self.assertEqual(max_tokens, 1600)
            self.assertEqual(set(record), {"documents", "authorized_tools", "slot_vocabulary", "branch_vocabulary"})

    def test_retry_is_once_label_free_and_cannot_add_unrequested_slots(self):
        case = self.case("PROSE-P2-11")
        source = self.frozen[case["case_id"], "35B", runner.task05.ARMS[4]]["requests"][0]["output"]
        base = {**source, "evidence": [
            item for item in source["evidence"] if not any(
                reading.startswith("family_history=") for reading in item["readings"])
        ]}
        base["evidence"].append(group("No prostate cancer history in these relatives.",
                                      "family_history=false"))
        calls = []

        def transport(prompt, record, schema, max_tokens):
            calls.append((prompt, record, schema, max_tokens))
            if schema is runner.REPAIR_SCHEMA:
                return {"repairs": [
                    group("He denies prostate cancer in these relatives.", "family_history=false"),
                    group("Overall PI-RADS 2", "pirads=2", ident="R2"),
                ]}, {"requests": 1}
            return base, {"requests": 1}

        result = runner.run_grounded(runner.task05.agent_case(case), complete=transport, repair=True)
        self.assertEqual(len(calls), 2)
        _, record, schema, max_tokens = calls[-1]
        self.assertIs(schema, runner.REPAIR_SCHEMA)
        self.assertEqual(max_tokens, runner.REPAIR_MAX_TOKENS)
        self.assertEqual(set(record), {"documents", "requested_fields", "quote_error"})
        self.assertEqual(record["requested_fields"], ["family_history"])
        self.assertEqual(record["quote_error"], "QUOTE_NOT_VERBATIM_IN_REPORT")
        self.assertEqual(record["documents"], case["initial_notes"])
        self.assertTrue(result["focused_retry_used"])
        self.assertFalse(result["facts"]["family_history"])
        self.assertEqual(result["decision"], case["eval_ground_truth"]["reference_action"])

    def test_transport_configuration_and_exclusive_lock(self):
        with TemporaryDirectory(dir="/tmp") as tmp:
            lock_file = Path(tmp) / "lock"
            for model, (url, model_id) in runner.task05.MODELS.items():
                transport = runner.task05.LocalCompletion(model)

                def fake_http(request, timeout):
                    self.assertGreater(timeout, 0)
                    self.assertEqual(request.full_url, url + "/v1/chat/completions")
                    payload = json.loads(request.data)
                    self.assertEqual(payload["model"], model_id)
                    self.assertEqual(payload["temperature"], 0)
                    self.assertEqual(payload["seed"], 319)
                    self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
                    self.assertEqual(payload["response_format"]["type"], "json_schema")
                    with lock_file.open("a+b") as probe:
                        with self.assertRaises(BlockingIOError):
                            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return io.BytesIO(json.dumps({
                        "model": model_id, "usage": {"prompt_tokens": 9, "completion_tokens": 3},
                        "choices": [{"finish_reason": "stop", "message": {"content": '{"repairs":[]}'}}],
                    }).encode())

                with patch.object(runner.task05, "LOCK", lock_file), patch.object(transport.opener, "open", fake_http):
                    answer, receipt = transport(runner.REPAIR_PROMPT, {"documents": [], "requested_fields": []},
                                                runner.REPAIR_SCHEMA, runner.REPAIR_MAX_TOKENS)
                self.assertEqual(answer, {"repairs": []})
                self.assertEqual(receipt["requests"], 1)
                with lock_file.open("a+b") as probe:
                    fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_dry_run_and_privacy_scan(self):
        script = ROOT / "scripts/run_task07_span_grounding_ablation.py"
        with TemporaryDirectory(dir="/tmp") as tmp:
            entrypoint = (
                "from pathlib import Path; import sys; "
                "sys.path.insert(0, str(Path.cwd() / 'scripts')); "
                "import run_task07_span_grounding_ablation as runner; "
                "runner.DEST = Path(sys.argv.pop(1)) / 'dry'; "
                "runner.TRACE = runner.DEST / 'trace'; runner.SUMMARY = runner.DEST / 'summary'; "
                "runner.main()"
            )
            result = subprocess.run([sys.executable, "-B", "-c", entrypoint, tmp, "--dry-run"], cwd=ROOT,
                                    capture_output=True, text=True, check=True, timeout=60)
            self.assertEqual(list(Path(tmp).iterdir()), [])
        outcome = json.loads(result.stdout)
        self.assertTrue(outcome["simulated_live_arms"])
        self.assertEqual(outcome["episodes"], 640)
        self.assertEqual(outcome["new_live_cost"]["requests"], 0)
        from thesis_methods import defect_detectors
        paths = [script, Path(__file__), Path(spans.__file__), runner.TRACE, runner.SUMMARY,
                 ROOT / "reports/TASK07_SEMANTIC_SPAN_GROUNDING_ABLATION_REPORT.md"]
        for path in paths:
            if path.exists():
                data = path.read_text(encoding="utf-8")
                self.assertIsNone(defect_detectors.RAW_ID.search(data), path.name)
                self.assertIsNone(defect_detectors.__dict__["".join(("M", "R", "N"))].search(data), path.name)


if __name__ == "__main__":
    unittest.main()
