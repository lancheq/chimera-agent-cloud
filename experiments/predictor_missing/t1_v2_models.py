"""Retrospective grouped T1 OOF, plus a separately supervised importance head."""
from collections import Counter

import numpy as np
from scipy.special import logit
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, f1_score, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from t1_v2_intake import (FEATURES, OUT, TRANSFER, RATIONALE, TARGET, WEIGHT_KEYS, WEIGHT_LEVELS,
                          freeze_sources, from_release, path_for, pin, read, write)
from t1_v2_policy import replay_policies

SEED = 319
ARMS = ("legacy_lr_terminal_train", "lr_literal_zero", "lr_train_median", "hgb_native_nan", "hgb_native_nan_states")
PRIOR_MODE = dict(age="noted", fh="important", cspca="noted", pirads="decisive", vol="noted",
                  psa="important", comorbidity="noted", psad="important", dre="important", bx="noted")


def check_locked_inputs():
    names = ("observed_views.json", "fold_map.json", "case_rag_projection.json", "case_rag_schema.json")
    contract = {"feature_and_fold_fingerprints": {name: pin(OUT/name) for name in names},
        "primary": "Age at scoped released encounter only, retrospective. Historical decision qualification remains 0.",
        "sensitivity": "Scoped upfront DRE and only exact same-release successful tool evidence; unknown historical time marked.",
        "arms": list(ARMS), "scope": "Training release only, group-level OOF on frozen common splits.",
        "calibration": "Three inner patient-group folds, logistic calibration on OOF train probabilities.",
        "policy": "Prefix data and sealed observed returns. No live intervention or unseen tool value substitution.",
        "model_seed": SEED, "chance_prior_label_source": "Official training release T1 decision.",
        "importance_heads": ["medical_prior", "fold_frequency", "patient_context", "conditions_only", "context_and_importance"],
        "retrieval_budgets": [1,2], "binary_decision_threshold": 0.5}
    write(OUT/"analysis_lock.json",contract)
    return contract


def prepare_targets(rows):
    roster, _, hashes = freeze_sources()
    cases = {r["slot"]:r["case"] for r in roster}
    labels, compatible, revealed, provenance = [], [], [], Counter()
    for row in rows:
        case = cases[row["slot"]]
        for source,name in (("official_label",TARGET),("official_reasoning",RATIONALE)):
            assert row["source_receipts"][source] == hashes[str(path_for(case,name).relative_to(TRANSFER))]
        official = from_release(case,TARGET,hashes)
        if official not in ("yes","no"):
            raise ValueError("Unsupported published label")
        labels.append(int(official=="yes"))
        reason = from_release(case,RATIONALE,hashes)
        provenance["reasoning_file_bound"] += 1
        weights = reason.get("variable_weights")
        if not isinstance(weights,dict) or set(weights)-set(WEIGHT_KEYS):
            raise ValueError("Unexpected reasoning supervision shape")
        provenance["reasoning_has_text"] += bool(reason.get("free_text") and isinstance(reason["free_text"],str))
        provenance["complete_weight_keys"] += set(weights)==set(WEIGHT_KEYS)
        provenance["reveal_sequence_present"] += isinstance(reason.get("reveal_sequence"),list)
        provenance["reveal_sequence_nonempty"] += bool(reason.get("reveal_sequence"))
        provenance["nonofficial_or_unknown_weight_cells"] += sum(v not in WEIGHT_LEVELS for v in weights.values())
        compatible.append([WEIGHT_LEVELS.index(weights[k]) if weights.get(k) in WEIGHT_LEVELS else -1
                           for k in WEIGHT_KEYS])
        reveal = reason.get("reveal_sequence")
        if reveal is not None and (not isinstance(reveal,list) or any(not isinstance(v,str) for v in reveal)):
            raise ValueError("Unexpected reveal sequence supervision shape")
        revealed.append(set(reveal or []))
    return np.array(labels),np.array(compatible),revealed,dict(provenance)


