"""Acceptance tests for NRAS data conversion, visibility isolation, and adapters."""

from __future__ import annotations

import csv
import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from audit_raw_excel import RAW_XLSX, analyze_sheet, parse_xlsx, sha256_file
from nras_adapter import (
    NrasDataStore,
    NrasMcpToolbox,
    StructuredSimilarityRetriever,
    TaskBlockedError,
    VisibilityViolationError,
    build_agent_observed_features,
    build_full_baseline_features,
)


def _load_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class TestNrasDataStructureAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = json.loads((PROJECT_ROOT / "data" / "raw_manifest.json").read_text(encoding="utf-8"))
        cls.patients = _load_jsonl(PROJECT_ROOT / "data" / "processed" / "patients.jsonl")
        cls.slides = _load_jsonl(PROJECT_ROOT / "data" / "processed" / "slides.jsonl")
        cls.labels = _load_jsonl(PROJECT_ROOT / "data" / "processed" / "labels.jsonl")
        cls.dictionary = json.loads((PROJECT_ROOT / "configs" / "data_dictionary.json").read_text(encoding="utf-8"))
        cls.splits = json.loads((PROJECT_ROOT / "data" / "processed" / "splits_cv5_seed42.json").read_text(encoding="utf-8"))
        cls.store = NrasDataStore(PROJECT_ROOT)

    def test_raw_sha256_and_counts(self) -> None:
        self.assertEqual(self.manifest["raw_file_sha256"], sha256_file(RAW_XLSX))
        self.assertEqual(len(self.patients), 323)
        self.assertEqual(len(self.slides), 2400)
        self.assertEqual(len(self.labels), 323)
        self.assertEqual(len({p["patient_id"] for p in self.patients}), 323)
        self.assertEqual(len({s["slide_id"] for s in self.slides}), 2400)

    def test_lossless_roundtrip_against_raw_excel(self) -> None:
        parsed = parse_xlsx(RAW_XLSX)
        an = analyze_sheet(parsed["sheets"][0])
        raw_rows = an["dict_records"]
        self.assertEqual(len(raw_rows), 2400)

        p_map = {p["patient_id"]: p for p in self.patients}
        l_map = {l["patient_id"]: l for l in self.labels}
        s_map = {s["slide_id"]: s for s in self.slides}

        for r in raw_rows:
            pid = str(r["patient_id"])
            sid = str(r["slide_id"])
            self.assertIn(pid, p_map)
            self.assertIn(pid, l_map)
            self.assertIn(sid, s_map)
            self.assertEqual(s_map[sid]["patient_id"], pid)
            self.assertEqual(s_map[sid]["section_index"], str(r["section_index"]))
            self.assertFalse(s_map[sid]["image_available"])
            self.assertIsNone(s_map[sid]["image_path"])
            self.assertEqual(p_map[pid]["tumor_deposits_count_raw"], int(r["TD"]))
            self.assertEqual(p_map[pid]["kras_status_raw"], int(r["KRASstaus"]))
            self.assertEqual(l_map[pid]["nras_status_raw"], int(r["NRASstaus"]))
            self.assertAlmostEqual(l_map[pid]["os_months_raw"], float(str(r["更新_OS_a(月)"]).strip()), places=9)
            self.assertAlmostEqual(l_map[pid]["dfs_months_raw"], float(str(r["更新_DFS_a(月)"]).strip()), places=9)

    def test_anomalies_preserved_and_flagged(self) -> None:
        l_map = {l["patient_id"]: l for l in self.labels}
        p_map = {p["patient_id"]: p for p in self.patients}

        self.assertTrue(l_map["2015-32434"]["surv_calendar_outlier_flag"])
        self.assertEqual(l_map["2015-32434"]["os_months_raw"], 261.1)
        self.assertTrue(l_map["2018-33146"]["surv_calendar_outlier_flag"])
        self.assertEqual(l_map["2018-33146"]["os_months_raw"], 145.1)

        dfs_zero_count = sum(1 for l in self.labels if l["dfs_zero_flag"])
        self.assertEqual(dfs_zero_count, 23)

        dual_ras = sum(1 for p in self.patients if p["audit_flags_non_outcome"]["kras_nras_dual_positive_flag"])
        self.assertEqual(dual_ras, 17)

        n1c = sum(1 for p in self.patients if p["audit_flags_non_outcome"]["pn1_with_ln0_td_pos_flag"])
        self.assertEqual(n1c, 10)

        pm0_meta = sum(1 for p in self.patients if p["audit_flags_non_outcome"]["pm0_with_organ_meta_flag"])
        self.assertEqual(pm0_meta, 22)

    def test_unverified_fields_not_marked_verified(self) -> None:
        by_name = {f["std_name"]: f for f in self.dictionary["fields"]}
        for name in (
            "emr_flag_raw",
            "age_ge_50_flag_raw",
            "gender_raw",
            "tumor_location_code_raw",
            "braf_test_raw",
            "kras_status_raw",
            "nras_status_raw",
            "mmr_msi_status_raw",
            "liver_meta_raw",
            "lung_meta_raw",
            "bone_meta_raw",
            "brain_meta_raw",
        ):
            self.assertFalse(by_name[name]["semantic_verified"], f"{name} should be unverified")

    def test_csv_row_counts_match_jsonl(self) -> None:
        for stem, expected in (("patients", 323), ("slides", 2400), ("labels", 323)):
            with (PROJECT_ROOT / "data" / "processed" / f"{stem}.csv").open("r", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), expected)


class TestExperimentAdmissionAndLeakageIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.store = NrasDataStore(PROJECT_ROOT)
        cls.splits = json.loads((PROJECT_ROOT / "data" / "processed" / "splits_cv5_seed42.json").read_text(encoding="utf-8"))

    def test_blocked_tasks_rejected(self) -> None:
        for task in ("guideline_decision", "multimodal_wsi_agent"):
            with self.assertRaises(TaskBlockedError):
                self.store.get_task_config(task)
            with self.assertRaises(TaskBlockedError):
                self.store.init_ledger(task, "2015-02447")

    def test_nras_prediction_label_and_posterior_isolation(self) -> None:
        pid = "2015-02447"
        full = build_full_baseline_features(self.store, "nras_prediction", pid)
        feats = full["features"]
        for forbidden in (
            "patient_id",
            "slide_id",
            "nras_status_raw",
            "os_event_raw",
            "os_months_raw",
            "dfs_event_raw",
            "dfs_months_raw",
            "liver_meta_raw",
            "lung_meta_raw",
            "bone_meta_raw",
            "brain_meta_raw",
        ):
            self.assertNotIn(forbidden, feats)

        # Also check CHIMERA pilot files
        pilot_case = PROJECT_ROOT / "data" / "chimera_adapter" / "nras_pilot" / "agent_input" / pid
        prompt_obj = json.loads((pilot_case / "prompt.json").read_text(encoding="utf-8"))
        clinical_obj = json.loads((pilot_case / "clinical.json").read_text(encoding="utf-8"))
        self.assertNotIn("nras_status_raw", prompt_obj)
        self.assertNotIn("nras_status_raw", clinical_obj.get("molecular_testing", {}))

    def test_agent_observed_boundary_and_unknown_not_zero(self) -> None:
        pid = "2015-02447"
        ledger = self.store.init_ledger("nras_prediction", pid)
        toolbox = NrasMcpToolbox(self.store, task_name="nras_prediction")

        # Before calling staging tool, pn_stage_raw must be None (not 0) and masked False
        obs_before = build_agent_observed_features(ledger)
        self.assertIsNone(obs_before["features"]["pn_stage_raw"])
        self.assertFalse(obs_before["observed_mask"]["pn_stage_raw"])
        self.assertEqual(obs_before["tool_call_count"], 0)
        self.assertNotIn("patient_id", obs_before["features"])

        # Reveal staging via MCP tool
        resp = json.loads(toolbox.call_tool("get_staging_info", patient_id=pid, ledger=ledger))
        self.assertEqual(resp["acquisition_time"], "UNKNOWN")
        self.assertEqual(resp["fields"]["pn_stage_raw"], 1)

        obs_after = build_agent_observed_features(ledger)
        self.assertEqual(obs_after["features"]["pn_stage_raw"], 1)
        self.assertTrue(obs_after["observed_mask"]["pn_stage_raw"])
        self.assertEqual(obs_after["feature_provenance"]["pn_stage_raw"]["source"], "mcp_tool:get_staging_info")
        self.assertEqual(obs_after["tool_call_count"], 1)

    def test_os_prognosis_blocks_dfs_and_organ_meta(self) -> None:
        pid = "2015-02447"
        full = build_full_baseline_features(self.store, "os_prognosis", pid)
        self.assertIn("nras_status_raw", full["features"])
        for forbidden in ("os_event_raw", "os_months_raw", "dfs_event_raw", "dfs_months_raw", "liver_meta_raw"):
            self.assertNotIn(forbidden, full["features"])

    def test_cv5_patient_and_slide_disjointness(self) -> None:
        seen_patients: set[str] = set()
        fold_of_patient: dict[str, str] = {}
        for fold_name, fobj in self.splits["folds"].items():
            pids = set(fobj["val_patient_ids"])
            self.assertEqual(len(pids), fobj["val_count"])
            self.assertTrue(seen_patients.isdisjoint(pids))
            seen_patients.update(pids)
            for p in pids:
                fold_of_patient[p] = fold_name
        self.assertEqual(len(seen_patients), 323)

        # Every patient's slides belong to a single fold
        for pid in seen_patients:
            slides = self.store.get_patient_slides(pid)
            self.assertGreaterEqual(len(slides), 1)
            self.assertEqual({fold_of_patient[s["patient_id"]] for s in slides}, {fold_of_patient[pid]})

    def test_similarity_retrieval_no_self_or_test_leakage(self) -> None:
        fold0 = set(self.splits["folds"]["fold_0"]["val_patient_ids"])
        all_pids = set(self.store.list_patient_ids())
        train_pids = sorted(all_pids - fold0)
        val_pid = sorted(fold0)[0]

        # Overlapping pool and eval set must fail
        with self.assertRaises(VisibilityViolationError):
            StructuredSimilarityRetriever(
                self.store,
                task_name="nras_prediction",
                authorized_pool_ids=train_pids + [val_pid],
                forbidden_eval_ids=fold0,
            )

        retriever = StructuredSimilarityRetriever(
            self.store,
            task_name="nras_prediction",
            authorized_pool_ids=train_pids,
            forbidden_eval_ids=fold0,
        )
        ledger = self.store.init_ledger("nras_prediction", val_pid)
        neighbors = retriever.retrieve(ledger, query_patient_id=val_pid, top_k=5, include_pool_labels=True)
        self.assertEqual(len(neighbors), 5)
        for nb in neighbors:
            self.assertNotEqual(nb["neighbor_pool_id"], val_pid)
            self.assertNotIn(nb["neighbor_pool_id"], fold0)
            self.assertIn("nras_status_raw", nb["reference_labels"])

        # Self-retrieval on a training ID inside pool must also be blocked
        with self.assertRaises(VisibilityViolationError):
            retriever.retrieve(ledger, query_patient_id=train_pids[0], top_k=3)

    def test_mcp_toolbox_molecular_scope_and_similarity_tool(self) -> None:
        fold0 = set(self.splits["folds"]["fold_0"]["val_patient_ids"])
        train_pids = sorted(set(self.store.list_patient_ids()) - fold0)
        val_pid = sorted(fold0)[0]

        retriever = StructuredSimilarityRetriever(
            self.store,
            task_name="nras_prediction",
            authorized_pool_ids=train_pids,
            forbidden_eval_ids=fold0,
        )
        toolbox = NrasMcpToolbox(
            self.store,
            task_name="nras_prediction",
            similarity_retriever=retriever,
            allow_neighbor_labels=True,
        )
        ledger = self.store.init_ledger("nras_prediction", val_pid)
        mol_resp = json.loads(toolbox.call_tool("get_molecular_testing", patient_id=val_pid, ledger=ledger))
        self.assertNotIn("nras_status_raw", mol_resp["fields"])
        self.assertIn("kras_status_raw", mol_resp["fields"])

        sim_resp = json.loads(toolbox.call_tool("search_similar_cases", patient_id=val_pid, ledger=ledger, top_k=3))
        self.assertEqual(len(sim_resp["neighbors"]), 3)
        self.assertEqual(len(ledger.tool_call_history), 2)

        with self.assertRaises(VisibilityViolationError):
            build_agent_observed_features(ledger, feature_schema=["patient_id"])
        with self.assertRaises(VisibilityViolationError):
            build_agent_observed_features(ledger, feature_schema=["liver_meta_raw"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
