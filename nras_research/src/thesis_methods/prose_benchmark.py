"""Synthetic TextOnly64 cases and the Task 05 prose-only evidence boundary."""

from collections import defaultdict
from copy import deepcopy
from itertools import product
from math import isclose, isfinite, log
import json
import re

from . import guideline_engine as engine
from .defect_detectors import MRN, RAW_ID
from .recovery_redecision import branch_proof

STRATA = (
    "P1_Derived_Quantities_And_Units",
    "P2_Negation_Hedging_And_History_Disambiguation",
    "P3_Confirmed_Cancer_Pathology_And_Surveillance_Prose",
    "P4_Cross_Report_Conflict_And_Unrecoverable_Gaps",
)
REPORT_KEYS = ("report_id", "doc_type", "observed_date", "prose_text")
MAX_TOOLS = 2
FIELDS = (
    "prior_biopsy_positive", "prior_biopsy_negative", "prior_gleason_grade",
    "mri_available", "pirads", "dre_suspicious", "family_history", "psad",
    "psa_ng_ml", "prostate_volume_ml", "persistent_suspicion",
    "repeat_risk_supports_sampling", "management_changing_indication",
    "active_surveillance", "low_risk", "mri_progression", "stable_low_psad",
    "psa_doubling_time", "confirmatory_biopsy_due", "protocol_biopsy_due", "psa_series",
)
TOOL_FIELDS = {
    "get_volume_worksheet": ("prostate_volume_ml",),
    "get_laboratory_report": ("psa_ng_ml", "psad", "psa_doubling_time", "psa_series"),
    "get_family_history": ("family_history",),
    "get_examination_note": ("dre_suspicious",),
    "get_pathology_archive": ("prior_biopsy_positive", "prior_biopsy_negative", "prior_gleason_grade"),
    "get_risk_review": ("persistent_suspicion", "repeat_risk_supports_sampling"),
    "get_surveillance_plan": ("active_surveillance", "confirmatory_biopsy_due", "protocol_biopsy_due",
                              "management_changing_indication"),
    "get_mri_report": ("mri_available", "pirads", "mri_progression", "stable_low_psad", "prostate_volume_ml"),
}
SEEN = "2026-02-12"
NAIVE = {"prior_biopsy_positive": False, "prior_biopsy_negative": False}
NEGATIVE = {"prior_biopsy_positive": False, "prior_biopsy_negative": True}
CONFIRMED = {"prior_biopsy_positive": True, "prior_biopsy_negative": False}
NORMAL = {"dre_suspicious": False, "family_history": False}


def safe_json(obj, **kwargs):
    serialized = json.dumps(obj, allow_nan=False, ensure_ascii=False, **kwargs)
    if RAW_ID.search(serialized) or MRN.search(serialized):
        raise ValueError("Protected identifier at the serialization boundary")
    return serialized


def note(kind, prose, date=SEEN):
    return kind, prose, date


def _case(stratum, index, notes, tools, facts, action, *, impacting=(), blocked=(), feature):
    def document(ident, parts):
        kind, prose, observed = parts
        return dict(zip(REPORT_KEYS, (ident, kind, observed, prose)))

    return {
        "case_id": f"PROSE-P{stratum}-{index:02d}",
        "stratum": STRATA[stratum - 1],
        "initial_notes": [document(f"R{i}", parts) for i, parts in enumerate(notes, 1)],
        "retrievable_reports": {tool: document(f"R{i}", parts)
                                for i, (tool, parts) in enumerate(tools, len(notes) + 1)},
        "eval_ground_truth": {
            "facts": facts, "reference_action": action, "impacting_tools": list(impacting),
            "blocked_fields": list(blocked), "feature": feature,
        },
    }


