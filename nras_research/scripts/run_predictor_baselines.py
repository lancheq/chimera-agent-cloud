#!/usr/bin/env python3
"""
Step 3: Predictor Baseline Experiments (NRAS Classification & OS Prognosis).

Reuses CHIMERA experiments/predictor_missing/t1_v2_models.py methodology:
- Patient-level 5-fold CV (splits_cv5_seed42.json), zero cross-fold leakage.
- All preprocessing (OneHotEncoder for nominal Location, imputation, scaling),
  model fitting, and inner 3-fold Platt/logistic calibration strictly inside
  each training fold.
- Compares majority/prior reference, simple statistical reference, regularized
  Logistic Regression (with/without missingness indicators), shallow Random
  Forest, HistGradientBoosting (native NaN + observation states), and CoxPH
  (Harrell's C-index) for continuous OS prognosis.
- Strictly excludes patient_id, slide_id, posterior organ_meta, and target leaks.
"""

from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
from lifelines import CoxPHFitter
from lifelines.utils import concordance_index
from scipy.special import logit
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    f1_score,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nras_adapter import (  # noqa: E402
    NrasDataStore,
    NrasMcpToolbox,
    VisibilityViolationError,
    build_agent_observed_features,
    build_full_baseline_features,
)

SEED = 319
HORIZON_MONTHS = 60.0
LOCATION_COL = "tumor_location_code_raw"
CLINICAL_TOOLS = ("get_staging_info", "get_pathology_features", "get_molecular_testing")

NRAS_STAGES = (
    "stage_0_prompt_only",
    "stage_1_plus_staging",
    "stage_2_no_molecular",
    "stage_3_plus_molecular_seq",
    "full_legal_baseline",
)
OS_STAGES = (
    "stage_0_prompt_only",
    "stage_1_plus_staging",
    "stage_2_plus_pathology",
    "stage_3_plus_molecular",
    "full_legal_baseline",
)
MODEL_ARMS = (
    "dummy_prior",
    "lr_median_cal",
    "lr_missing_ind_cal",
    "rf_shallow_cal",
    "hgb_native_nan_cal",
    "hgb_native_nan_states_cal",
)

FORBIDDEN_GLOBAL = {
    "patient_id",
    "slide_id",
    "liver_meta_raw",
    "lung_meta_raw",
    "bone_meta_raw",
    "brain_meta_raw",
}


def load_cv5_folds(root: Path, patient_ids: list[str]) -> list[tuple[str, list[str], list[str]]]:
    raw = json.loads((root / "data/processed/splits_cv5_seed42.json").read_text(encoding="utf-8"))
    expected = set(patient_ids)
    seen: set[str] = set()
    folds: list[tuple[str, list[str], list[str]]] = []
    for name, fobj in sorted(raw["folds"].items()):
        val_ids = sorted(fobj["val_patient_ids"])
        val_set = set(val_ids)
        if not val_set <= expected or not seen.isdisjoint(val_set):
            raise VisibilityViolationError(f"CV fold integrity violated in {name}")
        seen.update(val_set)
        train_ids = sorted(expected - val_set)
        folds.append((name, train_ids, val_ids))
    if seen != expected:
        raise VisibilityViolationError("CV folds do not partition full patient cohort")
    return folds


