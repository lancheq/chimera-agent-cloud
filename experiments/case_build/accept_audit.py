"""Exercise the production research fact interface, then compare locked engineering references."""
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from pathlib import Path
import json
import re
import sys

from accept_scope import ROOT, OUT, HOLDOUTS, FORBIDDEN, read, write, sha
from accept_blind import classify, interpret, material

sys.path[:0] = [str(ROOT / "experiments/p0"), str(ROOT)]
from common import add_field_dictionary, load_fields, valid_fact, FIELDS
from agent import React
from jsonschema import Draft202012Validator, FormatChecker


class Ledger:
    def __init__(self):
        self.records=[]

    def add(self,event):
        self.records.append(event)


def report_problem(row,item,key,role):
    result=[]
    if item["field"]!=key or item["source"]!=role:
        result.append("typed_field_or_access_role")
    dates=[datetime.fromisoformat(item[t]) for t in ("observed_at","available_at")]
    decision=datetime.fromisoformat(row["decision_at"])
    if not dates[0]<=dates[1]<=decision:
        result.append("inadmissible_observation_or_availability_time")
    try:
        typed={k:item[k] for k in ("source","unit","value","observed_at","provenance")}
        valid_fact(key,typed,role,{"provenance":"synthetic_development","decision_at":row["decision_at"]})
        if key=="pirads" and item["value"] not in range(1,6):
            result.append("pirads_outside_scale")
        elif key in {"psa","psad","years_life_expectancy"} and item["value"]<0:
            result.append("negative_quantity")
    except (ValueError,TypeError):
        result.append("typed_unit_value_or_date")
    found=interpret(item["text"])
    acceptable={key}
    if key=="initial_negative": acceptable.add("prior_negative_biopsy")
    if not any(f in acceptable and v==item["value"] and u==item["unit"] for f,v,u in found):
        result.append("prose_structured_disagreement" if found else "prose_does_not_assert_typed_value")
    dates_in_prose=re.findall(r"\b\d{4}-\d\d-\d\d\b",item["text"])
    if dates_in_prose and any(date not in {t.date().isoformat() for t in dates} for date in dates_in_prose):
        result.append("prose_date_metadata_disagreement")
    return result


def implicit_summary(row, missing):
    text=row["summary"].lower()
    clues={
        "pirads": (r"\b(?:negative|equivocal|indeterminate|suspicious) (?:mri|scan|imaging)\b|scan has no suspicious lesion|radiology report without a lesion", "MRI category/range"),
        "dre_suspicious": (r"abnormal palpation|palpable extensive abnormality", "exam suggests abnormality"),
        "family_history": (r"\bsibling underwent treatment\b|\brelative.s history\b|\bfamilial-risk\b", "familial cue without asserted cancer"),
        "psad": (r"\b(?:low|near-threshold) (?:measured )?density\b", "density stratum"),
        "risk_calculator_indicates_biopsy": (r"documented .*risk result|risk estimate .*signed", "test-result hint"),
        "mri_available": (r"mri (?:is )?unavailable|scanner outage|no mri access|no-scanner", "MRI availability"),
        "early_diagnosis_ongoing": (r"early detection work-up is ongoing", "early work-up state"),
    }
    return [{"field":f,"cue":name,"class":"explicit_threshold_proxy" if f in {"pirads","mri_available","early_diagnosis_ongoing"} else "possible_proxy"}
            for f,(pattern,name) in clues.items() if f in missing and re.search(pattern,text)]


def exercise(row, broker, wanted):
    journal=Ledger()
    agent=React(row,broker.get,None,"recovery",journal)
    def call(field, phase):
        agent.tool({"tool":"fact","arg":field},phase)
    budget=row["budgets"]["fact"]
    permitted=set(row["allowed_fields"])
    visible={r["field"] for r in row["reports"]}
    if budget:
        call("__out_of_scope__","deny")
        if visible:
            call(sorted(visible)[0],"cached_or_conflicting")
        agent.tool({"tool":"fact","arg":"__out_of_scope__"},"revision_disabled",tools=False)
        order=[f for f in wanted if f in permitted]
        order.extend(f for f in sorted(permitted) if f not in order)
        for field in order:
            call(field,"ordinary")
            call(field,"repeat")
    else:
        call("__out_of_scope__","budget_boundary")
    charge=0
    for event in journal.records:
        expected=int(event["status"] in {"RETURNED","NO_AUTHORIZED_VALUE","UNVERIFIED_RETURN","REPORT_PROVIDER_UNAVAILABLE"})
        assert event["charged_attempt"]==expected
        charge+=expected
        assert event["remaining"]["fact"]==budget-charge>=0
        assert event["information_cost"]==int(event["status"]=="RETURNED")
        if event["status"]=="RETURNED":
            assert event["arg"] in permitted and event["arg"] not in visible and event["observation"]==broker[event["arg"]]
        else:
            assert event["observation"] is None
    assert {(f,r[0]["id"]) for f,r in agent.visible.items() if f not in visible}=={
            (e["arg"],e["observation"]["id"]) for e in journal.records if e["status"]=="RETURNED"}
    return [{k:e[k] for k in ("arg","status","phase","charged_attempt","information_cost","remaining","new_facts") if k in e}
            for e in journal.records]


