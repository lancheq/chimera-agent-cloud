"""Public module boundary without private historical imports."""
from itertools import product
from support import canonical, digest, pin, read, quote_key
from source import SourceIndex
from semantics import FIELDS, admitted, atom_key, semantic_once
from policy import Facts, atoms, condition_state, archived_factcheck, UNKNOWN, YES, NO, evaluate
from prompt import INSTRUCTION
from transport import Backend

def equivalents(left,right):
    unique={tuple(atom) for expr in (left,right) for atom in atoms(expr)}
    for values in product((True,False,None),repeat=len(unique)):
        state=dict(zip(unique,values))
        if evaluate(left,state)!=evaluate(right,state):
            return False
    return True
