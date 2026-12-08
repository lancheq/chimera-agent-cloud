"""Bind T1 training-release input and reconstruct paid evidence prefixes."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import sqlite3

from langchain_core.messages import ToolMessage
from sklearn.model_selection import GroupKFold

from chimera_agent_baseline.agent.evidence_features import assemble_t1_observed_features, date_interval

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output/t1_supplement_20261207/predictor_v2"
CH = ROOT / "output/challenge_final_profile_20261204"
DIRECT = ROOT / "output/task_configuration_20261204/full/candidate"
TRANSFER = ROOT / "data/round2_materials_20261121/train_release_transfer/20261121_104011_78d1168e"
COHORT = ROOT / "output/system_integration_20261203/live/cohort.json"
QUALIFICATION = ROOT / "output/research_continuation_20261206/historical_qualification.json"
RELEASE = "train_release_chimera_phase2"
STRUCTURED = "structured-prompt.json"
CLINICAL = "prostate-biopsy-decision-clinical-data.json"
TARGET = "prostate-biopsy-decision.json"
RATIONALE = "prostate-biopsy-decision-reasoning.json"
TOOL_FIELDS = {"get_psa_trend": "psa_trend", "get_mri_report": "radiology_report",
               "get_lab_results": "laboratory_results"}
FEATURES = ("age", "dre_observed", "psa", "psad", "vol", "pirads_int")
WEIGHT_KEYS = ("age", "fh", "cspca", "pirads", "vol", "psa", "comorbidity", "psad", "dre", "bx")
WEIGHT_LEVELS = ("not_used", "noted", "important", "decisive")
POST = re.compile(r"\b(?:Gleason|ISUP|prostatectomy|biops(?:y|ies)\s+(?:results?|showed|confirmed|revealed)|"
                  r"histopathology|biopsy[- ]proven|post[- ]?(?:biopsy|treatment|operative)|"
                  r"(?:received|underwent|treated with)\s+(?:radiotherapy|androgen|surgery)|"
                  r"biochemical recurrence)\b", re.I)
MRI_DATE = re.compile(r"\b(?:date of (?:exam|scan|report)|(?:exam(?:ination)?|scan|report) date)\s*[:=]?\s*"
                      r"(\d{4}-\d{2}-\d{2}|\d{1,2} [A-Za-z]{3,9} \d{4})", re.I)


def read(file):
    return json.loads(file.read_bytes())


def pin(file):
    return sha256(file.read_bytes()).hexdigest()


def write(file, value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if file.exists():
        if file.read_text() != payload:
            raise ValueError(f"Sealed artifact changed: {file.name}")
        return
    with file.open("x") as stream:
        stream.write(payload)


def verified_json(path, expected):
    if path.is_symlink() or path.resolve(strict=True) != path:
        raise ValueError("Source path redirected")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Source digest changed")
    return json.loads(raw)


def path_for(case, filename):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", case) or case in (".", ".."):
        raise ValueError("Invalid enrolled case key")
    return TRANSFER / RELEASE / "task1" / case / filename


def freeze_sources():
    qualified = read(QUALIFICATION)
    manifest = TRANSFER / "MANIFEST.json"
    freeze = read(CH / "input_freeze.json")
    for path in (COHORT, manifest, CH / "input_freeze.json", CH / "full_outputs_lock.json"):
        if pin(path) != qualified["metadata_sha256"][str(path.relative_to(ROOT))]:
            raise ValueError("Historical admission binding differs")
    assert freeze["historical_as_of"] == "UNKNOWN"
    roster = [x for x in read(COHORT) if x["task"] == 1]
    staged = {r["slot"]: r for r in freeze["current_views"] if r["task"] == 1}
    assert len(roster) == len(staged) == 91 and set(staged) == {r["slot"] for r in roster}
    source_hashes = {item["relative_path"]: item["sha256"] for item in read(manifest)["files"]}
    return roster, staged, source_hashes


def from_release(case, file, hashes):
    p = path_for(case, file)
    return verified_json(p, hashes[str(p.relative_to(TRANSFER))])


def fold_map(roster, staged, hashes):
    result = []
    for row in sorted(roster, key=lambda r: r["slot"]):
        slot, case = row["slot"], row["case"]
        structured = from_release(case, STRUCTURED, hashes)
        assert staged[slot]["source"][STRUCTURED] == hashes[str(path_for(case, STRUCTURED).relative_to(TRANSFER))]
        pid = structured.get("pid")
        if not isinstance(pid, str) or not pid.strip():
            raise ValueError("Group identity is missing")
        group = sha256(("PREDICTOR-V2/local-patient-group/" + pid).encode()).hexdigest()
        result.append({"slot": slot, "group": group})
    groups = [r["group"] for r in result]
    splitter = GroupKFold(n_splits=5)
    for index, (_, test) in enumerate(splitter.split(result, groups=groups)):
        for i in test:
            result[i]["fold"] = index
    assert len({r["slot"] for r in result}) == 91 and all("fold" in x for x in result)
    return result


def attempt_for(root, slot):
    folder = root / slot
    complete = read(folder / "completed.json")
    attempt = folder / f"attempt{complete['attempt']:02d}"
    scope = read(attempt / "scope.json")
    assert scope["slot"] == slot and scope["task"] == 1 and set(scope["available_tools"]) == TOOL_FIELDS.keys()
    for filename, digest in scope["inputs"].items():
        if pin(attempt / "input" / filename) != digest:
            raise ValueError("Archived input digest differs")
    return attempt, complete, scope


def load_ledger(attempt, slot, data):
    ledger, = attempt.glob("audit/*/temporary_evidence/output/task1/*/information_access.sqlite")
    receipt = read(ledger.with_name("information_access_receipt.json"))
    with sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        binding, spent, admitted = db.execute("select binding,spent,attempts from meta").fetchone()
        binding = json.loads(binding)
        assert binding == receipt["binding"] and binding["case_id"] == slot and binding["task"] == 1
        assert db.execute("select count(*) from pending").fetchone() == (0,)
        events = [json.loads(v[0]) for v in db.execute("select event from events order by seq")]
        cache = {k.removeprefix("clinical:"): json.loads(v) for k,v,s in
                 db.execute("select key,payload,source from cache where key like 'clinical:%'")
                 if s == "successful_tool_return"}
    assert events[0]["status"] == "session_initialized"
    assert all(e["case_id"] == slot and e["session_id"] == binding["session_id"] for e in events)
    assert sum(e.get("charged_units", 0) for e in events) == spent <= binding["budget_units"]
    assert sum(e["status"] in ("reserved", "cache_returned") for e in events) == admitted <= binding["max_attempts"]
    seen = {}
    for e in events[1:]:
        if e["status"] == "reserved":
            seen[e["request_id"]] = e["tool"]
        if e["status"] in ("returned", "no_section_returned", "fetch_failed"):
            assert seen.pop(e["request_id"]) == e["tool"]
            if e["status"] != "returned" or not e["fields"]:
                continue
            assert e["status"] == "returned" and e["success"] is True and e["allowed"] is True
            assert e["fields"] == [TOOL_FIELDS[e["tool"]]]
    assert not seen
    assert set(cache) == {f for e in events if e["status"] == "returned" for f in e["fields"]}
    if not all(v == data[k] for k,v in cache.items()):
        raise ValueError("Cache value differs from the corresponding run input")
    materialized, = attempt.glob(f"audit/*/temporary_evidence/input/task1/agent_input/*/{CLINICAL}")
    bound_view = verified_json(materialized, binding["snapshot_id"])
    assert bound_view.pop("case_id") == slot and bound_view == data
    return cache, events, binding, ledger


def projected_sections(cache, enc):
    output = {}
    flags = Counter()
    for field, value in cache.items():
        if field == "radiology_report":
            times = [date_interval(m) for m in MRI_DATE.findall(value)] if isinstance(value,str) else []
            if not isinstance(value,str) or POST.search(value):
                flags["radiology_role_excluded"] += 1
            elif enc and any(x and x[0] > enc[1] for x in times):
                flags["mri_after_encounter_proxy_excluded"] += 1
            else:
                output[field] = value
        elif isinstance(value,list):
            admissible = []
            for observation in value:
                if not isinstance(observation,dict):
                    continue
                when = date_interval(observation.get("date"))
                if enc and when and when[0] > enc[1]:
                    flags[field+"_after_encounter_proxy_excluded"] += 1
                    continue
                admissible.append(observation)
            output[field] = admissible
    return output, flags


def dre(value):
    if not isinstance(value,str):
        return None
    normal = {"normal","benign","nonsuspicious","non-suspicious","negative"}
    abnormal = {"abnormal","suspicious","positive","palpable nodule"}
    v = value.strip().lower()
    if v in normal:
        return 0
    if v in abnormal:
        return 1
    return None


def numeric(age):
    return float(age) if type(age) in (int,float) and 0 < age < 120 else None


def stage_features(available, evidence, events, cutoff, slot, age, dre_value):
    acquired = {}
    flags = Counter()
    spent = 0
    for event in events[1:]:
        units = event.get("charged_units",0)
        if (cutoff < 3 and spent == cutoff) or spent + units > cutoff:
            break
        spent += units
        flags[event["status"]] += 1
        if event["status"] == "returned" and event["success"]:
            for field in event["fields"]:
                tool = event["tool"]
                if field in available:
                    acquired[tool] = {"field":field, "request_id":event["request_id"],
                                      "charged_units": units}
    messages = [ToolMessage(name=tool, tool_call_id=v["request_id"],
                            content=json.dumps({"case_id":slot, v["field"]:evidence[v["field"]]}))
                for tool,v in acquired.items() if v["field"] in evidence]
    detail = assemble_t1_observed_features(messages,slot)
    derived = detail["fields"]
    values = dict.fromkeys(FEATURES)
    values.update(age=age, dre_observed=dre_value, **derived)
    return {"values":values, "units":spent, "events":dict(flags),
            "tool_order":list(acquired), "evidence_roles":acquired,
            "extraction_status": {name: meta["status"] for name, meta in detail["evidence"].items()}}


def build():
    roster, staged, hashes = freeze_sources()
    folds = fold_map(roster, staged, hashes)
    write(OUT / "fold_map.json", {"method":"GroupKFold(5), label blind",
         "cohort_sha256":pin(COHORT), "strict_clinical_n":0, "rows":folds})
    write(OUT / "case_rag_schema.json", {"release":TRANSFER.name, "split":"retrospective_development_only",
         "keys":{"slot":"registered internal slot", "views":"b0/b1/b2/b3 feature prefixes"},
         "fields":list(FEATURES), "main":"age only as approved demographic input",
         "sensitivity":"DRE, and numeric clinical evidence consumed via successful current release tools",
         "rules":["Treat null as unknown.","Use only training folds to fit scaling/imputation/index.",
                  "No case identifier, fold, text or trace code as feature.",
                  "No official test, pseudo labels, prior routine raw data or supervised targets in this projection."],
         "fold_map":"fold_map.json", "projection":"case_rag_projection.json"})
    outputs = read(CH / "full_outputs_lock.json")["slots"]
    direct_outputs = read(DIRECT.parents[1] / "official/final_candidate_outputs.json")
    rows, direct_rows, direct_diffs = [], [], Counter()
    filters, direct_filters = Counter(), Counter()
    for row in sorted(roster,key=lambda r:r["slot"]):
        case, slot = row["case"],row["slot"]
        meta = from_release(case,STRUCTURED,hashes)
        attempt, done, scope = attempt_for(CH/"full/candidate",slot)
        assert outputs[slot] == done["sockets"]
        official = from_release(case,CLINICAL,hashes)
        assert scope["inputs"] == staged[slot]["stage_inputs"] and scope["workflow"] == "adaptive_v2_smoke"
        initial = read(attempt/"input"/STRUCTURED)
        assert set(initial) <= {"age","dre","bx","enc_type"} and all(meta.get(k)==v for k,v in initial.items())
        data = read(attempt/"input"/CLINICAL)
        assert set(data) <= set(TOOL_FIELDS.values()) and all(official[k]==v for k,v in data.items())
        cache, events, binding, ledger = load_ledger(attempt,slot,data)
        direct, direct_done, prior = attempt_for(DIRECT,slot)
        prior_data = read(direct/"input/clinical-data.json")
        assert prior["workflow"] == "react" and set(prior_data) <= set(TOOL_FIELDS.values())
        dcache, devents, dbinding, dledger = load_ledger(direct,slot,prior_data)
        prior_initial = read(direct/"input"/STRUCTURED)
        direct_diffs["cases_with_extra_initial_fields"] += bool(set(prior_initial)-set(initial))
        direct_diffs["cases_with_equal_common_initial_values"] += all(prior_initial[k]==initial[k]
                                                                      for k in prior_initial.keys()&initial.keys())
        for k,v in dcache.items():
            direct_diffs[k+"_success"] += 1
            direct_diffs[k+"_matches_phase2"] += data.get(k)==v
        safe, dropped = projected_sections(cache,date_interval(meta.get("enc_date")))
        filters.update(dropped)
        baseline = verified_json(attempt/"sockets"/TARGET,done["sockets"][TARGET])
        direct_target = verified_json(direct/"sockets"/TARGET,direct_outputs[slot][TARGET])
        direct_matched = {k:v for k,v in dcache.items() if k in data and v == data[k]}
        dsafe, ddropped = projected_sections(direct_matched,date_interval(meta.get("enc_date")))
        direct_rows.append({"slot":slot, "generative_terminal_decision":direct_target,
            "views":{f"b{i}":stage_features(direct_matched,dsafe,devents,i,slot,numeric(initial.get("age")),
                                           dre(initial.get("dre"))) for i in range(4)}})
        direct_filters.update(ddropped)
        subsets = {}
        bound_tools = sorted(tool for tool, field in TOOL_FIELDS.items() if field in cache)
        for count in range(3):
            for tools in combinations(bound_tools,count):
                filtered = [e for e in events if e.get("tool") in tools or e["status"]=="session_initialized"]
                subsets["+".join(tools)] = stage_features(cache,safe,filtered,count,slot,numeric(initial.get("age")),
                                                          dre(initial.get("dre")))["values"]
        rows.append({"slot":slot,"fixed_observed_bundles":subsets,"source_receipts":{"adaptive_ledger":pin(ledger),"direct_ledger":pin(dledger),
            "official_label":hashes[str(path_for(case,TARGET).relative_to(TRANSFER))],
            "official_reasoning":hashes[str(path_for(case,RATIONALE).relative_to(TRANSFER))]},
            "generative_terminal_decision":baseline,"direct_generative_terminal_decision":direct_target,
            "tool_budget":binding["budget_units"], "tool_attempt_cap":binding["max_attempts"],
            "historical_time_qualification":"UNKNOWN",
            "views":{f"b{i}":stage_features(cache,safe,events,i,slot,numeric(initial.get("age")),
                                           dre(initial.get("dre"))) for i in range(4)}})
    write(OUT/"observed_views.json",{"rows":rows,"filters":dict(filters),"direct_route_version_audit":dict(direct_diffs),
        "strict_clinical_n":0,"cohort_sha256":pin(COHORT),"input_freeze_sha256":pin(CH/"input_freeze.json")})
    write(OUT/"direct_same_release_views.json",{
        "scope":"Direct ReAct historical trajectory; only identical current-release source sections projected",
        "filters":dict(direct_filters),"rows":direct_rows})
    write(OUT/"case_rag_projection.json",{"rows":[{"slot":r["slot"],"views": {
          b:{"main":{"age":v["values"]["age"]}, "sensitivity":v["values"]}
          for b,v in r["views"].items()}} for r in rows]})


if __name__ == "__main__":
    build()
