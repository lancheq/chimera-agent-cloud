"""Seal inventory and a reference-free natural-chart review view."""
import hashlib
from datetime import datetime
import os
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "output/t1_supplement_20261207/case_accept"
OUT = Path(os.environ.get("CASE_ACCEPT_ROOT", DEFAULT_OUT)).resolve()
if not OUT.is_relative_to(DEFAULT_OUT):
    raise ValueError("Write acceptance artifacts below the registered private task directory")
SETS = {
    "p0_archived": "p0_development_20261206/archived_cases",
    "p0_initial": "p0_development_20261206/cases",
    "p0_development": "p0_development_20261206/development_v2/cases",
    "p0_rebuild": "p0_development_20261206/rebuild/cases",
    "case_build": "continuous_research_20261206/case_build",
    "catalog_cases": "full_integrate_20261206/catalog_consumer_cases",
    "A": "research_continuation_20261206/a_data",
    "B": "research_continuation_20261206/b_data",
    "scope": "thesis_dev_close_20261207/panel",
}
HOLDOUTS = {"A", "B", "scope"}
FORBIDDEN = re.compile(r"\b(?:v2-\d{5}|AUA23-\d+|EAU25-[\d.]+[\w-]*|RULE_APPLIES|RULE_DOES_NOT_APPLY|CONSIDER_BIOPSY|DEFER_AND_MONITOR)\b", re.I)


def read(path):
    return json.loads(path.read_text())


def write(path, item):
    temp = path.with_suffix(path.suffix + ".tmp")
    with open(temp, "w", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        json.dump(item, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    temp.replace(path)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def body(item):
    return {k: item[k] for k in ("text", "observed_at", "available_at")}


def prepare(out):
    if (out / "blind_lock.json").exists():
        raise SystemExit("Blind version already locked")
    by_hash, blind, mapping, inventory = {}, [], {}, {}
    for name, relative in SETS.items():
        folder = ROOT / "output" / relative
        runtime = read(folder / "runtime.json")
        broker = read(folder / "broker.json")
        pins = {f: sha(folder / f) for f in ("runtime.json", "broker.json")}
        fingerprint = tuple(pins.values())
        original = by_hash.get(fingerprint)
        inventory[name] = {"folder": relative, "rows": len(runtime), "pins": pins,
                           "same_runtime_and_broker_as": original,
                           "role": "sealed" if name in HOLDOUTS else "development"}
        if original:
            continue
        by_hash[fingerprint] = name
        for chart in runtime:
            case = chart["case"]
            bid = hashlib.sha256(f"case-accept-v1/{name}/{case}".encode()).hexdigest()[:14]
            staged = broker[case]
            offered = [body(r) for f, r in sorted(staged.items()) if f in chart["allowed_fields"]
                       and datetime.fromisoformat(r["available_at"]) <= datetime.fromisoformat(chart["decision_at"])]
            view = {"blind_id": bid, "task": chart["task"], "encounter": chart["context"],
                    "edition": chart["corpus"], "question": chart["question"], "history": chart["summary"],
                    "initial_reports": [body(r) for r in chart["reports"] if datetime.fromisoformat(r["available_at"]) <= datetime.fromisoformat(chart["decision_at"])],
                    "legal_report_options": offered, "decision_at": chart["decision_at"],
                    "fact_budget": chart["budgets"]["fact"]}
            assert not FORBIDDEN.search(json.dumps(view)), (name, case, "answer/target in blind view")
            blind.append(view)
            mapping[bid] = {"set": name, "case": case}
    blind.sort(key=lambda r: r["blind_id"])
    write(out / "inventory.json", inventory)
    write(out / "blind_cases.json", blind)
    write(out / "custody_crosswalk.json", mapping)
    write(out / "blind_lock.json", {"version": "case-accept-blind-v1", "rows": len(blind),
          "files": {n: sha(out / n) for n in ("inventory.json", "blind_cases.json", "custody_crosswalk.json")},
          "sampling": "Census of every distinct runtime+broker version and all sealed cases. Deduplicate byte-identical copies only. Stratify development after locking judgments.",
          "review_input": "Blind ID, chart prose, question, encounter/edition metadata, ordered roles with dates and fact budget. No reference, target ID, structured truth, generator code/recipe or past predictions."})
    print(len(blind), {k: v["rows"] for k, v in inventory.items()})


if __name__ == "__main__":
    prepare(OUT if len(sys.argv) == 1 else Path(sys.argv[1]))