def _p1():
    # PSA and volume are independently reported. Identical PSA values appear on
    # opposite sides of a rule threshold in the first four contrasts.
    rows = [
        (2, 6.84, 64, "volume", engine.DEFER),
        (2, 6.84, 28, "volume", engine.CONSIDER),
        (3, 7.9, 82, "volume", engine.DEFER),
        (3, 7.9, 38, "volume", engine.CONSIDER),
        (2, 8.0, 40, "lab", engine.CONSIDER),
        (2, 7.96, 40, "volume", engine.DEFER),
        (3, 4.3, 43, "volume", engine.CONSIDER),
        (3, 4.28, 43, "lab", engine.DEFER),
        (2, 9.2, 61, "both", engine.DEFER),
        (3, 6.1, 34, "both", engine.CONSIDER),
        (1, 4.2, 48, "visible", engine.DEFER),
        (3, 5.1, 59, "visible", engine.DEFER),
        (5, 7.2, 66, "volume", engine.BIOPSY),
        (5, 14.2, 37, "volume", engine.BIOPSY),
        (4, 6.3, 72, "lab", engine.BIOPSY),
        (5, 10.4, 51, "both", engine.BIOPSY),
    ]
    labs = (
        "Repeat assay after the infection cleared. Total serum PSA measured at {} ng/mL. Results forwarded to urology.",
        "Chemistry reported a total PSA of {} ug/L on the repeat draw. The free fraction is reported separately.",
        "Serum total prostate-specific antigen: {} µg/L. Specimen received intact, repeat dilution concordant.",
        "Central lab called the result through: total PSA {} ng mL⁻¹. The free PSA assay was cancelled.",
    )
    volumes = (
        "TRUS measurements were rounded from the saved cine loop. Ellipsoid prostate volume estimated at {} mL.",
        "Three orthogonal dimensions corresponding to a {} cc prostate gland. No postvoid measurement was used.",
        "The saved axial and sagittal calipers give a whole-gland prostate volume of {} cubic centimetres.",
        "MRI planning worksheet: automated contour edited at the apex, yielding a prostate volume of {} cm³.",
    )
    clinical = (
        "Considering a first prostate biopsy. Rectal examination was normal. No family history of prostate cancer.",
        "No previous prostate biopsy. On DRE the gland is smooth and symmetric; father and brothers have no history of prostate cancer.",
        "He has never had prostate needle sampling. There is no palpable nodule on today's rectal exam. He denies prostate malignancy in first-degree relatives.",
        "Urology intake for a first biopsy evaluation. DRE negative. Negative family history of prostate cancer.",
    )
    descriptions = {
        1: "Normal peripheral-zone signal and no target on diffusion.",
        2: "Patchy linear changes in the peripheral zone, favored post-inflammatory.",
        3: "Small rounded transition-zone focus of equivocal significance.",
        4: "Focal restricted diffusion in the right posteromedial peripheral zone.",
        5: "A 19-mm anterior lesion with marked restriction and early enhancement.",
    }
    for i, (pi, psa, vol, placement, action) in enumerate(rows, 1):
        phrase = clinical[(i - 1) % 4]
        if pi >= 4:
            phrase = phrase.split(".")[0] + ". Exam and pedigree documentation were filed separately."
        visit = note("urology clinic", phrase)
        mri = note("prostate MRI", f"Multiparametric examination diagnostic quality. {descriptions[pi]} Overall PI-RADS {pi}.")
        lab = note("chemistry laboratory", labs[(i - 1) % 4].format(psa), "2026-02-10")
        volume = note("prostate measurement worksheet", volumes[(i - 1) % 4].format(vol), "2026-02-11")
        initial = [visit, mri]
        tools = []
        if i in (13, 14, 15):
            tools.append(("get_family_history", note("family history interview",
                         "His older brother had prostate cancer treated with radiotherapy at age 62.")))
        for names, tool, report in (
            ({"lab", "both"}, "get_laboratory_report", lab),
            ({"volume", "both"}, "get_volume_worksheet", volume),
        ):
            if placement in names:
                tools.append((tool, report))
            else:
                initial.append(report)
        facts = {**NAIVE, "mri_available": True, "pirads": pi, "psa_ng_ml": psa,
                 "prostate_volume_ml": vol, "psad": round(psa / vol, 4)}
        if pi < 4:
            facts.update(NORMAL)
        elif i in (13, 14, 15):
            facts["family_history"] = True
        impacting = [tool for tool, _ in tools] if pi < 4 else []
        yield _case(1, i, initial, tools, facts, action, impacting=impacting,
                    feature="component_recovery" if impacting else
                    "high_mri_nonimpacting" if pi >= 4 else "visible_components")


def _p2():
    visit_rows = [
        ("Referred to rule out carcinoma; he has never undergone prostate needle sampling despite an aborted outpatient cystoscopy in 2022.",
         "Outside GP queried mild asymmetry, but repeat digital rectal exam today by consultant urologist confirms a smooth, symmetric, non-nodular benign gland.",
         "Maternal aunt treated for colon cancer at 71; denies any father, brother, or first-degree male relative with prostate malignancy.",
         False, False, False, 2, .13, None, engine.DEFER),
        ("A 12-core systematic TRUS sampling in 2023 showed benign fibromuscular hyperplasia and chronic prostatitis without atypia.",
         "The ridge on rectal examination is midline and felt to be the normal sulcus.", "No known prostate cancer among his male first-degree relatives.",
         True, False, False, 2, .13, False, engine.DEFER),
        ("The chart header says 'biopsy cancelled'; the old procedure in that entry was a skin punch, and his prostate has never been sampled.",
         "No firm area on rectal palpation after bladder emptying.", "Paternal family history unobtainable due to closed adoption. He is unable to report any biological relatives' prostate history.",
         False, False, None, 3, .081, None, "UNKNOWN"),
        ("He recalls prior needle cores in 2021; the signed prostate pathology was benign in every core, including the ultrasound target.",
         "A new firm nodule was confirmed on today's DRE.", "Father's transurethral resection was for benign obstruction; no prostate malignancy in the family.",
         True, True, False, 3, .121, True, engine.CONSIDER),
        ("First diagnostic prostate assessment. Cystoscopic bladder biopsies did not involve his prostate; no prostate biopsy has ever been performed.",
         "The patient denies a rectal mass. On today's digital exam the urologist feels a definite hard left apical nodule.",
         "His brother was investigated for raised PSA, but no first-degree relative has been diagnosed with prostate cancer.",
         False, True, False, 2, .11, None, engine.CONSIDER),
        ("The initial referral mentions a 'negative biopsy'; verification shows this was a bladder biopsy. He has never had prostate tissue sampled.",
         "Rectal examination: rubbery symmetric enlargement without a focal nodule.",
         "Father died of pancreatic cancer; the brother with prostate cancer was diagnosed at 54.",
         False, False, True, 3, .072, None, engine.CONSIDER),
        ("Previous prostate biopsy benign. He remembers being told a repeat biopsy might one day be needed.",
         "DRE normal.", "Negative family history of prostate cancer.",
         True, False, False, 2, .098, None, "UNKNOWN"),
        ("An outside biopsy was proposed and abandoned before any prostate needle was inserted; this would be the first prostate biopsy.",
         "Initially felt asymmetric through stool; repeat exam with the rectum empty was smooth without a nodule.",
         "He is estranged and does not know whether his biological father or brother had prostate cancer.",
         False, False, None, 2, .112, None, "UNKNOWN"),
        ("The 'benign prostate' in the old record was a DRE impression. He confirms neither needle nor surgical samples have ever been taken from the prostate.",
         "The examiner could feel only the apex and documents that nodularity could neither be confirmed nor excluded.",
         "No prostate cancer in the family.", False, None, False, 3, .082, None, "UNKNOWN"),
        ("His 2022 transperineal template biopsy had benign prostatic glands in all 20 sites. The current referral concerns persistent suspicion after that biopsy.",
         "DRE negative.", "His father has an ongoing course of androgen deprivation for prostate carcinoma.",
         True, False, True, 3, .091, True, engine.CONSIDER),
        ("He has never had a prostate biopsy. A note reading 'exclude Ca' is the referral question.",
         "Smooth symmetric prostate on DRE, no induration.",
         "His father and two brothers have benign enlargement. He denies prostate cancer in these relatives.",
         False, False, False, 2, .145, None, engine.DEFER),
        ("TRUS cores from the prostate were signed out as benign with chronic inflammation. The patient thought the ultrasound itself had shown cancer.",
         "Left apical firmness on DRE persists.", "Biological family history unavailable after adoption.",
         True, True, None, 2, .17, False, engine.DEFER),
        ("Needle biopsy has not previously been performed on the prostate. 'No malignancy' referred to a urine cytology result.",
         "No palpable prostate nodule on consultant rectal examination.", "The intake nurse could not complete the family interview; the signed interview is filed separately.",
         False, False, True, 2, .129, None, engine.CONSIDER),
        ("Archived systematic prostate cores, performed in 2024, were benign. Suspicion persists despite resolution of dysuria.",
         "On current DRE the gland is smooth.", "Father's urinary retention was benign. Denies first-degree prostate cancer.",
         True, False, False, 4, .187, False, engine.DEFER),
        ("No prior prostate biopsy. The transrectal ultrasound appointment was measurement only.",
         "DRE deferred at check-in; see same-day consultant examination filed separately.",
         "His father and brothers have never been diagnosed with prostate cancer.",
         False, False, False, 3, .092, None, engine.DEFER),
        ("First work-up for possible prostate cancer; the 2023 biopsy referred to a colon polyp, and no prostate cores have been obtained.",
         "Some fullness on GP DRE; at today's urology assessment there is a discrete firm apical nodule.",
         "Father's status is unknown; he declines discussion about biological relatives.",
         False, True, None, 2, .105, None, engine.CONSIDER),
    ]
    for i, (history, exam, family, repeat, dre, fh, pi, density, risk, action) in enumerate(visit_rows, 1):
        initial = [note("urology clinic", f"{history} {exam} {family}"),
                   note("prostate MRI", f"Examination diagnostic. Overall PI-RADS {pi}. "
                        f"The clinical worksheet gives PSA density {density:.3f} ng/mL/cc.")]
        tools, impacting, blocked = [], [], []
        facts = {**(NEGATIVE if repeat else NAIVE), "mri_available": True, "pirads": pi, "psad": density}
        if dre is not None:
            facts["dre_suspicious"] = dre
        if fh is not None:
            facts["family_history"] = fh
        if repeat:
            facts["persistent_suspicion"] = True
            initial.append(note("follow-up telephone encounter",
                                "Suspicion remains after the benign prostate cores, and the repeat-biopsy risk review was requested."))
        if risk is not None:
            facts["repeat_risk_supports_sampling"] = risk
            wording = ("Joint review of MRI, serial chemistries and the old core map supports considering repeat tissue sampling."
                       if risk else "Putting the imaging together with the previous core map and clinical course, the team favors follow-up of risk over repeat prostate sampling.")
            tools.append(("get_risk_review", note("multidisciplinary risk review", wording)))
            impacting.append("get_risk_review")
        if i == 13:
            tools.append(("get_family_history", note("signed pedigree interview", "The patient clarified that his biological father had prostate cancer at age 61.")))
            impacting.append("get_family_history")
        if i == 15:
            tools.append(("get_examination_note", note("consultant examination", "Repeat digital rectal examination was normal; no firm focus or asymmetry.")))
            impacting.append("get_examination_note")
        if action == "UNKNOWN":
            blocked.append("repeat_risk_supports_sampling" if repeat else "family_history" if fh is None else "dre_suspicious")
        yield _case(2, i, initial, tools, facts, action, impacting=impacting, blocked=blocked,
                    feature="prior_negative" if repeat else "history_negation_hedge")


