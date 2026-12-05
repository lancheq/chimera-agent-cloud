"""Source-cited extraction and verification with the existing local 35B."""
import ast
import json
import math
import re
from time import monotonic

from support import quote_key
from support import beijing, canonical
from policy import atoms, OPS

FIELDS = {
    'pirads': ('score', 'PI-RADS score as observed'),
    'psad': ('ng/mL/cc', 'PSA density'),
    'psa': ('ng/mL', 'PSA concentration'),
    'dre_suspicious': ('bool', 'abnormal or suspicious digital rectal examination'),
    'dre_locally_advanced': ('bool', 'DRE suggests locally advanced disease'),
    'family_history': ('bool', 'family history of prostate cancer'),
    'curative_candidate': ('bool', 'candidate for curative treatment'),
    'mri_available': ('bool', 'MRI is available'),
    'prebiopsy_mri_done': ('bool', 'MRI already performed before the initial biopsy'),
    'prior_targeted_biopsy': ('bool', 'a prior targeted biopsy was performed'),
    'confirmatory_biopsy_planned': ('bool', 'confirmatory biopsy is being undertaken'),
    'repeat_biopsy_planned': ('bool', 'repeat biopsy is being undertaken'),
    'asymptomatic': ('bool', 'no symptoms'),
    'suspected_organ_confined': ('bool', 'suspected organ-confined prostate cancer'),
    'active_surveillance': ('bool', 'currently on active surveillance'),
    'psa_doubling_years': ('years', 'PSA doubling time in years'),
    'low_risk_pca': ('bool', 'low-risk prostate cancer'),
    'precise': ('score', 'PRECISE score on repeat MRI'),
    'mri_repeated_before_repeat_biopsy': ('bool', 'MRI is repeated before the repeat biopsy'),
    'psad_stable': ('bool', 'PSA density is stable'),
    'risk_calculator_indicates_biopsy': ('bool', 'risk calculator indicates biopsy'),
    'years_life_expectancy': ('years', 'life expectancy'),
}
GOALS = (
    'OMIT_BIOPSY_AND_MONITOR_PSA', 'TARGETED_BIOPSY_WITH_PERILESIONAL_SAMPLING',
    'LIMITED_BIOPSY_WITHOUT_MRI', 'MRI_BEFORE_INITIAL_BIOPSY', 'REPEAT_PSA_BEFORE_FURTHER_INVESTIGATION',
    'MRI_BEFORE_CONFIRMATORY_BIOPSY', 'OMIT_REPEAT_BIOPSY',
    'MRI_AND_REPEAT_BIOPSY', 'SYSTEMATIC_BIOPSY_IF_RISK_INDICATED',
    'PER_PROTOCOL_CONFIRMATORY_BIOPSY', 'OMIT_CONFIRMATORY_BIOPSY',
)

EXTRACT = """Convert a single authenticated guideline recommendation unit into a source-faithful
rule for the requested action. Use ONLY the passages in spans. This is rule extraction, not patient
decision or medical advice. No patient and no gold answer is supplied. Return one JSON object:
{"status":"ok","population":"brief context","action":{"span":"body1","quote":"..."},
 "grade":"Weak","conditions":[{"id":"a","field":"...","op":"eq","value":true,
 "unit":"bool","span":"body1","quote":"..."}],"logic":"a and (b or c)",
 "other_actions":[{"span":"body1","quote":"..."}]}
Use status "unresolved" with a reason if an executable rule for the requested action is not explicit.
Use the named field dictionary only. op is eq,lt,le,gt,ge. The phrase and/or is inclusive OR. For a numeric range, output two predicates
with different id values. The logic uses only atomic ids, and/or and parentheses. Retain all
applicability criteria of the requested action. Do not attach the criteria of the otherwise action
to the requested action. Quote each source clause verbatim from a single identified span. Quotes
for numeric predicates must include the actual number and comparator. A PI-RADS score or positive/negative MRI result already entails that an MRI was assessed.
Do not extract an additional mri_available predicate for those phrases. Only extract availability
when the source explicitly mentions availability or unavailability. For a composite suspicion criterion with an explicit
parenthetical definition, use those explicit terms rather than an extra suspicion field. A negative
finding means a boolean false when that is the dictionary meaning. Scope headings can name the
setting; do not invent additional patient predicates from a general chapter label. Use context in a
subgroup or note only when it actually restricts this action. Keep alternate actions and scoped
exceptions in other_actions with verbatim quotes. If the selected action itself is an exception,
encode its prerequisites directly. Do not switch an optional recommendation to a mandatory one.
No markdown and no extra keys. Write compact JSON."""
VERIFY = """Independently inspect the authenticated recommendation unit against the proposed JSON.
Check scope/branch, all necessary conditions, units and threshold direction, negation and exceptions,
decisive other actions, recommendation action and grade. For example 'less than' is strict, and
the action after 'otherwise' is a separate branch.
An explicit 'and/or' is inclusive OR, never a required conjunction. Reject an extra MRI
availability predicate that merely restates a PI-RADS score. Compare only with the cited source and the
complete source passed here. Do not accept missing decisive criteria or invented predicates.
An unambiguous named fact and exact quote can express synonymous concepts. Return compact JSON
{"accepted":true,"reason":"short explanation"} or {"accepted":false,"reason":"specific source mismatch"}.
Keep the explanation under 35 words. No patient decision is involved."""

NUM = re.compile(r'(?<!\w)[0-9]+(?:[.,][0-9]+)?')
NUMBER_WORDS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),
    range(21),
))


def cited_numbers(text):
    digits = {float(n.replace(",", ".")) for n in NUM.findall(text)}
    digits.update(NUMBER_WORDS[w] for w in re.findall(r"[a-z]+", text.casefold()) if w in NUMBER_WORDS)
    return digits


