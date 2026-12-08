"""Ground proposed clinical readings in ordered spans of a delivered document."""

from datetime import date
import re

from . import prose_benchmark as rigid


_ELLIPSIS = re.compile(r"…+|(?:\.\s*){2}\.")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[\"'“(]*[A-Z0-9])|\n+")
_CLAUSE_END = re.compile(r";\s*|,?\s+\b(?:but|however|whereas)\b[,]?\s+|,\s+and\s+(?=the\b)", re.I)
_REVERSAL = re.compile(
    r"\b(?:no|not|never|neither|nor|without|den(?:y|ies|ied|ial)|negative|"
    r"ruled?\s+out|rule\s+out|exclud\w*|refut\w*|retract\w*|erroneous|"
    r"incorrect|disprov\w*|except|but|however|instead|rather|yet|although|"
    r"despite|supersed\w*|revis\w*|correct(?:ed|ion)|revers\w*|"
    r"uncertain|unconfirmed|unverified|negat\w*|dismiss\w*|rescind\w*)\b", re.I,
)
_SHORT_ENTITY_VALUE = re.compile(
    r"\b(?:DRE\s+(?:normal|negative|positive)|(?:PI[ -]?RADS|PRECISE|GG|"
    r"grade group)\s*[1-5]|PSA\s+" + rigid._PSA_MEASUREMENT.pattern + r")\b", re.I,
)
_RELATIVE = re.compile(r"\b(?:fathers?|brothers?|sons?|parents?|first[- ]degree|"
                       r"family history|in the family)\b", re.I)
_KIN = r"(?:fathers?|brothers?|sons?|parents?|first[- ]degree (?:male )?relatives?|relatives?)"
_RELATIVE_REFERENCE = re.compile(r"\b(?:these|those|such) (?:relatives|family members)|\b(?:them|neither of them)\b", re.I)
_OTHER_RELATION = re.compile(r"\b(?:maternal|paternal) (?:aunt|uncle)|\b(?:cousin|"
                            r"aunt|uncle|grandfather|grandmother|stepfather|stepbrother|half[- ]brother)s?\b", re.I)
_CANCER = re.compile(r"\bprostat\w* (?:cancer|carcinoma|malignan(?:cy|cies)|adenocarcinoma)\b", re.I)
_UNCERTAIN = re.compile(r"\b(?:possible|possibly|suspect\w*|uncertain|unconfirmed|"
                        r"could not|cannot|could neither|questioned|queried|risk of|evaluate for|"
                        r"rule(?:d)? out|pending exclusion|exclud(?:e|ed)|refuted|retracted)\b", re.I)
_HYPOTHETICAL = re.compile(r"\b(?:if|hypothetical\w*|would be|might be|tentative\w*)\b", re.I)
_FAMILY_DIAGNOSIS = re.compile(
    r"\b(?:has|had|with|history of|diagnosed with|treated for|treatment for|"
    r"radiotherapy for|chemotherapy for|androgen deprivation for)\s+(?:documented )?$", re.I,
)
_OTHER_BIOPSY = re.compile(r"\b(?:cystoscop\w*|bladder|skin|colon|urine|renal|kidney|lung)\b", re.I)
_PROSTATE = re.compile(r"\b(?:prostat\w*|TRUS)\b", re.I)
_NO_PRIOR_CORES = re.compile(
    r"\b(?:first (?:diagnostic |prostate |work[- ]up |needle )*(?:biopsy|assessment|work[- ]up)|"
    r"no (?:prior |previous )(?:prostate |needle |prostatic )*(?:biopsy|sampling|cores?)\b|"
    r"no (?:prostate |needle |prostatic )*(?:biopsy|sampling|cores?)"
    r"(?:\s+(?:has|have) (?:ever )?been (?:performed|obtained|taken)\b|\s*(?=[.!?;]|$))|"
    r"never (?:been |had |undergone )*(?:(?:a|any) )?(?:prostate |prostatic |needle |tissue )*"
    r"(?:biopsy|sampling|sampled|taken)\b|"
    r"\b(?:biopsy|sampling)\b.{0,24}\bnot previously (?:been )?performed)\b", re.I,
)
_BIOPSY_REFERENCE = re.compile(r"\b(?:that|this|the|those|these) (?:prior |previous |archived )?"
                              r"(?:biopsy|sampling|cores?|specimen)s?\b", re.I)
_DRE = re.compile(r"\b(?:DRE|rectal (?:palpation|exam\w*)|digital exam\w*)\b", re.I)
_REPEAT_EXAM = re.compile(r"\b(?:repeat|repeated|final|confirmatory)\b.{0,48}"
                          r"\b(?:exam\w*|DRE|palpation)\b|\bre[- ]?exam\w*\b", re.I)