def design(rows, stage, main):
    values, statuses = [], []
    for row in rows:
        view = row["views"][stage]
        v = view["values"]
        values.append([np.nan if v[name] is None else v[name] for name in FEATURES])
        acquired = set(view["tool_order"])
        statuses.append([
            "get_mri_report" in acquired, bool(acquired & {"get_psa_trend","get_lab_results"}),
            view["units"] == 3,
        ])
    x = np.array(values)[:, :1] if main else np.array(values)
    missing = np.isnan(x).astype(float)
    state = missing if main else np.column_stack((missing,np.array(statuses,dtype=float)))
    return x, state


def estimator(name, y):
    if len(np.unique(y))<2:
        return DummyClassifier(strategy="prior")
    if name.startswith("hgb"):
        return HistGradientBoostingClassifier(learning_rate=0.08,max_leaf_nodes=7,max_iter=55,
                 min_samples_leaf=6,l2_regularization=2,early_stopping=False,random_state=SEED)
    impute = (SimpleImputer(strategy="constant",fill_value=0,keep_empty_features=True)
              if name=="lr_literal_zero" else SimpleImputer(strategy="median",keep_empty_features=True))
    return make_pipeline(impute,StandardScaler(),LogisticRegression(C=.5,class_weight="balanced",max_iter=300))


def fitted_estimator(arm, x, y):
    # A feature which is empty or constant in this fitting fold cannot split.
    # Filtering before HGB also prevents the installed bin mapper from failing
    # on an all-NaN column. No held-out row is inspected to select columns.
    if arm.startswith("hgb"):
        columns = np.array([len(np.unique(col[np.isfinite(col)]))>1 for col in x.T])
    else:
        columns = np.ones(x.shape[1],dtype=bool)
    data = x[:,columns] if columns.any() else np.zeros((len(x),1))
    model = estimator(arm,y) if columns.any() else DummyClassifier(strategy="prior")
    return model.fit(data,y), columns


def positive(est, x):
    if 1 not in est.classes_:
        return np.zeros(len(x))
    return est.predict_proba(x)[:,list(est.classes_).index(1)]


def fitted_positive(fitted,x):
    model,columns=fitted
    return positive(model,x[:,columns] if columns.any() else np.zeros((len(x),1)))


def logit_col(p):
    return logit(np.clip(p,1e-5,1-1e-5)).reshape(-1,1)


def fit_calibrated(arm, train_view, eval_view, y, groups, train):
    inner = np.empty(len(train))
    for fit,val in GroupKFold(n_splits=3).split(train,groups=groups[train]):
        assert set(groups[train[fit]]).isdisjoint(groups[train[val]])
        idx = train[fit]
        model = fitted_estimator(arm,train_view[idx],y[idx])
        inner[val] = fitted_positive(model,eval_view[train[val]])
    calibration = (LogisticRegression(C=1,max_iter=300) if len(np.unique(y[train]))>1
                   else DummyClassifier(strategy="prior"))
    calibration.fit(logit_col(inner),y[train])
    fitted = fitted_estimator(arm,train_view[train],y[train])
    return fitted, calibration


def evaluate_binary(y, p):
    decisions = (p>=.5).astype(int)
    bins = []
    for i in range(5):
        lo,hi=i/5,(i+1)/5
        m=(p>=lo)&(p<=hi if i==4 else p<hi)
        if m.any():
            bins.append({"n":int(m.sum()),"probability":float(p[m].mean()),"rate":float(y[m].mean())})
    return {"n":len(y),"accuracy":float(accuracy_score(y,decisions)),
            "macro_f1":float(f1_score(y,decisions,average="macro",labels=[0,1],zero_division=0)),
            "brier":float(brier_score_loss(y,p)),"log_loss":float(log_loss(y,p,labels=[0,1])),
            "auroc":float(roc_auc_score(y,p)),"average_precision":float(average_precision_score(y,p)),
            "ece5":float(sum(b["n"]*abs(b["probability"]-b["rate"]) for b in bins)/len(y)),
            "calibration_bins":bins,"positive_predictions":int(decisions.sum())}