def collect_stage_views(
    store: NrasDataStore,
    task_name: str,
    patient_ids: list[str],
    stage_names: tuple[str, ...],
) -> tuple[list[str], dict[str, dict[str, dict[str, Any]]], dict[str, dict[str, dict[str, bool]]]]:
    allowed = store.allowed_input_fields(task_name)
    forbidden = store.forbidden_fields(task_name) | FORBIDDEN_GLOBAL
    base_schema = sorted(f for f in allowed if f not in ("section_indices", "slide_count"))
    full_schema = sorted(f for f in allowed if f != "section_indices")
    if not set(full_schema).isdisjoint(forbidden):
        raise VisibilityViolationError(f"Forbidden field in schema for {task_name}")

    toolbox = NrasMcpToolbox(store, task_name=task_name)
    views: dict[str, dict[str, dict[str, Any]]] = {s: {} for s in stage_names}
    masks: dict[str, dict[str, dict[str, bool]]] = {s: {} for s in stage_names}

    for pid in patient_ids:
        ledger = store.init_ledger(task_name, pid, case_token="baseline_cv")
        for idx, stage in enumerate(stage_names[:4]):
            if idx > 0:
                toolbox.call_tool(CLINICAL_TOOLS[idx - 1], patient_id=pid, ledger=ledger)
            snap = build_agent_observed_features(ledger, feature_schema=base_schema)
            feats = dict(snap["features"])
            mask = dict(snap["observed_mask"])
            feats["slide_count"] = None
            mask["slide_count"] = False
            views[stage][pid] = feats
            masks[stage][pid] = mask

        full = build_full_baseline_features(store, task_name, pid)
        views["full_legal_baseline"][pid] = {f: full["features"][f] for f in full_schema}
        masks["full_legal_baseline"][pid] = {f: bool(full["observed_mask"][f]) for f in full_schema}

    return full_schema, views, masks


def rows_to_arrays(
    schema: list[str],
    pids: list[str],
    stage_view: dict[str, dict[str, Any]],
    stage_mask: dict[str, dict[str, bool]],
) -> tuple[np.ndarray, np.ndarray]:
    x = np.full((len(pids), len(schema)), np.nan, dtype=float)
    m = np.zeros((len(pids), len(schema)), dtype=float)
    for r, pid in enumerate(pids):
        row = stage_view[pid]
        mrow = stage_mask[pid]
        for c, fname in enumerate(schema):
            val = row.get(fname)
            x[r, c] = np.nan if val is None else float(val)
            m[r, c] = 1.0 if mrow.get(fname, False) else 0.0
    return x, m


def make_preprocessor(schema: list[str], *, add_missing_ind: bool = False) -> ColumnTransformer:
    loc_idx = [i for i, f in enumerate(schema) if f == LOCATION_COL]
    num_idx = [i for i, f in enumerate(schema) if f != LOCATION_COL]
    num_pipe = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=add_missing_ind, keep_empty_features=True),
        StandardScaler(),
    )
    cat_pipe = make_pipeline(
        SimpleImputer(strategy="constant", fill_value=-1, keep_empty_features=True),
        OneHotEncoder(handle_unknown="ignore", sparse_output=False),
    )
    return ColumnTransformer(
        transformers=[("num", num_pipe, num_idx), ("cat", cat_pipe, loc_idx)],
        remainder="drop",
    )


def build_estimator(arm: str, schema: list[str], y: np.ndarray):
    if len(np.unique(y)) < 2 or arm == "dummy_prior":
        return DummyClassifier(strategy="prior")
    if arm == "lr_median_cal":
        return Pipeline([
            ("prep", make_preprocessor(schema, add_missing_ind=False)),
            ("clf", LogisticRegression(C=0.5, class_weight="balanced", max_iter=500, random_state=SEED)),
        ])
    if arm == "lr_missing_ind_cal":
        return Pipeline([
            ("prep", make_preprocessor(schema, add_missing_ind=True)),
            ("clf", LogisticRegression(C=0.5, class_weight="balanced", max_iter=500, random_state=SEED)),
        ])
    if arm == "rf_shallow_cal":
        return Pipeline([
            ("prep", make_preprocessor(schema, add_missing_ind=True)),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=4,
                    min_samples_leaf=8,
                    class_weight="balanced_subsample",
                    random_state=SEED,
                ),
            ),
        ])
    if arm in ("hgb_native_nan_cal", "hgb_native_nan_states_cal"):
        return HistGradientBoostingClassifier(
            learning_rate=0.08,
            max_leaf_nodes=7,
            max_iter=55,
            min_samples_leaf=6,
            l2_regularization=2.0,
            early_stopping=False,
            random_state=SEED,
        )
    raise ValueError(f"Unknown arm: {arm}")