_CURRENT_EXAM = re.compile(r"\b(?:today(?:'s)?|current|final)\b.{0,40}"
                           r"\b(?:assessment|exam\w*|findings)\b", re.I)
_PSA = re.compile(r"\b(?:PSA|prostate-specific antigen)\b", re.I)
_TOTAL = re.compile(r"\btotal\s+(?:serum\s+)?(?:PSA|prostate-specific antigen)\b", re.I)
_NONTOTAL = r"\b(?:free (?:serum )?(?:PSA|prostate-specific antigen|fraction)|PSA density|PSAD|complexed PSA|percent free|PSA ratio)\b"
_PSA_MARKER = re.compile("|".join((_NONTOTAL, _TOTAL.pattern, _PSA.pattern)), re.I)
_UNAVAILABLE_READING = re.compile(r"\b(?:pending|cancelled|canceled|unavailable|not|never)\b", re.I)
_INLINE_DATE = re.compile(r"\b(?:\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?|"
                          r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|" + rigid._MON
                          + r"[a-z]*\s+(?:\d{1,2},?\s+)?\d{4}|"
                          r"(?:in|during|since|from)\s+(?:19|20)\d{2})\b", re.I)


def _parts(text, pattern):
    start = 0
    for match in pattern.finditer(text):
        yield start, match.start()
        start = match.end()
    yield start, len(text)


def _occurrences(text, segment):
    prefix = r"(?<!\w)" if segment[0].isalnum() else ""
    suffix = r"(?!\w)" if segment[-1].isalnum() else ""
    return list(re.finditer(prefix + re.escape(segment) + suffix, text))


def _anchor_paths(segments, text):
    """Keep a complete valid alignment for each reachable segment occurrence."""
    layers = [[item.span() for item in _occurrences(text, segment)] for segment in segments]
    if any(not layer for layer in layers):
        return [], "quote_not_verbatim"
    gap_blocked = False

    def connected(left, right):
        nonlocal gap_blocked
        if left[1] > right[0]:
            return False
        if _REVERSAL.search(text[left[1]:right[0]]):
            gap_blocked = True
            return False
        return True

    prefixes = [{span: (span,) for span in layers[0]}]
    for layer in layers[1:]:
        upstream = prefixes[-1]
        linked = {}
        for span in layer:
            parent = next((path for prev, path in upstream.items() if connected(prev, span)), None)
            if parent is not None:
                linked[span] = (*parent, span)
        prefixes.append(linked)
    suffixes = {span: () for span in prefixes[-1]}
    paths = list(prefixes[-1].values())
    for layer in reversed(prefixes[:-1]):
        linked = {}
        for span, prefix in layer.items():
            child = next(((adjacent, *suffix) for adjacent, suffix in suffixes.items()
                          if connected(span, adjacent)), None)
            if child is not None:
                linked[span] = child
                paths.append((*prefix, *child))
        suffixes = linked
    return list(dict.fromkeys(paths)), "ellipsis_scope_shift" if gap_blocked else "quote_not_verbatim"


def _family(value, clause, preceding):
    target = _CANCER.search(clause)
    if not target or rigid._ABSENT_RELATIVE.search(clause) or _UNCERTAIN.search(clause):
        return False
    if _OTHER_RELATION.search(clause):
        return False
    if not _RELATIVE.search(clause):
        if not (_RELATIVE_REFERENCE.search(clause) and _RELATIVE.search(preceding)
                and not (_OTHER_RELATION.search(preceding) or rigid._ABSENT_RELATIVE.search(preceding)
                         or _CANCER.search(preceding))):
            return False
    # A negated observation must govern the cancer-history proposition, not
    # a separate treatment, symptom, or relative in the same sentence.
    negated = re.search(
        r"\b(?:no (?:(?:known|documented) )?(?:(?:family )?history of )?|"
        r"negative (?:family )?history of |(?:never|not) (?:been )?(?:diagnosed with |had |reported )|"
        r"without (?:a history of )?|den(?:y|ies|ied) (?:any )?(?:family history of )?)"
        r"prostat\w* (?:cancer|carcinoma|malignan(?:cy|cies)|adenocarcinoma)\b|"
        r"\b(?:no|denies|denied|none of) (?:any )?(?:(?:his|her|biological|male) )*"
        + _KIN + r"(?:(?:\s*,\s*(?:(?:or|and) )?|\s+(?:or|and)\s+)" + _KIN + r")*"
        r"\s+(?:(?:has |have )?been diagnosed with|with|had|has) prostat\w* "
        r"(?:cancer|carcinoma|malignan(?:cy|cies)|adenocarcinoma)\b",
        clause, re.I,
    )
    if value:
        prefix, suffix = clause[:target.start()], clause[target.end():]
        explicit = (_FAMILY_DIAGNOSIS.search(prefix)
                    or re.match(r"\s+(?:was |is )?(?:diagnosed|confirmed|documented|treated)\b", suffix, re.I)
                    or re.search(_KIN + r"\s*:\s*$", prefix, re.I))
        return bool(explicit and not (negated or rigid._NEGATION.search(clause)
                                      or re.match(r"\s+screening\b", suffix, re.I)))
    affirmative = re.search(
        r"\b(?:with|has|had|diagnosed with|treated for|receiving.{0,40}for)\s+"
        r"prostat\w* (?:cancer|carcinoma|malignan(?:cy|cies)|adenocarcinoma)\b", clause, re.I,
    )
    return bool(negated and (not affirmative or negated.start() <= affirmative.start() < negated.end())
                and len(list(_CANCER.finditer(clause))) == 1)


