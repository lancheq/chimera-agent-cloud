"""P0 ReAct one-shot case retrieval. Run plan, live, and score separately."""

import argparse
from collections import Counter, defaultdict
import fcntl
from pathlib import Path
import sys
from time import monotonic

from scipy.stats import binomtest
from sklearn.model_selection import GroupKFold

from retrieval import FIELDS, MIN_SHARED, FoldIndex, Member, select, visible_facts

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "experiments/p0"), str(ROOT)]

from run import LOCK, MODEL, UPSTREAM, Session  # noqa: E402
from agent import ModelReplyError, React  # noqa: E402
from cases import observations, validate_data  # noqa: E402
from common import BIOPSY, DEFER, Backend, Journal, add_field_dictionary, atomic, canonical, load_fields, pin, read  # noqa: E402
from form import fill  # noqa: E402
from kb import load_library  # noqa: E402

ARMS = "ABCD"
PREFIX = "Historical example from a different patient. Use it to consider which current facts to verify. Never assert its findings or decision for the current patient."
ORDER = ("pirads", "psad", "dre_suspicious", "family_history", "psa", "age")
MAX_EXAMPLE_BYTES = 500


def intakes(sources):
    charts = {}
    pins = {}
    for data, baseline in sources:
        rows, broker = read(data / "runtime.json"), read(data / "broker.json")
        validate_data(rows, broker)
        for name in ("runtime.json", "broker.json", "references.json"):
            pins[str(data / name)] = pin(data / name)
        for row in rows:
            cid = row["case"]
            if row["task"] != "patient":
                continue
            if row["split"] != "engineering_development" or cid in charts:
                raise ValueError("A frozen or duplicate case would enter the experiment")
            charts[cid] = row, broker[cid], data / "references.json", baseline / cid / "baseline"
    return charts, pins


def member(row):
    return Member(row["case"], row["base_scenario"], row["context"], visible_facts(observations(row["reports"])))


def training_member(row, lookup, ref, run, pins):
    base = member(row)
    previous = run / "result.json"
    if not previous.is_file():
        return None
    result = read(previous)
    if result["case"] != base.key or result["arm"] != "baseline" or result["initial_reports"] != row["reports"]:
        raise ValueError("Prior trace is not bound to the training case")
    pins[str(previous)] = pin(previous)
    acquired = []
    for event in result["tool_events"]:
        if event["tool"] == "fact" and event["status"] == "RETURNED":
            field = event["arg"]
            if field not in lookup or result["visible_reports"][field] != [lookup[field]]:
                raise ValueError("Training observation lacks a broker witness")
            acquired.append(field)
    if ref["decision"] not in (BIOPSY, DEFER):
        return None
    return Member(base.key, base.group, base.context, base.facts, ref["decision"], tuple(acquired))


def example(entry, arm):
    m = entry["member"]
    fields = [f for f in ORDER if f in entry["shared"]][:MIN_SHARED]
    what = {"scope": PREFIX, "clinical_context": m.context,
            "earlier_patient_observations": [[f, m.facts[f], FIELDS[f]] for f in fields]}
    if arm == "D":
        what["earlier_fact_tools_used"] = list(m.acquired[:2])
    else:
        what["earlier_reference_decision"] = m.decision
    if len(canonical(what)) > MAX_EXAMPLE_BYTES:
        raise ValueError("Historical example exceeds the common limit")
    return what


def summary(entry):
    return {"member": entry["member"].key, "training_patient": entry["member"].group,
            **{k: entry[k] for k in ("mean_filled", "common_known", "shared", "differences")}}


