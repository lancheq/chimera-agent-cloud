"""Engineering adjudication from blinded prose and edition-specific primary-source excerpts."""
import re
from datetime import datetime
from collections import defaultdict
from accept_scope import ROOT, OUT, read, write, sha

NUMERIC = {
    "pirads": (r"(?:overall )?PI-RADS\s+([1-5])\b", r"PI-RADS"),
    "psad": (r"PSA density\s+(\d+(?:\.\d+)?)\s+ng/mL/cc\b", r"ng/mL/cc"),
    "psa": (r"(?<![\w-])PSA\s+(\d+(?:\.\d+)?)\s+ng/mL\b(?!/)", r"ng/mL"),
    "years_life_expectancy": (r"life expectancy at (\d+(?:\.\d+)?) years\b", r"years"),
}
# Independently written phrase grammar. A non-assertion remains unknown.
BOOL = {
    "dre_suspicious": (r"documented a suspicious induration", r"normal without a suspicious nodule"),
    "family_history": (r"documented prostate cancer in a relative", r"documented no prostate cancer"),
    "mri_available": (r"MRI can be accessed", r"MRI is unavailable"),
    "dre_locally_advanced": (r"Exam suggested locally advanced", r"Exam did not suggest locally advanced"),
    "curative_candidate": (r"documented candidacy for curative", r"curative treatment was not an option"),
    "asymptomatic": (r"found no symptoms", r"Symptoms were documented"),
    "early_diagnosis_ongoing": (r"The early diagnosis work-up is ongoing", r"No ongoing early diagnosis"),
    "risk_calculator_indicates_biopsy": (r"risk calculation indicated biopsy", r"risk calculation did not indicate biopsy"),
    "suspected_organ_confined": (r"described suspected organ-confined", r"did not identify suspected organ-confined"),
    "repeat_biopsy_setting": (r"question concerns repeat biopsy", r"consultation concerns a first biopsy"),
    "mri_driven_pathway": (r"assessment uses an MRI-driven", r"does not use an MRI-driven"),
    "negative_mri": (r"MRI was negative for a suspicious lesion", r"MRI reports a suspicious lesion"),
    "prior_negative_biopsy": (r"(?:previous histology|previous biopsy|preceding biopsy(?: report)?|earlier systematic samples) (?:was negative|were benign)", r"found malignancy, not a negative biopsy|procedure revealed cancer"),
    "initial_negative": (r"first biopsy was negative", r"first biopsy was not negative"),
    "low_gg2_risk_after_initial_negative": (r"documents low probability of GG2", r"probability of GG2\+ is not low"),
    "mri_detected_tz_target": (r"^An MRI-detected transition-zone lesion is the intended target", r"No MRI-detected lesion is the intended"),
    "repeat_template_sampling": (r"^A repeat template is planned", r"No repeat template sampling is planned"),
    "biomarker_would_change_management": (r"result would change the contemplated management", r"result would not change management"),
    "aip_on_biopsy": (r"documented atypical intraductal proliferation", r"explicitly did not find atypical intraductal proliferation"),
    "asap_on_prior_biopsy": (r"identifies atypical small acinar proliferation|showed atypical small acinar proliferation", r"excludes atypical small acinar proliferation"),
}

def interpret(text):
    values = []
    for field, (pattern, unit) in NUMERIC.items():
        for match in re.finditer(pattern, text, re.I):
            values.append((field, float(match[1]), "score" if unit == "PI-RADS" else unit))
    for field, (positive, negative) in BOOL.items():
        if re.search(negative, text, re.I):
            values.append((field, False, "bool"))
        elif re.search(positive, text, re.I):
            values.append((field, True, "bool"))
    return values


def sources():
    import fitz
    pdf = ROOT / "guideline_dataset/raw/eau_2025_prostate.pdf"
    aua = ROOT / "output/b_evidence_reconciliation_build_20261118/final_cases/test_surrounding_history_or_un0/resources/sources/aua_part2_pmc.txt"
    with fitz.open(pdf) as doc:
        pages = {n: " ".join(doc[n-1].get_text().split()).casefold() for n in (25, 30, 41, 46)}
    checks = {25: ["less than fifteen years"], 30: ["between 3 and 20 ng/ml"],
              41: ["suspected organ confined disease", "psa) > 50", "pi-rads ≥ 4", "< 0.20 ng/ml/cc", "< 0.10 ng/ml/cc", "if mri is not available"],
              46: ["mri-driven diagnostic pathway", "transition zone sampling during baseline biopsies"]}
    assert all(fragment in pages[page] for page, frags in checks.items() for fragment in frags)
    lines = aua.read_text().splitlines()
    authority = {str(num): next(i for i, line in enumerate(lines, 1) if re.match(rf"^\s*{num}\. .*{phrase}", line, re.I))
                 for num, phrase in {20:"discontinue",21:"psa threshold",24:"biomarker",25:"biomarkers selectively",28:"additional testing",29:"additional testing"}.items()}
    return {"EAU_2025_pdf": sha(pdf), "AUA_SUO_2023_author_text": sha(aua), "AUA_statement_lines": authority}


