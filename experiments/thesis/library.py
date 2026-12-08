"""Source-keyed offline catalog and incremental human-reviewed rule import."""
import re
from pathlib import Path
from time import monotonic, process_time

from compat import SourceIndex, admitted, digest, pin, read
from contracts import atomic, require

SIGNS = {"<": "lt", "<=": "le", "≤": "le", ">": "gt", ">=": "ge", "≥": "ge", "=": "eq"}
EXPLICIT = re.compile(r"(<=|>=|≤|≥|<|>|=)\s*([0-9]+(?:[.,][0-9]+)?)")


def verify_entry(entry):
    unit = entry["unit"]
    record = entry["parsed"]["record"]
    parsed = admitted(record, unit)
    require(parsed == entry["parsed"], "Serialized rule disagrees with validated expression")
    for condition in record["conditions"]:
        value = condition["value"]
        if type(value) not in (int, float):
            continue
        marks = [(symbol, float(limit.replace(",", "."))) for symbol, limit in EXPLICIT.findall(condition["quote"])]
        matching = [symbol for symbol, limit in marks if limit == value]
        if matching:
            require(condition["op"] in {SIGNS[s] for s in matching},
                    f"Comparator disagrees with explicit source symbol for {condition['field']}")
    return entry


class Catalog:
    def __init__(self, file, sources=None):
        self.raw = read(Path(file))
        require(sources is None or self.raw.get("source_bundle_sha256") == pin(sources),
                "Catalog belongs to a different source or index")
        self.entries = {}
        for key, entry in self.raw["entries"].items():
            verify_entry(entry)
            b = entry["unit"]["binding"]
            require(key == digest([b, entry["goal"]]), "Catalog identity mismatch")
            index_key = (b["source"], b["version"], b["record_id"], entry["goal"])
            require(index_key not in self.entries, "Duplicate catalog source and action")
            self.entries[index_key] = entry

    def lookup(self, row, index):
        record, reason = index.locate(row, "L2")
        if not record:
            return None, None, reason
        entry = self.entries.get((record["source"], record["version"], record["id"], row["goal"]))
        if entry:
            b = entry["unit"]["binding"]
            require((b["section"], b["parent_id"]) == (record["section_id"], record["parent_id"]),
                    "Index and catalog source context disagree")
        return record, entry, None if entry else "CATALOG_MISS"


def update(base, reviews, out, sources):
    start, cpu = monotonic(), process_time()
    require(not Path(out).exists(), "Catalog update needs a new output file")
    if base:
        data = Catalog(base,sources).raw
    else:
        data = {"source_bundle_sha256":pin(sources), "entries": {}}
    index = SourceIndex(sources)
    notes = []
    for rule in read(Path(reviews)):
        require(set(rule) == {"record", "goal", "reviewer", "note", "structured"} and
                all(rule[k] for k in ("record", "goal", "reviewer", "note")), "Incomplete source review")
        require(rule["record"] in index.row_by_id, "Source record outside the frozen index")
        unit, error = index.unit(rule["record"])
        require(unit is not None, f"Source unit cannot be bound: {error}")
        parsed = admitted(rule["structured"], unit)
        entry = {"goal": rule["goal"], "unit": unit, "parsed": parsed}
        verify_entry(entry)
        key = digest([unit["binding"], rule["goal"]])
        previous = data["entries"].get(key)
        data["entries"][key] = entry
        notes.append({"source_key": key, "previous_sha256": digest(previous) if previous else None,
                      "reviewer": rule["reviewer"], "note": rule["note"]})
    offline = {**data.get("offline_cost",{}), "incremental_wall_seconds":monotonic()-start,
               "incremental_cpu_seconds":process_time()-cpu, "reviewed_records_in_update":len(notes)}
    atomic(Path(out), {**data, "parent_sha256": pin(Path(base)) if base else None,
                       "review_changes": notes, "offline_cost": offline})
    return len(data["entries"])