def fit_estimator(arm: str, schema: list[str], x: np.ndarray, m: np.ndarray, y: np.ndarray):
    if arm in ("hgb_native_nan_cal", "hgb_native_nan_states_cal"):
        # Encode nominal Location inside train fold only; preserve NaNs for numeric columns
        loc_i = schema.index(LOCATION_COL)
        loc_vals = x[:, loc_i]
        levels = sorted({float(v) for v in loc_vals if np.isfinite(v)})
        parts = []
        for c, fname in enumerate(schema):
            if fname == LOCATION_COL:
                for lv in levels:
                    parts.append((loc_vals == lv).astype(float).reshape(-1, 1))
                parts.append(np.isnan(loc_vals).astype(float).reshape(-1, 1))
            else:
                parts.append(x[:, c : c + 1])
        mat = np.hstack(parts)
        if arm == "hgb_native_nan_states_cal":
            mat = np.hstack([mat, m])
        valid_cols = np.array([len(np.unique(col[np.isfinite(col)])) > 1 for col in mat.T])
        if not valid_cols.any():
            model = DummyClassifier(strategy="prior").fit(np.zeros((len(y), 1)), y)
            return ("hgb_dummy", model, levels, valid_cols, arm)
        model = build_estimator(arm, schema, y).fit(mat[:, valid_cols], y)
        return ("hgb", model, levels, valid_cols, arm)

    model = build_estimator(arm, schema, y).fit(x, y)
    return ("pipe", model, None, None, arm)


def predict_pos(fitted, schema: list[str], x: np.ndarray, m: np.ndarray) -> np.ndarray:
    kind, model, levels, valid_cols, arm = fitted
    if kind == "hgb_dummy":
        proba = model.predict_proba(np.zeros((len(x), 1)))
    elif kind == "hgb":
        loc_i = schema.index(LOCATION_COL)
        loc_vals = x[:, loc_i]
        parts = []
        for c, fname in enumerate(schema):
            if fname == LOCATION_COL:
                for lv in levels:
                    parts.append((loc_vals == lv).astype(float).reshape(-1, 1))
                parts.append(np.isnan(loc_vals).astype(float).reshape(-1, 1))
            else:
                parts.append(x[:, c : c + 1])
        mat = np.hstack(parts)
        if arm == "hgb_native_nan_states_cal":
            mat = np.hstack([mat, m])
        proba = model.predict_proba(mat[:, valid_cols])
    else:
        proba = model.predict_proba(x)

    if 1 not in model.classes_:
        return np.zeros(len(x), dtype=float)
    return proba[:, list(model.classes_).index(1)].astype(float)


def logit_col(p: np.ndarray) -> np.ndarray:
    return logit(np.clip(p, 1e-5, 1.0 - 1e-5)).reshape(-1, 1)


def fit_with_inner_calibration(
    arm: str,
    schema: list[str],
    x_tr: np.ndarray,
    m_tr: np.ndarray,
    y_tr: np.ndarray,
):
    fitted = fit_estimator(arm, schema, x_tr, m_tr, y_tr)
    if arm == "dummy_prior" or len(np.unique(y_tr)) < 2 or min(np.bincount(y_tr)) < 3:
        return fitted, None

    inner_oof = np.zeros(len(y_tr), dtype=float)
    skf = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
    for ifit, ival in skf.split(x_tr, y_tr):
        imodel = fit_estimator(arm, schema, x_tr[ifit], m_tr[ifit], y_tr[ifit])
        inner_oof[ival] = predict_pos(imodel, schema, x_tr[ival], m_tr[ival])
    cal = LogisticRegression(C=1.0, max_iter=300, random_state=SEED).fit(logit_col(inner_oof), y_tr)
    return fitted, cal


def evaluate_binary_oof(y: np.ndarray, p: np.ndarray) -> dict[str, Any]:
    preds = (p >= 0.5).astype(int)
    bins = []
    for i in range(5):
        lo, hi = i / 5.0, (i + 1) / 5.0
        mask = (p >= lo) & (p <= hi if i == 4 else p < hi)
        if mask.any():
            bins.append({"n": int(mask.sum()), "prob": float(p[mask].mean()), "rate": float(y[mask].mean())})
    ece5 = float(sum(b["n"] * abs(b["prob"] - b["rate"]) for b in bins) / len(y))
    return {
        "n": int(len(y)),
        "positive_count": int(y.sum()),
        "positive_rate": round(float(y.mean()), 4),
        "auroc": round(float(roc_auc_score(y, p)), 4),
        "auprc": round(float(average_precision_score(y, p)), 4),
        "accuracy": round(float(accuracy_score(y, preds)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y, preds)), 4),
        "macro_f1": round(float(f1_score(y, preds, average="macro", zero_division=0)), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "log_loss": round(float(log_loss(y, np.clip(p, 1e-6, 1.0 - 1e-6), labels=[0, 1])), 4),
        "ece5": round(ece5, 4),
    }


