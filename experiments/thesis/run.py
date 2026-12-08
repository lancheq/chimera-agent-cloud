"""Configuration-driven CLI for the biopsy guideline omission experiment."""
import argparse
from datetime import datetime
import fcntl
from pathlib import Path
import sys
import httpx
from time import monotonic

from compat import Backend, SourceIndex, pin, read, semantic_once
from contracts import adapt, atomic, cfg_file, require, split_data, attempts, latest_result, load_fields
from source import import_source
from engine import Journal, ModelSession, RetryableModelError, decide
from library import Catalog, update

HERE = Path(__file__).resolve().parent


def paths(cfg):
    return [Path(cfg["dataset"]) / k for k in ("runtime.json", "broker.json")] + [
        Path(cfg["catalog"]), Path(cfg["sources"]), *([Path(cfg["dataset"])/"fields.json"] if (Path(cfg["dataset"])/"fields.json").is_file() else []), *sorted(p for p in HERE.glob("*.py") if p.name != "evaluate.py")]


def pins(cfg):
    return {str(p): pin(p) for p in paths(cfg)}


def planned(rows, cfg, options):
    selected = [r for r in rows if not options.case or r["case"] == options.case]
    if options.limit:
        selected = selected[:options.limit]
    require(selected, "No selected cases")
    return [{"id": f"{i:04d}-{arm}", "case": row["case"], "arm": arm}
            for i, row in enumerate(selected)
            for arm in cfg["arms"][i%len(cfg["arms"]):]+cfg["arms"][:i%len(cfg["arms"])]]


def init(cfg, options):
    rows, _ = split_data(cfg["dataset"])
    catalog = Catalog(cfg["catalog"],cfg["sources"])
    if options.command == "validate":
        print(f"{len(rows)} cases, {len(catalog.entries)} catalog entries, {len(cfg['arms'])} arms")
        return None
    run_id = options.run_id or datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    require(Path(run_id).name == run_id and run_id not in ("", ".", ".."), "Use a simple run name")
    directory = Path(cfg["run_root"]) / run_id
    directory.mkdir(parents=True, mode=0o700)
    atomic(directory / "run.json", {"config": cfg, "plan": planned(rows, cfg, options),
                                   "pins": pins(cfg), "mode": options.command})
    print(f"Run {directory}", flush=True)
    return directory


def execute(directory, mode="resume", only=None, arm_filter=None):
    manifest = read(directory / "run.json")
    cfg = manifest["config"]
    require(pins(cfg) == manifest["pins"], "Frozen inputs or code changed. Start a new run.")
    with (directory / "writer.lock").open("a") as writer:
        fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows, broker = split_data(cfg["dataset"])
        inputs = {r["case"]: r for r in rows}
        index = SourceIndex(cfg["sources"])
        catalog = Catalog(cfg["catalog"],cfg["sources"])
        work = []
        for slot in manifest["plan"]:
            if (only and slot["case"] != only) or (arm_filter and slot["arm"] != arm_filter):
                continue
            path = directory / "slots" / slot["id"]
            result, _ = latest_result(path)
            failed = bool(result and result["error"])
            if (mode=="retry" and not failed) or (mode=="resume" and result):
                continue
            work.append((slot,path))
        if not work:
            print("No eligible slots")
            return
        with Path(cfg["lock"]).open("a") as shared:
            fcntl.flock(shared, fcntl.LOCK_EX)
            previously_bound = directory / "model.json"
            backend = Backend(cfg["model"])
            require(backend.model == cfg["model"]["id"], "Configured model and endpoint identity differ")
            identity = backend.identity
            if previously_bound.exists():
                require(read(previously_bound)==identity, "Model identity differs from the original run")
            else:
                atomic(previously_bound, identity)
            for slot,path in work:
                prior = attempts(path)
                if prior and not (prior[-1]/"result.json").exists():
                    attempt = prior[-1]
                else:
                    attempt = path / f"attempt-{len(prior)+1:04d}"
                    attempt.mkdir(parents=True, mode=0o700)
                journal = Journal(attempt/"requests.jsonl")
                row = inputs[slot["case"]]
                route_started = monotonic()
                record, entry, reason = catalog.lookup(row,index)
                route_seconds = monotonic()-route_started
                try:
                    options = cfg.get("treatments", {}).get(slot["arm"], {})
                    result = decide(row, broker[row["case"]], options.get("base", slot["arm"]),
                                    record, entry, cfg["budget"], ModelSession(backend,cfg["model"],journal),
                                    condition_table=options.get("condition_table"),
                                    factcheck_feedback=options.get("factcheck_feedback", False))
                except RetryableModelError as exc:
                    atomic(attempt/"transient.json", {"state":"RESUMABLE", "reason":str(exc)})
                    raise SystemExit(f"{slot['id']} interrupted. Use resume {directory}") from exc
                atomic(attempt/"result.json", {**result, **slot,
                    "retrieved_record": record["id"] if record else None,
                    "catalog_match": entry is not None, "lookup_reason": reason,
                    "route_seconds": route_seconds})
                print(f"{slot['id']} {result['terminal'] or result['error']}", flush=True)
            backend.verify()