def decisions(rows, y, groups, folds, main):
    all_metrics, predictions, terminal = {}, {}, []
    full,_ = design(rows,"b3",main)
    baseline = np.array([r["generative_terminal_decision"]=="yes" for r in rows])
    for i in range(4):
        stage=f"b{i}"
        x,status=design(rows,stage,main)
        all_metrics[stage],predictions[stage]= {},{}
        for arm in ARMS:
            view=np.column_stack((x,status)) if arm=="hgb_native_nan_states" else x
            train_view=full if arm=="legacy_lr_terminal_train" else view
            raw, calibrated=np.empty(len(y)),np.empty(len(y))
            for fit,test in folds:
                model,cal=fit_calibrated(arm,train_view,view,y,groups,fit)
                raw[test]=fitted_positive(model,view[test])
                calibrated[test]=positive(cal,logit_col(raw[test]))
                if i in (1,2) and arm=="lr_train_median" and not main:
                    terminal.append((i,test,model[0],cal))
            correct=(calibrated>=.5)==y
            baseline_correct=baseline==y
            all_metrics[stage][arm]={"raw":evaluate_binary(y,raw),"calibrated":evaluate_binary(y,calibrated),
                 "paired_vs_same_route_frozen_final":{"both_right":int((correct&baseline_correct).sum()),
                   "predictor_only_right":int((correct&~baseline_correct).sum()),
                   "agent_only_right":int((~correct&baseline_correct).sum()),
                   "both_wrong":int((~correct&~baseline_correct).sum())}}
            predictions[stage][arm]={"raw":raw.tolist(),"calibrated":calibrated.tolist()}
    return all_metrics, predictions,terminal


def ordinal_prior(mode):
    index=WEIGHT_LEVELS.index(mode)
    p=np.repeat(.10,4)
    p[index]=.70
    return p


def condition_relevance(key, x):
    if len(x) != len(FEATURES):
        return 1.
    value=dict(zip(FEATURES,x))
    rads=value["pirads_int"]
    if key=="pirads":
        return 1.5
    if key=="psad" and (np.isnan(rads) or rads<=3):
        return 1.4
    if key=="fh" and not np.isnan(rads) and rads<=3:
        return 1.3
    if key=="psa" and np.isnan(value["psa"]):
        return 1.25
    return 1.


def tilted(p, factor):
    score=p * np.array([1/factor,1,factor,factor])
    return score / score.sum()


def importance_metrics(y,p):
    mask=y>=0
    gt=y[mask]
    pred=p.argmax(2)[mask]
    important=(gt>=2).astype(int)
    pri=p[:,:,2:].sum(2)[mask]
    return {"n_cells":int(mask.sum()),"exact_accuracy":float(accuracy_score(gt,pred)),
            "ordinal_mae":float(np.abs(gt-pred).mean()),
            "macro_f1":float(f1_score(gt,pred,average="macro",labels=range(4),zero_division=0)),
            "important_brier":float(brier_score_loss(important,pri)),
            "important_average_precision":float(average_precision_score(important,pri))}


def importance(y, x, folds):
    keys=("medical_prior","fold_frequency","patient_context","conditions_only","context_and_importance")
    scores={k:np.empty((*y.shape,4)) for k in keys}
    for train,test in folds:
        for col,key in enumerate(WEIGHT_KEYS):
            eligible=train[y[train,col]>=0]
            labels=y[eligible,col]
            counts=np.bincount(labels,minlength=4)+.5
            freq=counts/counts.sum()
            context=np.tile(freq,(len(test),1))
            if len(np.unique(labels))>=2:
                model=make_pipeline(SimpleImputer(strategy="median",keep_empty_features=True),StandardScaler(),
                      LogisticRegression(C=.4,max_iter=300)).fit(x[eligible],labels)
                probabilities=np.full((len(test),4),.005)
                probabilities[:,model.classes_]=model.predict_proba(x[test])
                context=probabilities/probabilities.sum(1,keepdims=True)
            prior=ordinal_prior(PRIOR_MODE[key])
            scores["medical_prior"][test,col]=prior
            scores["fold_frequency"][test,col]=freq
            scores["patient_context"][test,col]=context
            for offset,i in enumerate(test):
                factor=condition_relevance(key,x[i])
                scores["conditions_only"][i,col]=tilted(prior,factor)
                scores["context_and_importance"][i,col]=tilted(context[offset],factor)
    summary = {}
    for key,p in scores.items():
        overall = importance_metrics(y,p)
        by_variable = {}
        for index,var in enumerate(WEIGHT_KEYS):
            target = y[:,index]
            present = target>=0
            by_variable[var] = {"n":int(present.sum()),
                "exact_accuracy":float((p[present,index].argmax(1)==target[present]).mean()),
                "important_brier":float(np.mean((p[present,index,2:].sum(1)-(target[present]>=2))**2))}
        summary[key] = overall | {"by_variable":by_variable}
    return summary,scores


