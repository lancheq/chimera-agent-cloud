"""Three-valued source-bound decisions and scoped fact access."""
from copy import deepcopy
import operator
from support import digest

UNKNOWN = 'UNKNOWN'
YES = 'RULE_APPLIES'
NO = 'RULE_DOES_NOT_APPLY'
OPS = {'eq': operator.eq, 'lt': operator.lt, 'gt': operator.gt, 'le': operator.le, 'ge': operator.ge}
SOURCE = {'initial_authorized', 'authorized_tool_result'}


def atoms(expression):
    if isinstance(expression, list):
        yield expression
    else:
        for part in next(iter(expression.values())):
            yield from atoms(part)


def evaluate(expression, state):
    if isinstance(expression, list):
        return state[tuple(expression)]
    logic, values = next(iter(expression.items()))
    if not values:
        return None
    children = [evaluate(item, state) for item in values]
    if logic == 'any':
        return True if True in children else None if None in children else False
    # Preserve the archived requirement to observe every prerequisite for a
    # negative conjunction. A witnessed true alternative closes its own branch.
    return None if None in children else all(children)


def observation(atom, observations):
    slot, op, threshold = atom
    values = observations.get(slot, [])
    if not values:
        return None, 'NOT_OBSERVED'
    if any(v.get('source') not in SOURCE for v in values):
        return None, 'UNVERIFIED_OBSERVATION'
    unique = {(float if type(v['value']) in (int, float) else type(v['value']), v['value'])
              for v in values}
    if len(unique) != 1:
        return None, 'CONFLICT'
    value_type, value = unique.pop()
    if op == 'eq':
        valid = value_type is (float if type(threshold) in (int, float) else type(threshold))
    else:
        valid = value_type in (int, float) and type(threshold) in (int, float)
    if not valid:
        return None, 'TYPE_MISMATCH'
    return bool(OPS[op](value, threshold)), 'OBSERVED'


def condition_state(expression, observations, binding, permitted, fact_left):
    predicates = list(dict.fromkeys(tuple(atom) for atom in atoms(expression)))
    reads = {atom: observation(atom, observations) for atom in predicates}
    states = {atom: result for atom, (result, reason) in reads.items()}
    resolved = evaluate(expression, states)
    rows = []
    for atom, (result, reason) in reads.items():
        slot = atom[0]
        relevant = (resolved is None and result is None and
                    (evaluate(expression, {**states, atom: True}) is not None or
                     evaluate(expression, {**states, atom: False}) is not None))
        rows.append({'source': binding, 'condition_id': digest([binding, atom]),
                     'predicate': list(atom), 'fact_key': slot, 'logic': expression,
                     'truth': 'UNKNOWN' if result is None else 'TRUE' if result else 'FALSE',
                     'observations': observations.get(slot, []), 'observation_state': reason,
                     'decision_relevant': relevant, 'tool': 'fact' if slot in permitted else None,
                     'authorized_tool_scope': slot in permitted, 'attempts_remaining': fact_left})
    verdict = UNKNOWN if resolved is None else YES if resolved else NO
    return verdict, rows


class Facts:
    """Broker owns synthetic values. The loop sees a dictionary of legal request keys."""
    def __init__(self, permitted, fetch):
        self.permitted = frozenset(permitted)
        self._fetch = fetch

    def call(self, slot, visible):
        if slot not in self.permitted:
            return None, 'OUTSIDE_TOOL_SCOPE'
        if slot in visible:
            return None, 'ALREADY_OBSERVED_OR_CONFLICTING'
        result = self._fetch(slot)
        if result is None:
            return None, 'NO_AUTHORIZED_VALUE'
        if result.get('source') != 'authorized_tool_result':
            return None, 'UNVERIFIED_RETURN'
        return deepcopy(result), None



def archived_factcheck(raw, support):
    # Same post-decision veto used for phase-1 lock-after comparisons.
    return UNKNOWN if raw in (YES, NO) and raw != support else raw

