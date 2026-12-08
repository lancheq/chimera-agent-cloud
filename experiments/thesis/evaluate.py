"""Structural checks, separate lock-after scoring, and publication-ready exports."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from compat import YES, NO, UNKNOWN, equivalents, atom_key, atoms, condition_state, pin, read
from contracts import atomic, require
from engine import Journal
from contracts import attempts, latest_result


def costs(path):
    totals = Counter()
    for attempt in attempts(path):
        events = Journal(attempt/"requests.jsonl",repair=False).records
        sends = {e["id"]: e for e in events if e["kind"]=="send"}
        responses = {e["id"]: e for e in events if e["kind"]=="response"}
        require(responses.keys() <= sends.keys(), "Response has no durable send intent")
        require(len(sends)==sum(e["kind"]=="send" for e in events) and
                len(responses)==sum(e["kind"]=="response" for e in events), "Duplicate model receipt")
        totals["model_requests"] += len(sends)
        totals["unmetered_attempts"] += len(sends.keys()-responses.keys())
        for e in responses.values():
            reason = (e["response"].get("choices") or [{}])[0].get("finish_reason")
            totals["truncated_responses"] += reason == "length"
            u = e["response"].get("usage")
            if u:
                totals["input_tokens"]+=u["prompt_tokens"]
                totals["output_tokens"]+=u["completion_tokens"]
            else:
                totals["unmetered_attempts"]+=1
            totals["model_seconds"] += e["seconds"]
        totals["format_repairs"] += len({e["fingerprint"] for e in events if e["kind"]=="format_repair"})
        totals["transport_errors"] += sum(e["kind"]=="transport_or_preflight" for e in events)
        totals["preflight_calls"] += max(len(sends),sum(e["kind"]=="preflight" for e in events))
        totals["preflight_seconds"] += sum(e.get("seconds",0) for e in events if e["kind"]=="preflight")
        totals["attempts"] += 1
    return totals


def check(directory, announce=True):
    manifest = read(directory/"run.json")
    states = Counter()
    for slot in manifest["plan"]:
        path = directory/"slots"/slot["id"]
        result, attempt = latest_result(path)
        if not result:
            states["pending"] += 1
        else:
            require(all(result[k]==slot[k] for k in slot), "Slot identity differs from run plan")
            require(result["terminal"] in (None, YES, NO, UNKNOWN), "Bad terminal")
            states["error" if result["error"] else "complete"] += 1
        costs(path)
    if announce:
        print(dict(states))
    return states


def metrics_for_result(result, label, exact_rule, located, eligible):
    """Metric contract applies equally to all arms after inference is sealed."""
    terminal, raw = result["terminal"], result.get("raw")
    end_support,_=condition_state(label["expression"],result["observed"],{},set(),0)
    expected=label["expected"]
    omitted={atom_key(a) for a in label.get("omitted_atoms",[])}
    detected=set(result["detected"])
    restored=set(result["restored"])
    supported=end_support==terminal and exact_rule and result["source_complete"]
    correct=terminal==expected and (terminal==UNKNOWN or supported)
    c=Counter(scored=1, correct_location=located, exact_rule=exact_rule, omissions=bool(omitted),
              intact=not omitted, correct=correct, correct_unknown=correct and terminal==UNKNOWN,
              omission_detected=bool(omitted) and detected==omitted,
              false_alert=not omitted and bool(detected),wrong_alert=bool(detected-omitted),
              exact_recovery=bool(omitted) and restored==omitted and exact_rule,
              wrong_recovery=bool(restored) and (restored!=omitted or not exact_rule),
              unsupported_determinate=terminal in (YES,NO) and not supported,
              raw_present=raw is not None,raw_matches_reference=raw==expected,
              raw_unsupported=raw in (YES,NO) and (raw!=end_support or not exact_rule or not result["source_complete"]),
              semantic_veto=raw in (YES,NO) and terminal==UNKNOWN,
              false_abstention=expected in (YES,NO) and terminal==UNKNOWN,
              format_invalid=str(result.get("error") or "").startswith("INVALID_RESPONSE"),
              facts_still_missing=sum(result["observed"].get(k)!=[v] for k,v in eligible.items()))
    failure=result.get("error") or result.get("stop")
    if not correct and not result.get("error"):
        failure=("wrong_or_unsupported_determinate" if terminal in (YES,NO) else
                 "source_or_catalog_missing" if not result.get("catalog_match") else
                 "condition_evidence_incomplete" if not result["source_complete"] else
                 "unacquired_fact" if end_support==UNKNOWN and eligible else "application_or_abstention")
    return c,failure


def evaluate(directory, output=None):
    states = check(directory,False)
    require(not states["pending"], "Evaluation needs a sealed run; execute resume first")
    manifest = read(directory/"run.json")
    dataset = Path(manifest["config"]["dataset"])
    require(all(pin(Path(p))==sha for p,sha in manifest["pins"].items() if
                Path(p).parent==dataset or Path(p)==Path(manifest["config"]["catalog"])),
            "Runtime data or catalog differ from the sealed run")
    reference_path=dataset/"references.json"
    reference=read(reference_path)
    broker=read(dataset/"broker.json")
    catalog = read(Path(manifest["config"]["catalog"]))
    rules = {(e["unit"]["binding"]["record_id"], e["goal"]): e for e in catalog["entries"].values()}
    goals = {r["case"]: r["goal"] for r in read(dataset/"runtime.json")}
    body, counts, across = [], defaultdict(Counter), defaultdict(dict)
    for slot in manifest["plan"]:
        root=directory/"slots"/slot["id"]
        result,_=latest_result(root)
        arm, case = slot["arm"], slot["case"]
        actual=result["terminal"]
        c=costs(root)
        c.update(cases=1, determinate=actual in (YES,NO), unknown=actual==UNKNOWN,
                 missing_terminal=actual is None, invalid_tools=sum(not e["returned"] for e in result["ledger"]),
                 fact_returns=sum(e["tool"]=="fact" and e["returned"] for e in result["ledger"]),
                 source_bytes=sum(e["bytes"] for e in result["ledger"] if e["tool"]=="source"))
        c["decision_seconds"]+=result["seconds"]
        if "route_seconds" in result:
            c["route_receipts"] += 1
            c["route_seconds"] += result["route_seconds"]
        elif "route_receipts" not in c:
            c["route_receipts"] = 0
        label=reference.get(case)
        failure=result["error"] or result["stop"]
        eligible = broker[case]
        c["fact_available"] += len(eligible)
        c["available_facts_observed"] += sum(result["observed"].get(k)==[v] for k,v in eligible.items())
        if label:
            located=result["retrieved_record"]==label["record"]
            entry=rules.get((label["record"],goals[case]))
            exact_rule=bool(located and entry and
                {atom_key(a) for a in atoms(label["expression"])}==set(entry["parsed"]["citations"]) and
                equivalents(label["expression"],entry["parsed"]["expression"]) and
                ("grade" not in label or entry["parsed"]["record"]["grade"]==label["grade"]))
            scored,failure=metrics_for_result(result,label,exact_rule,located,eligible)
            c.update(scored)
            across[case][arm]=bool(scored["correct"])
        counts[arm].update(c)
        body.append({**slot,"terminal":actual,"raw":result.get("raw"),"failure":failure,
                     "stratum":label.get("stratum") if label else None,**c})
    pairs={}
    for a in counts:
        for b in counts:
            if a>=b:
                continue
            matched=[(v[a],v[b]) for v in across.values() if a in v and b in v]
            pairs[f"{a}/{b}"]={"pairs":len(matched),"first_only":sum(x and not y for x,y in matched),
                             "second_only":sum(y and not x for x,y in matched)}
    dest = output or directory/"evaluation.json"
    build_ledger=Path(manifest["config"]["catalog"]).with_name("offline_cost.json")
    offline=read(build_ledger) if build_ledger.exists() else read(Path(manifest["config"]["catalog"])).get("offline_cost",{})
    by_stratum=defaultdict(Counter)
    for row in body:
        fields=("cases","scored","correct","false_abstention","exact_recovery","wrong_recovery",
                "unsupported_determinate","raw_unsupported","semantic_veto","fact_returns","fact_available",
                "model_requests","input_tokens","output_tokens","correct_location")
        by_stratum[f"{row['arm']}/{row['stratum']}"].update({k:row.get(k,0) for k in fields})
    atomic(dest,{"arms":counts,"paired":pairs,"rows":body,"reference_sha256":pin(reference_path),
                 "catalog_build_cost":offline,"strata":by_stratum,
                 "failures":Counter(r["failure"] for r in body if not r.get("correct")),
                 "scorer_sha256":pin(Path(__file__).resolve()), "mode":manifest["mode"],"runtime_slots":len(manifest["plan"]),"states":states})
    print(f"Scored {len(body)} slots → {dest}")


def report(directory, output=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data=read(directory/"evaluation.json")
    out=output or directory/"report"
    out.mkdir(parents=True,exist_ok=True)
    with (out/"arms.csv").open("w",newline="") as file:
        fields=sorted({k for row in data["arms"].values() for k in row})
        writer=csv.DictWriter(file,fieldnames=["arm",*fields])
        writer.writeheader()
        writer.writerows({"arm":arm,**row} for arm,row in data["arms"].items())
    with (out/"cases.csv").open("w",newline="") as file:
        fields=sorted({k for row in data["rows"] for k in row})
        writer=csv.DictWriter(file,fieldnames=fields)
        writer.writeheader()
        writer.writerows(data["rows"])
    fig,ax=plt.subplots(figsize=(7.4,4.4),layout="constrained")
    arms=data["arms"]
    if any(r.get("scored") for r in arms.values()):
        marks = [r for r in arms.values() if r.get("scored")]
        x = [r.get("input_tokens",0)/r["cases"] for r in marks]
        y = [r.get("correct",0)/r["scored"] for r in marks]
        ax.scatter(x,y,c="#126461")
        for i,(arm,r) in enumerate((item for item in arms.items() if item[1].get("scored"))):
            ax.annotate(arm,(x[i],y[i]),xytext=(5,6 if i%2 else -11),textcoords="offset points",fontsize=8)
        ax.set(xlabel="Metered input tokens per attempted case",ylabel="Evidence-supported correct terminal fraction",
               ylim=(-0.08,1.08))
    else:
        ax.bar(list(arms),[row.get("input_tokens",0) for row in arms.values()])
        ax.set(ylabel="Metered input tokens")
    ax.grid(alpha=.2)
    for extension in ("pdf","png"):
        fig.savefig(out/f"reliability_cost.{extension}",dpi=180)
    plt.close(fig)
    atomic(out/"paired_and_offline.json",{k:data[k] for k in ("paired","catalog_build_cost","failures")})
    print(f"Report and figures → {out}")
