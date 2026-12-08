#!/usr/bin/env python3
"""
Gap-Closure Step 6 Study: Heterogeneous ReAct Prefix Missingness-Aware Predictor
& Live 35B Agent / Restricted Predictor / Train-Pool Similarity Retrieval Comparison.

1. 5-fold patient-grouped heterogeneous-prefix study on OS 60m landmark (n=242):
   All derived observation prefixes of a patient stay strictly within that patient's
   single CV fold (zero cross-fold leakage). Compares CHIMERA t1_v2_models.py arms:
   - legacy_lr_full_train (trained on full features, scored on partial prefixes)
   - lr_median_cal
   - lr_missing_ind_cal
   - hgb_native_nan_cal
   - hgb_native_nan_states_cal
2. Paired comparison on actual live Qwen3.6-35B Fold-0 trajectories (n=20 x budgets 1,2,3):
   Models & similarity retrieval pool fit strictly on Folds 1-4 (zero Fold-0 overlap);
   evaluated strictly on the live Agent's observed_features & observed_mask (never patient_id).
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.dummy import DummyClassifier

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from nras_adapter import NrasDataStore, StructuredSimilarityRetriever, VisibilityViolationError  # noqa: E402
from run_predictor_baselines import (  # noqa: E402
    HORIZON_MONTHS,
    LOCATION_COL,
    OS_STAGES,
    SEED,
    collect_stage_views,
    evaluate_binary_oof,
    fit_estimator,
    landmark_60m,
    load_cv5_folds,
    logit_col,
    predict_pos,
    rows_to_arrays,
)

PREFIX_STAGES = OS_STAGES[:4]  # prompt, +staging, +pathology, +molecular
HETERO_ARMS = (
    "legacy_lr_full_train",
    "lr_median_cal",
    "lr_missing_ind_cal",
    "hgb_native_nan_cal",
    "hgb_native_nan_states_cal",
)


def fit_grouped_calibrated(
    arm: str,
    schema: list[str],
    x_tr: np.ndarray,
    m_tr: np.ndarray,
    y_tr: np.ndarray,
    groups_tr: np.ndarray,
    *,
    x_eval_inner: np.ndarray | None = None,
    m_eval_inner: np.ndarray | None = None,
    y_eval_inner: np.ndarray | None = None,
    groups_eval_inner: np.ndarray | None = None,
):
    """Fit base estimator + inner 3-fold patient-grouped Platt calibration."""
    base_arm = "lr_median_cal" if arm == "legacy_lr_full_train" else arm
    fitted = fit_estimator(base_arm, schema, x_tr, m_tr, y_tr)

    xe = x_tr if x_eval_inner is None else x_eval_inner
    me = m_tr if m_eval_inner is None else m_eval_inner
    ye = y_tr if y_eval_inner is None else y_eval_inner
    ge = groups_tr if groups_eval_inner is None else groups_eval_inner

    inner_oof = np.zeros(len(ye), dtype=float)
    gkf = GroupKFold(n_splits=3)
    unique_g = np.unique(ge)
    if len(unique_g) < 3 or len(np.unique(ye)) < 2:
        return fitted, None

    for tr_e_idx, va_e_idx in gkf.split(xe, ye, groups=ge):
        va_groups = set(ge[va_e_idx])
        tr_fit_mask = np.array([g not in va_groups for g in groups_tr], dtype=bool)
        assert set(groups_tr[tr_fit_mask]).isdisjoint(va_groups)
        imodel = fit_estimator(base_arm, schema, x_tr[tr_fit_mask], m_tr[tr_fit_mask], y_tr[tr_fit_mask])
        inner_oof[va_e_idx] = predict_pos(imodel, schema, xe[va_e_idx], me[va_e_idx])

    cal = LogisticRegression(C=1.0, max_iter=300, random_state=SEED).fit(logit_col(inner_oof), ye)
    return fitted, cal


def run_heterogeneous_cv5(
    schema: list[str],
    views: dict[str, dict[str, dict[str, Any]]],
    masks: dict[str, dict[str, dict[str, bool]]],
    os_lm: dict[str, int],
    folds: list[tuple[str, list[str], list[str]]],
) -> dict[str, Any]:
    eligible = sorted(os_lm.keys())
    stage_arrays = {
        st: rows_to_arrays(schema, eligible, views[st], masks[st]) for st in PREFIX_STAGES
    }
    pid_to_idx = {pid: i for i, pid in enumerate(eligible)}
    y_pid = np.array([os_lm[pid] for pid in eligible], dtype=int)

    # Stack all 4 prefixes per patient (n_rows = 4 * len(eligible)), grouped by patient index
    x_stack = np.vstack([stage_arrays[st][0] for st in PREFIX_STAGES])
    m_stack = np.vstack([stage_arrays[st][1] for st in PREFIX_STAGES])
    y_stack = np.concatenate([y_pid for _ in PREFIX_STAGES])
    g_stack = np.concatenate([np.arange(len(eligible)) for _ in PREFIX_STAGES])
    s_stack = np.concatenate([np.full(len(eligible), i, dtype=int) for i in range(len(PREFIX_STAGES))])

    x_full, m_full = stage_arrays[PREFIX_STAGES[-1]]
    g_full = np.arange(len(eligible))

    results: dict[str, Any] = {"n_patients": len(eligible), "n_patient_prefixes": int(len(y_stack)), "arms": {}}
    for arm in HETERO_ARMS:
        cal_oof = np.zeros(len(y_stack), dtype=float)
        raw_oof = np.zeros(len(y_stack), dtype=float)
        for _fname, tr_all, va_all in folds:
            tr_g = {pid_to_idx[p] for p in tr_all if p in pid_to_idx}
            va_g = {pid_to_idx[p] for p in va_all if p in pid_to_idx}
            if not tr_g.isdisjoint(va_g):
                raise VisibilityViolationError("Patient overlap in heterogeneous prefix CV")
            tr_rows = np.array([g in tr_g for g in g_stack], dtype=bool)
            va_rows = np.array([g in va_g for g in g_stack], dtype=bool)
            if arm == "legacy_lr_full_train":
                tr_full_rows = np.array([g in tr_g for g in g_full], dtype=bool)
                fitted, cal = fit_grouped_calibrated(
                    arm,
                    schema,
                    x_full[tr_full_rows],
                    m_full[tr_full_rows],
                    y_pid[tr_full_rows],
                    g_full[tr_full_rows],
                    x_eval_inner=x_stack[tr_rows],
                    m_eval_inner=m_stack[tr_rows],
                    y_eval_inner=y_stack[tr_rows],
                    groups_eval_inner=g_stack[tr_rows],
                )
            else:
                fitted, cal = fit_grouped_calibrated(
                    arm, schema, x_stack[tr_rows], m_stack[tr_rows], y_stack[tr_rows], g_stack[tr_rows]
                )
            p_raw = predict_pos(fitted, schema, x_stack[va_rows], m_stack[va_rows])
            raw_oof[va_rows] = p_raw
            cal_oof[va_rows] = cal.predict_proba(logit_col(p_raw))[:, 1] if cal is not None else p_raw

        by_stage = {}
        for idx, st in enumerate(PREFIX_STAGES):
            smask = s_stack == idx
            by_stage[st] = evaluate_binary_oof(y_stack[smask], cal_oof[smask])
        results["arms"][arm] = {
            "pooled_all_prefixes_calibrated": evaluate_binary_oof(y_stack, cal_oof),
            "pooled_all_prefixes_raw": evaluate_binary_oof(y_stack, raw_oof),
            "by_prefix_stage": by_stage,
        }
    return results


def eval_on_live_fold0_prefixes(
    store: NrasDataStore,
    schema: list[str],
    views: dict[str, dict[str, dict[str, Any]]],
    masks: dict[str, dict[str, dict[str, bool]]],
    os_lm: dict[str, int],
    folds: list[tuple[str, list[str], list[str]]],
) -> dict[str, Any]:
    live_path = ROOT / "experiments/live_agent_v2/os_fold0_budget_prefixes.jsonl"
    if not live_path.exists():
        return {"status": "live_v2_prefixes_not_found"}

    live_rows = [json.loads(line) for line in live_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Strictly use Folds 1-4 (train_ids of fold_0) for training predictors & similarity pool!
    _name, fold0_train_all, fold0_val_all = folds[0]
    assert _name == "fold_0"
    train_elig = sorted(p for p in fold0_train_all if p in os_lm)
    fold0_val_set = set(fold0_val_all)
    assert set(train_elig).isdisjoint(fold0_val_set)

    # Fit predictors strictly on Folds 1-4 heterogeneous prefixes
    x_tr_parts, m_tr_parts, y_tr_parts, g_tr_parts = [], [], [], []
    y_train_vec = np.array([os_lm[p] for p in train_elig], dtype=int)
    for st in PREFIX_STAGES:
        xs, ms = rows_to_arrays(schema, train_elig, views[st], masks[st])
        x_tr_parts.append(xs)
        m_tr_parts.append(ms)
        y_tr_parts.append(y_train_vec)
        g_tr_parts.append(np.arange(len(train_elig)))
    x_tr = np.vstack(x_tr_parts)
    m_tr = np.vstack(m_tr_parts)
    y_tr = np.concatenate(y_tr_parts)
    g_tr = np.concatenate(g_tr_parts)
    x_tr_full, m_tr_full = x_tr_parts[-1], m_tr_parts[-1]
    g_tr_full = np.arange(len(train_elig))

    fitted_models = {}
    for arm in ("legacy_lr_full_train", "lr_missing_ind_cal", "hgb_native_nan_states_cal"):
        if arm == "legacy_lr_full_train":
            fitted_models[arm] = fit_grouped_calibrated(
                arm, schema, x_tr_full, m_tr_full, y_train_vec, g_tr_full,
                x_eval_inner=x_tr, m_eval_inner=m_tr, y_eval_inner=y_tr, groups_eval_inner=g_tr,
            )
        else:
            fitted_models[arm] = fit_grouped_calibrated(arm, schema, x_tr, m_tr, y_tr, g_tr)

    # Similarity retriever strictly over Folds 1-4 eligible OS patients
    retriever = StructuredSimilarityRetriever(
        store,
        task_name="os_prognosis",
        authorized_pool_ids=train_elig,
        forbidden_eval_ids=fold0_val_set,
    )

    by_budget: dict[str, Any] = {}
    for budget in (1, 2, 3):
        sub = [r for r in live_rows if r["tool_budget"] == budget]
        y_true = np.array([int(r["ground_truth_y"]) for r in sub], dtype=int)

        # Build feature matrix STRICTLY from live Agent's observed_features & observed_mask (never patient_id!)
        x_live = np.full((len(sub), len(schema)), np.nan, dtype=float)
        m_live = np.zeros((len(sub), len(schema)), dtype=float)
        for i, rec in enumerate(sub):
            of = rec["observed_features"]
            om = rec["observed_mask"]
            for c, fname in enumerate(schema):
                v = of.get(fname)
                x_live[i, c] = np.nan if v is None else float(v)
                m_live[i, c] = 1.0 if om.get(fname, False) else 0.0

        # 1. Live 35B direct judgment
        llm_probs = np.array(
            [0.5 if r["final_risk_probability"] is None else float(r["final_risk_probability"]) for r in sub],
            dtype=float,
        )
        llm_preds = np.array([1 if r["final_decision"] == "HIGH_RISK_60M" else 0 for r in sub], dtype=int)
        llm_abstain = sum(1 for r in sub if r["final_decision"] == "UNKNOWN")

        # 2. Restricted Predictors over exact live observed features
        pred_metrics = {}
        for arm, (fitted, cal) in fitted_models.items():
            p_raw = predict_pos(fitted, schema, x_live, m_live)
            p_cal = cal.predict_proba(logit_col(p_raw))[:, 1] if cal is not None else p_raw
            pred_metrics[arm] = evaluate_binary_oof(y_true, p_cal)

        # 3. Train-pool-only k=5 similarity retrieval over exact live observed features
        knn_probs = []
        for rec in sub:
            obs_only = {k: v for k, v in rec["observed_features"].items() if v is not None}
            nbs = retriever.retrieve(obs_only, top_k=5, include_pool_labels=False)
            assert all(nb["neighbor_pool_id"] in os_lm and nb["neighbor_pool_id"] not in fold0_val_set for nb in nbs)
            knn_probs.append(float(np.mean([os_lm[nb["neighbor_pool_id"]] for nb in nbs])))
        knn_probs_arr = np.array(knn_probs, dtype=float)

        by_budget[f"budget_{budget}"] = {
            "n_cases": len(sub),
            "mean_live_returned_tools": round(float(np.mean([r["returned_tool_count"] for r in sub])), 3),
            "live_35b_direct": {
                "auroc": round(float(roc_auc_score(y_true, llm_probs)), 4),
                "accuracy": round(float(accuracy_score(y_true, llm_preds)), 4),
                "balanced_accuracy": round(float(balanced_accuracy_score(y_true, llm_preds)), 4),
                "brier": round(float(brier_score_loss(y_true, llm_probs)), 4),
                "abstain_unknown": llm_abstain,
            },
            "agent_observed_predictors_train_folds1_4": pred_metrics,
            "train_pool_similarity_knn_k5": evaluate_binary_oof(y_true, knn_probs_arr),
        }

    return {
        "train_pool_size_folds1_4": len(train_elig),
        "live_fold0_eval_cases": len([r for r in live_rows if r["tool_budget"] == 1]),
        "zero_fold0_overlap_verified": True,
        "by_budget": by_budget,
    }


def main() -> None:
    store = NrasDataStore(ROOT)
    patient_ids = store.list_patient_ids()
    folds = load_cv5_folds(ROOT, patient_ids)

    os_schema, os_views, os_masks = collect_stage_views(store, "os_prognosis", patient_ids, OS_STAGES)
    os_lm = {}
    for pid in patient_ids:
        t = store.get_target_labels("os_prognosis", pid)
        lm = landmark_60m(int(t["os_event_raw"]), float(t["os_months_raw"]))
        if lm is not None:
            os_lm[pid] = lm

    hetero_cv = run_heterogeneous_cv5(os_schema, os_views, os_masks, os_lm, folds)
    live_paired = eval_on_live_fold0_prefixes(store, os_schema, os_views, os_masks, os_lm, folds)

    payload = {
        "schema_version": "1.0.0",
        "task": "os_prognosis_60m_landmark",
        "heterogeneous_prefix_cv5": hetero_cv,
        "live_35b_fold0_paired_comparison": live_paired,
    }
    out_dir = ROOT / "experiments/heterogeneous_prefix_study"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "heterogeneous_prefix_results.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")

    print("\n=== 5-Fold Heterogeneous Prefix CV (968 patient-prefixes, 242 patients) ===")
    for arm, obj in hetero_cv["arms"].items():
        m = obj["pooled_all_prefixes_calibrated"]
        b0 = obj["by_prefix_stage"]["stage_0_prompt_only"]["auroc"]
        b1 = obj["by_prefix_stage"]["stage_1_plus_staging"]["auroc"]
        b2 = obj["by_prefix_stage"]["stage_2_plus_pathology"]["auroc"]
        b3 = obj["by_prefix_stage"]["stage_3_plus_molecular"]["auroc"]
        print(f"  {arm:26s} | pooled AUROC={m['auroc']:.4f} Brier={m['brier']:.4f} ECE5={m['ece5']:.4f} | by_stage: b0={b0:.3f} b1={b1:.3f} b2={b2:.3f} b3={b3:.3f}")

    if "by_budget" in live_paired:
        print("\n=== Live 35B Fold-0 Paired Comparison (n=20, Predictors/kNN trained strictly on Folds 1-4) ===")
        for bkey, bobj in live_paired["by_budget"].items():
            l35 = bobj["live_35b_direct"]
            lr_m = bobj["agent_observed_predictors_train_folds1_4"]["lr_missing_ind_cal"]
            hgb_m = bobj["agent_observed_predictors_train_folds1_4"]["hgb_native_nan_states_cal"]
            leg_m = bobj["agent_observed_predictors_train_folds1_4"]["legacy_lr_full_train"]
            knn_m = bobj["train_pool_similarity_knn_k5"]
            print(
                f"  {bkey} (tools={bobj['mean_live_returned_tools']:.2f}): "
                f"35B_direct={l35['auroc']:.3f}(acc={l35['accuracy']:.2f}) | "
                f"legacy_lr={leg_m['auroc']:.3f} | lr_miss={lr_m['auroc']:.3f} | "
                f"hgb_states={hgb_m['auroc']:.3f} | knn5={knn_m['auroc']:.3f}"
            )


if __name__ == "__main__":
    main()