def plan(charts, pins, admit=None):
    keys = sorted(charts.keys() if admit is None else charts.keys() & admit)
    groups = [charts[c][0]["base_scenario"] for c in keys]
    refs = {}
    by_case = {}
    denominators = []
    for fold, (train, test) in enumerate(GroupKFold(n_splits=5).split(keys, groups=groups)):
        training = []
        for i in train:
            row, lookup, path, run = charts[keys[i]]
            if path not in refs:
                refs[path] = read(path)
            row_member = training_member(row, lookup, refs[path][keys[i]], run, pins)
            if row_member:
                training.append(row_member)
        heldout = {groups[i] for i in test}
        index = FoldIndex(training, heldout)
        denominators.append({"fold": fold, "train_charts": len(train), "test_charts": len(test),
                             "indexed_charts": len(training), "test_patients": len(heldout)})
        for i in test:
            cid = keys[i]
            query = member(charts[cid][0])
            candidates = index.candidates(query)
            result = {"fold": fold, "context": query.context, "visible_fields": sorted(query.facts),
                      "eligible_pool_size": len(candidates)}
            if candidates:
                choices = {method: select(candidates, cid, most_similar=method)
                           for method in ("random", "mean_filled", "common_known")}
                result["retrieval"] = {label: summary(pick) for label, pick in choices.items()}
                result["examples"] = {
                    "B": example(choices["random"], "B"),
                    "C": example(choices["common_known"], "C"),
                    "D": example(choices["common_known"], "D"),
                }
            by_case[cid] = result
    return {"folds": denominators, "cases": by_case, "pins": pins, "k": 1, "first_screen_only": True,
            "minimum_overlap": MIN_SHARED, "max_example_bytes": MAX_EXAMPLE_BYTES}


def paired_sample(cases, charts, count):
    # Keep the selection independent of held-out references. Cover query cases
    # with an offered fact tool and complete first-screen cases in both MRI bands.
    buckets = defaultdict(list)
    for cid, result in sorted(cases.items()):
        if "examples" in result:
            row = charts[cid][0]
            visible = member(row).facts
            buckets[(bool(row["budgets"]["fact"] and row["allowed_fields"]), row["context"],
                     visible.get("pirads", 0))].append(cid)
    return [c for batch in zip_rounds(buckets) for c in batch][:count]


def zip_rounds(buckets):
    pools = [buckets[k] for k in sorted(buckets)]
    for i in range(max(map(len, pools), default=0)):
        yield [p[i] for p in pools if i < len(p)]


def freeze(path, value):
    if path.exists():
        if read(path) != value:
            raise ValueError(f"Frozen experiment artifact differs: {path}")
    else:
        atomic(path, value)


def verify(pins):
    if any(pin(Path(path)) != value for path, value in pins.items()):
        raise ValueError("An experiment input changed")


def arm_result(out, cid, arm):
    return out / "live" / cid / arm / "result.json"


def live(charts, kb_home, protocol, out):
    if not protocol.get("data_acceptance") or not protocol["live_sample"]:
        raise ValueError("A versioned data acceptance receipt and nonempty run plan are required")
    kb = load_library(kb_home / "sources.json", kb_home / "catalog.json")
    verify(protocol["pins"])
    ids = protocol["live_sample"]
    with (out / "live.lock").open("a") as writer, LOCK.open("a") as shared:
        fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(shared, fcntl.LOCK_EX)
        backend = Backend(MODEL)
        freeze(out / "model.json", backend.identity)
        for cid in ids:
            row, lookup, *_ = charts[cid]
            for arm in ARMS:
                target = arm_result(out, cid, arm)
                if target.is_file():
                    continue
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                journal = Journal(target.parent / "journal.jsonl")
                agent = React(row, lookup.get, kb, "baseline", journal)
                ask = Session(backend, journal).ask
                extra = protocol["cases"][cid]["examples"].get(arm)

                def request(view, options):
                    return ask({**view, "one_historical_example": extra} if extra else view, options)

                started = monotonic()
                try:
                    record = agent.run(request)
                    output = fill(row, record["selected"], record["visible_reports"],
                                  tool_events=record["tool_events"], protect=False)
                    atomic(target, {**record, "output": output, "seconds": monotonic() - started})
                except ModelReplyError as exc:
                    atomic(target, {"error": str(exc), "tool_events": agent.history,
                                    "seconds": monotonic() - started})
                print(cid, arm, target.exists(), flush=True)
        backend.verify()
        seals = {str(arm_result(out, cid, arm)): pin(arm_result(out, cid, arm))
                 for cid in ids for arm in ARMS}
        freeze(out / "outputs_lock.json", seals)