def draft(record_id, goal, output, cfg):
    load_fields(cfg["dataset"])
    index = SourceIndex(cfg["sources"])
    require(record_id in index.row_by_id, "Source record outside the frozen index")
    unit, error = index.unit(record_id)
    require(unit is not None, f"Source binding failed: {error}")
    path = Path(output)
    require(not path.exists(), "Draft output exists")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    journal = Journal(path.with_suffix(".requests.jsonl"))
    with Path(cfg["lock"]).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = semantic_once(Backend(cfg["model"]), journal.add, unit, goal)
    atomic(path, {"state":"REVIEW_REQUIRED", "record":record_id, "goal":goal, "source":unit,
                  "draft":result})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate","smoke","experiment","debug"):
        item = sub.add_parser(name)
        item.add_argument("--config", required=True)
        item.add_argument("--run-id")
        item.add_argument("--case", required=name=="debug")
        item.add_argument("--limit", type=int, default=2 if name=="smoke" else None)
    for name in ("resume","retry","check","evaluate","report"):
        item = sub.add_parser(name)
        item.add_argument("run", type=Path)
        if name=="retry":
            item.add_argument("--case")
            item.add_argument("--arm")
        if name in ("evaluate","report"):
            item.add_argument("--output", type=Path)
    item = sub.add_parser("adapt")
    item.add_argument("source")
    item.add_argument("output")
    item.add_argument("--format", choices=("synthetic","approved-projection","typed"), required=True)
    item = sub.add_parser("library-update")
    item.add_argument("reviews")
    item.add_argument("output")
    item.add_argument("--base")
    item.add_argument("--config", required=True)
    item = sub.add_parser("library-draft")
    item.add_argument("record")
    item.add_argument("goal")
    item.add_argument("output")
    item.add_argument("--config", required=True)
    item=sub.add_parser("source-import")
    item.add_argument("rows")
    item.add_argument("output",type=Path)
    item.add_argument("--pdf")
    opt = parser.parse_args()
    command = opt.command
    if command in ("validate","smoke","experiment","debug"):
        cfg = cfg_file(opt.config)
        if opt.limit is not None:
            require(opt.limit>0, "--limit must be positive")
        directory = init(cfg,opt)
        if directory:
            execute(directory)
    elif command in ("resume","retry"):
        execute(opt.run, command, getattr(opt,"case",None), getattr(opt,"arm",None))
    elif command in ("check","evaluate","report"):
        from evaluate import check, evaluate, report
        if command=="check":
            check(opt.run)
        elif command=="evaluate":
            evaluate(opt.run,opt.output)
        else:
            report(opt.run,opt.output)
    elif command=="adapt":
        print(f"{adapt(opt.source,opt.output,opt.format)} cases imported")
    elif command=="library-update":
        cfg=cfg_file(opt.config)
        load_fields(cfg["dataset"])
        print(f"{update(opt.base,opt.reviews,opt.output,cfg['sources'])} rules compiled")
    elif command=="source-import":
        require(not opt.output.exists(), "Source output exists")
        atomic(opt.output,import_source(opt.rows,opt.pdf))
    else:
        draft(opt.record,opt.goal,opt.output,cfg_file(opt.config))


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, AttributeError, httpx.HTTPError) as exc:
        sys.exit(f"Error: {exc}")