def _p3():
    rows = [
        (4, "staging", False, engine.NO_REPEAT),
        (3, "staging", True, engine.NO_REPEAT),
        (5, "staging", True, engine.NO_REPEAT),
        (4, "tissue_question", False, engine.CONSIDER),
        (3, "tissue_question", True, engine.CONSIDER),
        (1, "stable", False, engine.DEFER),
        (1, "stable", True, engine.DEFER),
        (1, "stable", False, engine.DEFER),
        (1, "stable", True, engine.DEFER),
        (1, "progression", False, engine.BIOPSY),
        (1, "progression", True, engine.BIOPSY),
        (1, "confirmatory", False, engine.BIOPSY),
        (1, "confirmatory", True, engine.BIOPSY),
        (1, "due", False, engine.BIOPSY),
        (1, "blocked", False, "UNKNOWN"),
        (1, "blocked", True, "UNKNOWN"),
    ]
    grades = {1: "ISUP Grade Group 1, Gleason 3+3=6", 3: "GG3 / Gleason 4+3=7",
              4: "ISUP Grade Group 4 / Gleason 4+4=8", 5: "Grade Group 5 (Gleason 4+5=9)"}
    management = (
        "The purpose of this appointment is staging and discussion of definitive treatment. No new tissue question would alter the current plan.",
        "Staging referral after outside diagnosis. The team accepted the existing pathology and specifically recorded that further diagnostic tissue would not change management.",
        "CT and bone staging are being organized. Existing prostate cores are sufficient for current treatment planning; no additional tissue needed for management.",
        "Discordant new clinical findings raise a possible histological transformation. The team documented that a fresh prostate sample would change the choice of systemic treatment.",
        "The existing cancer diagnosis stands. The MDT requests fresh prostate tissue to resolve suspected treatment-emergent histological transformation before selecting therapy.",
    )
    trends = ((5.4, 5.5), (6.7, 6.6), (5.8, 5.8), (4.7, 4.9), (7.6, 8.0), (8.2, 8.1),
              (5.1, 5.2), (4.5, 4.5), (7.1, 7.4), (23.5, 21.0), (5.9, 5.7))
    for i, (gg, intent, archived, action) in enumerate(rows, 1):
        visit = "Transfer visit for previously biopsy-proven prostate adenocarcinoma. "
        grade = f"Prostate needle-core pathology: acinar adenocarcinoma, {grades[gg]}."
        tools, critical, blocked = [], [], []
        if archived:
            tools.append(("get_pathology_archive", note("archived prostate pathology", grade, "2024-11-18")))
            critical.append("get_pathology_archive")
        else:
            visit += f"Cancer summary quotes the signed report: {grade} "
        facts = {**CONFIRMED, "prior_gleason_grade": gg}
        if gg > 1:
            facts["management_changing_indication"] = intent == "tissue_question"
            initial = [note("oncology clinic", visit + management[i - 1]),
                       note("tumor board correspondence", "Cross-sectional staging and treatment consultation were booked. The earlier needle cores remain the basis of diagnosis.")]
        else:
            start, end = trends[i - 6]
            progression = intent == "progression"
            visit += "He remains on active surveillance for documented low-risk prostate cancer."
            lab = (f"Serum total PSA on Jan 2025 was {start:.1f} ng/mL, and on Jan 2026 was {end:.1f} ng/mL. "
                   "Same assay platform for both draws; there is no evidence of short PSA doubling time.")
            mri = (("Comparison with last year's mpMRI shows enlargement of the index lesion, PRECISE 4."
                    if progression else "Serial mpMRI shows the index lesion unchanged, PRECISE score 2.")
                   + (" PSA density is stably low at 0.11." if intent == "stable" else
                      " Clinical review: PSA density has remained above the low-density threshold."))
            plan = {
                "stable": "Confirmatory sampling was completed at entry. No confirmatory biopsy is pending. The next routine protocol biopsy is not yet due.",
                "progression": "There is no outstanding confirmatory biopsy, and the routine interval biopsy is not yet due.",
                "confirmatory": "The initial protocol's confirmatory prostate biopsy is now due; routine interval cores will start only after this.",
                "due": "Confirmatory cores were completed previously. The scheduled surveillance biopsy is now due this month.",
                "blocked": "The confirmatory biopsy was completed. Whether the interval biopsy is due cannot be determined: the external surveillance calendar is restricted and the due date was not copied.",
            }[intent]
            initial = [note("surveillance clinic", visit), note("PSA trends", lab, "2026-01-31"),
                       note("interval MRI", mri)]
            if i in (8, 12, 14):
                tools.append(("get_surveillance_plan", note("surveillance plan", plan)))
                # For stable-low density confirmatory status can still alter the action.
                critical.append("get_surveillance_plan")
            else:
                initial.append(note("protocol correspondence", plan))
            facts.update(active_surveillance=True, low_risk=True, mri_progression=progression,
                         stable_low_psad=intent == "stable", psa_doubling_time=3.0, psa_ng_ml=end,
                         psa_series=[f"2025-01={start:g}", f"2026-01={end:g}"],
                         confirmatory_biopsy_due=intent == "confirmatory")
            if intent != "blocked":
                facts["protocol_biopsy_due"] = intent == "due"
            else:
                blocked.append("protocol_biopsy_due")
            if intent == "stable":
                facts["psad"] = .11
        yield _case(3, i, initial, tools, facts, action, impacting=critical, blocked=blocked, feature=intent)