def run_binary_cv_suite(
    schema: list[str],
    stage_views: dict[str, dict[str, dict[str, Any]]],
    stage_masks: dict[str, dict[str, dict[str, bool]]],
    labels_by_pid: dict[str, int],
    folds: list[tuple[str, list[str], list[str]]],
    stage_names: tuple[str, ...],
    simple_ref_feature: str | None = None,
) -> dict[str, Any]:
    eligible_pids = sorted(labels_by_pid.keys())
    pid_to_idx = {pid: i for i, pid in enumerate(eligible_pids)}
    y_all = np.array([labels_by_pid[pid] for pid in eligible_pids], dtype=int)

    results: dict[str, Any] = {}
    for stage in stage_names:
        x_all, m_all = rows_to_arrays(schema, eligible_pids, stage_views[stage], stage_masks[stage])
        results[stage] = {}
        for arm in MODEL_ARMS:
            raw_oof = np.zeros(len(eligible_pids), dtype=float)
            cal_oof = np.zeros(len(eligible_pids), dtype=float)
            fold_aurocs = []
            for _fname, tr_all, va_all in folds:
                tr_idx = np.array([pid_to_idx[p] for p in tr_all if p in pid_to_idx], dtype=int)
                va_idx = np.array([pid_to_idx[p] for p in va_all if p in pid_to_idx], dtype=int)
                assert set(tr_idx).isdisjoint(set(va_idx))
                fitted, cal = fit_with_inner_calibration(arm, schema, x_all[tr_idx], m_all[tr_idx], y_all[tr_idx])
                p_raw = predict_pos(fitted, schema, x_all[va_idx], m_all[va_idx])
                raw_oof[va_idx] = p_raw
                if cal is not None:
                    cal_oof[va_idx] = cal.predict_proba(logit_col(p_raw))[:, 1]
                else:
                    cal_oof[va_idx] = p_raw
                fold_aurocs.append(float(roc_auc_score(y_all[va_idx], cal_oof[va_idx])))
            results[stage][arm] = {
                "oof_calibrated": evaluate_binary_oof(y_all, cal_oof),
                "oof_raw": evaluate_binary_oof(y_all, raw_oof),
                "fold_auroc_mean": round(float(np.mean(fold_aurocs)), 4),
                "fold_auroc_std": round(float(np.std(fold_aurocs)), 4),
            }

        # Simple single-feature statistical reference when feature is observed in this stage
        if simple_ref_feature and simple_ref_feature in schema:
            f_idx = schema.index(simple_ref_feature)
            if np.isfinite(x_all[:, f_idx]).any():
                ref_oof = np.zeros(len(eligible_pids), dtype=float)
                for _fname, tr_all, va_all in folds:
                    tr_idx = np.array([pid_to_idx[p] for p in tr_all if p in pid_to_idx], dtype=int)
                    va_idx = np.array([pid_to_idx[p] for p in va_all if p in pid_to_idx], dtype=int)
                    pipe = make_pipeline(
                        SimpleImputer(strategy="median"),
                        StandardScaler(),
                        LogisticRegression(C=1.0, max_iter=300, random_state=SEED),
                    )
                    pipe.fit(x_all[tr_idx, f_idx : f_idx + 1], y_all[tr_idx])
                    ref_oof[va_idx] = pipe.predict_proba(x_all[va_idx, f_idx : f_idx + 1])[:, 1]
                results[stage][f"simple_univariate_{simple_ref_feature}"] = {
                    "oof_calibrated": evaluate_binary_oof(y_all, ref_oof),
                }

    return results