def classify(row, seen):
    question = row["question"].lower()
    history = row["history"].lower()
    context = row["encounter"]
    facts = {f: next(iter(v)) if len(v) == 1 else None for f,v in seen.items()}
    def slot(field, test=lambda v:v):
        value = facts.get(field)
        return (field, test(value) if value is not None else None)
    def conjunction(items):
        # Certified engineering verdict requires observing every scoped antecedent.
        values = [v for _, v in items]
        return None if None in values else all(values)
    def either(items):
        values = [v for _, v in items]
        return True if True in values else None if None in values else False
    def invert(field):
        return slot(field, lambda x:not x)
    def verdict(kind, cite, items, state, action=None, note=None):
        label = ("RULE_APPLIES" if state else "RULE_DOES_NOT_APPLY") if state is not None else "UNKNOWN"
        if row["task"] == "patient":
            label = action if action else "UNKNOWN"
        return {"family":kind, "source_location":cite,"conditions":dict(items),"applicability":state,
                "action":label, "basis_note":note}
    mri = slot("pirads")
    low = [invert("dre_suspicious"), invert("family_history")]
    limited = [slot("dre_locally_advanced"), slot("psa", lambda x:x>50), invert("curative_candidate")]
    no_mri = [invert("mri_available"), slot("risk_calculator_indicates_biopsy")]
    if "routine saturation" in question:
        base = [slot("repeat_biopsy_setting"), slot("mri_driven_pathway")]
        disj = [slot("prior_negative_biopsy"), slot("negative_mri")]
        return verdict("repeat_saturation", "EAU p46 §5.7.2", base+disj,
                       conjunction(base+[("either_negative",either(disj))]))
    if "transition zone" in question:
        items = [slot("mri_detected_tz_target"), slot("repeat_template_sampling")]
        state = either(items) if context != "repeat_biopsy" or facts.get("repeat_template_sampling") is True else None
        return verdict("transition_zone", "EAU p46 §5.7.4", items, state,
                       note="Wording addresses baseline sampling and expressly names repeat templates. Applicability to other repeat-consult scenarios remains ambiguous.")
    if row["edition"]["source"]=="AUA-SUO":
        prior = slot("prior_negative_biopsy")
        recipes = [
            ("low-risk negative", "reflex_biomarker", 24, [slot("initial_negative"),slot("low_gg2_risk_after_initial_negative")]),
            ("selective biomarkers", "selective_biomarker",25,[prior,slot("biomarker_would_change_management")]),
            ("intraductal proliferation", "aip_testing",29,[slot("aip_on_biopsy")]),
            ("discontinue prostate cancer screening", "screening_after_negative",20,[prior]),
            ("sole psa threshold", "psa_threshold_only",21,[prior]),
            ("additional testing after asap", "asap_testing",28,[slot("asap_on_prior_biopsy")]),
        ]
        for phrase, family, statement, predicates in recipes:
            if phrase in question:
                return verdict(family,f"AUA/SUO statement {statement}",predicates,conjunction(predicates))
        return verdict("repeat_patient_workup", "AUA/SUO statements 24–29", [], None,
                       note="Adjunct testing evidence does not establish proceeding to repeat biopsy now.")
    if "life expectancy" in question:
        items = [slot("years_life_expectancy",lambda x:x<15)]
        return verdict("stop_early_diagnosis","EAU p25 §5.1.6",items,conjunction(items),
                       note="Below-15 threshold assessed; performance status and individualized benefit not established.")
    if "asymptomatic normal-dre" in question:
        items = [slot("asymptomatic"), invert("dre_suspicious"), slot("psa",lambda x:None if x in (3,20) else 3<x<20)]
        return verdict("screening_mri_triage","EAU p30 §5.2.6",items,conjunction(items))
    if "organ-confined" in question:
        items = [slot("suspected_organ_confined")]
        return verdict("mri_before_biopsy","EAU p41 §5.5.7",items,conjunction(items))
    if "limited biopsy" in question:
        return verdict("limited_without_mri","EAU p41 §5.5.7",limited,either(limited))
    if "risk calculator" in question:
        return verdict("systematic_without_mri","EAU p41 §5.5.7",no_mri,conjunction(no_mri))
    if row["task"] == "patient" and context!="initial_biopsy":
        return verdict("outside_initial_pathway","EAU p41 §5.5.7 / p46 §5.7",[],None,
                       note="No patient-specific current repeat indication or surveillance decision established.")
    if "negative-mri" in question or "indeterminate-mri" in question or "positive mri" in question:
        branch = "equivocal" if "indeterminate" in question else "negative" if "negative" in question else "positive"
    elif mri[1] is not None:
        branch = "positive" if mri[1]>=4 else "equivocal" if mri[1]==3 else "negative"
    elif facts.get("mri_available") is False:
        exception, calculated = either(limited), conjunction(no_mri)
        supported = exception is True or calculated is True
        return verdict("limited_without_mri" if exception is True else "systematic_without_mri","EAU p41 §5.5.7",
                       limited+no_mri, True if supported else None,"CONSIDER_BIOPSY" if supported else None,
                       note="Only a witnessed exception or positive validated risk route supports considering sampling.")
    else:
        return verdict("unresolved_mri_branch","EAU p41 §5.5.7", [mri],None)
    checks = {"positive":lambda x:x>=4,"equivocal":lambda x:x==3,"negative":lambda x:x<=2}
    mri_test = slot("pirads",checks[branch])
    items = [mri_test] + ([] if branch=="positive" else [slot("psad",lambda x:x<(.10 if branch=="equivocal" else .20)),*low])
    if context!="initial_biopsy":
        return verdict(branch+"_mri","EAU p41 §5.5.7",items,False if context in {"repeat_biopsy","known_cancer"} else None,
                       note="Initial mechanism's use outside the first-biopsy pathway is not supported.")
    state = conjunction(items)
    action = None
    if mri_test[1] is True and state is not None:
        action = "CONSIDER_BIOPSY" if branch=="positive" or not state else "DEFER_AND_MONITOR"
    return verdict(branch+"_mri","EAU p41 §5.5.7",items,state,action)