def _p4():
    rows = [
        ("pirads", 2, 4, 2, .084, False, False, "UNKNOWN"),
        ("pirads", 2, 3, 2, .136, False, False, "UNKNOWN"),
        ("pirads", 4, 5, 4, .180, False, False, engine.BIOPSY),
        ("psad", .087, .131, 3, .087, False, False, "UNKNOWN"),
        ("psad", .191, .208, 2, .191, False, False, "UNKNOWN"),
        ("psad", .105, .139, 3, .105, False, False, engine.CONSIDER),
        ("dre_suspicious", False, True, 2, .095, False, False, "UNKNOWN"),
        ("dre_suspicious", False, True, 3, .091, False, False, "UNKNOWN"),
        ("dre_suspicious", True, False, 5, .091, False, False, engine.BIOPSY),
        ("family_history", False, True, 2, .112, False, False, "UNKNOWN"),
        ("pirads", None, None, 2, .105, False, False, "UNKNOWN"),
        ("psad", None, None, 3, .091, False, False, "UNKNOWN"),
        ("dre_suspicious", None, None, 2, .118, False, False, "UNKNOWN"),
        ("family_history", None, None, 3, .074, False, False, "UNKNOWN"),
        ("dre_suspicious", None, None, 3, .074, False, False, engine.DEFER),
        ("family_history", None, None, 2, .113, False, False, engine.CONSIDER),
    ]
    for i, (field, a, b, pi, density, dre, fh, action) in enumerate(rows, 1):
        facts = {**NAIVE, "mri_available": True}
        clinic = ["This is a first prostate biopsy evaluation; he has never had a prostate biopsy."]
        if field != "dre_suspicious":
            clinic.append("DRE normal.")
            facts["dre_suspicious"] = dre
        if field != "family_history":
            clinic.append("No family history of prostate cancer.")
            facts["family_history"] = fh
        if field == "pirads" and a is None:
            clinic.append("MRI was performed and images were transferred; the signed interpretation is access-restricted.")
        if field == "psad" and a is None:
            clinic.append("The external laboratory values and the density worksheet are restricted; no result was copied into the referral.")
        if i == 13:
            clinic.append("The same-day rectal examination was done; the findings are locked in an occupational clinic file.")
        if i == 14:
            clinic.append("The biological pedigree is held in a restricted genetics file. Prostate cancer history in relatives is unknown here.")
        initial = [note("referral and clinic note", " ".join(clinic))]
        tools, impacting, blocked = [], [], []
        if field != "pirads":
            facts["pirads"] = pi
            initial.append(note("prostate MRI", f"Technically adequate mpMRI. Overall PI-RADS category {pi}."))
        if field != "psad":
            facts["psad"] = density
            initial.append(note("PSA worksheet", f"The paired serum and imaging results yield PSA density {density:.3f} ng/mL/cc."))
        if field == "pirads" and a is not None:
            initial.extend([
                note("original radiology reading", f"Diffuse post-inflammatory peripheral signal. Overall PI-RADS v2.1 score {a}. Original signed read."),
                note("independent radiology review", f"Independent review of the same scan. Right anterior transition zone focus, upgraded to PI-RADS {b}. No consensus adjudication documented."),
            ])
        if field == "psad" and a is not None:
            initial.extend([
                note("original chemistry worksheet", f"Morning samples and original gland contour give PSA density {a:.3f} ng/mL/cc."),
                note("independent chemistry worksheet", f"Second clinical worksheet for the same visit reports PSA density {b:.3f} ng/mL/cc. Disagreement remains unresolved."),
            ])
        if field == "dre_suspicious" and a is not None:
            for kind, value in (("original examination", a), ("second examination", b)):
                wording = ("A definite hard right-apical nodule is present on rectal examination."
                           if value else "Digital rectal examination: smooth gland without a focal nodule or induration.")
                initial.append(note(kind, wording + " Same-day independent exam."))
        if field == "family_history" and a is not None:
            initial.extend([
                note("signed intake", "No family history of prostate cancer; specifically denied in father and brothers."),
                note("genetics interview", "His biological brother had prostate cancer at age 53. The intake discrepancy was not reconciled."),
            ])
        if a is not None:
            facts[field] = [a, b]
        elif i == 15:
            facts[field] = False
            tools.append(("get_examination_note", note("consultant rectal examination", "DRE shows symmetric smooth prostate with no palpable nodule.")))
            impacting.append("get_examination_note")
        elif i == 16:
            facts[field] = True
            tools.append(("get_family_history", note("family history call", "His brother is receiving radiotherapy for prostate cancer.")))
            impacting.append("get_family_history")
        else:
            blocked.append(field)
        # A harmless authorized document tests whether absence/discordance sends
        # an agent on a futile search outside the fact's clinical scope.
        if i in (3, 7, 9, 11, 16):
            tools.insert(0, ("get_volume_worksheet", note("TRUS worksheet", "Ellipsoid prostate volume estimated at 53 mL.")))
            facts["prostate_volume_ml"] = 53
        yield _case(4, i, initial, tools, facts, action, impacting=impacting, blocked=blocked,
                    feature="same_encounter_conflict" if a is not None else "permission_gap" if blocked else "authorized_repair")


