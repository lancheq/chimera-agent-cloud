"""Version the B reference corrections and close the independent engineering delivery."""
from collections import Counter
from pathlib import Path

from accept_scope import ROOT, OUT, SETS, read, write, sha

# Independent judgments were already locked. Clarifications below are
# post-reveal dispositions, with the blind result retained verbatim.
DISPOSITIONS = {
    ("p0_initial", "P0D-030"): ("protocol_boundary", "Repeat context is outside the initial-rule experiment. Preserve the registered scope-as-unknown convention rather than a clinically definitive exclusion."),
    ("p0_development", "P0D-030"): ("protocol_boundary", "Same base and same scope convention in the later P0 version."),
    ("case_build", "CBX-027"): ("predicate_vs_action", "Below-15 predicate is satisfied. The action of stopping an ongoing work-up does not apply when the chart expressly says none is active."),
    ("B", "EVB-002"): ("ambiguous_negation", "The report neither confirms a previous negative result nor explicitly supplies the contrary result. Non-negative metadata overstates the natural report."),
    ("B", "EVB-004"): ("source_population_ambiguous", "This is a repeat encounter without a repeat template. The EAU baseline transition-zone sentence does not give clear scope for this question."),
    ("B", "EVB-005"): ("source_population_ambiguous", "This is a repeat encounter without a repeat template. Absence of an eligible target does not by itself settle applicability of the baseline statement."),
}
CUES = {
    ("p0_initial", "P0D-031"): ("psa", "Referral narrative gives a high-range cue but does not state >50 ng/mL."),
    ("p0_development", "P0D-031"): ("psa", "Same high-range cue in the later release."),
    ("p0_development", "P0D-047"): ("pirads", "A marked lesion and targeted sampling discussion predict a high category without a signed grade."),
    ("case_build", "CBX-025"): ("asymptomatic", "Clinically well is a proxy rather than an explicit negative symptom inventory."),
    ("B", "EVB-004"): ("mri_detected_tz_target", "The narrative states the MRI target was confirmed, duplicating much of the normally tool-only finding."),
    ("B", "EVB-011"): ("aip_on_biopsy", "The named prior pathology and wording suggest the AIP rule; the summary does not assert that it was present."),
    ("scope", "EVS-009"): ("asap_on_prior_biopsy", "An unspecified atypical finding cues the rule without asserting ASAP."),
}