def main():
    check_locked_inputs()
    view=read(OUT/"observed_views.json")
    rows=view["rows"]
    mapping=read(OUT/"fold_map.json")["rows"]
    assert [r["slot"] for r in rows]==[r["slot"] for r in mapping]
    groups=np.array([r["group"] for r in mapping])
    split=np.array([r["fold"] for r in mapping])
    folds=[]
    for n in range(5):
        train,test=np.where(split!=n)[0],np.where(split==n)[0]
        assert set(groups[train]).isdisjoint(groups[test])
        folds.append((train,test))
    write(OUT/"direct_appendix_lock.json", {"sha256":pin(OUT/"direct_same_release_views.json"),
        "same_folds_sha256":pin(OUT/"fold_map.json"),"clinical_qualification_n":0})
    y, weights, reveal, coverage = prepare_targets(rows)
    results, predictions, replay_models = {}, {}, None
    for contract in ("main", "unknown_time_sensitivity"):
        m,p,models=decisions(rows,y,groups,folds,contract=="main")
        results[contract]=m
        predictions[contract]=p
        if contract!="main":
            replay_models=models
    direct = read(OUT/"direct_same_release_views.json")
    assert [r["slot"] for r in direct["rows"]]==[r["slot"] for r in rows]
    m,p,_=decisions(direct["rows"],y,groups,folds,False)
    results["direct_scope_matched_sensitivity"]=m
    predictions["direct_scope_matched_sensitivity"]=p
    importance_scores={}
    for name, stages, strict in (("main",("b0","b3"),True),("unknown_time_sensitivity",("b0","b3"),False)):
        importance_scores[name]={}
        for stage in stages:
            x,_=design(rows,stage,strict)
            score, probability=importance(weights,x,folds)
            importance_scores[name][stage]=score
            if stage=="b0" and not strict:
                policy_prob=probability
    acquisition=replay_policies(rows,y,weights,reveal,policy_prob,replay_models)
    metrics={"published_decision_denominator":len(y),"label_counts":dict(Counter("yes" if x else "no" for x in y)),
              "strict_clinical_evaluation_n":0,"annotation_coverage":coverage,
              "weight_level_counts":dict(Counter(WEIGHT_LEVELS[x] for x in weights.flat if x>=0)),
              "decision_predictor":results,"variable_importance_predictor":importance_scores,
              "fixed_logged_tool_replay":acquisition,"new_model_requests":0,
              "frozen_route_decisions":{"adaptive_current_release":int(sum(
                  (r["generative_terminal_decision"]=="yes")==int(t) for r,t in zip(rows,y))),
                  "direct_older_release":int(sum(
                  (r["direct_generative_terminal_decision"]=="yes")==int(t) for r,t in zip(rows,y)))},
              "fold_majority_correct":int(sum(sum(y[test]==int(y[fit].mean()>=.5)) for fit,test in folds))}
    write(OUT/"evaluation.json",metrics)
    write(OUT/"oof_probabilities.json",{"slots":[r["slot"] for r in rows],"decision":predictions,
                          "variable_importance_sensitivity_b0":{k:v.tolist() for k,v in policy_prob.items()}})


if __name__=="__main__":
    main()