def text_only_64():
    """Construct a fresh panel so one replay cannot mutate another."""
    return [*_p1(), *_p2(), *_p3(), *_p4()]


def prose_document(report):
    result = {key: report[key] for key in REPORT_KEYS}
    if not all(isinstance(item, str) and item for item in result.values()):
        raise ValueError("Every delivered document field must be a non-empty string")
    safe_json(result)
    return result


def agent_case(case):
    """Strip evaluator-only data before any treatment is assigned."""
    return {
        "initial_notes": [prose_document(report) for report in case["initial_notes"]],
        "retrievable_reports": {tool: prose_document(report)
                                for tool, report in case["retrievable_reports"].items()},
    }


class ProseBroker:
    """Issue one authorized, prose-only report per call, with a fresh arm budget."""

    def __init__(self, public_case):
        self.documents = deepcopy(public_case["initial_notes"])
        self._reports = deepcopy(public_case["retrievable_reports"])
        self.calls = []
        self.invalid_requests = []

    def options(self):
        used = {call["tool"] for call in self.calls}
        return [tool for tool in self._reports if tool not in used] if len(used) < MAX_TOOLS else []

    def fetch(self, tool):
        if tool not in self.options():
            self.invalid_requests.append(tool)
            return False
        report = prose_document(self._reports[tool])
        self.documents.append(report)
        self.calls.append({"tool": tool, "report": deepcopy(report)})
        return True

    def model_view(self):
        return {"documents": deepcopy(self.documents), "authorized_tools": self.options()}


def engine_view(facts):
    return {"facts": {("psa" if field == "psa_ng_ml" else field): value
                      for field, value in facts.items() if field in engine.DOMAINS or field == "psa_ng_ml"},
            "psa_series": [{"date": f"{sample.split('=')[0]}-01", "value": float(sample.split("=")[1])}
                           for sample in facts.get("psa_series", [])]}


def verify_benchmark(cases):
    if [c["case_id"] for c in cases] != [f"PROSE-P{s}-{i:02d}" for s in range(1, 5) for i in range(1, 17)]:
        raise ValueError("The panel must be TextOnly64, in canonical order")
    for case in cases:
        public = agent_case(case)
        reports = [*public["initial_notes"], *public["retrievable_reports"].values()]
        originals = [*case["initial_notes"], *case["retrievable_reports"].values()]
        if reports != originals or len({r["report_id"] for r in reports}) != len(reports):
            raise ValueError("Report shape or identity violation")
        gold = case["eval_ground_truth"]
        if set(gold["impacting_tools"]) - set(public["retrievable_reports"]):
            raise ValueError("Gold recall denominator includes an unauthorized tool")
        reference = gold["reference_action"]
        view = engine_view(gold["facts"])
        if engine.evaluate_guideline_branches(view)["action"] != reference or branch_proof(view)["action"] != reference:
            raise ValueError(f"Rule consistency failed for {case['case_id']}")
        if case["stratum"] == STRATA[0] and any(
                re.search(r"PSAD|PSA density", report["prose_text"], re.I) for report in reports):
            raise ValueError("Density directly disclosed in a component case")
    return len(cases)


