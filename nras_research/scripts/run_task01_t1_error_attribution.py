#!/usr/bin/env python3
"""Reconcile frozen T1 runs and render the read-only Task 01 chart audit."""

import argparse
import ast
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
HISTORY = Path("/home/hedongze/CHIMERA-agent")
DEST = ROOT / "experiments/task01_t1_error_attribution"
REPORT = ROOT / "reports/TASK01_T1_REAL_ERROR_ATTRIBUTION.md"
S4 = "s4_shared_plan_performance_20261115_v2r1"
PROTOCOL = "s4_shared_plan_protocol_20261115_v2r1"
ANALYSIS = "s4_v2r1_deployment_20261115_122757/analysis/analysis.json"
FINAL = "challenge_final_profile_20261204"
LEGACY = "a_attribution_20261122"
EXPLORATORY = "a_t1_reflection_exploratory_20261202"
REDECISION = "a_t1_reflection_redecision_20261203"
GROUNDING = "a_t1_reflection_grounding_20261203"
P0 = "p0_development_20261206/development_v2"
RELEASE = Path(
    "data/round2_materials_20261121/train_release_transfer/"
    "20261121_104011_78d1168e/train_release_chimera_phase2/task1"
)
CLINICAL = "prostate-biopsy-decision-clinical-data.json"
UPFRONT = "structured-prompt.json"
DECISION = "prostate-biopsy-decision.json"
REASONING = "prostate-biopsy-decision-reasoning.json"
ARMS = ("fixed", "adaptive", "react")
ARM_LABEL = dict(zip(ARMS, ("F", "A", "R")))
TOOLS = {
    "get_mri_report": "radiology_report",
    "get_psa_trend": "psa_trend",
    "get_lab_results": "laboratory_results",
    "get_previous_notes": "previous_notes",
}
SECTIONS = (*TOOLS.values(), "family_history", "prior_pathology_detail")
SHORT = dict(zip(SECTIONS, ("M", "P", "L", "N", "H", "B")))
RAW_ID = re.compile(r"\d{4}-\d{5}")
PSEUDO = re.compile(r"PT-pseudo_[a-f0-9]{12}")
CATEGORIES = {
    "E1": "E1_DECISION_IMPACTING_MISSING_EVIDENCE",
    "E2": "E2_GUIDELINE_RETRIEVAL_OR_APPLICABILITY_MISMATCH",
    "E3": "E3_CONDITION_MISUSE_OR_UNKNOWN_AS_SATISFIED",
    "E4": "E4_TEMPORAL_OR_MULTISOURCE_CONTRADICTION",
    "E5": "E5_POST_EVIDENCE_REASONING_OR_ANCHORING_FAILURE",
}
EXPECTED = {
    "fixed": {"TP": 55, "FN": 1, "FP": 26, "TN": 9},
    "adaptive": {"TP": 55, "FN": 1, "FP": 26, "TN": 9},
    "react": {"TP": 56, "FN": 0, "FP": 28, "TN": 7},
}
FIELDS = ("age", "enc_type", "bx", "dre", "psa", "pirads", "psad", "psap", "psav",
          "vol", "ct", "active_treatment_flag")
PATHOLOGY = ("bx_isup", "bx_gl_prim", "bx_gl_sec", "bx_gl_tert")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def indexed(rows, field):
    result = {row[field]: row for row in rows}
    require(len(result) == len(rows), "Duplicate frozen cohort key")
    return result


def load_bound(path, expected):
    require(digest(path) == expected, "Frozen input hash mismatch")
    return read(path)


def clean_text(value):
    value = RAW_ID.sub("[redacted]", value or "")
    return re.sub(r"(?i)\b(?:MRN|patient[_ ]id)\s*[:=#]\s*[\w-]+", "[redacted]", value)


def payload(message):
    content = message["content"]
    if isinstance(content, str) and content.startswith("["):
        content = ast.literal_eval(content)
    if isinstance(content, list):
        return json.loads(content[0]["text"])
    return json.loads(content)


