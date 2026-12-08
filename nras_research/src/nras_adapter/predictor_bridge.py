"""Predictor feature builders separating full-baseline vs agent-observed modes."""

from __future__ import annotations

from typing import Any

from nras_adapter.datastore import (
    NrasDataStore,
    ObservationLedger,
    VisibilityViolationError,
)

# Predictable numeric/categorical features; excludes raw IDs and non-scalar lists.
NON_PREDICTOR_FIELDS = {"patient_id", "slide_id", "section_indices"}


def build_agent_observed_features(
    ledger: ObservationLedger,
    feature_schema: list[str] | None = None,
) -> dict[str, Any]:
    """Build predictor input strictly from the Agent's ObservationLedger.

    Never accepts patient_id or datastore access; unobserved fields remain None
    (distinct from 0/negative) and explicit observed_<field> indicators are emitted.
    """
    obs = ledger.observed_values()
    bad = set(obs.keys()) & ledger.forbidden_fields
    if bad:
        raise VisibilityViolationError(
            f"Forbidden fields present in ledger for task '{ledger.task_name}': {sorted(bad)}"
        )

    candidates = (
        list(feature_schema)
        if feature_schema is not None
        else sorted(f for f in ledger.allowed_fields if f not in NON_PREDICTOR_FIELDS)
    )

    features: dict[str, Any] = {}
    observed_mask: dict[str, bool] = {}
    for fname in candidates:
        if fname in NON_PREDICTOR_FIELDS:
            raise VisibilityViolationError(
                f"Identity/non-feature field '{fname}' cannot be included in predictor features"
            )
        if fname in ledger.forbidden_fields:
            raise VisibilityViolationError(
                f"Forbidden field '{fname}' requested in predictor schema for task '{ledger.task_name}'"
            )
        is_obs = fname in obs and obs[fname] is not None
        observed_mask[fname] = is_obs
        features[fname] = obs[fname] if is_obs else None

    return {
        "mode": "agent_observed_restricted",
        "task_name": ledger.task_name,
        "case_token": ledger.case_token,
        "features": features,
        "observed_mask": observed_mask,
        "feature_provenance": ledger.provenance(),
        "tool_call_count": len(ledger.tool_call_history),
    }


def build_full_baseline_features(
    store: NrasDataStore,
    task_name: str,
    patient_id: str,
) -> dict[str, Any]:
    """Build full allowed baseline features for traditional ML upper-bound reference.

    Strictly excludes target_fields, forbidden_posterior_fields, and patient_id/slide_id.
    """
    raw_allowed = store.get_full_allowed_baseline(task_name, patient_id)
    features = {
        k: v for k, v in raw_allowed.items() if k not in NON_PREDICTOR_FIELDS
    }
    return {
        "mode": "full_baseline_reference",
        "task_name": task_name,
        "features": features,
        "observed_mask": {k: (v is not None) for k, v in features.items()},
    }