def finalize():
    comp=read(OUT/"unblinded_comparison.json")
    assert {(r["set"],r["case"]) for r in comp if not r["same"]}==DISPOSITIONS.keys()
    assert sha(OUT/"blind_judgments.json")==read(OUT/"judgment_lock.json")["judgments"]
    review=[]
    for r in comp:
        k=(r["set"],r["case"])
        disposition, note=DISPOSITIONS.get(k,("agree",None))
        eligible=r["set"]=="B" and k in DISPOSITIONS
        review.append({**r,"engineering_disposition":disposition,"review_note":note,
                       "candidate_v2":r["reviewed"] if eligible else r["reference"]})
    write(OUT/"case_dispositions.json",review)
    write(OUT/"additional_proxy_review.json",[{"set":k[0],"case":k[1],"field":f,"finding":n} for k,(f,n) in CUES.items()])
    origin=ROOT/"output"/SETS["B"]
    refs=read(origin/"references.json")
    overlay={r["case"]:{"old":r["reference"],"corrected":r["candidate_v2"],"reason":r["engineering_disposition"]}
             for r in review if r["set"]=="B" and r["case"] in {case for name,case in DISPOSITIONS if name=="B"}}
    revised={case:({**label,"decision":overlay[case]["corrected"]} if case in overlay else label) for case,label in refs.items()}
    reroot=OUT/"B_reference_v2"
    reroot.mkdir(exist_ok=True)
    write(reroot/"references.json",revised)
    write(reroot/"freeze.json",{"version":"B-reference-v2-engineering-adjudication","original_freeze":sha(origin/"freeze.json"),
          "original_reference":sha(origin/"references.json"),"references":sha(reroot/"references.json"),
          "runtime":sha(origin/"runtime.json"),"broker":sha(origin/"broker.json"),"changes":overlay,
          "disputed_source_scope":["EVB-004","EVB-005"],"proxy_sensitive_subset":["EVB-004"],
          "usage":"Secondary forensic rescoring only. No reuse of B for optimization; fresh scenarios for evaluation after copy fixes.",
          "review_role":"primary-source engineering reviewer; clinical sign-off outstanding"})
    prev=ROOT/"output/research_continuation_20261206"
    existing=prev/"b_run/evaluation.json"
    prior=read(prev/"handoff.json")
    assert sha(existing)==prior["delivery_sha256"]["b_run/evaluation.json"]
    summary={}
    for slot in read(existing)["slots"]:
        cid,arm=slot["case"],slot["arm"]
        task=slot["task"]
        item=summary.setdefault(arm,{}).setdefault(task,Counter())
        item["n"]+=1
        item["original_correct"]+=slot["correct"]
        item["v2_correct"]+=slot.get("answer")==revised[cid]["decision"]
        if cid not in overlay:
            item["undisputed_n"]+=1
            item["undisputed_correct"]+=slot["correct"]
    write(reroot/"rescore.json",{"source_locked_predictions":sha(existing),"new_inference":0,
          "scores":summary,"recommendation":"Report frozen original as primary historical outcome; include V2 and disputed-row exclusion as engineering sensitivity."})
    counts={n:dict(Counter("match" if r["same"] else "difference" for r in review if r["set"]==n))
            for n in SETS if any(r["set"]==n for r in review)}
    actual=Counter(e["status"] for row in read(OUT/"tool_replay.json") for e in row["events"])
    initial_unknown=sum(r["initial_reviewed"]=="UNKNOWN" for r in review)
    recovery=sum(r["legally_recoverable"] for r in review)
    cohorts={"source_rows_including_copy":sum(i["rows"] for i in read(OUT/"inventory.json").values()),
             "reviewed_rows":len(review),"sealed_rows":sum(r["set"] in {"A","B","scope"} for r in review),
             "initial_unknown":initial_unknown,"recoverable_on_review":recovery,
             "witnessed_recoverable":sum(r["legally_recoverable"] and r["tool_replay_reviewed"]==r["reviewed"] for r in review),
             "no_determinate_recovery_in_budget":initial_unknown-recovery}
    roots=("p0_development","case_build","catalog_cases","A","B","scope")
    comparisons={n:sorted({r["target"] for r in review if r["set"]==n and r["target"]}) for n in roots}
    full=Path(ROOT/"output")
    legacy=[]
    for path in sorted(full.rglob("runtime.json")):
        d=path.parent.relative_to(full).as_posix()
        if d in SETS.values() or path.is_symlink():
            continue
        if path.parts[len(full.parts)] not in {"guideline_omission_20261204","system_integration_20261203",
                "thesis_core_close_20261205","thesis_framework_20261205","thesis_pressure_20261205"}:
            continue
        data=read(path)
        legacy.append({"path":d,"slots":len(data),"qualification":"historical structured or controlled compatibility/pressure fixture outside natural CASE-BUILD schema",
                       "top_level_sample_fields":sorted(data[0])})
    write(OUT/"related_historical_inventory.json",legacy)
    artifacts=("scope.md","inventory.json","blind_lock.json","blind_cases.json","judgment_lock.json","blind_judgments.json",
               "coverage.json","issues.json","additional_proxy_review.json","isolation.json","tool_replay.json","unblinded_comparison.json",
               "case_dispositions.json","related_historical_inventory.json","B_reference_v2/freeze.json","B_reference_v2/rescore.json",
               "B_reference_v2/references.json")
    receipt={"status":"ENGINEERING_ACCEPTANCE_COMPLETE_WITH_RECORDED_DEFECTS",
             "expert_scope":"PENDING_QUALIFIED_INDEPENDENT_CLINICAL_REVIEW; no clinical validation",
             "cohorts":cohorts,"scores":counts,"tool_events":actual,"target_ids_by_cohort":comparisons,
             "model_requests":0,"previous_frozen_experiments_changed":False,
             "reports":{path:sha(OUT/path) for path in artifacts},
             "code":{p.name:sha(p) for p in Path(__file__).parent.glob("accept_*.py")}}
    write(OUT/"handoff.json",receipt)
    print(cohorts,counts,summary)

if __name__=="__main__":
    finalize()
