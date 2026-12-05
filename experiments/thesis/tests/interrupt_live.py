"""Terminate this run's own process after one commit and a new durable send intent."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep

if len(sys.argv)!=4:
    raise SystemExit("Usage: interrupt_live.py CONFIG RUN_ID RUN_ROOT")
config, name, root = sys.argv[1:]
run_py = Path(__file__).resolve().parents[1]/"run.py"
run_dir = Path(root)/name
receipt = Path(root)/f"{name}-interrupt.json"
assert not run_dir.exists() and not receipt.exists()
with (Path(root)/f"{name}-interrupt.log").open("x") as log:
    proc = subprocess.Popen([sys.executable,"-B",str(run_py),"experiment","--config",config,
                             "--run-id",name],stdout=log,stderr=subprocess.STDOUT)
    while proc.poll() is None:
        complete = list(run_dir.glob("slots/*/attempt-*/result.json"))
        inflight = []
        for p in run_dir.glob("slots/*/attempt-*/requests.jsonl"):
            if (p.parent/"result.json").exists():
                continue
            kinds = [json.loads(line)["kind"] for line in p.read_bytes().splitlines(keepends=True)
                     if line.endswith(b"\n")]
            if kinds.count("send")>kinds.count("response"):
                inflight.append(p)
        if complete and inflight:
            proc.terminate()
            proc.wait()
            witness = {"terminated_returncode": proc.returncode,
                       "sealed_before": {str(p):sha256(p.read_bytes()).hexdigest() for p in complete},
                       "inflight_journals":[str(p) for p in inflight]}
            receipt.write_text(json.dumps(witness,indent=2)+"\n")
            print(witness,flush=True)
            break
        sleep(0.02)
    else:
        raise SystemExit(f"Run exited before interruption; see {log.name}")
