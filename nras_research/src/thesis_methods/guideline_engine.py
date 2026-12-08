"""EAU 2025 prostate biopsy evidence model for the Task 02 research endpoint.

The published recommendation rows and the Task 01 encounter-scope projection
are kept explicit. Supported actions concern biopsy at the current encounter.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from itertools import combinations
from math import isfinite, log
from operator import eq, ge, gt, lt
import re


class State(str, Enum):
    SATISFIED = "SATISFIED"
    VIOLATED = "VIOLATED"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


INITIAL = "INITIAL_DIAGNOSTIC"
REPEAT = "REPEAT_POST_NEGATIVE"
SURVEILLANCE = "KNOWN_CANCER_SURVEILLANCE"
MANAGEMENT = "KNOWN_CANCER_CONFIRMED_MANAGEMENT"
STOP = "LIMITED_LIFE_EXPECTANCY_STOP"
UNROUTED = "UNKNOWN"
BIOPSY = "BIOPSY"
CONSIDER = "CONSIDER_BIOPSY"
DEFER = "DEFER_AND_MONITOR"
NO_REPEAT = "NO_REPEAT_DIAGNOSTIC_BIOPSY"
STOP_ACTION = "STOP_EARLY_DIAGNOSIS"
MRI_FIRST = "MRI_FIRST"

BOOLEAN_FIELDS = (
    "prior_biopsy_positive", "prior_biopsy_negative", "dre_suspicious", "family_history",
    "active_surveillance", "advanced_disease", "high_grade_confirmed", "management_changing_indication",
    "favorable_intermediate", "low_risk", "mri_progression", "stable_low_psad",
    "protocol_biopsy_due", "confirmatory_biopsy_due", "poor_performance",
    "mri_available", "persistent_suspicion", "repeat_risk_supports_sampling",
    "risk_calculator_indicates_biopsy", "dre_locally_advanced", "curative_candidate",
)
# One value per equivalence class induced by the predicates, plus meaningful
# boundary values. These are support witnesses rather than epidemiologic priors.
DOMAINS = {key: (False, True) for key in BOOLEAN_FIELDS}
DOMAINS.update({
    "pirads": (1, 2, 3, 4, 5),
    "psad": (0.05, 0.10, 0.15, 0.20, 0.24),
    "psa": (5.0, 50.0, 60.0),
    "prior_gleason_grade": (1, 2, 3, 4, 5),
    "psa_doubling_time": (2.0, 3.0, 8.0),
    "years_life_expectancy": (8.0, 15.0, 20.0),
})
SOURCE = {
    "early_diagnosis_stop": ("5.1.4", "Strong"),
    "positive_mri": ("5.5.7", "Weak"),
    "negative_mri_defer": ("5.5.7", "Weak"),
    "negative_mri_consider": ("5.5.7", "Weak"),
    "equivocal_mri_defer": ("5.5.7", "Weak"),
    "equivocal_mri_consider": ("5.5.7", "Weak"),
    "limited_biopsy": ("5.5.7", "Weak"),
    "no_mri_risk": ("5.5.7", "Strong"),
    "mri_first": ("5.5.7 / 5.7.1", "Strong / narrative"),
    "repeat_follow_up": ("5.7.1", "narrative"),
    "repeat_risk_review": ("5.7.1", "narrative"),
    "surveillance_trigger": ("6.2.1.b", "mixed"),
    "surveillance_stable": ("6.2.1.b", "Weak"),
    "surveillance_interval": ("6.2.1.b", "Strong"),
    "confirmed_management": ("6.3", "Task 01 scope projection"),
    "management_indication": ("6.3", "Task 01 scope projection"),
    "insufficient": (None, None),
}
OPS = {"eq": eq, "lt": lt, "ge": ge, "gt": gt}
ALIASES = {
    "dre": "dre_suspicious", "psa_density": "psad", "pi_rads": "pirads",
    "prior_grade_group": "prior_gleason_grade", "prior_negative_biopsy": "prior_biopsy_negative",
}
CONTEXTS = {
    "INITIAL_DIAGNOSTIC": "initial_biopsy", "REPEAT_POST_NEGATIVE": "repeat_biopsy",
    "KNOWN_CANCER_SURVEILLANCE": "known_cancer",
    "KNOWN_CANCER_CONFIRMED_MANAGEMENT": "known_cancer",
    "LIMITED_LIFE_EXPECTANCY_STOP": "screening",
}


@dataclass(frozen=True)
class Outcome:
    population: str
    action: str
    branch: str

    @property
    def endpoint(self):
        return self.population, self.action


class NeedValue(Exception):
    """A reachable predicate requires an observation or a counterfactual value."""

    def __init__(self, field):
        self.field = field


def _scalar(field, value):
    if field in BOOLEAN_FIELDS:
        if type(value) is bool:
            return value
        if isinstance(value, str):
            return {"true": True, "false": False}.get(value.casefold())
        return None
    if field == "prior_gleason_grade" and isinstance(value, str):
        match = re.fullmatch(r"(?:gg|(?:isup )?grade group)?\s*([1-5])", value.strip(), re.I)
        value = int(match[1]) if match else None
    if field not in DOMAINS or type(value) not in (int, float) or not isfinite(value):
        return None
    if field in {"pirads", "prior_gleason_grade"}:
        return int(value) if value in DOMAINS[field] else None
    return value if value >= 0 else None


def _date(value):
    if not isinstance(value, str):
        return None
    for fmt in (None, "%b %Y", "%d %b %Y", "%B %Y", "%Y-%m-%d"):
        try:
            if fmt is not None:
                return datetime.strptime(value, fmt)
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (parsed.astimezone(timezone.utc).replace(tzinfo=None)
                    if parsed.tzinfo is not None else parsed)
        except ValueError:
            continue
    return None


def _dated_values(items):
    """Compare the most recent dated observation; keep unresolved same-time values."""
    dated = [(when, val) for when, val in items if when is not None]
    if not dated:
        return tuple(dict.fromkeys(val for _, val in items))
    latest = max(when for when, _ in dated)
    return tuple(dict.fromkeys(v for when, v in items if when is None or when == latest))


PATTERNS = {
    "pirads": r"(?:overall\s+)?\bPI[ -]?RADS(?:\s+(?:score|category|assessment))?\s*[:=]?\s*([1-5])(?!\d|\.\d)",
    "psad": r"\b(?:PSA[ -]?(?:D\b|density)|PSAD|prostate-specific antigen density)\s*(?:was|is|calculates to|of|=|:|approximately|~|at)?\s*(0\.\d+|1\.\d+)(?!\d)",
    "psa": r"(?:serum assay:\s*)?\bPSA\s*(?:is|=|of|:)?\s*(\d+(?:\.\d+)?)\s*ng\s*/\s*m[lL](?!\s*/)",
    "years_life_expectancy": r"(?:estimated )?life expectancy\s*(?:is|of|:)?\s*(\d+(?:\.\d+)?)\s*years",
    "psa_doubling_time": r"(?:PSA[- ]?(?:doubling time|DT))\s*(?:is|=|of|:)?\s*(\d+(?:\.\d+)?)\s*years",
    "prior_gleason_grade": r"\b(?:ISUP\s*)?(?:grade\s*group\s*|GG\s*)([1-5])\b",
}
BOOLEAN_PATTERNS = {
    "prior_biopsy_positive": (
        r"biopsy[- ](?:confirmed|proven)|prior (?:positive|malignant) (?:prostate )?biopsy|prior PCa diagnosis",
        r"no prior (?:prostate )?biopsy|biopsy[ -]na[iï]ve|first biopsy evaluation|prior (?:benign|negative) (?:prostate )?biopsy",
    ),
    "prior_biopsy_negative": (r"prior (?:benign|negative) (?:prostate )?biopsy|previous (?:benign|negative) biopsy",
                              r"no prior (?:prostate )?biopsy|biopsy[ -]na[iï]ve|first biopsy evaluation"),
    "active_surveillance": (r"(?:under|on|enrolled in|continues?) active surveillance|biopsy-proven prostate cancer under surveillance",
                            r"(?:not on|off|no longer on) active surveillance"),
    "high_grade_confirmed": (r"(?:biopsy|histolog\w*)[- ](?:confirmed|proven) high[- ]grade|high[- ]grade (?:PCa|prostate cancer)[^.]{0,15}(?:was )?(?:confirmed|proven)", r"not high[- ]grade"),
    "advanced_disease": (r"(?:confirmed|established|known) (?:metastatic|advanced) (?:prostate cancer|PCa)",
                         r"no (?:evidence of )?metastatic disease"),
    "dre_suspicious": (r"rectal examination[^.]{0,42}(?:revealed|found|documented) [^.]{0,25}(?:nodule|asymmetry)|\bDRE\s*(?:was|:)?\s*(?:abnormal|suspicious)",
                       r"rectal examination was normal|\bDRE\s*(?:was|:)?\s*(?:negative|normal)"),
    "family_history": (r"(?:positive family history of prostate cancer|father|brother) (?:had|with|was diagnosed with) prostate cancer|positive family history of prostate cancer",
                       r"no prostate cancer in the family|no family history of prostate cancer|negative family history of prostate cancer"),
    "mri_available": (r"(?:MRI|mpMRI) (?:is|was) available", r"(?:MRI|mpMRI) (?:is|was) unavailable|MRI (?:cannot|could not) be obtained|no (?:prior |current )?MRI (?:is available|(?:has been|was) (?:obtained|performed))"),
    "low_risk": (r"(?:document\w*|confirmed) low-risk disease|low-risk prostate cancer",
                 r"(?:document\w*|confirmed) high-risk disease"),
    "favorable_intermediate": (r"\b(?:favourable|favorable) intermediate-risk", r"\b(?:unfavourable|unfavorable) intermediate-risk"),
    "mri_progression": (r"\bPRECISE\s*[45]\b|comparable (?:serial )?MRI (?:shows|demonstrates) progression",
                        r"\bPRECISE\s*3\b|MRI and PSA show no progression"),
    "stable_low_psad": (r"PSA density is stably low at 0\.(?:0\d+|1[0-4]\d*)\b",
                        r"cannot be omitted under the stable low-risk exception"),
    "management_changing_indication": (
        r"sample is specifically needed to clarify histologic transformation|explicit management-changing indication (?:is|was) documented",
        r"no (?:separate )?management-changing indication|no repeat diagnostic tissue (?:is )?needed for management",
    ),
    "protocol_biopsy_due": (r"(?:protocol|scheduled) surveillance biopsy is due", r"protocol biopsy is not due"),
    "confirmatory_biopsy_due": (r"confirmatory biopsy is due", r"no (?:early )?confirmatory biopsy (?:is due|is pending)"),
    "persistent_suspicion": (r"persistent suspicion", r"suspicion (?:has )?resolved"),
    "repeat_risk_supports_sampling": (r"combined risk assessment (?:supports|indicates) (?:repeat )?(?:sampling|biopsy)",
                                      r"combined risk assessment (?:favours|favors) follow-up"),
    "risk_calculator_indicates_biopsy": (r"risk calculation indicated biopsy|risk calculator (?:supports|indicates) biopsy",
                                         r"risk calculation did not indicate biopsy|risk calculator does not (?:support|indicate) biopsy"),
    "dre_locally_advanced": (r"exam suggested locally advanced disease", r"exam did not suggest locally advanced disease"),
    "curative_candidate": (r"documented candidacy for curative treatment", r"not a candidate for curative treatment"),
    "poor_performance": (r"performance status precludes early diagnosis|severe irreversible frailty", r"performance status is normal"),
}


def _text_values(text, fields=None):
    hits = {}
    for key, pattern in PATTERNS.items():
        if fields is None or key in fields:
            matches = re.findall(pattern, text, re.I)
            if matches:
                hits[key] = [float(item) for item in matches]
    if fields is None or "prior_gleason_grade" in fields:
        grades = {(3, 3): 1, (3, 4): 2, (4, 3): 3, (4, 4): 4,
                  (3, 5): 4, (5, 3): 4, (4, 5): 5, (5, 4): 5, (5, 5): 5}
        for a, b in re.findall(r"\bGleason(?:\s+score)?(?:\s+of|\s*[:=])?\s*([345])\s*\+\s*([345])", text, re.I):
            hits.setdefault("prior_gleason_grade", []).append(grades[int(a), int(b)])
    for key, (positive, negative) in BOOLEAN_PATTERNS.items():
        if fields is not None and key not in fields:
            continue
        # Negative mentions can contain the corresponding positive phrase.
        if re.search(negative, text, re.I):
            hits[key] = [False]
            text_for_positive = re.sub(negative, "", text, flags=re.I)
        else:
            text_for_positive = text
        if re.search(positive, text_for_positive, re.I):
            hits.setdefault(key, []).append(True)
    if fields is None or "psa_doubling_time" in fields:
        if re.search(r"no evidence of short PSA doubling time|MRI and PSA show no progression", text, re.I):
            hits.setdefault("psa_doubling_time", []).append(3.0)
    return hits


def _all_text(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _all_text(item)
    elif isinstance(value, list):
        for item in value:
            yield from _all_text(item)


def extract_observations(view, witnesses=None):
    """Extract structured values and conservative prose witnesses from the supplied view.

    Generated witnesses require a verbatim substring and a field-specific decoder.
    Conflicting contemporaneous observations remain in their original value sets.
    """
    section = view.get("delivered_sections", {})
    upfront = view.get("upfront", {})
    history = view.get("history", "")
    context = view.get("context") or upfront.get("enc_type") or ""
    context = CONTEXTS.get(context, context)
    if view.get("context") == SURVEILLANCE:
        context = "known_cancer_surveillance"
    observations = {}
    series = []

    def add(field, value, when=None):
        field = ALIASES.get(field, field)
        value = _scalar(field, value)
        if value is not None:
            observations.setdefault(field, []).append((_date(when), value))

    for field, value in view.get("facts", {}).items():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    add(field, item.get("value"), item.get("observed_at"))
                else:
                    add(field, item)
        else:
            add(field, value)
    for key in ("pirads", "psad", "psa", "bx_isup"):
        add("prior_gleason_grade" if key == "bx_isup" else key, upfront.get(key))
    if upfront.get("bx_gl_prim") and upfront.get("bx_gl_sec") and not observations.get("prior_gleason_grade"):
        score = f"Gleason {upfront['bx_gl_prim']}+{upfront['bx_gl_sec']}"
        for grade in _text_values(score).get("prior_gleason_grade", ()):
            add("prior_gleason_grade", grade)
    if upfront.get("bx") in {"Positive", "Negative", "None"}:
        add("prior_biopsy_positive", upfront["bx"] == "Positive")
        add("prior_biopsy_negative", upfront["bx"] == "Negative")
    if upfront.get("dre") in {"Normal", "Abnormal", "Abnormal - suspicious", "Suspicious", "Nodule", "Nodus"}:
        add("dre_suspicious", upfront["dre"] != "Normal")
    for report in view.get("reports", ()):
        field, timestamp = report.get("field"), report.get("observed_at")
        if field in DOMAINS and _scalar(field, report.get("value")) is not None:
            add(field, report["value"], timestamp)
        else:
            for key, values in _text_values(report.get("text", "")).items():
                for value in values:
                    add(key, value, timestamp)
    # In clinical text, inspect historical PSA separately and avoid interpreting
    # raw lab measurements, local lesion scores or dated history as a new MRI.
    notes = [history, *_all_text(upfront.get("note_sections", [])),
             *_all_text(section.get("previous_notes")), *_all_text(section.get("radiology_report"))]
    mri_text = section.get("radiology_report")
    if isinstance(mri_text, str):
        date_match = re.search(r"\b(\d{1,2} [A-Za-z]+ \d{4})\b", mri_text[:240])
        when = date_match[1] if date_match else None
        impression = re.split(r"\b(?:impression|conclusion)\s*:", mri_text, flags=re.I)[-1]
        for key, values in _text_values(impression, {"pirads", "psad"}).items():
            if key == "pirads" and values:
                values = [max(values)]
            for value in values:
                add(key, value, when)
    context_fields = set(BOOLEAN_FIELDS) | {"prior_gleason_grade", "years_life_expectancy", "psa_doubling_time"}
    for note in notes:
        for key, values in _text_values(note, context_fields).items():
            if key in {"prior_biopsy_positive", "prior_biopsy_negative", "dre_suspicious"} and key in observations:
                continue
            for value in values:
                add(key, value)
    if witnesses:
        available_text = [*notes, *[x.get("text", "") for x in view.get("reports", ())]]
        for field, quote in witnesses.items():
            if field not in observations and field in DOMAINS and isinstance(quote, str):
                if quote and any(quote in text for text in available_text):
                    for value in _text_values(quote, {field}).get(field, ()):
                        add(field, value)
    for item in [*view.get("psa_series", ()), *(section.get("psa_trend") or ())]:
        if isinstance(item, dict):
            when = _date(item.get("date", item.get("observed_at")))
            val = _scalar("psa", item.get("value", item.get("val")))
            if when is not None and val is not None:
                series.append((when, val))
    dated_psa = re.compile(r"(\d+(?:\.\d+)?)\s*in\s*([A-Z][a-z]{2} \d{4})")
    for note in notes + [report.get("text", "") for report in view.get("reports", ())]:
        if "PSA" in note:
            for value, when in dated_psa.findall(note):
                if _date(when) is not None:
                    series.append((_date(when), float(value)))
    current_note_psa = re.compile(
        r"(?:latest measurement registers at|\bclinical review[^.]*PSA\s+at|"
        r"\bPSA (?:elevation to|level of|at)|laboratory analysis demonstrates[^.]*PSA increase to)"
        r"\s*(\d+(?:\.\d+)?)\s*ng/mL", re.I)
    for note in section.get("previous_notes") or ():
        if isinstance(note, dict):
            text = note.get("text", "")
            # The internal note heading controls: some legacy wrapper dates
            # differ from the timestamp printed in the note itself.
            heading = re.match(r"(\d{1,2} [A-Za-z]+ \d{4})\s*[-–]", text)
            when = _date(heading[1] if heading else note.get("date"))
            measurement = current_note_psa.search(text)
            if when is not None and measurement:
                series.append((when, float(measurement[1])))
    lab_rows = section.get("laboratory_results")
    if isinstance(lab_rows, list):
        for item in lab_rows:
            if isinstance(item, dict) and str(item.get("name", "")).casefold() in {"psa", "total psa"}:
                when = _date(item.get("date"))
                match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*ng/mL", str(item.get("value", "")), re.I)
                if when is not None and match:
                    series.append((when, float(match[1])))
    series = sorted(set(series))
    if series and "psa" not in observations:
        latest = series[-1][0]
        for when, val in series:
            if when == latest:
                observations.setdefault("psa", []).append((when, val))
    # An MRI category witnesses access. In the repeat pathway the same fixed
    # observation makes the no-MRI diagnostic branch structurally unavailable.
    if (observations.get("pirads") or any(
            entry.get("field") in {"negative_mri", "abnormal_mri"} and entry.get("value") is True
            for entry in view.get("reports", ()))) and not observations.get("mri_available"):
        add("mri_available", True)
    # Only use a log-slope when a dated, strictly rising series actually supports it.
    if (len(series) >= 3 and "psa_doubling_time" not in observations and series[0][1] > 0
            and (series[-1][0] - series[0][0]).days >= 180
            and all(b[0] > a[0] and b[1] > a[1] for a, b in zip(series, series[1:]))):
        years = (series[-1][0] - series[0][0]).days / 365.25
        add("psa_doubling_time", log(2) * years / log(series[-1][1] / series[0][1]))
    return context, {key: _dated_values(items) for key, items in observations.items()}, series


class PopulationGate:
    """Resolve indication scope from biopsy history and encounter intent."""

    def route(self, context, get):
        group = context.casefold()
        confirmed = ("known_cancer" in group or "prior pca diagnosis" in group
                     or get("prior_biopsy_positive", False))
        if confirmed:
            if get("advanced_disease", False) or get("high_grade_confirmed", False):
                return MANAGEMENT
            grade = get("prior_gleason_grade")
            if grade >= 3:
                return MANAGEMENT
            if grade == 2 and not get("favorable_intermediate"):
                return MANAGEMENT
            return SURVEILLANCE
        if "screening" in group or "early detection" in group:
            if get("poor_performance", False) or get("years_life_expectancy") < 15:
                return STOP
        if "repeat_biopsy" in group or "prior negative" in group or get("prior_biopsy_negative", False):
            return REPEAT
        return INITIAL

    def coarse(self, context, observed):
        """Identify routes witnessed before any counterfactual completion."""
        group = context.casefold()
        positive = observed.get("prior_biopsy_positive", ())
        negative = observed.get("prior_biopsy_negative", ())
        if positive == (True,) or "known_cancer" in group or "prior pca diagnosis" in group:
            if (observed.get("advanced_disease") == (True,) or observed.get("high_grade_confirmed") == (True,)) or (
                    len(observed.get("prior_gleason_grade", ())) == 1
                    and observed["prior_gleason_grade"][0] >= 3):
                return MANAGEMENT
            if observed.get("prior_gleason_grade") == (1,) or (
                observed.get("prior_gleason_grade") == (2,)
                and observed.get("favorable_intermediate") == (True,)
            ):
                return SURVEILLANCE
            return "KNOWN_CANCER"
        if negative == (True,) or "repeat_biopsy" in group or "prior negative" in group:
            return REPEAT
        if "screening" in group or "early detection" in group:
            life = observed.get("years_life_expectancy", ())
            if (len(life) == 1 and life[0] < 15) or observed.get("poor_performance") == (True,):
                return STOP
        return INITIAL if context or positive == (False,) else UNROUTED


class ThreeValuedConditionTable:
    """Open-world predicate truth and auditable action traces."""

    def __init__(self, observed):
        self.observed = observed

    def state(self, field, operator, target):
        values = self.observed.get(field, ())
        if not values:
            return State.UNKNOWN
        truths = {OPS[operator](value, target) for value in values}
        if len(truths) > 1:
            return State.CONFLICT
        return State.SATISFIED if True in truths else State.VIOLATED


def _choose(context, get):
    population = PopulationGate().route(context, get)

    def result(action, branch):
        return Outcome(population, action, branch)

    if population == STOP:
        return result(STOP_ACTION, "early_diagnosis_stop")
    if population == MANAGEMENT:
        if get("management_changing_indication", False):
            return result(CONSIDER, "management_indication")
        return result(NO_REPEAT, "confirmed_management")
    if population == SURVEILLANCE:
        if not get("active_surveillance", context.casefold() == "known_cancer_surveillance"):
            return result("UNKNOWN", "insufficient")
        if get("mri_progression") or get("psa_doubling_time") < 3 or get("confirmatory_biopsy_due"):
            return result(BIOPSY, "surveillance_trigger")
        if (get("low_risk") and get("stable_low_psad")):
            return result(DEFER, "surveillance_stable")
        if get("protocol_biopsy_due"):
            return result(BIOPSY, "surveillance_interval")
        return result(DEFER, "surveillance_interval")
    if population == REPEAT:
        if not get("persistent_suspicion", True):
            return result(DEFER, "repeat_follow_up")
        if not get("mri_available"):
            return result(MRI_FIRST, "mri_first")
        if get("repeat_risk_supports_sampling"):
            return result(CONSIDER, "repeat_risk_review")
        return result(DEFER, "repeat_follow_up")
    if not get("mri_available"):
        if get("dre_locally_advanced") or get("psa") > 50 or not get("curative_candidate"):
            return result(CONSIDER, "limited_biopsy")
        if get("risk_calculator_indicates_biopsy"):
            return result(BIOPSY, "no_mri_risk")
        return result(DEFER, "no_mri_risk")
    pi = get("pirads")
    if pi >= 4:
        return result(BIOPSY, "positive_mri")
    cutoff = 0.10 if pi == 3 else 0.20
    prefix = "equivocal_mri" if pi == 3 else "negative_mri"
    if get("psad") < cutoff and not get("dre_suspicious") and not get("family_history"):
        return result(DEFER, prefix + "_defer")
    return result(CONSIDER, prefix + "_consider")


_NO_DEFAULT = object()


def _solve(context, values, explore_optional=False):
    """Represent admissible completions as short-circuited decision paths."""
    def visit(assignments):
        def get(field, default=_NO_DEFAULT):
            if field in assignments:
                return assignments[field]
            candidates = values.get(field, ())
            if len(candidates) == 1:
                return candidates[0]
            if not candidates and default is not _NO_DEFAULT:
                optional = {"management_changing_indication", "active_surveillance", "poor_performance"}
                if not (explore_optional and field in optional and default is not None):
                    return default
            raise NeedValue(field)

        try:
            outcome = _choose(context, get)
        except NeedValue as required:
            field = required.field
            for value in values.get(field) or DOMAINS[field]:
                yield from visit({**assignments, field: value})
        else:
            yield assignments, outcome

    yield from visit({})


def _states(observed):
    table = ThreeValuedConditionTable(observed)
    rows = [(key, "eq", True) for key in BOOLEAN_FIELDS]
    rows += [("pirads", "ge", 4), ("pirads", "eq", 3), ("pirads", "lt", 3),
             ("psad", "lt", 0.10), ("psad", "lt", 0.15), ("psad", "lt", 0.20),
             ("prior_gleason_grade", "ge", 3), ("psa", "gt", 50),
             ("psa_doubling_time", "lt", 3), ("years_life_expectancy", "lt", 15)]
    return [{"field": key, "operator": op, "target": target,
             "state": table.state(key, op, target).value, "values": list(observed.get(key, ()))}
            for key, op, target in rows]


def _audit(context, observed):
    paths = list(_solve(context, observed))
    routes = sorted({leaf.population for _, leaf in paths})
    actions = sorted({leaf.action for _, leaf in paths})
    branches = sorted({leaf.branch for _, leaf in paths})
    return {"observation_states": {key: ("CONFLICT" if len(values) > 1 else "OBSERVED")
                                   for key, values in observed.items()},
            "population": routes[0] if len(routes) == 1 else PopulationGate().coarse(context, observed),
            "possible_populations": routes,
            "action": actions[0] if len(actions) == 1 else "UNKNOWN",
            "possible_actions": actions,
            "branches": [{"id": branch, "edition": "EAU 2025", "section": SOURCE[branch][0],
                          "strength": SOURCE[branch][1]} for branch in branches],
            "condition_table": _states(observed)}


class CounterfactualImpactAnalyzer:
    """Exact paired-completion analysis over the finite predicate partitions."""

    def analyze(self, context, observed):
        paths = list(_solve(context, observed, explore_optional=True))
        by_endpoint = {}
        for path, outcome in paths:
            by_endpoint.setdefault(outcome.endpoint, []).append(path)
        effects = {}
        # A path is a partial assignment. Two paths with differing endpoints
        # and one differing shared coordinate admit a same-other-values witness.
        for (left, left_paths), (right, right_paths) in combinations(by_endpoint.items(), 2):
            for a in left_paths:
                for b in right_paths:
                    different = [key for key in a.keys() & b.keys() if a[key] != b[key]]
                    if len(different) != 1:
                        continue
                    key = different[0]
                    if len(observed.get(key, ())) == 1 or key in effects:
                        continue
                    effects[key] = {"assignment_pair": [{**b, **a}, {**a, **b}],
                                    "endpoint_pair": [list(left), list(right)]}
        impacting = sorted(key for key in effects if not observed.get(key))
        missing = sorted(key for key in (*DOMAINS, "psa_series") if not observed.get(key))
        # Conflicts cannot be resolved by a missing-field query. For each possible
        # answer, retain only certificates that are sufficient against all
        # completions consistent with that answer, including source conflicts.
        certificates = {}
        active_fields = set(impacting)
        for path, outcome in paths:
            if outcome.action == "UNKNOWN":
                continue
            query = tuple(sorted(path.keys() & active_fields))
            assignment = {key: path[key] for key in query}
            consistent = {candidate.endpoint for other, candidate in paths
                          if all(other.get(key, value) == value for key, value in assignment.items())}
            if consistent == {outcome.endpoint}:
                certificates.setdefault(outcome.endpoint, set()).add(query)
        all_certificates = set().union(*certificates.values())
        minimum = min(map(len, all_certificates), default=None)
        minimal = sorted(query for query in all_certificates if len(query) == minimum)
        by_action = []
        for (population, action), queries in sorted(certificates.items()):
            size = min(map(len, queries))
            by_action.append({"population": population, "action": action, "size": size,
                              "sets": [list(query) for query in sorted(queries) if len(query) == size]})
        return {
            "missing": {key: ("DECISION_IMPACTING_MISSING" if key in impacting else "NON_IMPACTING_MISSING")
                        for key in missing},
            "impacting": impacting,
            "conflicts_affecting_endpoint": sorted(key for key in effects if observed.get(key)),
            "minimum_query_sets": [list(query) for query in minimal],
            "minimum_query_size": minimum,
            "minimum_query_sets_by_endpoint": by_action,
            "witnesses": effects,
        }


def evaluate_guideline_branches(view, *, witnesses=None):
    """Return current population, action candidates and per-predicate truth.

    Pass a mapping with a clinical context, optional structured facts and
    optional records in reports. A report can carry text alone or a field,
    typed value, observed_at and source. Use a list of such values in facts
    for repeated observations. Missing slots may be omitted or set to None.
    Include only material delivered by the decision boundary.
    """
    context, observed, _ = extract_observations(view, witnesses)
    return _audit(context, observed)


def analyze_counterfactual_impact(view, *, witnesses=None):
    """Label modeled missing fields and return matching completion witnesses.

    Accepts the same view as evaluate_guideline_branches. Minimum query sets
    are attainable certificates for specific answers, grouped by endpoint.
    Authorization remains the responsibility of the caller.
    """
    context, observed, series = extract_observations(view, witnesses)
    if series:
        observed["psa_series"] = (True,)
    return CounterfactualImpactAnalyzer().analyze(context, observed)
