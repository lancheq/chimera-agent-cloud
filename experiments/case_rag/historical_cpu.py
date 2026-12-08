"""Measure eligible neighbourhoods in the approved historic release projection."""

import argparse
from collections import Counter
from pathlib import Path
import json
import sys

from retrieval import FoldIndex, MIN_SHARED, Member, select

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/predictor_missing"))

from t1_v2_intake import STRUCTURED, TARGET, freeze_sources, from_release, pin, write  # noqa: E402

METHODS = ("random", "mean_filled", "common_known")
MODES = ("main", "sensitivity")
VIEWS = ("b0", "b1", "b2", "b3")


def evaluate(registered, projection, folds, schema):
    slots = set(registered)
    if len(registered) != 91 or len(projection) != 91 or len(folds) != 91 or not slots == projection.keys() == folds.keys():
        raise ValueError("Retrospective projection does not match registered slots")
    patient_folds = {}
    for slot in slots:
        patient = folds[slot]["group"]
        fold = folds[slot]["fold"]
        if patient_folds.setdefault(patient, fold) != fold:
            raise ValueError("A patient appears in two folds")

    summaries = {}
    neighbours = {}
    for v in VIEWS:
        for mode in MODES:
            name = f"{v}_{mode}"
            fields = tuple(schema["fields"]) if mode == "sensitivity" else ("age",)
            pool = {}
            for slot in slots:
                values = projection[slot][v][mode]
                if set(values) != set(fields):
                    raise ValueError("Projection contains an unexpected feature")
                if any(x is not None and type(x) not in (int, float) for x in values.values()):
                    raise ValueError("Projection contains a nonnumeric observation")
                context, _ = registered[slot]
                pool[slot] = Member(slot, folds[slot]["group"], context,
                                    {k: x for k, x in values.items() if x is not None})
            summary = Counter(query_cases=len(pool), known_contexts=sum(bool(m.context) for m in pool.values()))
            quality = {m: Counter() for m in METHODS}
            selections = {}
            contexts = {}
            for fold in sorted(set(patient_folds.values())):
                test = [slot for slot in slots if folds[slot]["fold"] == fold]
                train = [m for slot, m in pool.items() if folds[slot]["fold"] != fold and m.context]
                index = FoldIndex(train, {pool[s].group for s in test}, fields) if train else None
                for slot in sorted(test):
                    query = pool[slot]
                    by_context = contexts.setdefault(query.context or "unknown", Counter())
                    by_context["query_cases"] += 1
                    if not query.context:
                        summary["context_missing"] += 1
                        continue
                    if len(query.facts) < MIN_SHARED:
                        summary["fewer_than_three_known_fields"] += 1
                        continue
                    candidates = index.candidates(query) if index else []
                    if not candidates:
                        summary["no_candidate_within_context_and_overlap"] += 1
                        continue
                    selected = {m: select(candidates, slot, most_similar=m) for m in METHODS}
                    summary["retrieved"] += 1
                    by_context["retrieved"] += 1
                    by_context["retrieved_query_mri_known"] += "pirads_int" in query.facts
                    by_context["paired_mri_known_common"] += (
                        "pirads_int" in query.facts and "pirads_int" in selected["common_known"]["member"].facts
                    )
                    summary["rankings_differ_top1"] += selected["mean_filled"]["member"].key != selected["common_known"]["member"].key
                    selections[slot] = {}
                    _, outcome = registered[slot]
                    for method, entry in selected.items():
                        prior = entry["member"]
                        prior_outcome = registered[prior.key][1]
                        q = quality[method]
                        q["mri_both_known"] += "pirads_int" in query.facts and "pirads_int" in prior.facts
                        if "pirads_int" in query.facts and "pirads_int" in prior.facts:
                            x, y = query.facts["pirads_int"], prior.facts["pirads_int"]
                            q["same_mri_band"] += (x >= 4, x == 3) == (y >= 4, y == 3)
                        q["decision_agreement_descriptive"] += prior_outcome == outcome
                        q["shared_total"] += len(entry["shared"])
                        selections[slot][method] = {"training_slot": prior.key, "shared": entry["shared"],
                                                    "known_differences": entry["differences"]}
            summaries[name] = {"coverage": summary, "selection_quality": quality, "context_strata": contexts}
            neighbours[name] = selections
    return summaries, neighbours


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--direct-projection", type=Path)
    args = parser.parse_args()
    args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    source, _, hashes = freeze_sources()
    paths = [args.projection / f"{name}.json" for name in ("case_rag_projection", "fold_map", "case_rag_schema")]
    projection, folds, schema = (json.loads(path.read_text()) for path in paths)
    if schema["split"] != "retrospective_development_only" or folds["strict_clinical_n"] != 0:
        raise ValueError("Unexpected authority for supplied clinical observations")
    registered = {}
    for row in source:
        slot, case = row["slot"], row["case"]
        structured = from_release(case, STRUCTURED, hashes)
        context = structured.get("enc_type")
        if not isinstance(context, str):
            context = ""
        # Provenance-bound label is used for descriptive scoring after selection.
        # No rationale, label or clinical record is used in a distance.
        outcome = from_release(case, TARGET, hashes)
        if outcome not in ("yes", "no"):
            raise ValueError("Unexpected released T1 decision")
        registered[slot] = context.strip().casefold(), outcome
    if args.direct_projection:
        projection = json.loads(args.direct_projection.read_text())
        paths.append(args.direct_projection)
        views = {r["slot"]: {
            key: {"main": {"age": v["values"]["age"]}, "sensitivity": v["values"]}
            for key, v in r["views"].items()
        } for r in projection["rows"]}
    else:
        views = {r["slot"]: r["views"] for r in projection["rows"]}
    if len(views) != len(projection["rows"]):
        raise ValueError("Duplicate historic slot in projection")
    data, selections = evaluate(registered, views, {r["slot"]: r for r in folds["rows"]}, schema)
    write(args.out / "historical_selections.json", selections)
    write(args.out / "historical_cpu.json", {
        "measurements": data, "source_sha256": {path.name: pin(path) for path in paths},
        "context": "release encounter type, a matching stratum without verified clinical equivalence",
        "ledger_route": "Direct ReAct, same-release evidence by verified equivalence" if args.direct_projection
                        else "adaptive run with actual ledger, Phase 2 release",
        "interpretation": "retrospective retrieval and descriptive agreement on already exposed training release",
        "minimum_shared": MIN_SHARED, "folds": 5, "llm_requests": 0,
    })


if __name__ == "__main__":
    main()