def _psa_marker(clause, value):
    """Find the analyte governing the proposed numeric result."""
    markers = list(_PSA_MARKER.finditer(clause))
    for measurement in rigid._PSA_MEASUREMENT.finditer(clause):
        if not rigid._same_number([measurement[1]], value):
            continue
        preceding = [marker for marker in markers if marker.end() < measurement.start()]
        if not preceding:
            continue
        marker = preceding[-1]
        if (not re.fullmatch(_NONTOTAL, marker[0], re.I)
                and not _UNAVAILABLE_READING.search(clause[marker.end():measurement.start()])):
            return marker[0]
    return ""


def _binding(field, value, fragment, clause, preceding, sentence, following, report):
    if field != "management_changing_indication" and _HYPOTHETICAL.search(clause):
        return False
    if field == "family_history":
        return (_family(value, fragment, preceding) and _family(value, clause, preceding)
                and not any(part != clause and _family(not value, part, preceding)
                            for part in _CLAUSE_END.split(sentence)))

    if field == "dre_suspicious":
        expressly_rectal = _DRE.search(clause)
        repeats = _REPEAT_EXAM.search(clause) or _CURRENT_EXAM.search(clause)
        if not expressly_rectal and not (repeats and _DRE.search(preceding + " " + sentence)):
            return False
        if value and not repeats and _REPEAT_EXAM.search(following) and _DRE.search(following + " " + sentence):
            if rigid._supports(field, False, following, report):
                return False
        if value and not repeats and any(
            part != clause and _REPEAT_EXAM.search(part) and rigid._supports(field, False, part, report)
            for part in _CLAUSE_END.split(sentence)
        ):
            return False
        return rigid._supports(field, value, fragment, report) and rigid._supports(field, value, clause, report)

    if field in {"prior_biopsy_positive", "prior_biopsy_negative"}:
        reference = _BIOPSY_REFERENCE.search(clause)
        anaphoric = (reference and _PROSTATE.search(preceding)
                     and rigid._CORE_TERM.search(preceding) and not _OTHER_BIOPSY.search(preceding))
        if (_OTHER_BIOPSY.search(clause)
                or reference and _OTHER_BIOPSY.search(preceding) and not _PROSTATE.search(clause)):
            return False
        no_prior_cores = _NO_PRIOR_CORES.search(clause)
        if not (_PROSTATE.search(clause) or anaphoric or
                rigid._CORE_TERM.search(clause) and _PROSTATE.search(report["doc_type"])
                or no_prior_cores and re.search(r"\burolog\w*\b", report["doc_type"], re.I)):
            return False
        if _UNCERTAIN.search(clause) and not (value is False and no_prior_cores):
            return False
        if value is False and no_prior_cores:
            return bool(_NO_PRIOR_CORES.search(fragment))
        if field == "prior_biopsy_positive" and value is False and rigid._FIRST.search(clause):
            return False
        return rigid._supports(field, value, fragment, report) and rigid._supports(field, value, clause, report)

    if field in {"pirads", "prior_gleason_grade", "low_risk", "mri_progression", "active_surveillance"}:
        # A present token can still be embedded in a repudiated or tentative statement.
        if _UNCERTAIN.search(clause):
            return False
        if field in {"pirads", "prior_gleason_grade"} and _REVERSAL.search(clause):
            return False
        if field == "mri_progression" and re.search(r"\b(?:proposed|not|incorrect)\s+PRECISE\b", clause, re.I):
            return False

    if field in {"psa_ng_ml", "psa_series"}:
        measurement = value if field == "psa_ng_ml" else float(value.split("=")[1])
        if not _psa_marker(clause, measurement):
            return False
    if field == "prostate_volume_ml" and not re.search(
            r"\b(?:prostate|gland|TRUS|ellipsoid)\b", clause, re.I):
        return False
    return rigid._supports(field, value, fragment, report) and rigid._supports(field, value, clause, report)