ATOMIC_ID = re.compile(r'[a-z][a-z0-9_]{0,11}')


def event_request(backend, journal, phase, prompt, payload, max_tokens):
    request = {'model': backend.model, 'messages': [
        {'role': 'system', 'content': prompt},
        {'role': 'user', 'content': canonical(payload).decode()},
    ], 'temperature': 0, 'seed': 319, 'stream': False, 'max_tokens': max_tokens,
        'chat_template_kwargs': {'enable_thinking': False}, 'reasoning_budget_tokens': 0,
        'response_format': {'type': 'json_object'}}
    event = {'phase': phase, 'request': request, 'submitted': False}
    start = monotonic()
    try:
        count = backend.count(request)
        event['count'] = count
        if not count['fits']:
            raise ValueError('request does not fit native model context')
        event['submitted'] = True
        event['send_utc8'] = beijing()
        journal(event)
        response = backend.send('/v1/chat/completions', request)
        event['response'] = response
        assert response['usage']['prompt_tokens'] == count['input_tokens']
        choice = response['choices'][0]
        if choice['finish_reason'] == 'length':
            raise ValueError('extraction output truncated')
        return json.loads(choice['message']['content'])
    except Exception as exc:
        event['failure'] = f'{type(exc).__name__}: {exc}'
        return None
    finally:
        event['seconds'] = monotonic() - start
        event['finished'] = True
        journal(event)


def expression(logic, conditions):
    def parse(node):
        if isinstance(node, ast.Name):
            if node.id not in conditions:
                raise ValueError('unknown condition id')
            used.add(node.id)
            return conditions[node.id]
        if isinstance(node, ast.BoolOp):
            key = 'all' if isinstance(node.op, ast.And) else 'any'
            return {key: [parse(child) for child in node.values]}
        raise ValueError('unsupported logic')
    if not isinstance(logic, str) or len(logic) > 400:
        raise ValueError('invalid logic')
    used = set()
    result = parse(ast.parse(logic, mode='eval').body)
    if used != set(conditions):
        raise ValueError('unreferenced condition')
    return result


def source_quote(quote, spans):
    if not isinstance(quote, dict) or not {'span', 'quote'} <= quote.keys():
        raise ValueError('citation missing')
    span, text = quote['span'], quote['quote']
    if not isinstance(span, str) or span not in spans or not isinstance(text, str):
        raise ValueError('unknown source span')
    if len(quote_key(text)) < 4 or quote_key(text) not in quote_key(spans[span]):
        raise ValueError('quotation absent in cited source')


def admitted(record, unit):
    if not isinstance(record, dict) or record.get('status') != 'ok':
        raise ValueError('no executable extraction')
    fields = {'status', 'action', 'population', 'grade', 'conditions', 'logic', 'other_actions'}
    if set(record) != fields or not isinstance(record['population'], str):
        raise ValueError('invalid extraction fields')
    source_quote(record['action'], unit['spans'])
    if record['grade'] != unit['grades'].get(record['action']['span']):
        raise ValueError('incorrect action strength or strength owner')
    other = record['other_actions']
    if not isinstance(other, list):
        raise ValueError('invalid alternate action')
    for pointer in other:
        source_quote(pointer, unit['spans'])
    conditions = record['conditions']
    if not isinstance(conditions, list) or not 1 <= len(conditions) <= 16:
        raise ValueError('no bounded atomic conditions')
    compiled = {}
    for item in conditions:
        if not isinstance(item, dict) or set(item) != {'id','field','op','value','unit','span','quote'}:
            raise ValueError('malformed predicate')
        source_quote(item, unit['spans'])
        key, op, value = item['field'], item['op'], item['value']
        if key not in FIELDS or op not in OPS or not ATOMIC_ID.fullmatch(item['id']) or item['id'] in compiled:
            raise ValueError('invalid value, field, operator or id')
        unit_name = FIELDS[key][0]
        if item['unit'] != unit_name:
            raise ValueError('field unit mismatch')
        if unit_name == 'bool':
            if op != 'eq' or type(value) is not bool:
                raise ValueError('untyped boolean')
        elif type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError('untyped numeric comparator')
        elif value not in cited_numbers(item['quote']):
            raise ValueError('numeric comparison value absent from citation')
        compiled[item['id']] = [key, op, value]
    expr = expression(record['logic'], compiled)
    if len(set(atom_key(a) for a in atoms(expr))) != len(conditions):
        raise ValueError('duplicate executable predicates')
    return {'expression': expr, 'citations': {atom_key(compiled[c['id']]): c for c in conditions},
            'record': record}


def atom_key(atom):
    return json.dumps([atom[0], atom[1], float(atom[2]) if type(atom[2]) in (int, float) else atom[2]],
                      ensure_ascii=False, separators=(',', ':'))


def semantic_once(backend, journal, unit, goal):
    payload = {'spans': unit['spans'], 'strength_by_span': unit['grades'], 'requested_action': goal,
               'fields': FIELDS}
    proposal = event_request(backend, journal, 'extract', EXTRACT, payload, 1152)
    try:
        parsed = admitted(proposal, unit)
    except (ValueError, TypeError, KeyError, SyntaxError) as error:
        return {'status': 'EXTRACTION_REJECTED', 'why': str(error), 'proposal': proposal}
    check = event_request(backend, journal, 'verify', VERIFY, {**payload, 'candidate': proposal}, 384)
    if not isinstance(check, dict) or check.get('accepted') is not True or not isinstance(check.get('reason'), str):
        return {'status': 'SEMANTIC_REJECTED', 'why': check, 'proposal': proposal,
                'structural_parse': parsed}
    return {'status': 'ACCEPTED', 'parsed': parsed, 'verification': check}