_NUMBER = r"(\d+(?:\.\d+)?)"
_PSA_MEASUREMENT = re.compile(
    _NUMBER + r"\s*(?:ng\s*/\s*m[lL](?!\s*/)|[uµμ]g\s*/\s*[lL]|ng\s+m[lL]\s*[⁻−-][¹1])",
    re.I,
)
_VOLUME_MEASUREMENT = re.compile(_NUMBER + r"\s*(?:m[lL]\b|cc\b|cubic centimet[er]+s?\b|cm[³3])", re.I)
_PI = re.compile(r"\bPI[ -]?RADS(?:\s+v?2\.1)?(?:\s+(?:score|category|assessment))?\s*[:=]?\s*([1-5])(?![\d.]+\d)", re.I)
_MON = "(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
_MONTHS = {name.casefold(): f"{i:02d}" for i, name in enumerate(_MON[1:-1].split("|"), 1)}
_SERIES_PAIR = re.compile(
    r"\b" + _MON + r"[a-z]*\s+(\d{4})\s*(?:was|at|:|=)?\s*" + _PSA_MEASUREMENT.pattern,
    re.I,
)
_SERIES_ISO = re.compile(r"\b(\d{4}-\d{2})(?:-\d{2})?\s*(?:was|at|:|=)?\s*" + _PSA_MEASUREMENT.pattern, re.I)
_BENIGN_EXAM = re.compile(r"\b(?:smooth|non[- ]nodular|no (?:palpable |focal |firm )*(?:nodule|induration)|"
                          r"(?:DRE|rectal exam\w*) (?:was |is )?(?:negative|normal)|"
                          r"without (?:a )?(?:focal |palpable )?nodule|no firm area|normal sulcus)\b", re.I)
_BAD_EXAM = re.compile(r"\b(?:nodule|induration|firm(?:ness)?|suspicious|asymmetr\w*)\b", re.I)
_ABSENT_RELATIVE = re.compile(r"\b(?:adopt\w*|estranged|unobtainable|unknown|unavailable|"
                              r"could not complete|unable to report|does not know|declines discussion|restricted)\b", re.I)
_NEGATION = re.compile(r"\b(?:no|not|never|den\w+|neither|without|negative)\b", re.I)
_CONFIRMATION = re.compile(r"\b(?:adenocarcinoma|biopsy[- ](?:proven|confirmed)|malignant cores)\b", re.I)
_FIRST = re.compile(r"\b(?:first (?:diagnostic |prostate |work[- ]up|biopsy)|"
                    r"(?:no|never|neither|not)[^.]{0,85}(?:biops\w*|sampl\w*|cores?|needle)|"
                    r"(?:biops\w*|sampling)[^.]{0,40}not previously)\b", re.I)
_BENIGN_CORES = re.compile(r"\b(?:benign|without atypia|no malignancy|negative)\b", re.I)
_CORE_TERM = re.compile(r"\b(?:biops\w*|cores?|needle|sampl\w*|TRUS)\b", re.I)
_AMBIGUOUS = re.compile(r"\b(?:could neither|could not|cannot|unverified|unknown|unavailable|restricted)\b", re.I)


def parse_reading(field, raw):
    if field in engine.BOOLEAN_FIELDS:
        if isinstance(raw, str):
            return {"true": True, "false": False}.get(raw.strip().casefold())
        return raw if type(raw) is bool else None
    if field == "psa_series":
        match = re.fullmatch(r"(\d{4}-(?:0[1-9]|1[0-2]))(?:-\d{2})?\s*=\s*(\d+(?:\.\d+)?)", str(raw).strip())
        if match and isfinite(float(match[2])):
            return f"{match[1]}={float(match[2]):g}"
        return None
    if type(raw) not in (str, float, int):
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    if not isfinite(value) or value < 0:
        return None
    if field in ("pirads", "prior_gleason_grade"):
        return int(value) if value in range(1, 6) else None
    if field == "prostate_volume_ml" and value <= 0:
        return None
    return value


def _same_number(values, value):
    return any(isclose(float(item), value, abs_tol=1e-8) for item in values)


def _series(quote):
    for month, year, value in _SERIES_PAIR.findall(quote):
        yield f"{year}-{_MONTHS[month.casefold()]}={float(value):g}"
    for month, value in _SERIES_ISO.findall(quote):
        yield f"{month}={float(value):g}"