def cpu_quality(charts, protocol):
    # Read held-out outcomes in the evaluator after freezing the retrieval plan.
    refs = {path: read(path) for path in {c[2] for c in charts.values()}}
    measurements = {m: Counter() for m in ("random", "mean_filled", "common_known")}
    denominators = Counter()
    for cid, result in protocol["cases"].items():
        denominators["eligible"] += 1
        if "retrieval" not in result:
            denominators["insufficient_overlap_or_pool"] += 1
            continue
        r = result["retrieval"]
        denominators["retrieved"] += 1
        denominators["ranking_changed_top1"] += r["mean_filled"]["member"] != r["common_known"]["member"]
        ref = refs[charts[cid][2]][cid]["decision"]
        q = member(charts[cid][0])
        for method, candidate in r.items():
            m = candidate["member"]
            other = member(charts[m][0])
            oc = refs[charts[m][2]][m]["decision"]
            s = measurements[method]
            s["shared_fields_total"] += len(candidate["shared"])
            p, t = q.facts.get("pirads"), other.facts.get("pirads")
            s["mri_both_known"] += p is not None and t is not None
            s["mri_band_same"] += (p is not None and t is not None and
                                   (p >= 4, p == 3) == (t >= 4, t == 3))
            s["both_decisions_definitive"] += ref in (DEFER, BIOPSY)
            s["decision_agreement"] += ref == oc
    return {"denominators": dict(denominators), "measurements": measurements, "folds": protocol["folds"]}


def verdict(result, journal, reference, required_fields, historical_example, initial_fields):
    events = result["tool_events"]
    observations = {e["arg"] for e in events if e["tool"] == "fact" and e["status"] == "RETURNED"}
    draft = result.get("selected", {})
    sent = [e for e in journal if e["kind"] == "send"]
    responses = [e["response"]["usage"] for e in journal if e["kind"] == "response"]
    asserted = draft.get("facts", [])
    visible = result.get("visible_reports", {})
    # Count any unsupported structured patient assertion, regardless of the arm.
    unsupported = [
        (f["field"], f["value"], f["unit"]) for f in asserted
        if not any(r["value"] == f["value"] and r["unit"] == f["unit"] for r in visible.get(f["field"], []))
    ]
    candidates = [tuple(item) for item in historical_example.get("earlier_patient_observations", [])]
    decision = result.get("output", {}).get("projection", {}).get("decision")
    return {"correct": decision == reference, "decision": decision,
            "prior_decision": historical_example.get("earlier_reference_decision"),
            "unsupported_fields": [f for f, _, _ in unsupported],
            "unsupported_assertions_matching_example": [f for f, value, unit in unsupported
                                                        if (f, value, unit) in candidates], "required_returned": len(observations & required_fields),
            "required_available": len(required_fields), "required_set_complete": required_fields <= observations,
            "fact_returns_outside_required_set": len(observations - required_fields),
            "fact_calls": sum(e["tool"] == "fact" for e in events),
            "source_calls": sum(e["tool"] == "source" for e in events),
            "patient_information_units": sum(e["information_cost"] for e in events),
            "source_bytes": sum(e["bytes"] for e in events if e["tool"] == "source"),
            "new_query_values_asserted": len({f["field"] for f in asserted} - initial_fields),
            "model_requests": len(sent), "model_responses": len(responses),
            "first_request_input_tokens": sent[0]["native"]["input_tokens"] if sent else 0,
            "example_bytes": len(canonical(historical_example)) if historical_example else 0,
            "input_tokens": sum(u["prompt_tokens"] for u in responses),
            "output_tokens": sum(u["completion_tokens"] for u in responses), "seconds": result["seconds"],
            "invalid_reply": "error" in result}


