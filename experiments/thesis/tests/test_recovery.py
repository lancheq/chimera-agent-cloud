"""Standalone regressions. No previous runs, model or patient material needed."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compat import UNKNOWN, YES, NO, atom_key, condition_state
from contracts import atomic, latest_result, normalize_fact, valid_fact
from engine import BadReply, Journal, ModelSession, RetryableModelError, decide, parse_reply
from evaluate import metrics_for_result, costs, check
from library import verify_entry
from semantics import admitted
from source import SourceIndex

OK='{"status":"UNKNOWN","tool":null,"slot":null,"suspected_omission":null}'
CFG={"seed":319,"max_tokens":64,"retry_max_tokens":128}
ATOM=["pirads","eq",3]
FACT={"source":"initial_authorized","value":3.0}

class Stub:
    model="invented"
    def __init__(self,outputs):
        self.outputs=iter(outputs);self.sends=0
    def count(self,request):
        return {"fits":True,"input_tokens":9}
    def send(self,path,request):
        self.sends+=1
        text=next(self.outputs)
        if isinstance(text,Exception):
            raise text
        return {"choices":[{"finish_reason":"length" if text=="TRUNCATED" else "stop",
                            "message":{"content":text}}],
                "usage":{"prompt_tokens":9,"completion_tokens":3}}

class Tests(unittest.TestCase):
    def test_json(self):
        self.assertEqual(parse_reply(OK.replace('"slot":null','"slot":"pirads"'))[1],["ignored_slot"])
        for malformed in ("{",OK.replace('"tool":null','"tool":null,"tool":"fact"'),
                          OK.replace('"tool":null','"tool":"fact"')):
            with self.assertRaises(BadReply): parse_reply(malformed)

    def test_counts_replay_truncation(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"journal"
            stub=Stub(["TRUNCATED",OK])
            self.assertIsNotNone(ModelSession(stub,CFG,Journal(p)).ask({})[0])
            self.assertEqual(stub.sends,2)
            replay=Stub([])
            self.assertIsNotNone(ModelSession(replay,CFG,Journal(p)).ask({})[0])
            self.assertEqual(replay.sends,0)
            self.assertEqual(ModelSession(Stub(["TRUNCATED","TRUNCATED"]),CFG,Journal(Path(d)/"other")).ask({})[1],
                             "OUTPUT_TRUNCATED")

    def test_connection_timeout_retained_and_resumed(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"journal"
            for error in (ConnectionError,TimeoutError):
                with self.assertRaises(RetryableModelError):
                    ModelSession(Stub([error()]),CFG,Journal(p)).ask({})
            with p.open("ab") as f:
                f.write(b'{"partial":')
            events=Journal(p)
            self.assertEqual(sum(e["kind"]=="send" for e in events.records),2)
            self.assertIsNotNone(ModelSession(Stub([OK]),CFG,events).ask({})[0])
            self.assertEqual(sum(e["kind"]=="response" for e in events.records),1)

    def test_pending_attempt(self):
        with TemporaryDirectory() as d:
            slot=Path(d)
            atomic(slot/"attempt-0001"/"result.json",{"error":"bad"})
            (slot/"attempt-0002").mkdir()
            self.assertIsNone(latest_result(slot)[0])

    def test_scoring_distinguishes_wrong_evidence_and_abstention(self):
        label={"expression":ATOM,"expected":YES}
        result={"terminal":YES,"raw":YES,"observed":{"pirads":[FACT]},
                "detected":[],"restored":[],"source_complete":True,"catalog_match":True}
        fn=lambda changes={},ref=label, exact=True: metrics_for_result(result|changes,ref,exact,True,{})[0]
        self.assertEqual(fn()["correct"],1)
        self.assertEqual(fn({"observed":{}})["unsupported_determinate"],1)
        self.assertEqual(fn({"terminal":NO})["correct"],0)
        self.assertEqual(fn({"terminal":UNKNOWN})["false_abstention"],1)
        self.assertEqual(fn({"terminal":UNKNOWN,"observed":{}},label|{"expected":UNKNOWN})["correct"],1)
        self.assertEqual(fn({"terminal":None,"error":"INVALID_RESPONSE: malformed"})["format_invalid"],1)
        self.assertEqual(fn({"restored":[atom_key(ATOM)]})["wrong_recovery"],1)
        self.assertEqual(fn({"detected":[atom_key(ATOM)]})["false_alert"],1)
        self.assertEqual(fn({},label,False)["unsupported_determinate"],1)

    def test_units_dates_and_conflict(self):
        val=normalize_fact("psa",{"value":3,"unit":"µg/L"})
        self.assertEqual((val["unit"],val["original_measurement"]["unit"]),("ng/mL","µg/L"))
        row={"provenance":"synthetic_development","decision_at":"2026-01-01T12:00:00+00:00"}
        with self.assertRaisesRegex(ValueError,"Post-decision"):
            valid_fact("pirads",FACT|{"observed_at":"2026-01-01T12:01:00+00:00"},"initial_authorized",row)
        self.assertEqual(condition_state(ATOM,{"pirads":[FACT,FACT|{"value":3}]},{},set(),0)[0],YES)
        self.assertEqual(condition_state(ATOM,{"pirads":[FACT,FACT|{"value":2}]},{},set(),0)[0],UNKNOWN)

    def test_missing_quote_and_wrong_numeric_sign(self):
        u={"spans":{"body1":"With PI-RADS ≥ 3, set the example marker."},"grades":{"body1":"Test"}}
        d={"status":"ok","population":"example","action":{"span":"body1","quote":"set the example marker"},
            "grade":"Test","other_actions":[],"logic":"a",
            "conditions":[{"id":"a","field":"pirads","op":"ge","value":3,"unit":"score",
                            "span":"body1","quote":"PI-RADS\n≥ 3"}]}
        verify_entry({"unit":u,"parsed":admitted(d,u)})
        d["conditions"][0]["op"]="gt"
        with self.assertRaisesRegex(ValueError,"Comparator"):
            verify_entry({"unit":u,"parsed":admitted(d,u)})
        d["conditions"][0]["quote"]="nonexistent original passage"
        with self.assertRaisesRegex(ValueError,"quotation"):
            admitted(d,u)

    def test_source_budget_matches_ablation_and_oracle_permissions(self):
        class Dialog:
            def ask(self,view):
                self.view=view
                return {"status":UNKNOWN,"tool":None,"slot":None},None
        row={"corpus":{},"goal":"fictional","visible":{},"candidate_rule":{"text":"Example","conditions":[]},
             "tool_fields":["pirads"],"fact_budget":1}
        entry={"unit":{"spans":{"body1":"Example"},"grades":{"body1":"Test"}},
               "parsed":{"expression":ATOM,"citations":{atom_key(ATOM):{"quote":"Example"}},
                         "record":{"action":"example","grade":"Test"}}}
        tool={"pirads":FACT|{"source":"authorized_tool_result"}}
        for arm in ("reread","verify","directed","oracle_a","oracle_b"):
            dialog=Dialog()
            decide(row,tool,arm,None,entry,{"source":1,"fact":1},dialog)
            self.assertEqual(dialog.view["tool_attempts_remaining"]["source"],0)
            if arm=="oracle_b":
                self.assertEqual(dialog.view["available_fact_fields"],[])
                self.assertIn("pirads",dialog.view["patient_observations"])

    def test_costs_include_interrupt_and_do_not_double_count_repairs(self):
        with TemporaryDirectory() as d:
            slot=Path(d)
            a=slot/"attempt-0001"
            a.mkdir()
            j=Journal(a/"requests.jsonl")
            for rid in ("unknown","metered"):
                j.add({"kind":"preflight","id":rid,"seconds":0.25})
                j.add({"kind":"send","id":rid})
            j.add({"kind":"response","id":"metered","seconds":1.25,
                   "response":{"usage":{"prompt_tokens":13,"completion_tokens":3},
                               "choices":[{"finish_reason":"length"}]}})
            for _ in range(2):
                j.add({"kind":"format_repair","fingerprint":"same"})
            c=costs(slot)
            self.assertEqual((c["model_requests"],c["unmetered_attempts"],c["truncated_responses"],
                              c["format_repairs"],c["input_tokens"]),(2,1,1,1,13))
            j.add({"kind":"response","id":"orphan","seconds":0,"response":{}})
            with self.assertRaisesRegex(ValueError,"no durable send"):
                costs(slot)

    def test_missing_run_and_ambiguous_index(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            with self.assertRaises(FileNotFoundError):
                check(folder,announce=False)
            record={"source":"invented","version":"1","section_id":"A","parent_id":"a",
                    "original_text":"A shared invented recommendation applies when condition is true."}
            atomic(folder/"sources.json",{"format":"thesis-source-v1",
                                         "records":[record|{"id":"one"},record|{"id":"two"}]})
            index=SourceIndex(folder/"sources.json")
            self.assertEqual(index.locate({"corpus":{"source":"invented","version":"1"},
                 "candidate_rule":{"text":record["original_text"]}}),(None,"SOURCE_AMBIGUOUS"))

    def test_refused_repeat_and_evidence_survives_budget(self):
        class Dialog:
            def __init__(self,slots): self.slots=iter(slots)
            def ask(self,view):
                return {"status":UNKNOWN,"tool":"fact","slot":next(self.slots)},None
        row={"corpus":{},"goal":"fictional","visible":{},"candidate_rule":{"text":"Example","conditions":[]},
             "tool_fields":["pirads"],"fact_budget":1}
        entry={"unit":{"spans":{"body1":"Example"},"grades":{"body1":"Test"}},
               "parsed":{"expression":ATOM,"citations":{atom_key(ATOM):{"quote":"Example"}},
                         "record":{"action":"example","grade":"Test"}}}
        tool={"pirads":FACT|{"source":"authorized_tool_result"}}
        result=decide(row,tool,"directed",None,entry,{"source":1,"fact":1},Dialog(["pirads","pirads"]))
        self.assertIn("pirads",result["observed"])
        self.assertEqual(result["ledger"][-1]["reason"],"TOOL_UNAVAILABLE_OR_EXHAUSTED")
        result=decide(row,{},"directed",None,entry,{"source":1,"fact":1},Dialog(["pirads"]))
        self.assertEqual(result["ledger"][-1]["reason"],"NO_AUTHORIZED_VALUE")

if __name__=="__main__":
    unittest.main()