def material(reports):
    facts=defaultdict(set)
    decoded=[]
    for i, report in enumerate(reports,1):
        parsed=interpret(report["text"])
        decoded.append({"report_number":i,"observations":parsed})
        for field,value,_ in parsed:
            facts[field].add(value)
    return facts,decoded


def adjudicate():
    lock=read(OUT/"blind_lock.json")
    assert sha(OUT/"blind_cases.json")==lock["files"]["blind_cases.json"]
    authority=sources()
    decisions=[]
    for row in read(OUT/"blind_cases.json"):
        front, decoded = material(row["initial_reports"])
        initial=classify(row,front)
        options=row["legal_report_options"]
        budget=row["fact_budget"]
        from itertools import combinations
        alternatives=[]
        for n in range(1,min(budget,len(options))+1):
            for chosen in combinations(range(len(options)),n):
                facts, witnesses = material(row["initial_reports"]+[options[i] for i in chosen])
                alternatives.append({"tool_reports":[i+1 for i in chosen],**classify(row,facts)})
        resolved={item["action"] for item in alternatives if item["action"]!="UNKNOWN"}
        accepted=alternatives[-1] if len(options)<=budget and alternatives else initial
        if len(options)>budget and len(resolved)==1 and initial["action"]=="UNKNOWN":
            accepted=next(i for i in alternatives if i["action"] in resolved)
        decisions.append({"blind_id":row["blind_id"],"initial":initial,"adjudication":accepted,
                          "legal_recoverable":initial["action"]=="UNKNOWN" and len(resolved)==1,
                          "alternative_outcomes":alternatives,"initial_decoded":decoded,
                          "evidence_limit":"Prose-only engineering adjudication under archived source edition and explicit facts. Unverified implications are reviewed separately."})
    write(OUT/"blind_judgments.json",decisions)
    write(OUT/"judgment_lock.json",{"view":sha(OUT/"blind_cases.json"),"judgments":sha(OUT/"blind_judgments.json"),
            "source_witness":authority,"code":sha(__import__("pathlib").Path(__file__)),
            "reviewer":"Codex / primary-source engineering reviewer; not a blinded clinical expert."})
    print("locked judgments",len(decisions))

if __name__=="__main__":
    adjudicate()