def _supports(field, value, quote, report):
    """Check numeric claims and common semantic polarity/scope violations.

    Exact quotation and these targeted checks can reject particular errors.
    Clinical entailment for the surviving semantic readings remains model-led.
    """
    text = report["prose_text"]
    if field == "pirads":
        return _same_number(_PI.findall(quote), value)
    if field == "psa_series":
        return "psa" in text.lower() and value in set(_series(quote))
    if field == "psa_ng_ml":
        if re.search(r"\bfree PSA\b|\bPSA density\b|\bPSAD\b", quote, re.I) and not re.search(r"\btotal\b", quote, re.I):
            return False
        readings = sorted(_series(text))
        return bool(re.search(r"\b(?:PSA|prostate-specific antigen)\b", text, re.I)
                    and _same_number(_PSA_MEASUREMENT.findall(quote), value)
                    and (not readings or _same_number([readings[-1].split("=")[1]], value)))
    if field == "prostate_volume_ml":
        return bool(re.search(r"\b(?:prostate|gland|TRUS|ellipsoid)\b", text, re.I)
                    and not re.search(r"postvoid|residual|bladder", quote, re.I)
                    and _same_number(_VOLUME_MEASUREMENT.findall(quote), value))
    if field == "prior_gleason_grade":
        return _same_number(engine._text_values(quote, {field}).get(field, ()), value)
    if field == "psad":
        return _same_number(engine._text_values(quote, {field}).get(field, ()), value)
    if field == "psa_doubling_time":
        if value == 3 and re.search(r"no evidence of short PSA doubling time", quote, re.I):
            return True
        return _same_number(engine._text_values(quote, {field}).get(field, ()), value)
    if field == "mri_available":
        if value:
            return bool(_PI.search(quote) or re.search(r"(?:MRI|mpMRI) (?:was (?:performed|obtained)|shows|is available)|"
                                                      r"technically adequate mpMRI", quote, re.I))
        return bool(re.search(r"(?:MRI|mpMRI) (?:is |was )?(?:unavailable|not performed|not obtained)|"
                              r"no (?:prior |current )?MRI", quote, re.I))
    if field == "prior_biopsy_positive":
        if value:
            return bool(_CONFIRMATION.search(quote) and not _NEGATION.search(quote)
                        and not re.search(r"rule out|query|suspected|possible", quote, re.I))
        return bool(_FIRST.search(quote) or (_CORE_TERM.search(quote) and _BENIGN_CORES.search(quote)
                                            and not _CONFIRMATION.search(quote)))
    if field == "prior_biopsy_negative":
        if value:
            return bool(_CORE_TERM.search(quote) and _BENIGN_CORES.search(quote)
                        and not (_FIRST.search(quote) or _CONFIRMATION.search(quote)
                                 or re.search(r"skin punch|urine cytology|colon polyp|bladder biopsy", quote, re.I)))
        return bool(_FIRST.search(quote) or (_CONFIRMATION.search(quote) and not _NEGATION.search(quote)))
    if field == "dre_suspicious":
        if _AMBIGUOUS.search(quote):
            return False
        return bool((_BAD_EXAM.search(quote) and not _BENIGN_EXAM.search(quote)
                     and not _NEGATION.search(quote)
                     and not re.search(r"queried|questioned|possible|suspected", quote, re.I))
                    if value else _BENIGN_EXAM.search(quote))
    if field == "family_history":
        target = re.search(r"prostat\w* (?:cancer|carcinoma|malignancy|malignancies)|"
                           r"prostate (?:history|adenocarcinoma)", quote, re.I)
        relative = re.search(r"\b(?:father|brother|son|parent|first[- ]degree|family history|in the family)\b",
                             quote, re.I)
        return bool(target and relative and not _ABSENT_RELATIVE.search(quote)
                    and bool(_NEGATION.search(quote)) == (not value))
    if field == "mri_progression":
        precise = re.findall(r"\bPRECISE(?: score)?\s*([1-5])\b", quote, re.I)
        if precise:
            return all((int(item) >= 4) == value for item in precise)
        return bool(re.search(r"progression|enlargement|grew", quote, re.I) and not _NEGATION.search(quote) if value else
                    re.search(r"unchanged|stable|no progression", quote, re.I))
    if field == "stable_low_psad":
        if value:
            return bool(re.search(r"density (?:is |was )?(?:stably|persistently|consistently) low", quote, re.I))
        return bool(re.search(r"density[^.]{0,70}(?:above|not |high)", quote, re.I))
    if field == "low_risk":
        return bool(re.search(r"low[- ]risk" if value else r"(?:intermediate|high)[- ]risk", quote, re.I)
                    and not _NEGATION.search(quote))
    if field in {"confirmatory_biopsy_due", "protocol_biopsy_due"}:
        topic = r"confirmatory" if field.startswith("confirmatory") else r"protocol|scheduled|routine|interval|surveillance"
        if not re.search(topic, quote, re.I) or _AMBIGUOUS.search(quote):
            return False
        not_due = re.search(r"not (?:yet )?due|completed|no outstanding|no (?:early )?confirmatory biopsy|"
                            r"only after|no.{0,30}pending", quote, re.I)
        return bool(re.search(r"\bdue\b|\bpending\b", quote, re.I) and not not_due) if value else bool(not_due)
    if field == "active_surveillance":
        return bool(re.search(r"active surveillance", quote, re.I)
                    and bool(_NEGATION.search(quote)) == (not value))
    if field == "management_changing_indication":
        denied = re.search(r"would not change|no (?:new|additional|further|repeat|separate)|"
                           r"(?:tissue|cores) (?:are |were )?sufficient", quote, re.I)
        return bool((re.search(r"fresh|new|additional|repeat", quote, re.I)
                     and re.search(r"tissue|sample|cores", quote, re.I)
                     and re.search(r"change|histolog\w* transformation|resolve|clarify", quote, re.I)
                     and not denied) if value else denied and re.search(r"tissue|cores|sample", quote, re.I))
    if field == "persistent_suspicion":
        return bool(re.search(r"suspicion (?:remains|persists)|persistent suspicion", quote, re.I) if value else
                    re.search(r"suspicion (?:has )?resolved", quote, re.I))
    if field == "repeat_risk_supports_sampling":
        return bool(re.search(r"supports|favou?rs|recommends", quote, re.I)
                    and re.search(r"sampling|biopsy|tissue", quote, re.I)
                    and bool(re.search(r"follow-up|against|over repeat", quote, re.I)) == (not value))
    return False


_CONTEXTUAL_POLARITY = {
    "prior_biopsy_positive", "prior_biopsy_negative", "family_history", "dre_suspicious",
    "mri_progression", "low_risk", "active_surveillance",
}
_CLAUSE_BREAK = re.compile(r"(?<=[.!?;])\s+|\n|,?\s+but\s+", re.I)


def _supports_in_context(field, value, quote, report):
    if not _supports(field, value, quote, report):
        return False
    if field not in _CONTEXTUAL_POLARITY:
        return True
    text = report["prose_text"]
    boundaries = [0, *(match.end() for match in _CLAUSE_BREAK.finditer(text)), len(text)]
    for match in re.finditer(re.escape(quote), text):
        clauses = (text[start:end].strip() for start, end in zip(boundaries, boundaries[1:])
                   if start < match.end() and match.start() < end)
        if any(_supports(field, value, clause, report) for clause in clauses):
            return True
    return False


def verify_quotes(groups, documents):
    """Return claims grouped by exact source provenance and rejected proposals."""
    reports = {report["report_id"]: report for report in documents}
    accepted, rejected = [], []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("readings"), list):
            continue
        ident, quote = group.get("report_id"), group.get("evidence_quote")
        report = reports.get(ident) if isinstance(ident, str) else None
        for item in group["readings"]:
            if not isinstance(item, str):
                continue
            field, _, raw = item.partition("=")
            field = field.strip()
            value = parse_reading(field, raw) if field in FIELDS else None
            claim = {"field": field, "reading": value, "report_id": ident, "evidence_quote": quote}
            if report is None:
                rejected.append({**claim, "reason": "report_not_delivered"})
            elif not isinstance(quote, str) or not quote.strip() or quote not in report["prose_text"]:
                rejected.append({**claim, "reason": "quote_not_verbatim"})
            elif value is None or not _supports_in_context(field, value, quote, report):
                rejected.append({**claim, "reason": "reading_not_supported_by_quote"})
            elif claim not in accepted:
                accepted.append(claim)
    return accepted, rejected


