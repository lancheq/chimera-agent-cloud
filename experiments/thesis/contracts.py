"""Validate and prepare three disjoint data files for inference, tools and scoring."""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import tempfile

from compat import FIELDS, canonical, read

BASE_FIELDS = dict(FIELDS)

def load_fields(dataset):
    FIELDS.clear()
    FIELDS.update(BASE_FIELDS)
    file=Path(dataset)/"fields.json"
    if file.is_file():
        for name,spec in read(file).items():
            require(isinstance(spec,list) and len(spec)==2 and all(isinstance(s,str) and s for s in spec), "Invalid field contract")
            require(name not in FIELDS or tuple(spec)==tuple(FIELDS[name]), "Cannot reinterpret a standard field")
            FIELDS[name]=tuple(spec)


ARMS = ("react", "reread", "verify", "directed", "oracle_a", "oracle_b")
CASE_KEYS = {"case", "task", "goal", "corpus", "section_query", "candidate_rule",
             "visible", "tool_fields", "fact_budget", "decision_at", "provenance"}


def require(test, message):
    if not test:
        raise ValueError(message)


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
        try:
            file.write(canonical(data) + b"\n")
            file.flush()
            os.fsync(file.fileno())
            os.replace(tmp, path)
            parent_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(parent_fd)
            finally:
                os.close(parent_fd)
        finally:
            tmp.unlink(missing_ok=True)


def cfg_file(path):
    import yaml
    path = Path(path).resolve()
    with path.open() as file:
        cfg = yaml.safe_load(file)
    required = {"dataset", "catalog", "sources", "arms", "model", "budget", "run_root", "lock"}
    require(required <= set(cfg) <= required | {"treatments"},
            "Invalid configuration keys; optional treatments define named comparisons")
    for k in ("dataset", "catalog", "sources", "run_root", "lock"):
        cfg[k] = str((path.parent / cfg[k]).resolve())
    arms = cfg["arms"]
    treatments = cfg.get("treatments", {})
    require(isinstance(treatments, dict) and set(treatments) <= set(arms), "Unknown treatment label")
    require(isinstance(arms, list) and arms and len(set(arms)) == len(arms)
            and set(arms) <= set(ARMS) | set(treatments), "Unknown, missing, or duplicated experiment arms")
    for name, item in treatments.items():
        require(name not in ARMS and name and name[0].isalpha() and
                all(c.isalnum() or c == "_" for c in name), "Invalid custom arm name")
        require(isinstance(item, dict) and set(item) == {"base", "condition_table", "factcheck_feedback"}
                and item["base"] in ("reread", "directed")
                and type(item["condition_table"]) is bool and type(item["factcheck_feedback"]) is bool,
                "Each custom arm needs reread/directed and two boolean settings")
    model = cfg["model"]
    require({"id", "seed", "max_tokens", "retry_max_tokens"} <= set(model) <= {"id", "seed", "max_tokens", "retry_max_tokens", "endpoint", "timeout_seconds"}, "Invalid model settings")
    require(isinstance(model["id"], str) and model["id"] and type(model["seed"]) is int
            and type(model["max_tokens"]) is int and type(model["retry_max_tokens"]) is int
            and 1 <= model["max_tokens"] <= model["retry_max_tokens"], "Invalid model identity or limits")
    budget = cfg["budget"]
    require(set(budget) == {"fact", "source"} and all(type(v) is int and v >= 0 for v in budget.values()),
            "Invalid tool budgets")
    return cfg


def timestamp(value):
    t = datetime.fromisoformat(value)
    require(t.utcoffset() is not None, "Observation and decision timestamps need a timezone")
    return t


def valid_fact(field, obs, role, row):
    require(field in FIELDS, f"Unknown field {field}")
    require(set(obs) <= {"source", "value", "unit", "observed_at", "provenance", "original_measurement"} and
            set(obs) >= {"source", "value"} and obs["source"] == role, "Invalid observation role")
    unit = FIELDS[field][0]
    value = obs["value"]
    require(type(value) is bool if unit == "bool" else
            type(value) in (float, int) and math.isfinite(value), f"Invalid value for {field}")
    require(obs.get("unit", unit) == unit, f"Unexpected unit for {field}: expected {unit}")
    if row["provenance"] != "synthetic_development":
        require("unit" in obs and bool(obs.get("provenance")) and bool(obs.get("observed_at")),
                f"{field} needs unit, observation time and source witness")
    if obs.get("observed_at"):
        require(row["decision_at"] and timestamp(obs["observed_at"]) <= timestamp(row["decision_at"]),
                f"Post-decision or unanchored observation {field}")


def normalize_fact(field, obs):
    unit=FIELDS[field][0]
    alias=obs.get("unit",unit)
    factor={("µg/L","ng/mL"):1,("ng/mL/mL","ng/mL/cc"):1,("months","years"):1/12}.get((alias,unit))
    if alias != unit and factor is not None and type(obs.get("value")) in (float,int):
        return {**obs,"unit":unit,"value":obs["value"]*factor,
                "original_measurement":{"unit":alias,"value":obs["value"]}}
    return obs


