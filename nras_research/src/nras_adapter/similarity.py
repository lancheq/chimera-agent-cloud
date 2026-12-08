"""Patient-level structured similarity retrieval with strict leakage isolation."""

from __future__ import annotations

from typing import Any, Iterable

from nras_adapter.datastore import NrasDataStore, ObservationLedger, VisibilityViolationError

# Feature comparison types:
# - nominal: exact match (1.0 if equal else 0.0); never treated as ordinal distance
# - binary: exact match (1.0 if equal else 0.0)
# - ordinal / numeric: normalized 1 - |a - b| / range
FEATURE_TYPES: dict[str, tuple[str, float]] = {
    "emr_flag_raw": ("binary", 1.0),
    "age_ge_50_flag_raw": ("binary", 1.0),
    "gender_raw": ("binary", 1.0),
    "tumor_location_code_raw": ("nominal", 1.0),
    "perineural_invasion_raw": ("binary", 1.0),
    "tumor_deposits_count_raw": ("numeric", 8.0),
    "lymph_node_positive_raw": ("binary", 1.0),
    "pn_stage_raw": ("ordinal", 2.0),
    "pm_stage_raw": ("binary", 1.0),
    "tnm_stage_raw": ("ordinal", 3.0),
    "kras_status_raw": ("binary", 1.0),
    "braf_test_raw": ("binary", 1.0),
    "mmr_msi_status_raw": ("binary", 1.0),
    "nras_status_raw": ("binary", 1.0),
}

DEFAULT_TASK_WEIGHTS: dict[str, dict[str, float]] = {
    "nras_prediction": {
        "kras_status_raw": 2.5,
        "tnm_stage_raw": 1.5,
        "pn_stage_raw": 1.2,
        "pm_stage_raw": 1.2,
        "tumor_location_code_raw": 1.2,
        "tumor_deposits_count_raw": 1.0,
        "perineural_invasion_raw": 1.0,
        "age_ge_50_flag_raw": 0.8,
        "gender_raw": 0.6,
        "braf_test_raw": 0.5,
        "mmr_msi_status_raw": 0.5,
        "emr_flag_raw": 0.3,
        "lymph_node_positive_raw": 1.0,
    },
    "os_prognosis": {
        "tnm_stage_raw": 3.0,
        "pm_stage_raw": 2.5,
        "pn_stage_raw": 2.0,
        "tumor_deposits_count_raw": 1.8,
        "perineural_invasion_raw": 1.5,
        "lymph_node_positive_raw": 1.5,
        "kras_status_raw": 1.2,
        "nras_status_raw": 1.0,
        "age_ge_50_flag_raw": 1.0,
        "tumor_location_code_raw": 0.8,
    },
    "dfs_prognosis": {
        "tnm_stage_raw": 3.0,
        "pm_stage_raw": 2.5,
        "pn_stage_raw": 2.0,
        "tumor_deposits_count_raw": 1.8,
        "perineural_invasion_raw": 1.5,
        "lymph_node_positive_raw": 1.5,
        "kras_status_raw": 1.2,
        "nras_status_raw": 1.0,
        "age_ge_50_flag_raw": 1.0,
        "tumor_location_code_raw": 0.8,
    },
}


def _pair_similarity(val_a: Any, val_b: Any, ftype: str, span: float) -> float:
    if ftype in ("binary", "nominal"):
        return 1.0 if val_a == val_b else 0.0
    diff = abs(float(val_a) - float(val_b))
    return max(0.0, 1.0 - diff / max(span, 1.0))


class StructuredSimilarityRetriever:
    """Retrieves similar historical patients strictly from an authorized pool."""

    def __init__(
        self,
        store: NrasDataStore,
        *,
        task_name: str,
        authorized_pool_ids: Iterable[str],
        forbidden_eval_ids: Iterable[str] = (),
        weights: dict[str, float] | None = None,
    ):
        self.store = store
        self.task_name = task_name
        self.cfg = store.get_task_config(task_name)
        self.allowed_fields = store.allowed_input_fields(task_name)
        self.forbidden_fields = store.forbidden_fields(task_name)
        self.pool_ids = sorted(set(authorized_pool_ids))
        self.forbidden_eval_ids = set(forbidden_eval_ids)

        overlap = set(self.pool_ids) & self.forbidden_eval_ids
        if overlap:
            raise VisibilityViolationError(
                f"Similarity pool overlaps with forbidden eval/test patients: {sorted(overlap)[:5]}"
            )

        self.weights = weights or DEFAULT_TASK_WEIGHTS.get(task_name, {})

    def retrieve(
        self,
        query_features: dict[str, Any] | ObservationLedger,
        *,
        query_patient_id: str | None = None,
        top_k: int = 5,
        include_pool_labels: bool = False,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k similar patients from authorized_pool_ids.

        - Never returns query_patient_id (raises if query_patient_id is in pool_ids
          unless explicitly absent).
        - Evaluates similarity ONLY on features observed (non-None) in query_features,
          keeping unknown/unobserved distinct from 0/negative.
        - Respects task visibility: never uses forbidden/target fields of query.
        """
        if query_patient_id is not None and query_patient_id in self.pool_ids:
            raise VisibilityViolationError(
                f"Self-retrieval leakage blocked: query_patient_id '{query_patient_id}' is inside retrieval pool"
            )

        if isinstance(query_features, ObservationLedger):
            if query_features.task_name != self.task_name:
                raise VisibilityViolationError(
                    f"Ledger task '{query_features.task_name}' != retriever task '{self.task_name}'"
                )
            q_map = query_features.observed_values()
        else:
            q_map = dict(query_features)

        # Reject forbidden keys in query
        bad_keys = set(q_map.keys()) & self.forbidden_fields
        if bad_keys:
            raise VisibilityViolationError(
                f"Query features contain forbidden fields for task '{self.task_name}': {sorted(bad_keys)}"
            )

        active_feats = [
            f for f, v in q_map.items()
            if v is not None and f in FEATURE_TYPES and f in self.allowed_fields
        ]
        if not active_feats:
            return []

        scored: list[tuple[float, int, str, dict[str, Any]]] = []
        for cand_id in self.pool_ids:
            cand_feats = self.store.get_full_allowed_baseline(self.task_name, cand_id)
            num = 0.0
            den = 0.0
            matched_count = 0
            for f in active_feats:
                cval = cand_feats.get(f)
                if cval is None:
                    continue
                ftype, span = FEATURE_TYPES[f]
                w = float(self.weights.get(f, 1.0))
                sim = _pair_similarity(q_map[f], cval, ftype, span)
                num += w * sim
                den += w
                matched_count += 1
            score = num / den if den > 0 else 0.0
            scored.append((score, matched_count, cand_id, cand_feats))

        scored.sort(key=lambda x: (-x[0], -x[1], x[2]))
        results: list[dict[str, Any]] = []
        for rank, (score, matched_count, cand_id, cand_feats) in enumerate(scored[:top_k], start=1):
            entry: dict[str, Any] = {
                "rank": rank,
                "neighbor_pool_id": cand_id,
                "similarity": round(score, 4),
                "compared_feature_count": matched_count,
                "features": {f: cand_feats[f] for f in active_feats if f in cand_feats},
            }
            if include_pool_labels:
                entry["reference_labels"] = self.store.get_target_labels(self.task_name, cand_id)
            results.append(entry)
        return results
