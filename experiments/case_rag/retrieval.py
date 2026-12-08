"""Fold-local T1 neighbours ranked only on currently visible observations."""

from dataclasses import dataclass
import hashlib

import numpy as np

from chimera_agent_baseline.knn_features import CaseKnnIndex

# The initial-biopsy comparison includes observations that distinguish the
# overlapping MRI branches. Each value has an explicit unit.
FIELDS = {
    "age": "years",
    "psa": "ng/mL",
    "psad": "ng/mL/cc",
    "pirads": "score",
    "dre_suspicious": "bool",
    "family_history": "bool",
}
MIN_SHARED = 3
SEED = 319


@dataclass(frozen=True)
class Member:
    key: str
    group: str
    context: str
    facts: dict
    decision: str | None = None
    acquired: tuple = ()


def visible_facts(reports):
    values = {}
    for field, unit in FIELDS.items():
        observations = reports.get(field, [])
        if not observations or any(r["unit"] != unit for r in observations):
            continue
        numbers = {r["value"] for r in observations}
        if len(numbers) != 1:
            continue
        value = numbers.pop()
        if (type(value) is bool if unit == "bool" else type(value) in (int, float)) and np.isfinite(value):
            values[field] = value
    return values


def vector(facts, fields):
    return np.array([facts.get(field, np.nan) for field in fields], dtype=float)


class FoldIndex:
    def __init__(self, training, heldout_groups, fields=tuple(FIELDS)):
        members = sorted(training, key=lambda member: member.key)
        if not members or len({m.key for m in members}) != len(members):
            raise ValueError("Training index is empty or has duplicate case keys")
        if any(m.group in heldout_groups for m in members):
            raise ValueError("A held-out patient would enter the index")
        self.heldout = frozenset(heldout_groups)
        self.members = members
        self.fields = tuple(fields)
        raw = np.stack([vector(m.facts, self.fields) for m in members])
        self.known = np.isfinite(raw)
        # Match the established CaseKnnIndex convention: means/stds belong to
        # the index; missing values are the zero vector after standardization.
        _, self.standardized, self.unit, self.mean, self.std = CaseKnnIndex.standardize(raw)

    def candidates(self, query, minimum=MIN_SHARED):
        if query.group not in self.heldout or any(
            m.key == query.key or m.group == query.group for m in self.members
        ):
            raise ValueError("Query identity is not isolated from training")
        if minimum < 2:
            raise ValueError("Cosine on fewer than two observations is undefined for this comparison")
        raw = vector(query.facts, self.fields)
        q = (raw - self.mean) / self.std
        q_filled = np.where(np.isfinite(q), q, 0.0)
        magnitude = np.linalg.norm(q_filled)
        if magnitude <= 1e-12:
            return []
        proposal = self.unit @ (q_filled / magnitude)
        rows = []
        for i, member in enumerate(self.members):
            shared = self.known[i] & np.isfinite(q)
            if member.context != query.context or int(shared.sum()) < minimum:
                continue
            left = self.standardized[i, shared]
            right = q[shared]
            denominator = np.linalg.norm(left) * np.linalg.norm(right)
            if denominator <= 1e-12:
                continue
            common = tuple(field for field, exists in zip(self.fields, shared, strict=True) if exists)
            differences = tuple(field for field in common if query.facts[field] != member.facts[field])
            rows.append({"member": member, "mean_filled": float(proposal[i]),
                         "common_known": float(np.clip(left @ right / denominator, -1, 1)),
                         "shared": common, "differences": differences})
        return rows


def select(rows, key, *, most_similar):
    if not rows:
        return None
    if most_similar == "random":
        return min(rows, key=lambda row: hashlib.sha256(
            f"{SEED}:{key}:{row['member'].key}".encode()).digest())
    if most_similar not in ("mean_filled", "common_known"):
        raise ValueError("Unrecognized similarity policy")
    return min(rows, key=lambda row: (-row[most_similar], -len(row["shared"]), row["member"].key))