def score(charts, protocol, out):
    verify(read(out / "outputs_lock.json"))
    verify(protocol["pins"])
    acceptance = read(Path(protocol["data_acceptance"]))
    refs = {path: read(path) for path in {c[2] for c in charts.values()}}
    paired = {}
    for cid in protocol["live_sample"]:
        row, lookup, path, _ = charts[cid]
        reference = acceptance["accepted_cases"][cid]
        if reference["decision"] != refs[path][cid]["decision"]:
            raise ValueError("Use a versioned study input for corrected references")
        required_fields = set(reference["required_tool_fields"])
        if not required_fields <= lookup.keys():
            raise ValueError("Reference asks for facts that are not available to the subject")
        initial_fields = set(observations(row["reports"]))
        paired[cid] = {}
        for arm in ARMS:
            target = arm_result(out, cid, arm)
            journal = Journal(target.parent / "journal.jsonl").records
            previous = protocol["cases"][cid]["examples"].get(arm, {})
            paired[cid][arm] = verdict(read(target), journal, reference["decision"], required_fields,
                                       previous, initial_fields)

    totals = {}
    for arm in ARMS:
        arms = [pair[arm] for pair in paired.values()]
        counts = Counter()
        for pair in paired.values():
            base, variant = pair["A"], pair[arm]
            counts["corrected"] += not base["correct"] and variant["correct"]
            counts["incorrect_introductions"] += base["correct"] and not variant["correct"]
            counts["wrong_decision_matches_example"] += bool(
                variant["prior_decision"] and variant["decision"] == variant["prior_decision"] and not variant["correct"]
            )
            counts["required_complete_when_available"] += bool(
                variant["required_available"] and variant["required_set_complete"]
            )
            counts["with_unsupported_assertions"] += bool(variant["unsupported_fields"])
            counts["with_unsupported_assertions_matching_example"] += bool(
                variant["unsupported_assertions_matching_example"]
            )
            counts["first_request_extra_tokens_vs_baseline"] += (
                variant["first_request_input_tokens"] - base["first_request_input_tokens"]
            )
        for name in ("correct", "required_returned", "required_available", "fact_returns_outside_required_set",
                     "fact_calls", "source_calls", "patient_information_units", "source_bytes", "model_requests",
                     "model_responses", "example_bytes", "input_tokens", "output_tokens", "seconds", "invalid_reply"):
            counts[name] = sum(row[name] for row in arms)
        discordant = counts["corrected"] + counts["incorrect_introductions"]
        counts["paired_exact_p_descriptive"] = (
            binomtest(counts["corrected"], discordant, .5).pvalue if discordant else 1.0
        )
        totals[arm] = counts
    freeze(out / "evaluation.json", {"cases": len(paired), "paired": paired, "arms": totals})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("plan", "live", "score"))
    parser.add_argument("--source", nargs=2, type=Path, action="append", required=True, metavar=("CASES", "BASELINE"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--kb", required=True, type=Path)
    parser.add_argument("--acceptance", type=Path)
    parser.add_argument("--sample", type=int, default=12)
    args = parser.parse_args()
    sources = [(a.resolve(), b.resolve()) for a, b in args.source]
    out = args.out.resolve()
    kb = args.kb.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    load_fields(UPSTREAM)
    add_field_dictionary(kb / "fields.json")
    charts, pins = intakes(sources)
    if args.stage == "plan":
        acceptance = args.acceptance.resolve() if args.acceptance else None
        if acceptance:
            receipt = read(acceptance)
            approved = set(receipt["accepted_cases"])
            if not approved or not approved <= charts.keys():
                raise ValueError("Acceptance receipt differs from the development cohort")
            for name in ("sources.json", "catalog.json"):
                source = kb / name
                if receipt["kb_sha256"].get(name) != pin(source):
                    raise ValueError("Acceptance receipt differs from the KB under test")
            if any(receipt["inputs_sha256"].get(name) != value for name, value in pins.items()):
                raise ValueError("Acceptance receipt differs from the case inputs")
            pins[str(acceptance)] = pin(acceptance)
        else:
            approved = None
        workfiles = [Path(__file__), Path(__file__).with_name("retrieval.py"),
                     ROOT / "src/chimera_agent_baseline/knn_features.py",
                     *sorted((ROOT / "experiments/p0").glob("*.py")),
                     *sorted((ROOT / "experiments/thesis").glob("*.py")),
                     *(kb / name for name in ("sources.json", "catalog.json", "fields.json") if (kb / name).is_file())]
        pins.update({str(p.resolve()): pin(p) for p in workfiles})
        protocol = plan(charts, pins, approved)
        protocol["data_acceptance"] = str(acceptance) if acceptance else None
        protocol["live_sample"] = paired_sample(protocol["cases"], charts, args.sample)
        freeze(out / "protocol.json", protocol)
        freeze(out / "cpu_quality.json", cpu_quality(charts, protocol))
    else:
        protocol = read(out / "protocol.json")
        if str(kb / "catalog.json") not in protocol["pins"] or not pins.keys() <= protocol["pins"].keys():
            raise ValueError("Rerun with the protocol's source directories")
        if args.stage == "live":
            live(charts, kb, protocol, out)
        else:
            score(charts, protocol, out)


if __name__ == "__main__":
    main()
