"""Shared six-arm ReAct driver with a durable request journal and bounded tools."""
from copy import deepcopy
import json
import os
from time import monotonic
import uuid

from compat import Facts, INSTRUCTION, UNKNOWN, YES, NO, archived_factcheck, atom_key, atoms
from compat import canonical, condition_state, digest, equivalents

FIELDS = {"status", "tool", "slot", "suspected_omission"}


class BadReply(ValueError):
    pass


class RetryableModelError(RuntimeError):
    pass


def parse_reply(text):
    text = text.strip()
    repairs = []
    lines = text.splitlines()
    if len(lines) >= 3 and lines[0].lower() in ("```json", "```") and lines[-1] == "```":
        text = "\n".join(lines[1:-1])
        repairs.append("json_fence")
    def unique(items):
        values = {}
        for k, v in items:
            if k in values:
                raise BadReply("duplicate JSON field")
            values[k] = v
        return values
    try:
        reply = json.loads(text, object_pairs_hook=unique)
    except (json.JSONDecodeError, ValueError) as exc:
        raise BadReply(str(exc)) from exc
    if not isinstance(reply, dict) or set(reply) != FIELDS:
        raise BadReply("wrong JSON fields")
    if reply["status"] not in (YES, NO, UNKNOWN) or reply["tool"] not in (None, "source", "fact"):
        raise BadReply("unknown status or tool")
    if reply["suspected_omission"] is not None and not isinstance(reply["suspected_omission"], str):
        raise BadReply("invalid omission field")
    if reply["tool"] and reply["status"] != UNKNOWN:
        raise BadReply("tool request with a determinate status")
    if reply["tool"] == "fact":
        if not isinstance(reply["slot"], str) or not reply["slot"].strip():
            raise BadReply("fact request without named field")
    elif reply["slot"] is not None:
        if not isinstance(reply["slot"], str):
            raise BadReply("invalid inert slot")
        # No dispatch reads slot for source or no-tool responses.
        reply["slot"] = None
        repairs.append("ignored_slot")
    return reply, repairs


class Journal:
    def __init__(self, path, repair=True):
        self.path = path
        self.records = []
        if path.exists():
            with path.open("rb+" if repair else "rb") as file:
                for line in file:
                    if not line.endswith(b"\n"):
                        # Only an incomplete final write may be discarded. Prior
                        # durable send intents still count as unmetered.
                        if repair:
                            file.seek(-len(line), os.SEEK_CUR)
                            file.truncate()
                            file.flush()
                            os.fsync(file.fileno())
                        break
                    self.records.append(json.loads(line))

    def add(self, event):
        with self.path.open("ab") as file:
            file.write(canonical(event) + b"\n")
            file.flush()
            os.fsync(file.fileno())
        self.records.append(event)


class ModelSession:
    def __init__(self, backend, config, journal):
        self.backend, self.config, self.journal = backend, config, journal
        self.sequence = 0

    def ask(self, view):
        self.sequence += 1
        for limit in dict.fromkeys((self.config["max_tokens"], self.config["retry_max_tokens"])):
            request = {
                "model": self.backend.model, "messages": [
                    {"role": "system", "content": INSTRUCTION},
                    {"role": "user", "content": canonical(view).decode()},
                ], "temperature": 0, "seed": self.config["seed"], "stream": False,
                "max_tokens": limit, "chat_template_kwargs": {"enable_thinking": False},
                "reasoning_budget_tokens": 0, "response_format": {"type": "json_object"},
            }
            fingerprint = digest([self.sequence, request])
            receipt = next((e for e in reversed(self.journal.records) if
                e["kind"] == "response" and e["fingerprint"] == fingerprint), None)
            if receipt is None:
                request_id = uuid.uuid4().hex
                start = monotonic()
                try:
                    count = self.backend.count(request)
                    self.journal.add({"kind": "preflight", "id": request_id, "seconds": monotonic()-start,
                                      "native_count":count})
                    if not count["fits"]:
                        return None, "CONTEXT_TOO_LONG"
                    self.journal.add({"kind": "send", "id": request_id, "fingerprint": fingerprint,
                                      "native_count": count, "request": request})
                    archived = self.backend.send("/v1/chat/completions", request)
                except Exception as exc:
                    self.journal.add({"kind": "transport_or_preflight", "id": request_id,
                                      "error_type": type(exc).__name__})
                    raise RetryableModelError(f"Model request interrupted: {type(exc).__name__}") from exc
                receipt = {"kind": "response", "id": request_id, "fingerprint": fingerprint,
                           "response": archived, "seconds": monotonic()-start}
                self.journal.add(receipt)
            native = next(e["native_count"]["input_tokens"] for e in self.journal.records
                          if e["kind"] == "send" and e["id"] == receipt["id"])
            archived = receipt["response"]
            if archived.get("usage", {}).get("prompt_tokens") != native:
                return None, "NATIVE_COUNT_MISMATCH"
            try:
                choice = archived["choices"][0]
            except (KeyError, IndexError, TypeError):
                return None, "INVALID_RESPONSE_ENVELOPE"
            if choice.get("finish_reason") == "length":
                continue
            try:
                answer, repairs = parse_reply(choice["message"]["content"])
            except (BadReply, KeyError, TypeError) as exc:
                return None, f"INVALID_RESPONSE: {exc}"
            if repairs:
                self.journal.add({"kind": "format_repair", "fingerprint": fingerprint, "repairs": repairs})
            return answer, None
        return None, "OUTPUT_TRUNCATED"