def _metadata_psa(field, value, fragments, report):
    if field not in {"psa_ng_ml", "psa_series"} or any(_INLINE_DATE.search(part) for part in fragments):
        return None
    try:
        observed = date.fromisoformat(report["observed_date"]).isoformat()
    except (ValueError, TypeError):
        return None
    text = report["prose_text"]
    readings = list(rigid._PSA_MEASUREMENT.finditer(text))
    if len(readings) != 1 or list(rigid._series(text)):
        return None
    psa = float(readings[0][1])
    if field == "psa_series" and value != f"{observed[:7]}={psa:g}":
        return None
    return observed, psa


def _verify_path(field, value, path, report, sentences):
    text = report["prose_text"]
    fragments = [text[start:end] for start, end in path]
    original_field = field
    inherited = _metadata_psa(field, value, fragments, report)
    if field == "psa_series" and inherited:
        field, value = "psa_ng_ml", inherited[1]
    for index, (sent_start, sent_end) in enumerate(sentences):
        sentence = text[sent_start:sent_end]
        preceding = text[slice(*sentences[index - 1])] if index else ""
        following = text[slice(*sentences[index + 1])] if index + 1 < len(sentences) else ""
        for start, end in _parts(sentence, _CLAUSE_END):
            start, end = sent_start + start, sent_start + end
            for low, high in path:
                if low >= end or high <= start:
                    continue
                fragment = text[max(low, start):min(high, end)]
                clause = text[start:end]
                date_witness = (inherited if inherited and not _INLINE_DATE.search(sentence)
                                and _TOTAL.fullmatch(_psa_marker(clause, value)) else None)
                if inherited and not date_witness and field != original_field:
                    continue
                if _binding(field, value, fragment, clause, preceding, sentence, following, report):
                    return field, value, path, (sent_start, sent_end), date_witness
    return None


def verify_quotes(groups, documents):
    """Return typed claims with span provenance and explicit rejection reasons.

    Offsets refer to whitespace-normalized prose. Context can bind the subject
    of a cited predicate, but a predicate from an uncited gap cannot be used.
    """
    reports = {item["report_id"]: {**item, "prose_text": " ".join(item["prose_text"].split())}
               for item in documents}
    accepted, rejected = [], []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("readings"), list):
            continue
        ident, quote = group.get("report_id"), group.get("evidence_quote")
        report = reports.get(ident) if isinstance(ident, str) else None
        paths, sentences, reason = [], [], "report_not_delivered"
        if report is not None:
            reason = "quote_not_verbatim"
            if isinstance(quote, str) and quote.strip():
                segments = [part.strip() for part in _ELLIPSIS.split(" ".join(quote.split()))]
                if len(segments) == 1 or all(
                    len(part) >= 12 or _SHORT_ENTITY_VALUE.fullmatch(part.rstrip("."))
                    for part in segments
                ):
                    paths, reason = _anchor_paths(segments, report["prose_text"])
                    sentences = list(_parts(report["prose_text"], _SENTENCE_END))
                else:
                    reason = "ellipsis_segment_too_short"
        for item in group["readings"]:
            if not isinstance(item, str):
                continue
            field, _, raw = item.partition("=")
            field = field.strip()
            value = rigid.parse_reading(field, raw) if field in rigid.FIELDS else None
            claim = {"field": field, "reading": value, "report_id": ident, "evidence_quote": quote}
            if not paths:
                rejected.append({**claim, "reason": reason})
                continue
            valid = next((witness for path in paths if value is not None and
                          (witness := _verify_path(field, value, path, report, sentences))), None)
            if valid is None:
                rejected.append({**claim, "reason": "reading_not_supported_by_quote"})
                continue
            bound_field, bound_value, anchors, window, inherited = valid
            grounded = {**claim, "field": bound_field, "reading": bound_value,
                        "anchor_offsets": [list(span) for span in anchors],
                        "matched_sentence_offsets": list(window)}
            if inherited:
                grounded["observation_date"] = inherited[0]
                grounded["date_source"] = "report_metadata"
            if bound_field != field:
                grounded["proposed_field"] = field
            if grounded not in accepted:
                accepted.append(grounded)
    return accepted, rejected


grounded_facts = rigid.grounded_facts