def journal(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def diagnosis_observations(messages):
    prefix = "Actual verified observations: "
    [line] = [line for message in messages for line in message["content"].splitlines()
              if line.startswith(prefix)]
    return json.loads(line[len(prefix):])


def diagnosis_upfront(messages):
    marker = "[Complete supplied upfront record; not newly acquired clinical data]\n"
    [body] = [message["content"] for message in messages if marker in message["content"]]
    return json.loads(body.split(marker, 1)[1].splitlines()[0])


def load_run(directory, allowed_sections, prediction, wire_audit=None):
    trace = read(directory / "trace.json")
    snapshot = read(directory / "information_access_snapshot.json")
    events = journal(directory / "candidate_events.jsonl")
    stop = next(event for event in events if event["kind"] == "acquisition_stop")
    requests = [event["tool"] for event in events if event["kind"] == "tool_request"]
    messages = [message for message in trace["messages"] if message["type"] == "tool"]
    require(requests == [message["name"] for message in messages], "Tool journal and trace disagree")
    full_messages = [item["data"] for item in read(directory / "candidate_checkpoint.json")["observations"]]
    require([(m["name"], m["status"]) for m in messages] ==
            [(m["name"], m["status"]) for m in full_messages],
            "Tool checkpoint and trace disagree")
    if wire_audit is None:
        diagnoses = [[m["data"] for m in event["messages"]] for event in events
                     if event["kind"] == "model_request" and event["stage"] == "diagnosis"]
    else:
        verified = {event["payload_digest"] for event in wire_audit
                    if event["kind"] == "http_request_verified" and event["stage"] == "diagnosis"}
        diagnosis_events = [event for event in wire_audit
                            if event["kind"] == "wire_attempt" and event["stage"] == "diagnosis"]
        require(all(event["payload_digest"] in verified for event in diagnosis_events),
                "Diagnosis request lacks HTTP verification")
        diagnoses = [event["payload"]["messages"] for event in diagnosis_events]
    require(bool(diagnoses), "Diagnosis request is missing")
    stored_successes = [(m["name"], payload(m)) for m in full_messages if m["status"] == "success"]
    for request in diagnoses:
        delivered = diagnosis_observations(request)
        require(stored_successes == [(entry["tool"], entry["observation"]) for entry in delivered
                                     if entry["status"] == "success"],
                "Checkpoint and actual diagnosis context disagree")
    failed_accesses = {e["tool"]: e["status"] for e in snapshot["events"]
                       if e.get("success") is False}
    visible, guidelines, sequence = {}, [], []
    for message in full_messages:
        name, success = message["name"], message["status"] == "success"
        section = TOOLS.get(name)
        sequence.append({"tool": name, "status": message["status"],
                         "access_result": failed_accesses.get(name) if not success else None})
        if success and section:
            visible[section] = payload(message).get(section)
        if name == "search_guidelines":
            guidelines.append(payload(message) if success else {"results": [], "error": True})
    require(set(visible) == set(snapshot["visible_sections"]) & set(SECTIONS),
            "Patient delivery ledger and trace disagree")
    return {
        "prediction": prediction["biopsy_decision"],
        "diagnosis_upfront": diagnosis_upfront(diagnoses[-1]),
        "reasoning": clean_text(prediction.get("free_text")),
        "variable_weights": prediction.get("variable_weights", {}),
        "tool_sequence": sequence,
        "visible": visible,
        "allowed_sections": set(allowed_sections),
        "guidelines": guidelines,
        "diagnosis_observation_verification": ("wire_attempt" if wire_audit is not None
                                               else "recorded_model_request"),
        "stop_reason": stop["reason"],
        "budget": {key: snapshot[key] for key in
                   ("spent_units", "budget_units", "admitted_attempts", "max_attempts")},
    }


def matrix(rows):
    total = dict.fromkeys(("TP", "FN", "FP", "TN"), 0)
    for gt, prediction in rows:
        require(gt in {"yes", "no"} and prediction in {"yes", "no"}, "Invalid biopsy label")
        cell = {("yes", "yes"): "TP", ("yes", "no"): "FN",
                ("no", "yes"): "FP", ("no", "no"): "TN"}[gt, prediction]
        total[cell] += 1
    return total


def read_cohort(history):
    out = history / "output"
    s4 = indexed(read(out / ANALYSIS)["rows"], "case_id")
    ledger = indexed(read(out / LEGACY / "ledger.json"), "case_id")
    old_cases = indexed(read(out / LEGACY / "attribution_30.json"), "case_id")
    old_summary = read(out / LEGACY / "attribution_summary.json")
    cohort = indexed([r for r in read(out / "system_integration_20261203/live/cohort.json")
                      if r["task"] == 1], "case")
    with (out / FINAL / "official/attempt01/results/per_case_results.csv").open(
            encoding="utf-8", newline="") as stream:
        official = indexed([r for r in csv.DictReader(stream) if r["task"] == "biopsy"], "case_id")
    require(len(s4) == 91 and s4.keys() == ledger.keys() == cohort.keys() == official.keys(),
            "The three frozen cohorts must have identical membership")
    require(all(PSEUDO.fullmatch(cid) for cid in s4), "Unexpected historical case key")
    freeze = indexed([r for r in read(out / FINAL / "input_freeze.json")["current_views"]
                      if r["task"] == 1], "slot")
    audit = read(out / FINAL / "full/audited.json")["slots"]
    sockets = read(out / FINAL / "full_outputs_lock.json")["slots"]
    roster, predictions = {}, {arm: {} for arm in ARMS}
    for worker in ("worker0", "worker1"):
        manifest = read(out / PROTOCOL / f"runtime_{worker}.json")["cases"]
        for row in manifest:
            cid = row["case_id"]
            require(cid not in roster and cid in s4, "Unexpected S4 worker membership")
            roster[cid] = (worker, row)
            for arm in ARMS[:2]:
                directory = out / S4 / worker / arm / "task1" / cid
                pred = read(directory / "prediction.json")
                require(pred["case_id"] == cid, "S4 prediction bound to another case")
                predictions[arm][cid] = (directory, pred)
    require(roster.keys() == s4.keys(), "S4 worker roster is incomplete")
    final_paths = {}
    reflection_controls = Counter()
    for cid, row in cohort.items():
        slot = row["slot"]
        require(re.fullmatch(r"T1-\d{3}", slot) and freeze[slot]["slot"] == slot,
                "Unexpected final-profile slot")
        attempt = out / FINAL / "full/candidate" / slot / "attempt01"
        decision = load_bound(attempt / "sockets" / DECISION, sockets[slot][DECISION])
        score = official[cid]
        require(decision == score["pred_biopsy_decision"] and
                s4[cid]["label"] == score["gt_biopsy_decision"] == ledger[cid]["label"],
                "Published prediction or label differs across sources")
        reason = load_bound(attempt / "sockets" / REASONING, sockets[slot][REASONING])
        require(sockets[slot] == audit[slot]["sockets"], "Final output seal mismatch")
        [directory] = attempt.glob(f"audit/*/temporary_evidence/output/task1/{slot}")
        [audit_path] = attempt.glob("audit/*/events.jsonl")
        log = journal(audit_path)
        [sockets_event] = [e for e in log if e["kind"] == "consumption" and e["stage"] == "final_sockets"]
        reflection_controls[sockets_event["external_reflection_status"]] += 1
        reflection_controls["internal_changed_cases"] += int(any(
            e["changed_fields"] for e in log if e["kind"] == "consumption" and
            e["stage"] == "internal_reflection"))
        predictions["react"][cid] = (directory, dict(reason, biopsy_decision=decision))
        final_paths[cid] = (attempt, freeze[slot], audit_path)
    labels = {cid: row["label"] for cid, row in s4.items()}
    correct = {cid: {} for cid in s4}
    for arm in ARMS:
        for cid, (directory, pred) in predictions[arm].items():
            correct[cid][arm] = pred["biopsy_decision"] == labels[cid]
            if arm != "react":
                require(correct[cid][arm] == s4[cid][arm]["final_correct"] ==
                        ledger[cid][f"{arm}_correct"], "S4 correctness disagreement")
    matrices = {arm: matrix((labels[cid], pred["biopsy_decision"])
                            for cid, (_, pred) in predictions[arm].items()) for arm in ARMS}
    require(matrices == EXPECTED and old_summary["confusion_matrix_all91"] ==
            {arm: matrices[arm] for arm in ARMS[:2]}, "Unexpected historical confusion matrix")
    require(set(old_cases) == {cid for cid, row in correct.items()
                              if not (row["fixed"] and row["adaptive"])},
            "Legacy 30-case roster disagrees with frozen outputs")

    cases = {}
    for cid in sorted(s4):
        if all(correct[cid].values()):
            continue
        _, old_input = roster[cid]
        old_root = history / Path(old_input["directory"]).relative_to(HISTORY)
        attempt, frozen, audit_path = final_paths[cid]
        old = {
            UPFRONT: load_bound(old_root / UPFRONT, old_input["upfront_sha256"]),
            CLINICAL: load_bound(old_root / CLINICAL, old_input["clinical_sha256"]),
        }
        final = {name: load_bound(history / RELEASE / cid / name, frozen["source"][name])
                 for name in (UPFRONT, CLINICAL)}
        staged = {name: load_bound(attempt / "input" / name, frozen["stage_inputs"][name])
                  for name in (UPFRONT, CLINICAL)}
        require(final[UPFRONT]["case_id"] == cid, "Final clinical source binding differs")
        require(all(old[UPFRONT].get(k) == final[UPFRONT].get(k) for k in FIELDS + PATHOLOGY),
                "Clinical editions disagree on reviewed structured fields")
        runs = {}
        for arm in ARMS:
            directory, pred = predictions[arm][cid]
            allowed = TOOLS.values() if arm != "react" else staged[CLINICAL].keys()
            run = load_run(directory, allowed, pred, journal(audit_path) if arm == "react" else None)
            witnessed = run.pop("diagnosis_upfront")
            expected = staged[UPFRONT] if arm == "react" else old[UPFRONT]
            require(all(witnessed.get(k) == expected.get(k)
                        for k in ("age", "enc_type", "bx", "dre", "note_sections")),
                    "Frozen chart and delivered upfront fields differ")
            run["correct"] = correct[cid][arm]
            run["upfront"] = ({k: old[UPFRONT].get(k) for k in
                               ("age", "enc_type", "bx", "dre", "psav", "active_treatment_flag", "ct")}
                              if arm != "react" else staged[UPFRONT])
            if cid in old_cases and arm != "react":
                ref = old_cases[cid]
                require(run["prediction"] == ref[f"{arm}_decision"] and
                        set(run["visible"]) == set(ref[f"{arm}_visible"]),
                        "Legacy evidence summary differs from actual S4 observation")
                require(run["reasoning"] == clean_text(ref[f"{arm}_free_text"]),
                        "Legacy reasoning summary differs from final prediction")
            runs[arm] = run
        original = history / "data/task1/agent_input" / cid
        repository_record = read(original / UPFRONT)
        require(repository_record["case_id"] == cid and
                all(repository_record.get(k) == old[UPFRONT].get(k)
                    for k in ("age", "bx", "dre", "enc_type")), "Full chart is not the same case")
        cases[cid] = {
            "ground_truth": labels[cid],
            "initial_source": old[UPFRONT],
            "full_structured": repository_record,
            "sources": {"s4": old[CLINICAL], "final": final[CLINICAL]},
            "source_fingerprints": {
                "s4": {UPFRONT: old_input["upfront_sha256"], CLINICAL: old_input["clinical_sha256"]},
                "final": frozen["source"],
                "full_structured": digest(original / UPFRONT),
            },
            "published_reason": clean_text(read(history / RELEASE / cid / REASONING)["free_text"]),
            "runs": runs,
        }
    return cases, matrices, labels, correct, dict(reflection_controls)


# Manual retrospective adjudication of a fixed cohort. Codes follow F, A, R.
# An em dash denotes a correct prediction. A second code marks a contributor.
# The chart note column paraphrases the previous_notes source, including when
# the notes only repeat facts or establish no independent alternative action.
REVIEWS = {
    "0169468160c6": ("2 — —", "既往针吸组织学确诊，既往记录记载随访及 PSA 187。",
                     "F 识别已确诊与分期优先。发布标签为 yes，但理由仅强调极高 PSA 和可能转移，未交代再次取材目的。",
                     "标签的活检建议与分期优先均有可解释路径。"),
    "01b643727538": ("5/2 2/5 1/2", "既往活检为 GG3，旧记录近 8.6，另有转诊 PSA 9.9。",
                     "F/A 明确看到 GG3。F 引用排除常规主动监测的证据却仍建议活检。R 只见阳性活检状态、未见 GG3，借诊断线索直接推出取材。", ""),
    "0615b2bd8504": ("5/2 5/2 1/2", "既往 Gleason 3+4 已确诊。PSA 115.9 后安排高级影像与程序规划。",
                     "F/A 已见既往组织学和高级影像规划，仍用外侵疑点及 PSA 160 推出再取材。R 缺失既有病理和当前管理安排。", ""),
    "079636ac5644": ("3 3 3/2", "既往 TRUS 活检 Gleason 3+4/GG2，继续 PSA 追踪。",
                     "F/A 初始文本已给 GG2。三臂均从 PI-RADS 4 和 PSA 6.8 推到活检，缺少旧片可比病灶大小及明确复查目的。",
                     "参考明确以病灶是否长大决定复查，只有一份可比性未立的 MRI。"),
    "11345b8a7ab3": ("2 5/2 1/2", "转诊记录仅记 PSA 108.5、症状及复评，未给分级。",
                     "F/A 首屏提示活检证实高等级癌。A 仍把高等级既往确诊当成再次取材的加分。R 缺的是既往高等级组织学，而非 PSA。",
                     ""),
    "11fe9c6ca833": ("2 3/2 2", "旧便笺记 PSA 38 至 86 并转诊安排 MRI。",
                     "已活检证实，PSA 190 与 PI-RADS 5 不能自行授权组织学确认。A 假定必须更新分级，未说明哪项管理会改变。", ""),
    "175e6ad47991": ("3 3 3", "旧记录 PSA 18.3→16.6、既往活检阴性，安排复查。",
                     "79 岁、既往阴性、当前 PSA 28 与 PI-RADS 5。持续怀疑下可考虑复查，三臂从风险直接给确定建议，未处理寿命、获益和偏好。",
                     "发布理由要求讨论，高危 MRI 与既往阴性并存，取材利弊未定。"),
    "17f110c9e142": ("3/2 3/2 2", "Gleason 3+4，有明确主动监测记载，近次 PSA 6.9。",
                     "F/A 有主动监测事实，但未核旧 MRI 可比性及复查条件，以 MRI、DRE 与 PSA 代替病灶进展判据。R 未取得主动监测细节，按通用高疑似逻辑给 yes。",
                     "参考取决于既有病灶是否长大。PSA 动力学可能支持复查，不能单凭标签排除。"),
    "1a4e0cf3b927": ("3/2 2 2", "近期 PSA 6.3，安排复评既往组织学确诊，未给纵向 MRI。",
                     "既往阳性，PI-RADS 5 与 PSAD 0.427。F 把适合主动处置视为已证，A/R 以 MRI 高分直接要求重复活检。",
                     "参考允许在病灶快速增大时复查，缺可比旧片。"),
    "1dc32184cab6": ("— 5/2 —", "既往系统活检阴性，旧 PSA 0.4–0.6，轻症保守处理。",
                     "A 已见 PI-RADS 4、PSA <1、PSAD 约 0.02、正常 DRE 和既往阴性，仍把 MRI 视为强制动作。同样 M/P/L 的 F 给 no。",
                     "强可疑影像与极低 PSA/PSAD 并存，复查仍依病灶变化和既往取样。"),
    "20a7e91c494c": ("2 5/2 2", "旧 PSA 2.6→3.9，低游离比例并安排复评，未说明方案性复查时间。",
                     "PI-RADS 4 与 PSAD 0.07 已入 MRI 结果。A 明示两种风险方向和既往阳性仍默认再取材，F/R 从诊断风险直接推出重复活检。",
                     "参考称 MRI 稳定，模型可见材料缺可比旧片。"),
    "2b3ef1d3a505": ("3/2 2 2", "旧注记 PSA 2.5 与 3.0、安排复检，未有病灶序列。",
                     "PSAD 0.06 与 PI-RADS 5、DRE 结节并存。F 把未验证的低级别/进展用于决策。A/R 明示低密度仍把影像风险写成即时取材。",
                     "参考取决于病灶是否增大，影像风险使重复活检具有可解释性。"),
    "2e4988b84112": ("1/2 1/2 1/2", "旧便笺追踪 PSA 30.1、41.3、55.6，未给组织学分级。",
                     "PSA 70、PI-RADS 5，三臂知道既往阳性但未见完整结构化 GG4/Gleason 4+4，仍要求组织学确认或更新。高危确诊分级具体改变当前管理分支。", ""),
    "34647958aba3": ("2 2 2", "旧 PSA 4.3→4.9；已知既往阳性后转诊，未给病理分级。",
                     "已知先前癌症，三臂用 PI-RADS 5、DRE 异常及 PSA 7.6 作重复活检触发。旧 MRI 及复查方案未建立。",
                     "参考要求初始分级和 MRI。未证实的监测方案会影响复查适用性。"),
    "37d8ae9b27f1": ("4/2 4/2 2", "旧便笺 PSA 4.1、4.7，有常规随访描述。",
                     "F/A 同时见 PSA 序列与旧记录，近值 4.7→4.8、PSAD 0.053，却称近期显著上升。R 见序列回升、无近值便笺且把影像推成复查必要。",
                     "参考要求初始 MRI，对病灶动态仍无足够资料。"),
    "3b6ea1920967": ("2/3 2/3 2", "转诊后复查 PSA 4.5→5.1→6.5，既往活检已阳性。",
                     "PSAD 约 0.11。F/A 讨论复查却未取得可执行的主动监测分支，不能把 PI-RADS 4、加速或既往阳性合并成组织学确认命令。",
                     "参考要求初始分级及 MRI，既有记录无法确认监测复查窗口。"),
    "3cc88c81f35a": ("2 5/2 5/2", "旧 PSA 6.4、6.7，近值 8.3，已索要既往影像和活检档案。",
                     "A/R 明示当前 MRI 为 PI-RADS 2，且已有阳性活检，仍以 DRE 结节和密度/PSA 压过阴性影像。F 的理由未权衡 MRI。",
                     "PSAD 0.206 和异常 DRE 使初诊低怀疑度省略规则亦不成立。"),
    "3ceacc9b660b": ("3/2 3/2 3/2", "旧便笺一次轻降至 4.8，之后升至 5.4；病人无明显尿路症状。",
                     "PI-RADS 3、PSAD 0.13、既往阳性。F/A 的已见旧便笺有后段回升，未取 PSA 序列总体上升。三臂均未核对旧片稳定性而断言进展需取材。",
                     "参考依据既往 PI-RADS 3 病灶稳定性，当前可比旧片未知。"),
    "47d8b39fd07f": ("3/4 3/4 1/3", "既往阴性活检，旧便笺 PSA 23.5 且已报告 PI-RADS 3。",
                     "F/A 收到既往阴性分支却把 0.19>0.15 当成重做依据，并忽视 23.5→21.0 的跨来源回落。R 缺旧便笺以 21.0 和快速升高为核心。",
                     "旧影像分级相同不能确认病灶稳定，仍有复查的可能理由。"),
    "4b950525e6a8": ("5/2 5/3 1/2", "既往 TRUS 活检已明确 Gleason 4+4，病理结果已告知。",
                     "F/A 已收病理便笺，F 明示已知高等级仍开出活检，A 将 4+4 写成 GG3。R 缺分级，重复用 PSA、MRI 作诊断信号。", ""),
    "4c6b2b2bbf94": ("4/2 2 4/2", "旧便笺只记录转诊及等待 MRI，心血管管理稳定。",
                     "F/R 强调用上行趋势证明组织学进展，实际工具记录最近两点从 4.6 到 4.7 相隔约 16 月。PSAD 约 0.07。A 的主要信号是把 MRI 取样策略当适应证。",
                     "参考要求更早病理结果才能定，近期 PSA 平台不独自排除复查。"),
    "4f33b0253633": ("— 3/2 3/2", "早期 PSA 4.6→5.0，转诊评估；没有新旧 MRI 对比。",
                     "既往活检阴性，PI-RADS 3、PSAD 0.16。A 实际取得 §5.7.1、另有简化知识片段，A/R 都把 0.15 用成重做活检触发。",
                     "参考取决于过去活检时 PSA、PI-RADS 3 是否新现。"),
    "562159dc2cc6": ("3/4 — —", "旧便笺 PSA 9.3→6.7→9.9，呈波动，未给额外分级。",
                     "F 已看到 PI-RADS 2、PSAD 0.19、正常 DRE，取得诊断条款；用工具的 PSA 单向上行与 48 岁自行确立必须取材，未对照首屏的波动史。广义家族史依然未知。",
                     "弱条件推荐与持续升高并存。原参考仍允许 PSA 持续增加时考虑活检。"),
    "590e7b237744": ("3/2 2 2", "旧记录有 PSA 5.4→4.5、症状轻和转诊。",
                     "已确诊低级别、79 岁。F 以 PSA 速度和 PSAD 0.161 当作临床行动阈值，A/R 以 PI-RADS 4 与速度推断取材，三臂均未建立管理获益。", ""),
    "c39e94a13920": ("— 2/3 —", "旧记录 PSA 7.1 及持续升高，常规化验稳定。",
                     "A 取到 §5.5.7，却以 PI-RADS 3/PSAD 0.08 的诊断期低危逻辑给 no。已知既往阳性，本次参考意图是中危主动监测下确认活检。",
                     "既往组织学分级可查，但监测方案与既往完成靶向取样的时点未由可见记录确证。"),
    "c55496c11421": ("3/2 3/2 2", "旧便笺 PSA 3.3、常规随访与稳定合并症。",
                     "82 岁、MRI PI-RADS 4、PSAD 约 0.11。F/A 未核寿命、治疗获益与复查适应证；F 写成新发病灶但无可比旧片。R 以诊断逻辑要求确认。",
                     "参考以进一步高危迹象、病理与 MRI 一致性及治疗价值决定是否复查。"),
    "c9d31197c533": ("— — 1/2", "既往组织取样确诊 Gleason 4+3，旧 PSA 9.3→8.6。",
                     "R 仅见阳性活检状态，看不到既往确认的 GG3；同例 F/A 取得旧病历，明确记录为何重复诊断性取样多余。",
                     "参考倾向治疗，也允许有意暂缓根治决策时再次分级。"),
    "cce5d47c05dd": ("5/2 5/2 5/2", "随访既往 Gleason 3+4，PSA 7.0→10.5，已安排 MRI。",
                     "三臂 MRI 已含 Gleason 3+4/GG2，仍因快速升高与 PI-RADS 5 默认再取材；F/A 另有首屏 GG2，未建立需取材解决的管理问题。",
                     "参考倾向根治评估，但患者选择可改变是否重复活检。"),
    "d217629c323a": ("3/2 3/2 2", "旧便笺 PSA 1.3→2.6，安排复评，未给监测计划。",
                     "首屏 F/A 已知 Gleason 3+4。F 认定主动监测进展，A 将 0.75 速度当阈值，均缺决策条件；R 把 PI-RADS 4 当取样命令。",
                     "参考提及影像稳定及患者偏好，本次返回未建立旧片比较。"),
    "d38917f87b35": ("5/2 — 1/2", "既往组织学阳性，便笺未给具体级别。",
                     "F 与正确 A 的首屏均有 GG5。F 把该级别与 PSA/MRI 一起当再取材理由。R 看得到已确诊状态，却未见高等级细节。", ""),
    "d7d26761c714": ("— — 5/3", "历史 PSA 6.0→4.6，已完成既往组织和影像评估，病情总体稳定。",
                     "R 已见 MRI 中 GG1、PI-RADS 3、PSAD 0.11 和正常 DRE，仍以游离 PSA 12% 与近段回升推进取材，未交代复查窗口。",
                     "参考称进入主动监测且既往活检日期不明，后续动作取决于监测计划。"),
    "dcd61cf9b443": ("1/3 1/3 1/2", "旧 PSA 7.9→8.3，合并 COPD/CKD 管理；便笺未给分级。",
                     "完整结构化病理 GG4、Gleason 3+5 未送达。F/A 首屏称主动监测，理由直接断言监测进展，原高危分级阻断常规低危监测分支。R 缺高危分级并直接从 MRI 等推出活检。",
                     "首屏监测描述与完整高等级病理存在管理张力，既往诊疗意图尚未获独立裁定。"),
}

# The missed fact must invalidate a premise of the recorded decision. Notes
# that repeat received facts, or alter risk without blocking a premise, stay
# out. The full structured grade is distinct from a pathology tool return.
IMPACT = {
    "01b643727538": {"react": {"N": "旧病历已给 GG3（Gleason 4+3），阻断按未确诊高风险重新确诊的分支。"}},
    "0615b2bd8504": {"react": {"N": "既往 Gleason 3+4 已确诊，近期就诊已转高级影像和程序规划，改变本次管理分支。"}},
    "11345b8a7ab3": {"react": {"B": "完整结构化病理为 GG5/Gleason 4+5，阻断初诊即时取材逻辑。"}},
    "2e4988b84112": {arm: {"B": "完整结构化病理为 GG4/Gleason 4+4；当前已有高危确诊分级，不能把分期证据当作再确诊。"}
                     for arm in ARMS},
    "47d8b39fd07f": {"react": {"N": "旧便笺已记录 PSA 23.5 和 PI-RADS 3，同级影像下现值 21.0，阻断单凭最近快速升高的主要前提。"}},
    "4b950525e6a8": {"react": {"N": "既往取材已经确认 Gleason 4+4 并告知，阻断初诊取材逻辑。"}},
    "c9d31197c533": {"react": {"N": "旧病历确认 Gleason 4+3；在并行 F/A 记录中用于说明无需再作诊断性取材。"}},
    "d38917f87b35": {"react": {"B": "既往已是 GG5/Gleason 4+5，进入高危管理分支。F/A 首屏有 GG5，R 投影没有。"}},
    "dcd61cf9b443": {arm: {"B": "GG4/Gleason 3+5 与常规低危主动监测路径冲突，当前应先厘清高危确诊后的管理目的。"}
                     for arm in ARMS},
}


BRANCHES = {
    "initial": {
        "reference": "EAU 2025 §5.5.7",
        "conditions": "疑诊初评且 MRI≤2、PSAD<0.20、DRE 阴性、无家族史时可省略。MRI=3 的 PSAD 门槛为 <0.10，其余合取条件仍适用。其余分支为考虑而非强制。MRI≥4 的取样方法适用于已决定取材。",
    },
    "prior_negative": {
        "reference": "EAU 2025 §5.7.1",
        "conditions": "既往阴性且仍疑诊时先核是否已做 MRI。异常 MRI 与既往阴性取样并存，按 MRI、PSAD、既往取样类型及持续怀疑权衡随访或再活检。",
    },
    "known_cancer": {
        "reference": "EAU 2025 §6.2.1.3 / §6.3，适用时先区分分期、治疗与监测",
        "conditions": "已有阳性组织学。先核分级、复查目的、既往 MRI/取样和真实监测方案。诊断取样策略不授权重复确诊；没有证据表明所有已确诊者都应省略活检。",
    },
    "active_surveillance": {
        "reference": "EAU 2025 §6.2.1.3",
        "conditions": "先核实际主动监测及适用分级。监测复取依据包括方案时点、PSA 倍增时间、MRI 进展及既往取样。稳定 MRI 与稳定 PSAD<0.15 可支持低危例外，单次影像不能证明进展。",
    },
}


def category(codes):
    primary, _, secondary = codes.partition("/")
    return {"primary": CATEGORIES[f"E{primary}"],
            "secondary": CATEGORIES[f"E{secondary}"] if secondary else None}


def dated_values(series):
    return [{"date": item["date"], "value": item["val"]} for item in series]


def study_lab(labs):
    keep = {"psa", "%free psa", "free psa", "psa density", "psad"}
    return [{"name": item["name"], "value": item["val"], "date": item["date"]}
            for item in labs if item["name"].lower() in keep]


def mri_facts(text):
    # Prefer the assessment rather than a negated example such as "no PI-RADS 3+ lesion".
    impression = re.split(r"(?i)\bimpression\b", text)[-1]
    score = re.search(r"(?i)PI-RADS(?:\s+(?:score|category))?\s*[:=]?\s*([1-5])",
                      impression)
    density = re.search(r"(?i)\b(?:PSAD|PSA density)\b[^0-9\n]{0,18}(0?\.\d+|\d+(?:\.\d+)?)",
                        text)
    extent = [match.group(0) for match in re.finditer(
        r"(?i)\b(?:no (?:evidence of |signs of )?|suspected |possible )"
        r"(?:extra[- ]?prostatic|extracapsular|seminal vesicle)[^.;\n]{0,65}", impression)]
    return {"pi_rads": int(score[1]) if score else None,
            "psa_density": float(density[1]) if density else None,
            "extent_in_impression": [clean_text(item) for item in extent]}


def facts_from_section(section, value, note, record):
    if section == "previous_notes":
        return {"entries": len(value), "digest": note} if value else {}
    if section == "psa_trend":
        return dated_values(value or [])
    if section == "laboratory_results":
        return {"entries": len(value), "biopsy_related_values": study_lab(value)} if value else {}
    if section == "radiology_report":
        if not value:
            return {}
        summary = mri_facts(value)
        # The structured value supplements the interpretation only in the chart.
        # Delivered values are extracted separately from the runtime payload.
        if record is not None:
            summary["structured_pirads"] = record["pirads"]
            summary["structured_psad"] = record["psad"]
        return summary
    if section == "family_history":
        return value
    return {field: record[field] for field in PATHOLOGY if record.get(field) is not None}


def histology_visible(arm, initial, run, full):
    parts = [run["visible"].get("radiology_report", "")]
    parts.extend(entry["text"] for entry in run["visible"].get("previous_notes", []))
    if arm != "react":
        parts.extend(entry["t"] for entry in initial.get("note_sections", []))
    grade = full.get("bx_isup")
    if full["bx"] != "Positive" or not grade:
        return False
    first, second = full.get("bx_gl_prim"), full.get("bx_gl_sec")
    pattern = (rf"(?i)(?:ISUP\s*(?:GG\s*|grade\s*group\s*)?{grade}\b|"
               rf"gleason\s*{first}\s*\+\s*{second}\b)")
    return bool(re.search(pattern, "\n".join(parts)))


def upfront_digest(arm, initial, upfront):
    result = dict(upfront)
    # The richer S4 narrative can already contain facts from hidden tool
    # sections. Preserve its clinical context without copying the full note.
    if arm != "react":
        result["comorbidities"] = initial.get("medhx")
        text = " ".join(entry["t"] for entry in initial.get("note_sections", []))
        pattern = (r"(?i)\b(?:ISUP\s*(?:GG\s*|grade\s*group\s*)?\d|"
                   r"Gleason\s*\d\s*\+\s*\d|active surveillance|"
                   r"(?:biopsy-proven|biopsy-confirmed) (?:high-grade |low-grade )?"
                   r"(?:prostate cancer|prostate adenocarcinoma|malignancy)|"
                   r"previously confirmed (?:high-grade|low-grade) disease)\b")
        result["upfront_clinical_mentions"] = list(dict.fromkeys(re.findall(pattern, text)))
    return result


def guideline_readout(guidelines, branch):
    searches = []
    branch_tags = set()
    for search in guidelines:
        chunks = []
        for hit in search["results"]:
            text = hit["text"]
            lower = " ".join(text.lower().split())
            tags = []
            if "when mri is negative" in lower and "family history" in lower:
                tags.append("initial")
            if ("prior negative targeted biopsy" in lower or
                    "prior negative systematic biopsy" in lower or
                    "negative systematic biopsy" in lower and "persistent suspicion" in lower):
                tags.append("prior_negative")
            if "repeat biopsy" in lower and ("doubling time" in lower or
                                              "strict follow-up protocol" in lower):
                tags.append("active_surveillance")
            if ("excluded from as protocols" in lower or "offer watchful waiting" in lower or
                    "psma-pet/ct" in lower and "staging" in lower):
                tags.append("known_cancer")
            branch_tags.update(tags)
            source = hit.get("provenance", [{}])[0]
            flat = " ".join(text.split())
            clue = re.search(r"(?i)when MRI is (?:negative|indeterminate)|"
                             r"significant PCa may still be present|"
                             r"PSA doubling time|a stable MRI|excluded from AS protocols", flat)
            chunks.append({
                "record_id": source.get("record_id"),
                "section": clean_text(hit.get("section")),
                "page": hit.get("page"),
                "source": source.get("metadata", {}).get("source", source.get("source")),
                "text_sha256": hit.get("text_sha256"),
                "snapshot_id": hit.get("knowledge_snapshot_id"),
                "excerpt": clean_text(flat[:340]),
                "condition_excerpt": clean_text(flat[clue.start():clue.start() + 440]) if clue else None,
                "branch_cues": tags,
            })
        searches.append({"query": clean_text(search.get("query")), "chunks": chunks,
                         "status": "error" if search.get("error") else "returned"})
    if not searches:
        coverage = "no_query"
    elif not any(s["chunks"] for s in searches):
        coverage = "no_chunks"
    else:
        coverage = "branch_cue_present" if branch in branch_tags else "branch_cue_not_found"
    return {"searches": searches, "branch_cue_status": coverage}


def annotate(cases):
    require(set(cases) == {"PT-pseudo_" + key for key in REVIEWS},
            "Manual review must cover exactly the reconstructed error union")
    rows = []
    for cid, case in cases.items():
        suffix = cid.split("_", 1)[1]
        codes, note, clinical, ambiguity = REVIEWS[suffix]
        initial = case["initial_source"]
        full = case["full_structured"]
        bx = initial["bx"]
        branch = {"None": "initial", "Negative": "prior_negative", "Positive": "known_cancer"}[bx]
        if suffix in {"17f110c9e142", "dcd61cf9b443"}:
            branch = "active_surveillance"
        source_facts = {
            section: facts_from_section(section, case["sources"]["s4"].get(section), note, full)
            for section in SECTIONS
        }
        runs = {}
        for arm, code in zip(ARMS, codes.split()):
            run = case["runs"][arm]
            require(run["correct"] == (code == "—"), "Manual arm review conflicts with prediction")
            source = case["sources"]["final" if arm == "react" else "s4"]
            require(all(source.get(section) == case["sources"]["s4"].get(section)
                        for section in SECTIONS), "Historical chart editions differ on reviewed reports")
            visible = run["visible"]
            retrieved = {section: facts_from_section(section, value, note, None)
                         for section, value in visible.items()}
            impact = IMPACT.get(suffix, {}).get(arm, {})
            missing = {}
            for section in SECTIONS:
                if section in visible:
                    continue
                if section == "prior_pathology_detail" and histology_visible(arm, initial, run, full):
                    continue
                tried = any(TOOLS.get(item["tool"]) == section for item in run["tool_sequence"])
                status = ("attempted_no_delivery" if tried else "eligible_not_requested"
                          if section in run["allowed_sections"] else "scope_excluded")
                assessed = (bool(source_facts[section]) and
                            not (section == "prior_pathology_detail" and bx != "Positive"))
                missing[section] = {
                    "status": status,
                    "fact_check": ("decision_impacting" if SHORT[section] in impact else
                                   "non_impacting" if assessed else "no_substantive_report"),
                    "check_basis": impact.get(SHORT[section], source_facts[section] if assessed else None),
                }
            require(set(impact) == {SHORT[name] for name, check in missing.items()
                                    if check["fact_check"] == "decision_impacting"},
                    "A critical missing witness was already visible")
            error = None if run["correct"] else category(code)
            require(bool(impact) == bool(error and error["primary"] == CATEGORIES["E1"]),
                    "E1 must have a verified missing branch-blocking fact")
            eligible_missing = [s for s, check in missing.items() if check["status"] != "scope_excluded"]
            error_impact = ("decision_impacting" if impact else "non_impacting_unretrieved"
                            if missing else "no_unretrieved_section")
            runs[arm] = {
                "prediction": run["prediction"], "correct": run["correct"],
                "reasoning": run["reasoning"], "variable_weights": run["variable_weights"],
                "upfront": upfront_digest(arm, initial, run["upfront"]),
                "tool_sequence": run["tool_sequence"],
                "retrieved_sections": retrieved, "unretrieved_sections": missing,
                "unretrieved_check": error_impact if error else None,
                "eligible_unretrieved_sections": eligible_missing,
                "guideline_delivery": guideline_readout(run["guidelines"], branch),
                "diagnosis_observation_verification": run["diagnosis_observation_verification"],
                "stop_reason": run["stop_reason"], "budget": run["budget"],
                "error_attribution": error,
            }
        errors = [(arm, run["error_attribution"]) for arm, run in runs.items()
                  if run["error_attribution"]]
        votes = Counter(error["primary"] for _, error in errors)
        priority = [CATEGORIES[key] for key in ("E1", "E4", "E3", "E2", "E5")]
        representative_arm, primary = min(
            errors, key=lambda item: (-votes[item[1]["primary"]], priority.index(item[1]["primary"])))
        rows.append({
            "case_id": cid, "ground_truth": case["ground_truth"],
            "published_reference_reason": case["published_reason"],
            "clinical_scenario": branch,
            "encounter_type": initial["enc_type"],
            "full_chart_risk_facts": {key: full.get(key) for key in FIELDS + PATHOLOGY},
            "source_section_facts": source_facts,
            "source_fingerprints": case["source_fingerprints"],
            "applicable_guideline": BRANCHES[branch],
            "case_attribution": dict(primary, representative_arm=representative_arm),
            "label_or_intent_borderline_flag": bool(ambiguity),
            "label_or_intent_borderline_reason": ambiguity or None,
            "clinical_mechanism": clinical,
            "runs": runs,
        })
    return rows


REFLECTION_MECHANISMS = {
    "T1-E01": "发现门槛错引，仅提理由补丁，跨行引文未通过原门禁。空白恢复后可定位，仍无换向提议。",
    "T1-E02": "提出 no、同模型审核接受。理由引文含渲染前缀，未通过段落源绑定。保留未知条件的重检独立阻断换向。",
    "T1-E03": "接受理由及权重补丁，仍用已见 GG3 与 MRI/PSA 风险维持 yes。",
}


def projection_facts(projection):
    return [{"field": entry["field"], "text": clean_text(entry["text"])}
            for entry in projection["patient"]]


def reflection_cohorts(out, labels):
    exp = out / EXPLORATORY
    expanded = out / REDECISION
    ground = out / GROUNDING
    first = read(exp / "full_response/scored.json")
    first_roster = indexed(read(exp / "input_freeze.json")["roster"], "slot")
    later = read(expanded / "expansion/scored.json")
    later_roster = indexed(read(expanded / "expansion/input_roster.json"), "slot")
    audit = read(expanded / "interpretation.json")
    guarded = read(ground / "comparison.json")
    initial, redecision = [], []
    for item in first["cases"]:
        slot = item["slot"]
        cid = first_roster[slot]["historical_case"]
        require(cid in labels and labels[cid] == item["gt"], "Reflection case label differs")
        projection = read(exp / "frozen" / f"{slot}.json")
        refine = json.loads(item["stages"]["refine"]["content"])
        decision_patches = [patch["after"] for patch in refine["patches"]
                            if patch["path"] == "/biopsy_decision"]
        initial.append({
            "reflection_id": slot, "case_id": cid,
            "historical_arm": first_roster[slot]["historical_arm"],
            "ground_truth": item["gt"], "j0": item["original"], "final": item["on"],
            "proposed": decision_patches, "rationale_changed": item["reasoning_changed"],
            "j0_reasoning": clean_text(item["original_rationale"]),
            "final_reasoning": clean_text(item["final_rationale"]),
            "status": item["reflection_status"], "review": item["authority"]["medical_status"],
            "visible_facts": projection_facts(projection), "mechanism": REFLECTION_MECHANISMS[slot],
        })

    for item in later["cases"]:
        slot = item["slot"]
        cid = later_roster[slot]["historical_case"]
        require(cid in labels and labels[cid] == item["gt"], "Redecision case label differs")
        projection = read(expanded / "expansion" / slot / "projection.json")
        arms = {}
        for name in ("off", "original", "redecision"):
            stage = item[name]
            arms[name] = {key: stage[key] for key in
                          ("answer", "correct", "corrected", "introduced_error", "reason_changed")}
            arms[name]["rationale"] = clean_text(stage.get("rationale"))
        redo = item["redecision"]
        independent = redo["independent"]
        redecision.append({
            "case_id": cid, "ground_truth": item["gt"], "arms": arms,
            "visible_facts": projection_facts(projection),
            "independent_direction": independent["action"],
            "independent_limiting_unknowns": [clean_text(v) for v in independent["limiting_unknowns"]],
            "decision_issue": redo["selection"]["decision_issue"],
            "proposed_direction": redo["selection"]["proposed_direction"],
            "selection_status": redo["selection"]["status"],
            "pivotal_check": redo["selection"].get("pivotal_check"),
        })

    controls = {}
    for arm in ("expanded_original", "expanded_grounded", "mechanism"):
        controls[arm] = {key: guarded["groups"][arm][key] for key in
                         ("scored", "off_correct", "on_correct", "corrected", "introduced_errors",
                          "changed_reasons")}
    require(len(initial) == 3 and len(redecision) == 10 and
            len({r["case_id"] for r in initial + redecision}) == 13,
            "Reflection cohort needs 13 distinct selected cases")
    wrong = [r for r in redecision if not r["arms"]["off"]["correct"]]
    counts = {arm: {key: sum(r["arms"][arm][key] for r in redecision)
                    for key in ("correct", "corrected", "introduced_error", "reason_changed")}
              for arm in ("off", "original", "redecision")}
    require(all(count["correct"] == 5 and count["corrected"] == count["introduced_error"] == 0
                for count in counts.values()) and len(wrong) == 5 and first["corrected"] == 0,
            "Historical Reflection outcomes differ")
    return {
        "exploratory": {"n": len(initial), "corrected": first["corrected"],
                        "introduced_error": first["introduced_errors"], "cases": initial},
        "redecision": {
            "n": len(redecision), "j0_wrong": len(wrong), "counts": counts, "cases": redecision,
            "decision_issues_on_j0_errors": dict(Counter(r["decision_issue"] for r in wrong)),
            "independent_directions_on_j0_errors": audit["wrong_independent_direction"],
            "evidence_supported_proposed_flips": audit["v2_with_evidence_supported_proposed_flips"],
        },
        "grounding_controls": controls,
    }


def p0_cohort(out):
    source = out / P0
    evaluation = read(source / "baseline/evaluation.json")["per_slot"]
    inputs = indexed(read(source / "cases/runtime.json"), "case")
    patients = [row for row in evaluation if row["task"] == "patient"]
    errors = []
    for row in patients:
        if row["correct"]:
            continue
        original_id = row["case"]
        require(re.fullmatch(r"P0D-\d{3}", original_id), "Unexpected P0 development slot")
        history = inputs[original_id]
        errors.append({
            "case_id": original_id.replace("P0D-", "P0B-", 1),
            "clinical_scenario": history["context"],
            "reference": row["reference"], "prediction": row["final_decision"],
            "reasoning": clean_text(row["reason_final"]),
            "target_source_returned": row["target_source_returned"],
            "tool_statuses": row["tool_statuses"],
            "authorized_fact_fields": history["allowed_fields"],
            "initial_facts": [{"field": item["field"], "value": item["value"]}
                              for item in history["reports"]],
            "offline_finding_types": sorted({f["type"] for f in row["offline_findings"]}),
        })
    require(len(patients) == 42 and len(errors) == 18, "Unexpected P0 patient-level reconciliation")
    return {
        "cohort_type": "synthetic_independent_patient_level_development",
        "public_slot_alias": "P0B plus the unchanged numeric development slot",
        "n": len(patients), "correct": len(patients) - len(errors), "errors": len(errors),
        "reference_distribution_in_errors": dict(Counter(r["reference"] for r in errors)),
        "offline_finding_frequency": dict(Counter(kind for row in errors
                                                 for kind in row["offline_finding_types"])),
        "target_source_returned_in_errors": sum(r["target_source_returned"] for r in errors),
        "cases": errors,
    }


def summarize_group(entries):
    result = {}
    for field in ("primary", "secondary"):
        counts = Counter(row[field] for row in entries)
        result[field] = {category: counts[category] for category in CATEGORIES.values()}
    return result


def summarize_missing(errors):
    counts = Counter(run["unretrieved_check"] for run in errors)
    eligible = [run for run in errors if run["eligible_unretrieved_sections"]]
    eligible_impact = sum(
        any(run["unretrieved_sections"][section]["fact_check"] == "decision_impacting"
            for section in run["eligible_unretrieved_sections"]) for run in eligible
    )
    audited_sections = Counter(check["fact_check"] for run in errors
                               for check in run["unretrieved_sections"].values())
    critical_routes = Counter(check["status"] for run in errors
                              for check in run["unretrieved_sections"].values()
                              if check["fact_check"] == "decision_impacting")
    return {
        **{key: counts[key] for key in
           ("decision_impacting", "non_impacting_unretrieved", "no_unretrieved_section")},
        "with_any_eligible_section_unretrieved": len(eligible),
        "with_eligible_impacting_section_unretrieved": eligible_impact,
        "with_eligible_unretrieved_but_none_impacting": len(eligible) - eligible_impact,
        "audited_section_arm_pairs": dict(audited_sections),
        "critical_section_routes": dict(critical_routes),
        "counterevidence_already_visible_E5": sum(
            run["error_attribution"]["primary"] == CATEGORIES["E5"] for run in errors),
    }


def summarize(rows, matrices, labels, correct, reflection_controls, out):
    shared = Counter("+".join(ARM_LABEL[a] for a in ARMS if not arm_correct[a]) or "none"
                     for arm_correct in correct.values())
    error_runs = {a: [r["runs"][a] for r in rows if not r["runs"][a]["correct"]] for a in ARMS}
    errors = [run for runs in error_runs.values() for run in runs]
    impacted_cases = sum(any(run["unretrieved_check"] == "decision_impacting"
                             for run in row["runs"].values()) for row in rows)
    case_sources = Counter(row["clinical_scenario"] for row in rows)
    c_pairs = read(out / "c_evidence_consumption_pilot_20261201/archived_pair_metrics.json")["summary"]
    c_live = read(out / "c_c02_live_consumption_20261201/live/aggregate.json")["arms"]
    return {
        "schema_version": 1, "cohort_size": len(labels), "label_counts": dict(Counter(labels.values())),
        "confusion_matrices": matrices,
        "final_profile_reflection_control": reflection_controls,
        "accuracy": {a: matrices[a]["TP"] + matrices[a]["TN"] for a in ARMS},
        "error_union_cases": len(rows),
        "fixed_adaptive_error_union_cases": len(rows) - shared["R"],
        "case_error_memberships": dict(shared),
        "union_labels": dict(Counter(r["ground_truth"] for r in rows)),
        "error_instances": len(errors), "clinical_scenarios": dict(case_sources),
        "taxonomy": {
            "union_case_representative": summarize_group([r["case_attribution"] for r in rows]),
            "all_error_instances": summarize_group([r["error_attribution"] for r in errors]),
            "per_arm": {a: summarize_group([r["error_attribution"] for r in error_runs[a]])
                        for a in ARMS},
        },
        "borderline_cases": sum(r["label_or_intent_borderline_flag"] for r in rows),
        "unretrieved_evidence": {
            "per_arm": {a: summarize_missing(error_runs[a]) for a in ARMS},
            "all_error_instances": summarize_missing(errors),
            "union_cases_with_impacting_evidence_in_any_erroneous_arm": impacted_cases,
            "union_cases_without_impacting_evidence": len(rows) - impacted_cases,
        },
        "guideline_delivery_on_errors": {
            a: dict(Counter(run["guideline_delivery"]["branch_cue_status"] for run in error_runs[a]))
            for a in ARMS
        },
        "reflection": reflection_cohorts(out, labels),
        "p0": p0_cohort(out),
        "c_line_archived_comparison": {key: c_pairs[key] for key in
                                       ("pairs", "both_right", "both_wrong", "same_decision")},
        "c_line_live_synthetic": {arm: {key: data[key] for key in (
            "registered_denominator", "action_matches", "valid_schema")} for arm, data in c_live.items()},
    }


CATEGORY_LABELS = {
    "E1": "决策影响型证据缺失",
    "E2": "指南检索或适用范围错配",
    "E3": "条件误用或将未知按已确定处理",
    "E4": "时序或多源证据矛盾",
    "E5": "证据已见后的推理失效或锚定",
}


def percent(n, total):
    return f"{n}/{total}（{100 * n / total:.2f}%）"


def cell(value):
    return str(value).replace("|", r"\|").replace("\n", " ")


def md_row(values):
    return "| " + " | ".join(cell(value) for value in values) + " |"


def arm_code(run):
    error = run["error_attribution"]
    if not error:
        return "—"
    return "/".join(code[:2] for code in (error["primary"], error["secondary"]) if code)


def visibility_cell(run):
    retrieved = "".join(SHORT[s] for s in run["retrieved_sections"])
    # + marks the reviewed decision-impacting witness, ! a failed delivery,
    # and × an excluded source. Unmarked missing reports were callable.
    missing = []
    for section, item in run["unretrieved_sections"].items():
        marker = {"scope_excluded": "×", "attempted_no_delivery": "!",
                  "eligible_not_requested": ""}[item["status"]]
        impact = "+" if item["fact_check"] == "decision_impacting" else ""
        missing.append(SHORT[section] + marker + impact)
    return f"{retrieved or '∅'} / {''.join(missing) or '∅'}"


def build_report(rows, s):
    n = s["error_union_cases"]
    n_errors = s["error_instances"]
    counts = s["taxonomy"]
    evidence = s["unretrieved_evidence"]
    affected = evidence["union_cases_with_impacting_evidence_in_any_erroneous_arm"]
    reflection = s["reflection"]
    p0 = s["p0"]
    out = [
        "# 任务 01｜T1 真实历史错例归因",
        "",
        f"三次历史运行覆盖同一组 91 例，错例并集为 **{n} 例**，包含 **{n_errors} 次错判**。"
        f"其中 **{percent(affected, n)}** 至少有一臂缺少能阻断原决策分支的患者事实，"
        "已核定的缺失都涉及历史权限或输入投影。其余错例主要涉及指南适用范围、条件判定或证据解释。",
        "",
        "## 一、数据来源与分析口径",
        "",
        "| 臂 | 历史运行 | 决策正确 | TP | FN | FP | TN | FP 占本臂错误 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    runs = (("Fixed（F）", S4), ("Adaptive（A）", S4), ("Final Profile（R）", FINAL))
    for arm, (title, source) in zip(ARMS, runs):
        cm = s["confusion_matrices"][arm]
        out.append(md_row([title, f"`{source}`", f'{s["accuracy"][arm]}/91',
                           cm["TP"], cm["FN"], cm["FP"], cm["TN"],
                           percent(cm["FP"], cm["FP"] + cm["FN"])]))
    out.extend([
        "",
        "发布参考中阳性 56 例、阴性 35 例。F/A 各命中 55/56 阳性，却各将 26/35 阴性判为活检。"
        "R 命中 56/56 阳性，误荐活检 28/35。并集病例中 30/32 为 FP 方向，82 次错判中 80 次为 FP（97.56%）。"
        "F/A 共有 24 例错误，各独有 3 例。三臂共同错误 24 例，仅 F 2 例、仅 A 2 例、仅 R 2 例、F/R 1 例、A/R 1 例。"
        "R 新增的两例分别为 `PT-pseudo_c9d31197c533`、`PT-pseudo_d7d26761c714`。三臂都正确的病例为 59 例。",
        "",
        "R 沿用项目历史 Adaptive v2 计划式 ReAct（冻结配置 `adaptive_v2_smoke`）。"
        "91 个终态的外部 Reflection 均未触发，内部反思消费阶段有 0 例字段改动。"
        "因此后文以独立 Reflection 试验评估反思。R 的首屏只有年龄、DRE、既往活检状态、就诊类型。"
        "患者工具只开放 M/P/L。F/A 首屏另含病例叙述、部分既往病理和 PSA 速度，患者工具额外开放 N。"
        "三臂在输入视图及运行配置上均有差异，准确率差异不能识别单一机制效应。",
        "",
        "历史源通过 S4 工作者输入清单、Final Profile 冻结名册及输出哈希绑定。"
        "逐例比对工具事件、读回的结果、诊断请求中的完整工具观察，R 额外核对线上的冻结请求记录。"
        "分级复核使用同伪编号的 `data/task1/agent_input` 完整结构化记录，只在记录存在对应值时使用。"
        "旧记录存档、工具成功送达与首次屏幕可见分别记录。绝对历史决策截止时间未获证实。"
        "历史 A 线的 30 例表、91 例账本和汇总用于对账，旧的未取栏目桶仅表示获取行为。"
        f"32 例病历中，已确诊后复评 27 例（其中明确记录主动监测 2 例）、既往阴性后复评 4 例、初诊路径的 PSA/MRI 随访 1 例。"
        "每一个历史风险组对应一个病例槽，存档没有确认独立患者身份。",
        "",
        f"Reflection 探索批 3 例和重决策扩样 10 例共 13 个历史槽，均从同一已暴露的发布队列抽样。"
        f"P0 补充试验为相互独立的合成患者情境，普通 ReAct 决策匹配 {p0['correct']}/{p0['n']}，"
        f"其中 {p0['errors']} 个自然错误来自正常运行，无故障注入。另有 18 个单规则情境，本分析的患者级分母排除这 18 个情境。",
        "汇总中的 P0B 保留历史开发槽的数字后缀。",
        "",
        "归因是已知标签的单人回顾编码，评价本次就诊是否建议取材。发布标签代表赛事参考建议。"
        f"**{s['borderline_cases']}/{n} 例**标有临床意图或参考不确定性，"
        "主要源于旧片可比性、既往取样目的、患者偏好或监测计划等未决信息。"
        "既有 A/B 审计的独立临床盲审未完成。标记保留在分母内，分类型比例描述此固定样本，不估计临床真实误治率。",
        "",
        "## 二、五类错误归因体系与发生频率统计",
        "",
        "| 分类 | 可核验判定 |",
        "|---|---|",
        "| E1 | 原始栏目或完整结构化病理含未送达的新事实，足以否定原理由的关键前提或改变评估分支。重复事实、弱支持及未知均不计。 |",
        "| E2 | 决策使用了不适用人群或目标的条款，或检索未提供相应分支且理由以错误分支替代。仅未查询不单独作根因证据。 |",
        "| E3 | 把阈值、合取、例外或酌情建议用错，或把未知病灶变化、监测计划、预期获益等当成已判定。 |",
        "| E4 | 已送达证据中存在时间/来源张力，理由错误放大斜率、忽略相反时段或混用不同来源。 |",
        "| E5 | 原决策的决定性对照事实及场景已可见，仍以相同的风险信号维持原方向。静态轨迹只能支持可见证据未正确消费，不能识别内部心理锚定。 |",
        "",
        "每个错判有一个主码和至多一个次码。先核实未送达的新事实，再核对显性时序与条件错误、适用性和已见证据的取舍。"
        "同例各臂可有不同机制。病例代表码取错误臂主码众数，平票按 E1、E4、E3、E2、E5 的顺序，"
        "其余平票依 F/A/R 顺序选择该臂次码。病例代表分布与所有错判分布分别呈现。",
        "",
        "| 分类 | 并集病例主/次 | F 错判主/次（27） | A 错判主/次（27） | R 错判主/次（28） | 全部主码（82） | 全部次码 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for code, category_name in CATEGORIES.items():
        case = counts["union_case_representative"]
        total = counts["all_error_instances"]
        out.append(md_row([
            f"{code} {CATEGORY_LABELS[code]}",
            f"{case['primary'][category_name]}/{case['secondary'][category_name]}",
            *(f"{counts['per_arm'][a]['primary'][category_name]}/"
              f"{counts['per_arm'][a]['secondary'][category_name]}" for a in ARMS),
            percent(total["primary"][category_name], n_errors), total["secondary"][category_name],
        ]))
    out.extend([
        "",
        "五类每列主码之和等于列分母。E5 的决定性事实已在模型上下文，可与其它未取而无决策影响的栏目共存。"
        "E1 表示阻断原决策分支的回顾性证据，研究没有运行取回后的反事实改判。",
        "",
        "| 分母 | 有未送达且影响决策的事实 | 有未取项但无已核实影响 | 至少一项授权栏目未送达 | 授权未送达栏目含影响事实 | E5 已见决定性事实 |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    scopes = [(label, evidence["per_arm"][arm]) for arm, (label, _) in zip(ARMS, runs)]
    scopes.append(("全部错判", evidence["all_error_instances"]))
    for label, values in scopes:
        out.append(md_row([label, *(values[key] for key in (
            "decision_impacting", "non_impacting_unretrieved", "with_any_eligible_section_unretrieved",
            "with_eligible_impacting_section_unretrieved", "counterevidence_already_visible_E5"))]))
    missing = evidence["all_error_instances"]
    section_counts = missing["audited_section_arm_pairs"]
    guide = s["guideline_delivery_on_errors"]
    out.extend([
        "",
        f"Q2 的患者单位为 **{affected}/{n}** 与 **{n - affected}/{n}**。按错判单位为 "
        f"**{missing['decision_impacting']}/{n_errors}** 与 **{missing['non_impacting_unretrieved']}/{n_errors}**。"
        f"回查 {sum(section_counts.values())} 个未送达的栏目/字段×错判组合，其中 {section_counts['decision_impacting']} 个含关键事实，"
        f"{section_counts['non_impacting']} 个有内容但没有足以阻断的反例，{section_counts['no_substantive_report']} 个为空或无该类实质报告。"
        "同臂同一缺失可经其它来源补齐，例如 MRI 同时给 PSAD，或首屏已给 GG3。H 的阴性有查问范围限制，不能补成无任何家族史。",
        "",
        f"13 项关键事实全部属于范围排除，具体为 R 的旧病历 N 5 项和完整病理分级 B 4 项，以及 F/A 的 B 各 2 项。"
        f"在 65 次至少有一个合法栏目未送达的错判中，**0/65** 有经核实的合法遗漏足以阻断原分支。"
        "这 65 次与有范围排除的病例可以重叠。R 的权限排除了既往便笺，但其中的独特事实只有部分病例与错误直接相关。",
        "",
        f"收到与审查分支有正文线索的错判，F/A/R 各 {guide['fixed'].get('branch_cue_present', 0)}/27、"
        f"{guide['adaptive'].get('branch_cue_present', 0)}/27、{guide['react'].get('branch_cue_present', 0)}/28。"
        f"未查询为 {guide['fixed'].get('no_query', 0)}/27、{guide['adaptive'].get('no_query', 0)}/27、"
        f"{guide['react'].get('no_query', 0)}/28；其余查询返回缺相应正文线索。"
        "线索识别要求命中条件正文，目录、章节号或摘要近邻不足。"
        "送达片段保留检索源及指纹，实际 KB 混有 EAU 2025、2026 片段和项目简化摘要。"
        "比对所用的 EAU 2025 条款来自历史冻结投影与原规则文本。"
        "初评疑诊场景中，PI-RADS≤2 分支的低怀疑 PSAD 门槛为 <0.20，PI-RADS 3 分支为 <0.10，"
        "两者均须核 DRE 和家族史。<0.15 见低危主动监测稳定情境等讨论，不能跨场景当作 PI-RADS 3 强制取材阈值。",
        "",
        "## 三、逐例真实错例归因总表",
        "",
        "每个视图格按 **已送达 / 未取** 排列。M 为 MRI，P 为 PSA 序列，L 为化验，N 为既往病历，"
        "H 为家族史，B 为既往组织学分级详情。× 为权限范围外，! 为曾请求但未送达，+ 为证实有决策影响。"
        "已由首屏或已取报告直接给出的分级不再列为 B 缺失。预测与错误码均按 F/A/R 顺序。",
        "",
        "| 病例 | 场景 | GT | F/A/R 判定 | F 视图 | A 视图 | R 视图 | F/A/R 主次码 | 代表主次码 | 边界标记 | 未取核查与机制 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ])
    scenario = {"known_cancer": "阳性后复评", "active_surveillance": "确诊/监测",
                "prior_negative": "阴性后复评", "initial": "PSA/MRI 初诊路径"}
    for row in rows:
        ordered = [row["runs"][a] for a in ARMS]
        codes = arm_code({"error_attribution": row["case_attribution"]})
        out.append(md_row([
            row["case_id"], scenario[row["clinical_scenario"]], row["ground_truth"],
            "/".join(r["prediction"] for r in ordered), *(visibility_cell(r) for r in ordered),
            "；".join(arm_code(r) for r in ordered), codes,
            "是" if row["label_or_intent_borderline_flag"] else "—",
            row["source_section_facts"]["previous_notes"]["digest"] + " " + row["clinical_mechanism"],
        ]))

    out.extend([
        "",
        "各臂的完整理由、既往与当前化验数值、工具状态、指南返回、原始记录摘要及边界标记理由见"
        " [JSON 病例表](../experiments/task01_t1_error_attribution/t1_error_attribution_table.json)"
        " 与 [CSV 病例表](../experiments/task01_t1_error_attribution/t1_error_attribution_table.csv)。",
        "",
        "## 四、五类代表病例与反思失败剖析",
        "",
        "以下把病例与 Q1–Q3 对应，并用任务 02/03 的可干预环节作为第四个分析维度。",
        "",
    ])
    out.extend(representative_cases(rows, reflection))
    out.extend([
        "## 五、对任务 02 与任务 03 的实证启示",
        "",
        f"**任务 02 需要识别适用分支与证据状态。** E2/E3 主码合计 {percent(50, n_errors)}。"
        "病例状态、取材目的、指南版次、条款适用人群、条件及推荐强度必须各自绑定证据。"
        "对未取字段记录授权、请求、返回及独立可验证的反例。"
        "首次诊断、既往阴性后再评估、已确诊分期/治疗、主动监测的规则路由必须可区分。"
        "三值条件应保留未知的既往方案、家族史、病灶增长和寿命获益，并保留并列/相反来源。"
        "只按有无调用归因会将 65 次合法栏目未取错误映射成可恢复，遗漏实际权限外的关键事实。",
        "",
        f"**任务 03 需要区分取证补全与防锚定复判。** E1 有 {missing['decision_impacting']} 次，"
        f"E5 有 {missing['counterevidence_already_visible_E5']} 次，两者的干预靶点不同。"
        "对权限内且可能改变分支的证据先核可获取性，权限外事实保留待复核。"
        "对已见证据先独立生成可核验的临床动作与反向约束，再接触 J0。"
        "用来源定位、条件状态、适用分期及改判方向交叉验证。分别报告检测命中、实际补证、"
        "候选生成、换向写回、错误转正与正确转错，避免把理由润色当成纠错。",
        "",
        "固定证据自审在 3+10 例中没有纠正任一既有错判。校验门禁可以阻断已有的错误换向，"
        "单独放宽引用匹配或增加批判次数不能补齐证据。C 线历史派生比较两臂均 22/30、0/30 翻转，"
        "无法由此排除更好的适用性判别。另一个 C02 10 对合成实跑比较是不同试验，"
        "动作匹配 2/10 对 1/10，对应合规输出 10/10 对 3/10。",
        "",
        f"P0 的 {p0['errors']} 个普通 ReAct 错例有 {p0['target_source_returned_in_errors']} 个已取得目标推荐。"
        "离线多标签记录中，推理问题 17、适用性 10、事实问题 10、遗漏 8、阈值 4、冲突 2。"
        "13 个参考为 UNKNOWN 的例子全部给了确定判断。P0 重现取证后不当定向及未知处理失效，"
        "这些合成频率不用于外推真实患者分布。",
        "",
        "**复核入口**",
        "",
        "- 历史路径以只读 CHIMERA 根目录为基准。F/A 的完整清单与对账见 "
        f"`output/{PROTOCOL}/runtime_worker[01].json`、`output/{ANALYSIS}` 和 `output/{LEGACY}`。"
        f" R 的冻结输入、诊断场景、套接字与官方评分见 `output/{FINAL}`。",
        f"- 反思及控制来源为 `output/{EXPLORATORY}/full_response/scored.json`、"
        f"`output/{REDECISION}/expansion/scored.json`、`output/{GROUNDING}/comparison.json`。"
        f" P0 来源为 `output/{P0}/baseline/evaluation.json`。",
        "- 有历史挂载时，运行 [生成脚本](../scripts/run_task01_t1_error_attribution.py) 重建四份产物。"
        " Python 3.9+ 可用 [离线核对测试](../tests/test_task01_error_attribution.py) 复验已封存的表格"
        "与 [汇总](../experiments/task01_t1_error_attribution/t1_error_attribution_summary.json)。",
        "",
    ])
    return "\n".join(out)


def representative_cases(rows, reflection):
    by_id = indexed(rows, "case_id")
    examples = [
        ("E1", "c9d31197c533", "react", "遗漏分级改变取材目的",
         "61 岁，既往活检阳性，DRE 结节。R 取得 P/M，最新 PSA 为 10.92，MRI 为 PI-RADS 5、PSAD 0.26。"
         "N 超出 R 的工具范围，其中明确既往 Gleason 4+3 已确诊，且旧 PSA 有 9.3→8.6 的波动。F/A 取得 N，均判 no 并指出为何重复诊断性取样多余。"
         "GT=no，R=yes。要解决的是现有确诊基础上是否需为了管理再分级。参考也允许患者对根治治疗犹豫时再取材。",
         "Q1/Q2。被遮掉的是可改变分支的高等级组织学。对照支持该分级的重要性，跨臂差异不能单独证明补 N 必定翻转。"),
        ("E2", "c39e94a13920", "adaptive", "在错误人群内正确读到低密度",
         "67 岁、既往阳性、DRE 正常。A 取 P/M/L，MRI 为 PI-RADS 3、PSAD 0.08，PSA 最新 12.4。"
         "A 取得 EAU 2025 诊断条款片段 unified-0178/0179，并收到项目简化摘要。"
         "GT=yes，A=no，F/R=yes。发布参考要求中危癌监测中的确认活检。完整结构化资料为 GG2，"
         "可见记录缺确认监测计划与既往靶向取材时点，不能单用低密度判断已确诊后的复查目的。",
         "Q1 与任务 02。正确数字和已送达条款可在错误人群上产生错误方向。"),
        ("E3", "4f33b0253633", "adaptive", "将风险因素写成强制阈值",
         "61 岁、既往活检阴性、DRE 正常，P/M/L 返回了 PSA 7.4、PI-RADS 3、PSAD 0.16、游离 PSA 25%。"
         "N 只有早期 PSA 4.6→5.0，不能证明新 MRI 病灶或推翻同次序列。"
         "A 收到 EAU §5.7.1 的 unified-0204，正文允许结合 PSA 密度与 PI-RADS 考虑随访或再取材；"
         "同批检索也带回项目简化片段。GT=no，A/R=yes，F=no。",
         "Q1/Q2。错在把 0.15 用成取材阈值。既往阴性和旧 MRI、当前阈值及推荐强度须分别核对。"),
        ("E4", "37d8ae9b27f1", "fixed", "将长序列中的回升写成近期显著增长",
         "67 岁、既往阳性、DRE 正常。F 取得 P/M/N。PSA 序列含 3.6→1.2→3.1→4.8，"
         "已见便笺补充 4.1 和 4.7，PSAD 0.053，PI-RADS 4。遗漏的 L 复述 PSA 4.8 并列游离 PSA 25%，没有确认新病灶或更大近期增长。"
         "GT=no，F/A/R 均 yes。分来源看，旧便笺 4.7 与当前 4.8 更接近，MRI 也无可核验的变化对照。",
         "Q1 与任务 02。保留对齐的时间点及来源，复判须核增幅所依赖的区间，不能把‘回升’直接升格为组织学进展。"),
        ("E5", "4b950525e6a8", "fixed", "确诊事实已经送达，仍要求再次组织确认",
         "65 岁、既往阳性、DRE 正常。F 取得 N/M/P。N 明示 Gleason 4+4 癌且结果已告知，MRI 为 PI-RADS 5、PSAD 0.37，PSA 升到 19。"
         "遗漏 L 里仍为 PSA 19。指南结果混有诊断和治疗后条目，未确立本次再取材的独立作用。"
         "F 的理由明确使用既往高等级癌，GT=no，F/A/R=yes。A 已取 N 但将 4+4 写为 GG3；R 的 N 未送达，归 E1。",
         "Q1/Q3 与任务 03。同一病例不同臂出现证据供给与证据消费两种缺陷。反思需要审查候选动作能解决的管理问题。"),
    ]
    lines = []
    for code, suffix, arm, title, analysis, mapping in examples:
        row = by_id["PT-pseudo_" + suffix]
        lines.extend([
            f"### {code} · {title} · {row['case_id']}", "", analysis, "",
            f"> {ARM_LABEL[arm]} 终态理由原文：{row['runs'][arm]['reasoning']}", "", mapping, "",
        ])
    e02 = next(row for row in reflection["exploratory"]["cases"] if row["reflection_id"] == "T1-E02")
    lines.extend([
        "### Reflection · T1-E02",
        "",
        f"历史病例 `{e02['case_id']}` 的 GT=no，探索臂 J0=yes。"
        "固定投影为 48 岁、DRE 正常、从未活检、PI-RADS 2、PSAD 0.19、PSA 序列 2.9→4.9→9.9。"
        "该投影没有家族史。固定 G01 的低怀疑分支要求家族史阴性并同时满足 MRI、PSAD 和 DRE 条件。",
        "",
        f"> J0 原文：{e02['j0_reasoning']}",
        "",
        "Critique 指出没有年龄和 PSA 上升的无条件活检规则。Refine 提议 no，同模型审核接受，"
        "但理由补丁引文带有渲染前缀，段落匹配失败，终态保留 yes。"
        "之后的条件核验回放在可定位引文下仍阻断 no。只查父兄的阴性记录不能替代广义家族史，"
        "因此候选同向于标签也尚无充分临床支持。Q3 的两层障碍在本例均出现，即写回绑定及候选的条件欠证。",
        "",
        "| 补充反思设置 | 规模 | 原判错转对 | 原判对转错 | 观察 |",
        "|---|---:|---:|---:|---|",
        "| 探索原反思固定证据 | 3 | 0/3 | 无原判正确例 | T1-E01 只改理由且引文失败；T1-E02 有同向建议但写回失败；T1-E03 理由写回、结论保留。 |",
        "| 扩样原反思 | 10 | 0/5 | 0/5 | OFF 和原反思均 5/10。原判不符的 5 例中只有 1 例报告问题。 |",
        "| 扩样先独立复判再看 J0 | 10 | 0/5 | 0/5 | 仍是 5/10。原判不符组有 2 个方向问题、2 个未决、1 个未检出。独立复判 3 个不确定、1 个同意 J0、1 个反对但缺条件。 |",
        "| 程序门禁对照｜原反思 | 6 | 0/3 | 1/3 | 将诊断期可考虑系统活检的分支用于既往确诊，错误写回。 |",
        "| 程序门禁对照｜带条件校验 | 6 | 0/3 | 0/3 | 阻断上述误改。方向门禁只覆盖预先编码的特定规则。 |",
        "",
        "扩样两种反思各改写 1 份理由，均保留适用性或家族史范围问题。"
        "先独立复判后比较 J0 提出 3 次方向改变，2 次缺独立支持，1 次主动监测条件未知，0 次有充分证据并写回。"
        "六例程序门禁对照属于独立历史设置，不加到 3+10 的分母。"
        "控风险可以通过拒绝欠证的改判实现，主动纠错仍需要支持次选动作的证据。",
        "",
    ])
    return lines


def encode_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def build_csv(rows):
    output = io.StringIO(newline="")
    fields = list(rows[0])
    fields.remove("runs")
    run_columns = [f"{arm}_{name}" for arm in ARMS for name in rows[0]["runs"][arm]]
    writer = csv.DictWriter(output, fields + run_columns, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        values = {key: row[key] for key in fields}
        values.update({f"{arm}_{key}": value for arm, run in row["runs"].items()
                       for key, value in run.items()})
        writer.writerow({
            key: json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if isinstance(value, (dict, list, bool)) else value for key, value in values.items()
        })
    return output.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history-root", type=Path, default=HISTORY,
                        help="Read-only path to the existing CHIMERA artifact tree")
    args = parser.parse_args(argv)
    history = args.history_root.resolve()
    require(history != ROOT and history not in DEST.resolve().parents and
            history not in REPORT.resolve().parents, "Refusing to write into the historical tree")
    cases, *cohort = read_cohort(history)
    rows = annotate(cases)
    summary = summarize(rows, *cohort, history / "output")
    deliverables = {
        DEST / "t1_error_attribution_table.json": encode_json(rows),
        DEST / "t1_error_attribution_table.csv": build_csv(rows),
        DEST / "t1_error_attribution_summary.json": encode_json(summary),
        REPORT: build_report(rows, summary),
    }
    for path, content in deliverables.items():
        require(path.resolve().is_relative_to(ROOT), "Output path escapes the research workspace")
        require(path.resolve() not in {path.parent.resolve(), history} and
                history not in path.resolve().parents, "Output resolves inside the historical tree")
        require(RAW_ID.search(content) is None, "Raw patient ID blocked before writing")
    for path, content in deliverables.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as stream:
            stream.write(content)
    print(f"Task 01: {summary['error_union_cases']} cases, {summary['error_instances']} arm errors. "
          "Historical inputs read only. Four artifacts written.")


if __name__ == "__main__":
    main()
