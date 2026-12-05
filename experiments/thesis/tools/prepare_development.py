"""Generate a wholly invented two-case demo. No clinical recommendation is supplied."""
from argparse import ArgumentParser
from pathlib import Path
import json
import subprocess
import sys

ENTRY=Path(__file__).resolve().parents[1]/"run.py"
ARMS=["react","reread","verify","directed","oracle_a","oracle_b"]


def put(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)


def prepare(target,model,endpoint,lock):
    target.mkdir(mode=0o700,parents=True)
    data=target/"dataset"
    data.mkdir(mode=0o700)
    text="For invented records with index A > 5 and indicator B present, set a demonstration marker."
    binding={"record_id":"demo-row","source":"invented","version":"1","section":"demo","page":1,"parent_id":"demo-parent"}
    put(target/"rows.json",[{"id":"demo-row","original_text":text,"section_id":"demo","page":1,"parent_id":"demo-parent",
        "source":"invented","version":"1",
        "unit":{"binding":binding,"spans":{"body1":text},"grades":{"body1":"Demo"}}}])
    caserows=[]; broker={}
    rule=[["index_a","gt",5],["indicator_b","eq",True]]
    for omit in (False,True):
        key=f"fiction-{int(omit)}"
        caserows.append({"case":key,"task":"biopsy_applicability","goal":"INVENTED_MARKER","decision_at":None,
            "corpus":{"source":"invented","version":"1"},"section_query":None,
            "candidate_rule":{"text":text if not omit else text.replace(" and indicator B present",""),
                              "conditions":rule if not omit else rule[:1]},
            "visible":{"index_a":[{"value":7,"source":"initial_authorized"}]},
            "fact_budget":1,"tool_fields":["indicator_b"],"provenance":"synthetic_development"})
        broker[key]={"indicator_b":{"value":True,"source":"authorized_tool_result"}}
    put(data/"runtime.json",caserows);put(data/"broker.json",broker)
    # Public example intentionally has no scoring answer file. Its generated
    # empty reference mapping demonstrates the unscored import/report path.
    put(data/"references.json",{})
    put(data/"fields.json",{"index_a":["score","Invented index A"],"indicator_b":["bool","Invented marker B"]})
    draft={"status":"ok","population":"wholly invented records","action":{"span":"body1","quote":"set a demonstration marker"},
        "grade":"Demo","logic":"a and b","other_actions":[],
        "conditions":[{"id":"a","field":"index_a","op":"gt","value":5,"unit":"score","quote":"index A > 5","span":"body1"},
                      {"id":"b","field":"indicator_b","op":"eq","value":True,"unit":"bool","quote":"indicator B present","span":"body1"}]}
    put(target/"reviews.json",[{"record":"demo-row","goal":"INVENTED_MARKER","reviewer":"invented fixture maintainer",
                                "note":"Public test sentence; no clinical content","structured":draft}])
    put(target/"config.yaml",{"sources":"sources.json","catalog":"catalog.json","dataset":"dataset","arms":ARMS,
        "run_root":"runs","lock":str(lock.resolve()) if lock else "model.lock","budget":{"source":1,"fact":1},
        "model":{"id":model,"endpoint":endpoint,"seed":319,"max_tokens":256,"retry_max_tokens":512}})
    cli=[sys.executable,"-B",str(ENTRY)]
    subprocess.run([*cli,"source-import",str(target/"rows.json"),str(target/"sources.json")],check=True)
    subprocess.run([*cli,"library-update",str(target/"reviews.json"),str(target/"catalog.json"),
                    "--config",str(target/"config.yaml")],check=True)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--model",required=True)
    p.add_argument("--endpoint",default="http://127.0.0.1:8765")
    p.add_argument("--lock",type=Path)
    a=p.parse_args()
    prepare(a.directory,a.model,a.endpoint,a.lock)