def compute_feature_importance(
    schema: list[str],
    stage_view: dict[str, dict[str, Any]],
    stage_mask: dict[str, dict[str, bool]],
    labels_by_pid: dict[str, int],
    folds: list[tuple[str, list[str], list[str]]],
) -> list[dict[str, Any]]:
    """Compute OOF permutation importance (AUROC drop) on lr_median_cal strictly fit on train folds."""
    eligible_pids = sorted(labels_by_pid.keys())
    pid_to_idx = {pid: i for i, pid in enumerate(eligible_pids)}
    y_all = np.array([labels_by_pid[pid] for pid in eligible_pids], dtype=int)
    x_all, m_all = rows_to_arrays(schema, eligible_pids, stage_view, stage_mask)

    active_cols = [i for i in range(len(schema)) if np.isfinite(x_all[:, i]).any()]
    imp_accum: dict[str, list[float]] = {schema[i]: [] for i in active_cols}
    for _fname, tr_all, va_all in folds:
        tr_idx = np.array([pid_to_idx[p] for p in tr_all if p in pid_to_idx], dtype=int)
        va_idx = np.array([pid_to_idx[p] for p in va_all if p in pid_to_idx], dtype=int)
        model = build_estimator("lr_median_cal", schema, y_all[tr_idx]).fit(x_all[tr_idx], y_all[tr_idx])
        perm = permutation_importance(
            model, x_all[va_idx], y_all[va_idx], scoring="roc_auc", n_repeats=15, random_state=SEED
        )
        for i in active_cols:
            imp_accum[schema[i]].append(float(perm.importances_mean[i]))

    ranked = [
        {
            "feature": fname,
            "mean_auroc_drop": round(float(np.mean(vals)), 4),
            "std_auroc_drop": round(float(np.std(vals)), 4),
        }
        for fname, vals in imp_accum.items()
    ]
    ranked.sort(key=lambda r: -r["mean_auroc_drop"])
    return ranked


def run_coxph_cv(
    schema: list[str],
    stage_views: dict[str, dict[str, dict[str, Any]]],
    os_outcomes: dict[str, tuple[int, float]],
    folds: list[tuple[str, list[str], list[str]]],
    stage_names: tuple[str, ...],
    excluded_ids: set[str],
) -> dict[str, Any]:
    import pandas as pd

    eligible = sorted(pid for pid in os_outcomes if pid not in excluded_ids)
    out: dict[str, Any] = {"n_patients": len(eligible), "events": sum(os_outcomes[p][0] for p in eligible)}

    # Univariate TNMstage CoxPH simple statistical reference
    for label, stage_or_ref in [("simple_univariate_tnm_stage_raw", "stage_1_plus_staging")] + [
        (s, s) for s in stage_names
    ]:
        risk_oof: dict[str, float] = {}
        fold_cindices = []
        for _fname, tr_all, va_all in folds:
            tr_ids = [p for p in tr_all if p in eligible]
            va_ids = [p for p in va_all if p in eligible]
            if label == "simple_univariate_tnm_stage_raw":
                cols = ["tnm_stage_raw"]
            else:
                cols = [
                    f for f in schema
                    if any(stage_views[stage_or_ref][p].get(f) is not None for p in tr_ids)
                ]
            tr_records = []
            va_records = []
            loc_levels = sorted({
                stage_views[stage_or_ref][p][LOCATION_COL]
                for p in tr_ids
                if LOCATION_COL in cols and stage_views[stage_or_ref][p].get(LOCATION_COL) is not None
            })
            # Drop first level as reference for CoxPH non-collinearity
            loc_dummies = loc_levels[1:] if len(loc_levels) > 1 else []

            def build_df(id_list: list[str], medians: dict[str, float] | None = None):
                recs = []
                for p in id_list:
                    r = {}
                    for f in cols:
                        v = stage_views[stage_or_ref][p].get(f)
                        if f == LOCATION_COL:
                            for lv in loc_dummies:
                                r[f"loc_{lv}"] = 1.0 if v == lv else 0.0
                        else:
                            r[f] = np.nan if v is None else float(v)
                    r["duration"] = max(float(os_outcomes[p][1]), 1e-4)
                    r["event"] = int(os_outcomes[p][0])
                    recs.append(r)
                df = pd.DataFrame(recs)
                feat_cols = [c for c in df.columns if c not in ("duration", "event")]
                if medians is None:
                    medians = {c: float(df[c].median()) if df[c].notna().any() else 0.0 for c in feat_cols}
                for c in feat_cols:
                    df[c] = df[c].fillna(medians[c])
                return df, medians, feat_cols

            df_tr, meds, feat_cols = build_df(tr_ids)
            # Drop zero-variance columns in train fold
            keep = [c for c in feat_cols if df_tr[c].nunique() > 1]
            df_va, _, _ = build_df(va_ids, medians=meds)
            cph = CoxPHFitter(penalizer=0.1)
            cph.fit(df_tr[keep + ["duration", "event"]], duration_col="duration", event_col="event")
            hazards = cph.predict_partial_hazard(df_va[keep]).to_numpy().ravel()
            for p, h in zip(va_ids, hazards):
                risk_oof[p] = float(h)
            fold_cindices.append(
                float(concordance_index(df_va["duration"], -hazards, df_va["event"]))
            )

        all_dur = np.array([max(os_outcomes[p][1], 1e-4) for p in eligible])
        all_ev = np.array([os_outcomes[p][0] for p in eligible])
        all_risk = np.array([risk_oof[p] for p in eligible])
        out[label] = {
            "oof_c_index": round(float(concordance_index(all_dur, -all_risk, all_ev)), 4),
            "fold_c_index_mean": round(float(np.mean(fold_cindices)), 4),
            "fold_c_index_std": round(float(np.std(fold_cindices)), 4),
        }
    return out