def decide(row, tools, arm, source, entry, budgets, model, *,
           condition_table=None, factcheck_feedback=False):
    start = monotonic()
    visible = deepcopy(row["visible"])
    initial = row["candidate_rule"]["conditions"]
    current = initial[:]
    permits = set(row["tool_fields"])
    left = {"source": budgets["source"], "fact": min(budgets["fact"], row["fact_budget"])}
    if arm == "oracle_b":
        visible.update({field: [value] for field, value in tools.items()})
        left["fact"], permits = 0, set()
    facts = Facts(permits, tools.get)
    parsed = entry["parsed"] if entry else None
    known = parsed["citations"] if parsed else {}
    observed_conditions = {atom_key(a) for a in initial}
    comparable = bool(parsed) and observed_conditions <= known.keys()
    missing = {k: known[k] for k in known.keys()-observed_conditions} if comparable else {}
    detected = sorted(missing) if arm in ("verify", "directed") else []
    restored = []
    ledger, tool_history = [], []
    source_view = None
    binding = {**row["corpus"], "requested_action": row["goal"]}
    if source:
        binding.update(section=source["section_id"], page=source["page"])

    def receipt(tool, reason=None, value=None, slot=None):
        ledger.append({"tool": tool, "reason": reason, "slot": slot, "returned": value is not None,
                       "bytes": len(canonical(value)) if value is not None else 0})
        return value is not None

    def obtain_source(full):
        nonlocal source_view, current
        if not left["source"] and not arm.startswith("oracle"):
            return receipt("source", "SOURCE_BUDGET_EXHAUSTED")
        if not arm.startswith("oracle"):
            left["source"] -= 1
        if not entry:
            return receipt("source", "NO_VERIFIED_SOURCE")
        u = entry["unit"]
        if full:
            source_view = {"binding": binding, "spans": u["spans"], "grades": u["grades"]}
        else:
            source_view = {"binding": binding, "citations": [missing[k] for k in sorted(missing)],
                           "reference_action": parsed["record"]["action"], "grade": parsed["record"]["grade"]}
        current = list(atoms(parsed["expression"]))
        return receipt("source", value=source_view)

    if arm in ("reread", "oracle_a", "oracle_b"):
        obtain_source(True)
    elif arm == "directed" and detected and obtain_source(False):
        restored = detected[:]
    if arm != "react":
        # These arms get fixed or pre-provided source evidence, or explicitly
        # ablate it. Do not advertise a model tool that policy will refuse.
        left["source"] = 0

    def has_full_rule():
        if not parsed or {atom_key(a) for a in current} != known.keys():
            return False
        if source_view or arm=="directed" and comparable:
            return True
        visible_logic=row["candidate_rule"].get("expression",{"all":initial})
        return equivalents(visible_logic,parsed["expression"])

    show_table = arm == "directed" if condition_table is None else condition_table
    raw, stop, error = None, None, None
    support = UNKNOWN
    decision_only = False
    feedback = None
    # Keep normal source/fact budgets. Permit one verification feedback turn
    # and one verdict-only retry if a resolved rule gets a redundant request.
    for _ in range(2 + left["source"] + left["fact"] + int(factcheck_feedback)):
        full = has_full_rule()
        expr = parsed["expression"] if full else {"all": current}
        app, table = condition_state(expr, visible, binding, permits, left["fact"])
        support = app if full else UNKNOWN
        relevant = {r["fact_key"] for r in table if r["decision_relevant"]}
        allowed = permits - visible.keys() if left["fact"] and not decision_only else set()
        if full:
            allowed &= relevant
        allowed = sorted(allowed)
        view = {"rule_locator": binding, "candidate_excerpt": row["candidate_rule"]["text"],
                "effective_conditions": current, "patient_observations": visible,
                "authenticated_source_return": source_view,
                "tool_attempts_remaining": {"source": 0, "fact": 0} if decision_only else left,
                "available_fact_fields": allowed, "previous_tool_results": tool_history}
        if row.get("context"):
            view["patient_context"]=row["context"]
        if full and (source_view or arm == "directed"):
            view["rule_logic"] = expr
        if show_table:
            view["condition_state"] = table
        if decision_only:
            view["tool_request_feedback"] = "The authenticated evidence already determines applicability. Return a verdict using the present evidence, with no tool calls."
        if feedback and raw is None and not decision_only and not feedback["shown"]:
            view["factcheck_feedback"] = {"reason":feedback["trigger"],"evidence_gaps":feedback["fields"]}
            feedback["shown"] = True
        if arm == "verify":
            # The ablation flags the mismatch but does not supply recovered conditions.
            view["condition_verification"] = ("missing_conditions" if detected else
                      "complete" if comparable else "unverified")
        answer, error = model.ask(view)
        if not answer:
            stop = "MODEL_OUTPUT"
            break
        tool, slot = answer["tool"], answer["slot"]
        if tool is None:
            raw = answer["status"]
            stop = "MODEL_TERMINAL"
            if factcheck_feedback and feedback is None and full and support == UNKNOWN and allowed:
                # Allow a provisional UNKNOWN or vetoed determinate to be
                # reconsidered. No peek at which allowed keys the broker holds.
                feedback = {"trigger": "UNCERTAIN_WITH_RELEVANT_GAP" if raw == UNKNOWN else
                            "DETERMINATE_WITH_UNVERIFIED_PREREQUISITE",
                            "fields": allowed, "before_raw": raw,
                            "before_terminal": archived_factcheck(raw,support), "shown": False,
                            "ledger_offset": len(ledger)}
                raw = None
                continue
            break
        if decision_only:
            receipt(tool, "DECISION_ONLY", slot=slot)
            stop = "DECISION_ONLY_REFUSED"
            break
        if tool == "fact" and full and support in (YES, NO):
            receipt("fact", "UNNECESSARY_FACT_REQUEST", slot=slot)
            stop = "REDUNDANT_FACT"
            decision_only = True
            continue
        if tool == "source":
            if arm == "react" and obtain_source(True):
                tool_history.append({"tool": "source", "status": "returned"})
                continue
            if arm != "react":
                receipt("source", "SOURCE_POLICY")
            stop = "SOURCE_REFUSED"
            break
        if slot not in allowed:
            receipt("fact", "TOOL_UNAVAILABLE_OR_EXHAUSTED", slot=slot)
            stop = "FACT_REFUSED"
            break
        left["fact"] -= 1
        value, reason = facts.call(slot, visible)
        receipt("fact", reason, value=value, slot=slot)
        if not value:
            stop = "FACT_REFUSED"
            break
        visible[slot] = [value]
        tool_history.append({"tool": "fact", "slot": slot, "status": "returned"})
    # Carry the actual evidence through budget or protocol termination.
    full = has_full_rule()
    if full:
        support, _ = condition_state(parsed["expression"], visible, binding, permits, left["fact"])
    else:
        support = UNKNOWN
    terminal = archived_factcheck(raw, support) if raw else (None if error else UNKNOWN)
    if feedback:
        feedback["fact_returns"] = sum(e["tool"] == "fact" and e["returned"]
                                       for e in ledger[feedback.pop("ledger_offset"):])
    return {"raw": raw, "terminal": terminal, "support": support, "source_complete": full,
            "condition_table_enabled": show_table, "feedback": feedback,
            "detected": detected, "restored": restored, "observed": visible,
            "ledger": ledger, "error": error, "stop": stop or "BUDGET", "seconds": monotonic()-start}