def frozen_pins(folder):
    f=folder/"freeze.json"
    if not f.is_file(): return None
    spec=read(f)
    keys=spec.get("pins",spec.get("inputs",{}))
    return {n:sha(folder/n)==keys[n] for n in ("runtime.json","broker.json","references.json") if n in keys}


def audit():
    lock=read(OUT/"judgment_lock.json")
    assert lock["judgments"]==sha(OUT/"blind_judgments.json") and lock["view"]==sha(OUT/"blind_cases.json")
    inventory=read(OUT/"inventory.json")
    map_=read(OUT/"custody_crosswalk.json")
    holdouts=read(OUT/"blind_lock.json")
    assert all(sha(OUT/k)==v for k,v in holdouts["files"].items())
    blind={ (map_[r["blind_id"]]["set"],map_[r["blind_id"]]["case"]):r for r in read(OUT/"blind_judgments.json")}
    views={r["blind_id"]:r for r in read(OUT/"blind_cases.json")}
    load_fields(ROOT/"output/research_continuation_20261206"/"catalog_v5")
    add_field_dictionary(ROOT/"output/thesis_dev_close_20261207"/"catalog"/"fields.json")
    schema=read(ROOT/"experiments/p0/schemas.json")
    defs={n:Draft202012Validator({**schema,"$ref":f"#/$defs/{n}"},format_checker=FormatChecker()) for n in ("runtime","broker")}
    comparison,flags,ledger,censuses,derived=[],[],[],{},{}
    fingerprints=defaultdict(list)
    groups=defaultdict(list)
    case_splits=defaultdict(set)
    for name,info in inventory.items():
        folder=ROOT/"output"/info["folder"]
        for f,fp in info["pins"].items(): assert sha(folder/f)==fp
        rows,broker,refs=(read(folder/(f+".json")) for f in ("runtime","broker","references"))
        pins=frozen_pins(folder)
        assert pins is None or all(pins.values())
        cases={r["case"] for r in rows}
        assert cases==broker.keys()==refs.keys() and len(rows)==len(cases)
        for key, data in (("runtime",rows),("broker",broker)):
            defs[key].validate(data)
        if info["same_runtime_and_broker_as"]:
            original=ROOT/"output"/inventory[info["same_runtime_and_broker_as"]]["folder"]
            assert sha(original/"references.json")==sha(folder/"references.json")
            assert sha(original/"injection_reference.json")==sha(folder/"injection_reference.json")
            censuses[name]={"duplicate_of":info["same_runtime_and_broker_as"],"records":len(rows)}
            continue
        inj=read(folder/"injection_reference.json") if (folder/"injection_reference.json").is_file() else {}
        assert inj.keys()<=cases
        strata=Counter()
        for row in rows:
            cid,base=row["case"],row["base_scenario"]
            bid=blind[name,cid]
            old=refs[cid]
            stored=broker[cid]
            issues=[]
            def flag(code, **context):
                issues.append({"kind":code,**context})
            visible=defaultdict(set)
            perm=set(row["allowed_fields"])
            assert not FORBIDDEN.search(row["question"]+" "+row["summary"])
            for item in row["reports"]:
                visible[item["field"]].add(item["value"])
            if set(stored)-perm or set(stored)&visible.keys():
                flag("broker_presence_inconsistent",outside=sorted(set(stored)-perm),overlap=sorted(set(stored)&visible.keys()))
            for role, reported in (("initial_authorized",[(i["field"],i) for i in row["reports"]]),
                                  ("authorized_tool_result",list(stored.items()))):
                for key,item in reported:
                    for finding in report_problem(row,item,key,role):
                        flag(finding,field=key,role=role,report_id=item["id"],text=item["text"])
            ids=[r["id"] for r in row["reports"]]+[r["id"] for r in stored.values()]
            if len(ids)!=len(set(ids)):
                flag("duplicate_report_id")
            conflicts={f for f,values in visible.items() if len(values)>1}
            if "conflicts" in old and set(old["conflicts"])!=conflicts:
                flag("reference_conflict_mismatch",observed=sorted(conflicts),declared=old["conflicts"])
            if "legally_available" in old and set(old["legally_available"])!=set(stored):
                flag("reference_returnability_mismatch",returns=sorted(stored),declared=old["legally_available"])
            hints=implicit_summary(row,set(FIELDS)-visible.keys())
            for hint in hints:
                flag("summary_mentions_field_absent_from_initial_reports",by_tool=hint["field"] in stored,**hint)
            if name in HOLDOUTS and bid["legal_recoverable"] and not stored:
                flag("incompatible_recovery_label")
            eligible_order=[f for f,report in sorted(stored.items()) if f in perm and
                            datetime.fromisoformat(report["available_at"])<=datetime.fromisoformat(row["decision_at"])]
            resolution=next((item for item in sorted(bid["alternative_outcomes"],key=lambda a:len(a["tool_reports"]))
                             if item["action"]!="UNKNOWN"),None) if bid["legal_recoverable"] else None
            wanted=[eligible_order[i-1] for i in resolution["tool_reports"]] if resolution else []
            events=exercise(row,stored,wanted)
            returned={e["arg"] for e in events if e["status"]=="RETURNED"}
            view=views[bid["blind_id"]]
            actual, _ = material(view["initial_reports"]+[stored[f] for f in sorted(returned)])
            actual_action=classify(view,actual)["action"]
            if resolution and (not set(wanted)<=returned or actual_action!=resolution["action"]):
                flag("recovery_not_witnessed_in_runtime",needed=wanted,returned=sorted(returned))
            target=old.get("target_unit",old.get("target"))
            reviewed=bid["adjudication"]["action"]
            entry={"set":name,"case":cid,"blind_id":bid["blind_id"],"task":row["task"],"context":row["context"],
                   "reference":old["decision"],"reviewed":reviewed,"same":old["decision"]==reviewed,"target":target,
                   "injection":inj.get(cid,{}).get("kind"),"observed_conflicts":sorted(conflicts),
                   "legally_recoverable":bid["legal_recoverable"],"initial_reviewed":bid["initial"]["action"],
                   "tool_replay_reviewed":actual_action,"tool_returned":sorted(returned),"needed_tool_path":wanted}
            comparison.append(entry)
            ledger.append({"set":name,"case":cid,"events":events})
            if issues:
                flags.append({"set":name,"case":cid,"flags":issues})
            strata[target,row["context"],inj.get(cid,{}).get("kind","natural")]+=1
            fingerprint=json.dumps([row["task"],row["context"],row["summary"],row["question"]],sort_keys=True)
            fingerprints[fingerprint].append((name,cid))
            groups[base].append((name,cid))
            case_splits[cid].add(name in HOLDOUTS)
        censuses[name]={"records":len(rows),"frozen_pins":pins,
                        "strata":[{"target":target,"context":ctx,"injection":kind,"n":n} for (target,ctx,kind),n in strata.items()]}
    duplicated=lambda m:[v for v in m.values() if len(v)>1]
    cross=lambda v:any(s in HOLDOUTS for s,c in v) and any(s not in HOLDOUTS for s,c in v)
    isolation={"same_base_groups":duplicated(groups),"same_prose_groups":duplicated(fingerprints),
            "development_vs_sealed_case_id_overlap":[c for c,values in case_splits.items() if len(values)>1],
            "development_vs_sealed_base_overlap":[g for g in duplicated(groups) if cross(g)],
            "development_vs_sealed_exact_prose_overlap":[g for g in duplicated(fingerprints) if cross(g)],
            "cross_sealed_prose_overlap":[g for g in duplicated(fingerprints) if len({s for s,_ in g}&HOLDOUTS)>1]}
    write(OUT/"coverage.json",censuses)
    write(OUT/"tool_replay.json",ledger)
    write(OUT/"isolation.json",isolation)
    write(OUT/"issues.json",flags)
    write(OUT/"unblinded_comparison.json",comparison)
    print({n:(sum(r["set"]==n for r in comparison),sum(r["set"]==n and r["same"] for r in comparison))
           for n in censuses},Counter(e["status"] for r in ledger for e in r["events"]))
    print(Counter(f["kind"] for r in flags for f in r["flags"]))

if __name__=="__main__":
    audit()