def split_data(directory):
    p = Path(directory)
    load_fields(p)
    rows, broker = read(p / "runtime.json"), read(p / "broker.json")
    require(isinstance(rows, list) and rows, "Empty runtime dataset")
    ids = set()
    for row in rows:
        require(CASE_KEYS <= set(row) <= CASE_KEYS|{"context"} and row["task"] == "biopsy_applicability",
                "Case schema includes unknown fields or has the wrong decision task")
        require(isinstance(row["case"], str) and row["case"] and row["case"] not in ids, "Invalid case ID")
        ids.add(row["case"])
        require(set(row["corpus"]) == {"source", "version"}, "Corpus metadata must use source and version only")
        for note in row.get("context",[]):
            require(set(note)=={"text","observed_at","provenance"} and isinstance(note["text"],str)
                    and bool(note["provenance"]),"Invalid context provenance")
            require(row["decision_at"] and timestamp(note["observed_at"])<=timestamp(row["decision_at"]),
                    "Post-decision or unanchored context")
        rule = row["candidate_rule"]
        require({"text","conditions"} <= set(rule) <= {"text","conditions","expression"} and isinstance(rule["text"], str) and
                bool(rule["text"]) and isinstance(rule["conditions"], list), "Invalid retrieved guideline evidence")
        require(type(row["fact_budget"]) is int and row["fact_budget"] >= 0, "Invalid case budget")
        require(isinstance(row["tool_fields"], list) and set(row["tool_fields"]) <= set(FIELDS),
                "Invalid case tool allowlist")
        require(row["provenance"] in {"synthetic_development", "approved_t1_projection"},
                "Expected a known data permission role")
        if row["provenance"] != "synthetic_development":
            timestamp(row["decision_at"])
        require(isinstance(row["goal"], str) and bool(row["goal"]), "Missing clinical question")
        for predicate in rule["conditions"]:
            require(isinstance(predicate, list) and len(predicate) == 3 and predicate[0] in FIELDS and
                    predicate[1] in {"eq", "lt", "le", "gt", "ge"}, "Invalid visible condition")
        tool = broker.get(row["case"], {})
        require(not set(tool) & set(row["visible"]) and set(tool) <= set(row["tool_fields"]),
                "Broker includes a first-screen fact or a field outside its allowlist")
        for field, records in row["visible"].items():
            require(isinstance(records, list) and records, "Unknown values must be omitted, not encoded as null")
            for obs in records:
                normalized=normalize_fact(field,obs)
                valid_fact(field, normalized, "initial_authorized", row)
                obs.update(normalized)
        for field, obs in tool.items():
            normalized=normalize_fact(field,obs)
            valid_fact(field, normalized, "authorized_tool_result", row)
            obs.update(normalized)
    require(ids == set(broker), "Runtime and broker case identities differ")
    return rows, broker


def adapt(source, dest, mode):
    source, dest = Path(source), Path(dest)
    require(not dest.exists(), f"Dataset output exists: {dest}")
    if mode == "synthetic":
        src_rows, broker, refs = (read(source / f"{name}.json") for name in ("rows", "broker", "reference"))
        rows = []
        for item in src_rows:
            require(set(item) == {"case","section_query","corpus","goal","candidate_rule","visible"},
                    "Unexpected field in legacy synthetic runtime")
            rows.append({**item, "task": "biopsy_applicability", "provenance": "synthetic_development",
                         "tool_fields": sorted(FIELDS), "fact_budget": 1, "decision_at": None})
    elif mode == "typed":
        rows,broker=split_data(source)
        refs=read(source/"references.json") if (source/"references.json").is_file() else {}
    else:
        # Input is a prepared grant-scoped export, never a raw chart or a GT directory.
        rows = read(source / "runtime.json")
        broker = read(source / "broker.json")
        refs = read(source / "references.json") if (source / "references.json").exists() else {}
        require(all(row["provenance"] == "approved_t1_projection" for row in rows),
                "Historical or mentor data must be mapped to an approved T1 projection")
    dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        temp = Path(folder) / "dataset"
        atomic(temp / "runtime.json", rows)
        atomic(temp / "broker.json", broker)
        atomic(temp / "references.json", refs)
        if (source/"fields.json").is_file():
            atomic(temp/"fields.json",read(source/"fields.json"))
        split_data(temp)
        require(set(refs) <= {row["case"] for row in rows}, "Reference case outside the dataset")
        os.rename(temp, dest)
    return len(rows)


def attempts(directory):
    return sorted(directory.glob("attempt-[0-9][0-9][0-9][0-9]"))


def latest_result(directory):
    history = attempts(directory)
    if not history:
        return None, None
    latest = history[-1]
    terminal = latest / "result.json"
    return (read(terminal) if terminal.exists() else None), latest