def landmark_60m(event: int, months: float) -> int | None:
    if event == 0 and months < HORIZON_MONTHS:
        return None
    return int(event == 1 and months <= HORIZON_MONTHS)


def main() -> None:
    store = NrasDataStore(ROOT)
    patient_ids = store.list_patient_ids()
    folds = load_cv5_folds(ROOT, patient_ids)

    raw_labels = {}
    with (ROOT / "data/processed/labels.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                raw_labels[r["patient_id"]] = r

    outliers = {pid for pid, r in raw_labels.items() if r["surv_calendar_outlier_flag"]}

    # 1. NRAS classification baselines
    nras_schema, nras_views, nras_masks = collect_stage_views(store, "nras_prediction", patient_ids, NRAS_STAGES)
    nras_y = {pid: int(store.get_target_labels("nras_prediction", pid)["nras_status_raw"]) for pid in patient_ids}
    nras_res = run_binary_cv_suite(
        nras_schema, nras_views, nras_masks, nras_y, folds, NRAS_STAGES, simple_ref_feature="kras_status_raw"
    )
    nras_imp_no_mol = compute_feature_importance(
        nras_schema, nras_views["stage_2_no_molecular"], nras_masks["stage_2_no_molecular"], nras_y, folds
    )
    nras_imp_with_mol = compute_feature_importance(
        nras_schema, nras_views["stage_3_plus_molecular_seq"], nras_masks["stage_3_plus_molecular_seq"], nras_y, folds
    )

    # 2. OS 60m landmark binary baselines (all eligible vs excl. 2 calendar outliers)
    os_schema, os_views, os_masks = collect_stage_views(store, "os_prognosis", patient_ids, OS_STAGES)
    os_outcomes = {}
    os_lm_all = {}
    os_lm_clean = {}
    for pid in patient_ids:
        t = store.get_target_labels("os_prognosis", pid)
        ev, mo = int(t["os_event_raw"]), float(t["os_months_raw"])
        os_outcomes[pid] = (ev, mo)
        lm = landmark_60m(ev, mo)
        if lm is not None:
            os_lm_all[pid] = lm
            if pid not in outliers:
                os_lm_clean[pid] = lm

    os_lm_all_res = run_binary_cv_suite(
        os_schema, os_views, os_masks, os_lm_all, folds, OS_STAGES, simple_ref_feature="tnm_stage_raw"
    )
    os_lm_clean_res = run_binary_cv_suite(
        os_schema, os_views, os_masks, os_lm_clean, folds, OS_STAGES, simple_ref_feature="tnm_stage_raw"
    )
    os_imp_path = compute_feature_importance(
        os_schema, os_views["stage_2_plus_pathology"], os_masks["stage_2_plus_pathology"], os_lm_all, folds
    )
    os_imp_full = compute_feature_importance(
        os_schema, os_views["stage_3_plus_molecular"], os_masks["stage_3_plus_molecular"], os_lm_all, folds
    )

    # 3. OS continuous CoxPH C-index baselines
    cox_all = run_coxph_cv(os_schema, os_views, os_outcomes, folds, OS_STAGES, excluded_ids=set())
    cox_clean = run_coxph_cv(os_schema, os_views, os_outcomes, folds, OS_STAGES, excluded_ids=outliers)

    payload = {
        "schema_version": "1.0.0",
        "seed": SEED,
        "cv_folds": 5,
        "patient_count": len(patient_ids),
        "calendar_outlier_count": len(outliers),
        "nras_prediction": {
            "n_patients": len(nras_y),
            "positive_count": sum(nras_y.values()),
            "stages": nras_res,
            "feature_importance_no_molecular": nras_imp_no_mol,
            "feature_importance_with_molecular_seq": nras_imp_with_mol,
        },
        "os_prognosis_60m_landmark": {
            "horizon_months": HORIZON_MONTHS,
            "all_eligible": {
                "n_patients": len(os_lm_all),
                "positive_count": sum(os_lm_all.values()),
                "stages": os_lm_all_res,
            },
            "excluding_calendar_outliers": {
                "n_patients": len(os_lm_clean),
                "positive_count": sum(os_lm_clean.values()),
                "stages": os_lm_clean_res,
            },
            "feature_importance_stage2_pathology": os_imp_path,
            "feature_importance_stage3_molecular": os_imp_full,
        },
        "os_prognosis_coxph": {
            "all_patients": cox_all,
            "excluding_calendar_outliers": cox_clean,
        },
    }

    out_dir = ROOT / "experiments" / "predictor_baselines"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "predictor_baselines_results.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_file}")

    # Compact console summary
    print("\n=== NRAS Classification (OOF Calibrated AUROC / Brier) ===")
    for st in NRAS_STAGES:
        row_s = "  " + f"{st:28s}"
        for arm in ("dummy_prior", "lr_median_cal", "lr_missing_ind_cal", "rf_shallow_cal", "hgb_native_nan_cal", "hgb_native_nan_states_cal"):
            m = nras_res[st][arm]["oof_calibrated"]
            row_s += f" | {arm.split('_')[0]}:{m['auroc']:.3f}"
        if "simple_univariate_kras_status_raw" in nras_res[st]:
            m = nras_res[st]["simple_univariate_kras_status_raw"]["oof_calibrated"]
            row_s += f" | kras1d:{m['auroc']:.3f}"
        print(row_s)

    print("\n=== OS 60m Landmark All Eligible n=242 (OOF Calibrated AUROC) ===")
    for st in OS_STAGES:
        row_s = "  " + f"{st:28s}"
        for arm in ("dummy_prior", "lr_median_cal", "lr_missing_ind_cal", "rf_shallow_cal", "hgb_native_nan_cal", "hgb_native_nan_states_cal"):
            m = os_lm_all_res[st][arm]["oof_calibrated"]
            row_s += f" | {arm.split('_')[0]}:{m['auroc']:.3f}"
        if "simple_univariate_tnm_stage_raw" in os_lm_all_res[st]:
            m = os_lm_all_res[st]["simple_univariate_tnm_stage_raw"]["oof_calibrated"]
            row_s += f" | tnm1d:{m['auroc']:.3f}"
        print(row_s)

    print("\n=== OS Continuous CoxPH OOF Harrell's C-index ===")
    for key in ("simple_univariate_tnm_stage_raw", *OS_STAGES):
        print(f"  {key:32s} | all(n=323): {cox_all[key]['oof_c_index']:.4f} | clean(n=321): {cox_clean[key]['oof_c_index']:.4f}")


if __name__ == "__main__":
    main()