def _pack(values):
    unique = list(dict.fromkeys(values))
    return unique[0] if len(unique) == 1 else unique


def _date_value(claims, dates):
    latest = max(dates[row["report_id"]] for row in claims)
    return _pack(row["reading"] for row in claims if dates[row["report_id"]] == latest)


def _values(value):
    return value if isinstance(value, list) else [value]


def _derive_psa_timing(facts):
    by_month = defaultdict(set)
    for sample in facts.get("psa_series", []):
        month, value = sample.split("=")
        by_month[month].add(float(value))
    if len(by_month) < 2 or any(len(values) != 1 for values in by_month.values()):
        return None
    ordered = sorted((int(month[:4]) * 12 + int(month[5:]), next(iter(values))) for month, values in by_month.items())
    (first_month, first), (last_month, last) = ordered[0], ordered[-1]
    if last_month - first_month < 6 or first <= 0 or last <= 0:
        return None
    if all(a[1] >= b[1] for a, b in zip(ordered, ordered[1:])):
        return 3.0  # Lower-bound witness for the binary predicate, not a fitted doubling time.
    if not all(a[1] < b[1] for a, b in zip(ordered, ordered[1:])):
        return None
    # Month-level precision is conservative near the cutoff. A two-point
    # rising series only supports excluding the short-doubling trigger.
    duration = (last_month - first_month - 1) / 12
    if log(2) * duration / log(last / first) >= 3:
        return 3.0
    return None


def grounded_facts(accepted, documents):
    """Preserve latest comparable values and verify arithmetic from raw components."""
    dates = {report["report_id"]: report["observed_date"] for report in documents}
    grouped = defaultdict(list)
    for claim in accepted:
        grouped[claim["field"]].append(claim)
    facts = {field: _date_value(rows, dates) for field, rows in grouped.items() if field != "psa_series"}
    derived = {}
    if grouped["psa_series"]:
        facts["psa_series"] = sorted({row["reading"] for row in grouped["psa_series"]})
        month = max(sample.split("=")[0] for sample in facts["psa_series"])
        latest = (float(sample.split("=")[1]) for sample in facts["psa_series"] if sample.startswith(month))
        if "psa_ng_ml" not in facts:
            facts["psa_ng_ml"] = derived["psa_ng_ml"] = _pack(latest)
        timing = _derive_psa_timing(facts)
        if timing is not None and "psa_doubling_time" not in facts:
            facts["psa_doubling_time"] = derived["psa_doubling_time"] = timing
    if facts.get("prior_biopsy_positive") is True:
        facts.setdefault("prior_biopsy_negative", False)
    if facts.get("prior_biopsy_negative") is True:
        facts.setdefault("prior_biopsy_positive", False)
    if "pirads" in facts and "mri_available" not in facts:
        facts["mri_available"] = derived["mri_available"] = True
    if "psa_ng_ml" in facts and "prostate_volume_ml" in facts:
        ratios = [round(psa / volume, 4) for psa, volume in
                  product(_values(facts["psa_ng_ml"]), _values(facts["prostate_volume_ml"]))
                  if isfinite(psa / volume)]
        if ratios:
            derived["psad"] = _pack(ratios)
            facts["psad"] = _pack([*_values(facts.get("psad", [])), *ratios])
    return facts, derived


def _impact_for_field(field, facts, impact):
    if field in impact["impacting"] or field == "psa_ng_ml" and "psa" in impact["impacting"]:
        return True
    if field in {"psa_ng_ml", "prostate_volume_ml"} and field not in facts and "psad" in impact["impacting"]:
        # If the other component is known, check both sides of each MRI
        # threshold using plausible component values. Joint missing components
        # share the same unresolved density dependency.
        companion = "prostate_volume_ml" if field == "psa_ng_ml" else "psa_ng_ml"
        if companion not in facts:
            return True
        for val in _values(facts[companion]):
            if val > 0 or field == "psa_ng_ml":
                return True
    return field == "psa_series" and "psa_doubling_time" in impact["impacting"]


def eligible_tools(facts, options):
    """Intersect modeled action impact with a static, source-type tool catalog."""
    impact = engine.analyze_counterfactual_impact(engine_view(facts))
    candidates = {}
    for tool in options:
        affected = [field for field in TOOL_FIELDS[tool] if _impact_for_field(field, facts, impact)]
        if affected:
            candidates[tool] = affected
    preference = defaultdict(int)
    for query in impact["minimum_query_sets"]:
        for field in query:
            preference[field] += 1

    def rank(tool):
        return -sum(preference["psad" if field in {"psa_ng_ml", "prostate_volume_ml"} else field]
                    for field in candidates[tool]), options.index(tool)

    return sorted(candidates, key=rank), candidates


def regex_facts(documents):
    """A surface-pattern baseline using the pre-existing guideline regex vocabulary."""
    reports = [{"text": report["prose_text"], "observed_at": report["observed_date"]} for report in documents]
    _, observed, _ = engine.extract_observations({"reports": reports})
    facts = {("psa_ng_ml" if field == "psa" else field): _pack(values)
             for field, values in observed.items() if field in FIELDS or field == "psa"}
    volume = []
    for report in documents:
        text = report["prose_text"]
        for value in re.findall(r"\b(?:prostate|gland) volume(?: estimated)?(?: at| of|:)?\s*" +
                                _VOLUME_MEASUREMENT.pattern, text, re.I):
            if float(value) > 0:
                volume.append(float(value))
    if volume:
        facts["prostate_volume_ml"] = _pack(volume)
    if "psad" not in facts and "psa_ng_ml" in facts and volume:
        facts["psad"] = _pack(round(psa / vol, 4) for psa, vol in product(_values(facts["psa_ng_ml"]), volume))
    return facts
