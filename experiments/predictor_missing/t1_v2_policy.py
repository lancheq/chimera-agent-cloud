"""Replay only already acquired T1 returns. Unsupported actions stay unknown."""
from collections import Counter

import numpy as np
from scipy.special import logit

from t1_v2_intake import FEATURES, WEIGHT_KEYS

TOOLS = {
    "get_mri_report": ("pirads", "psad", "vol"),
    "get_psa_trend": ("psa",),
    "get_lab_results": ("psa",),
}
PROXY_ROLE = {
    "get_mri_report": "radiology_report",
    "get_psa_trend": "psa_trend",
    "get_lab_results": "laboratory_results",
}
MEASURED = {
    "get_mri_report": {"pirads_int","psad","vol"},
    "get_psa_trend": {"psa"},
    "get_lab_results": {"psa"},
}
VAR_FOR = {"pirads_int":"pirads","psad":"psad","vol":"vol","psa":"psa"}


def bundle_key(tools):
    return "+".join(sorted(tools))


def rank_policy(row, p, index):
    initial = row["views"]["b0"]["values"]
    estimates = {}
    for tool, keys in TOOLS.items():
        v = [p[index,WEIGHT_KEYS.index(key),2:].sum() for key in keys]
        estimates[tool] = float(max(v)) if any(initial[k] is None for k in MEASURED[tool]) else 0.
    return sorted(estimates, key=lambda t: (-estimates[t], t))


def fixed_order_choices(row, rank, budget):
    seen = row["views"]["b3"]["tool_order"]
    return [t for t in (seen if rank is None else rank) if t in seen][:budget]


def measure(row, chosen, important, revealed):
    bundles = row["fixed_observed_bundles"]
    before = bundles[""]
    unique = set()
    redundant = 0
    for i,tool in enumerate(chosen):
        after = bundles[bundle_key(chosen[:i+1])]
        new = {key for key in MEASURED[tool] if before[key] is None and after[key] is not None}
        redundant += not bool(new)
        unique.update((tool,key) for key in new)
        before=after
    strong = {VAR_FOR[key] for tool,key in unique
              if PROXY_ROLE[tool] in revealed and VAR_FOR[key] in important}
    vector = [np.nan if before[key] is None else before[key] for key in FEATURES]
    return vector, len({k for _,k in unique}), len(strong), redundant


def replay_policies(rows, y, weights, reveal, predictions, folds):
    objective = [set(WEIGHT_KEYS[j] for j,v in enumerate(reference) if v>=2)
                 for reference in weights]
    estimators = {(budget,column):(model,cal) for budget,test,model,cal in folds for column in test}
    result = {}
    for budget in (1,2):
        budget_metrics = {}
        for arm,p in [("actual_log_order",None),*predictions.items()]:
            counts=Counter()
            votes=[]
            for i,row in enumerate(rows):
                rank=rank_policy(row,p,i) if p is not None else None
                choices=fixed_order_choices(row,rank,budget)
                logged=row["views"]["b3"]["tool_order"]
                if rank is not None:
                    counts["top_action_not_logged"] += rank[0] not in logged
                    counts["top_action_matches_first_logged"] += bool(logged and rank[0]==logged[0])
                else:
                    counts["top_action_matches_first_logged"] += bool(logged)
                vec, fields, necessary, redundant = measure(row,choices,objective[i],reveal[i])
                counts.update(units=len(choices), independent_facts=fields,
                              weak_reference_priority_facts=necessary,redundant_no_new_scalar=redundant)
                model,cal=estimators[budget,i]
                p1=model.predict_proba(np.asarray([vec]))[0,list(model.classes_).index(1)] if 1 in model.classes_ else 0.
                c=cal.predict_proba([[logit(np.clip(p1,1e-5,1-1e-5))]])[0,list(cal.classes_).index(1)] if 1 in cal.classes_ else 0.
                votes.append(c>=.5)
            votes=np.array(votes)
            compare=np.array([r["generative_terminal_decision"]=="yes" for r in rows])==y
            correctness=votes==y
            budget_metrics[arm]={**counts, "n":len(rows),"decision_correct":int(correctness.sum()),
                "predictor_only_correct":int((correctness&~compare).sum()),
                "full_agent_only_correct":int((~correctness&compare).sum())}
        result[str(budget)]=budget_metrics
    return {"scope":"Fixed subsets of observed returns, evidence order modelled offline, support capped by logged tools.",
            "role_proxy":"Weight important/decisive + aligned official reference reveal + successfully extracted scalar.",
            "live_strategy_comparison":"NOT_RUN; logged supports do not identify unobserved actions or fresh model decisions.",
            "fixed_budget_results":result}
