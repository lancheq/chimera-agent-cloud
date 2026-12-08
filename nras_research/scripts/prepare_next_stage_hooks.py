#!/usr/bin/env python3
"""
Step 6: Next-stage research preparation from actual live ReAct trajectories.

Extracts observed feature prefixes from live Qwen3.6-35B ReAct runs (Suite 1),
verifies train-fold-only StructuredSimilarityRetriever readiness over those
heterogeneous prefixes, and records clean entry points and dependencies for:
  1. Missingness-aware Predictor training on variable ReAct prefixes
  2. Train-fold feature importance guidance
  3. Similar-case retrieval comparison (strictly train-fold pool only)
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nras_adapter import NrasDataStore, StructuredSimilarityRetriever  # noqa: E402


def main() -> None:
    store = NrasDataStore(ROOT)
    splits = json.loads((ROOT / "data/processed/splits_cv5_seed42.json").read_text(encoding="utf-8"))
    fold0 = sorted(splits["folds"]["fold_0"]["val_patient_ids"])
    train_pool = sorted(set(store.list_patient_ids()) - set(fold0))

    traces_path = ROOT / "experiments/live_agent_pilot/suite1_react_traces.jsonl"
    traces = [json.loads(line) for line in traces_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    baselines = json.loads(
        (ROOT / "experiments/predictor_baselines/predictor_baselines_results.json").read_text(encoding="utf-8")
    )

    prefix_stats = {}
    retrieval_checks = {}

    for task_name in ("os_prognosis", "nras_prediction"):
        react_eps = [t for t in traces if t["task"] == task_name and t["arm"] == "react_active"]
        tool_sets = Counter(
            tuple(sorted(ev["tool"] for ev in ep["tool_events"] if ev["status"] == "RETURNED"))
            for ep in react_eps
        )
        prefix_stats[task_name] = {
            "live_dev_cases": len(react_eps),
            "unique_observed_tool_subsets": len(tool_sets),
            "tool_subset_distribution": {" + ".join(k) if k else "prompt_only": v for k, v in tool_sets.items()},
            "mean_returned_tools": round(sum(ep["returned_tool_count"] for ep in react_eps) / len(react_eps), 3),
        }

        # Verify StructuredSimilarityRetriever on partial prefixes (using Fold 0 test cases against train_pool ONLY)
        retriever = StructuredSimilarityRetriever(
            store, task_name=task_name, authorized_pool_ids=train_pool, forbidden_eval_ids=fold0
        )
        # Check k=5 similarity coverage on prompt_only vs staging+pathology vs full observed
        stage_cov = {}
        for stage_label, extra_tools in [
            ("prompt_only", ()),
            ("prompt_plus_staging_pathology", ("get_staging_info", "get_pathology_features")),
        ]:
            sims = []
            compared_counts = []
            for pid in fold0[:10]:
                ledger = store.init_ledger(task_name, pid, case_token="prep_check")
                for tool in extra_tools:
                    store.reveal_tool_fields(task_name, pid, tool, ledger=ledger)
                nbs = retriever.retrieve(ledger, query_patient_id=pid, top_k=5, include_pool_labels=False)
                assert all(nb["neighbor_pool_id"] not in fold0 and nb["neighbor_pool_id"] != pid for nb in nbs)
                sims.append(sum(nb["similarity"] for nb in nbs) / len(nbs))
                compared_counts.append(nbs[0]["compared_feature_count"])
            stage_cov[stage_label] = {
                "checked_fold0_cases": 10,
                "train_pool_size": len(train_pool),
                "mean_top5_similarity": round(sum(sims) / len(sims), 4),
                "compared_feature_count": compared_counts[0],
                "zero_eval_overlap_verified": True,
            }
        retrieval_checks[task_name] = stage_cov

    manifest = {
        "schema_version": "1.0.0",
        "live_react_prefix_summary": prefix_stats,
        "train_fold_feature_importance_top5": {
            "os_prognosis_60m_stage2": baselines["os_prognosis_60m_landmark"]["feature_importance_stage2_pathology"][:5],
            "nras_prediction_no_molecular": baselines["nras_prediction"]["feature_importance_no_molecular"][:5],
            "nras_prediction_with_molecular_seq": baselines["nras_prediction"]["feature_importance_with_molecular_seq"][:5],
        },
        "similarity_retrieval_readiness_fold0": retrieval_checks,
        "reusable_modules": [
            "src/nras_adapter/datastore.py (NrasDataStore, ObservationLedger)",
            "src/nras_adapter/mcp_tools.py (NrasMcpToolbox, ToolSpec)",
            "src/nras_adapter/predictor_bridge.py (build_agent_observed_features, build_full_baseline_features)",
            "src/nras_adapter/similarity.py (StructuredSimilarityRetriever)",
            "src/nras_adapter/chimera_compat.py (ChimeraPilotCaseStore, ChimeraPilotToolRunner)",
            "scripts/run_predictor_baselines.py (5-fold sklearn/lifelines baselines + inner calibration)",
            "scripts/run_chimera_live_agent_pilot.py (Local 35B ReAct + general_audit + compact_feedback recovery)",
        ],
        "blocked_or_deferred_until_provider_confirmation": [
            "guideline_decision (missing pT, margin, LVI, treatment records, clinician decision labels)",
            "multimodal_wsi_agent (missing WSI image files / embeddings)",
            "strict_clinical_evaluation_of_nras_and_os (awaiting PENDING_CONFIRMATION_QUESTIONS.md answers)",
            "unverified_molecular_flags_in_llm_prompt (braf_test_raw=1 & mmr_msi_status_raw=1 caused natural 35B prior hallucination; mask or relabel until confirmed)",
        ],
    }

    out_dir = ROOT / "experiments/next_stage_prep"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "next_stage_manifest.json"
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(json.dumps(prefix_stats, indent=2))
    print(json.dumps(retrieval_checks, indent=2))


if __name__ == "__main__":
    main()
