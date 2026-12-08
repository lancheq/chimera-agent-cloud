"""Evaluate restricted clinical evidence and training-fold retrieval on the fixed CV split."""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import fmean, pstdev
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from nras_adapter import (
    NrasDataStore, NrasMcpToolbox, StructuredSimilarityRetriever,
    VisibilityViolationError, build_agent_observed_features, build_full_baseline_features,
)
from nras_adapter.chimera_compat import audit_chimera_contract
from nras_adapter.similarity import FEATURE_TYPES
from run_controlled_recovery_pilot import CLINICAL_TOOLS, OUTPUT, SPLITS

NRAS = "nras_prediction"
OS = "os_prognosis"
STAGES = (
    "stage_0_prompt_only", "stage_1_plus_staging",
    "stage_2_plus_pathology", "stage_3_plus_molecular_seq",
)
NO_MOL, WITH_MOL = STAGES[2:]
FULL = "full_baseline_reference"
LOCATION = "tumor_location_code_raw"
HORIZON = 60
L2 = 0.05
LEARNING_RATE = 0.15
ITERATIONS = 250
K = 5
COSTS = dict(zip(STAGES, range(4)))


class FoldEncoder:
    """Learn numeric scaling and the nominal vocabulary from training rows only."""

    def __init__(self, training: list[dict]):
        self.schema = tuple(sorted(training[0]))
        self.levels = sorted({row[LOCATION] for row in training if row[LOCATION] is not None})
        self.scales = {}
        for field in self.schema:
            if field == LOCATION:
                continue
            observed = [row[field] for row in training if row[field] is not None]
            self.scales[field] = (fmean(observed), pstdev(observed) or 1.0) if observed else (0.0, 1.0)

    def encode(self, row: dict) -> list[float]:
        encoded = []
        for field in self.schema:
            value = row[field]
            missing = value is None
            if field == LOCATION:
                encoded.extend(float(value == level) for level in self.levels)
                encoded.append(float(not missing and value not in self.levels))
            else:
                mean, scale = self.scales[field]
                # Neutral numeric coordinate for missing, paired with a separate indicator.
                encoded.append(0.0 if missing else (value - mean) / scale)
            encoded.append(float(missing))
        return encoded


def sigmoid(logit: float) -> float:
    if logit < 0:
        exp_logit = math.exp(logit)
        return exp_logit / (1.0 + exp_logit)
    return 1.0 / (1.0 + math.exp(-logit))


class LogisticRegression:
    """Batch gradient descent with fixed L2 penalty and an unpenalized intercept."""

    def __init__(self, features: list[list[float]], labels: list[int]):
        weights = [0.0] * len(features[0])
        intercept = 0.0
        n = len(labels)
        for _ in range(ITERATIONS):
            gradient = [0.0] * len(weights)
            intercept_gradient = 0.0
            for row, label in zip(features, labels):
                residual = sigmoid(intercept + sum(w * x for w, x in zip(weights, row))) - label
                intercept_gradient += residual
                for i, value in enumerate(row):
                    gradient[i] += residual * value
            intercept -= LEARNING_RATE * intercept_gradient / n
            weights = [
                w - LEARNING_RATE * (g / n + L2 * w)
                for w, g in zip(weights, gradient)
            ]
        self.weights, self.intercept = weights, intercept

    def score(self, features: list[float]) -> float:
        return sigmoid(self.intercept + sum(w * x for w, x in zip(self.weights, features)))


def binary_metrics(labels: list[int], scores: list[float]) -> dict:
    if len(labels) != len(scores) or set(labels) != {0, 1}:
        raise ValueError("Binary metrics require aligned scores and both classes")
    positive = [score for y, score in zip(labels, scores) if y == 1]
    negative = [score for y, score in zip(labels, scores) if y == 0]
    n_pos, n_neg = len(positive), len(negative)
    # Count exact rank comparisons. Give tied cross-class pairs half credit.
    twice_concordant = sum(2 * (pos > neg) + (pos == neg) for pos in positive for neg in negative)
    tp = sum(score >= 0.5 for score in positive)
    tn = sum(score < 0.5 for score in negative)
    return {
        "n": len(labels), "positive_count": n_pos, "negative_count": n_neg,
        "auroc": twice_concordant / (2 * n_pos * n_neg),
        "accuracy": (tp + tn) / len(labels),
        "balanced_accuracy": (tp / n_pos + tn / n_neg) / 2,
    }


def landmark_label(event: int, months: float) -> int | None:
    if event not in (0, 1) or not math.isfinite(months) or months < 0:
        raise ValueError("Invalid OS label")
    if event == 0 and months < HORIZON:
        return None
    return int(event == 1 and months <= HORIZON)


def cv_folds(root: Path, patient_ids: list[str]) -> list[tuple[str, list[str], list[str]]]:
    source = json.loads((root / SPLITS).read_text(encoding="utf-8"))["folds"]
    expected = set(patient_ids)
    seen = set()
    folds = []
    if len(source) != 5:
        raise VisibilityViolationError("Expected exactly five CV folds")
    for name, fold in sorted(source.items()):
        test = set(fold["val_patient_ids"])
        if len(test) != len(fold["val_patient_ids"]) or len(test) != fold["val_count"]:
            raise VisibilityViolationError("Invalid CV fold counts")
        if not test or not test <= expected or not seen.isdisjoint(test):
            raise VisibilityViolationError("CV test partitions must be disjoint and in-cohort")
        folds.append((name, sorted(expected - test), sorted(test)))
        seen.update(test)
    if seen != expected:
        raise VisibilityViolationError("CV test partitions must cover the patient cohort")
    return folds


def stage_features(store: NrasDataStore, task: str, patient_ids: list[str]) -> dict:
    allowed = store.allowed_input_fields(task)
    forbidden = store.forbidden_fields(task)
    scalar_fields = set(FEATURE_TYPES)
    if task == NRAS:
        scalar_fields.remove("nras_status_raw")
    schema = sorted(allowed & scalar_fields)
    if not set(schema).isdisjoint(forbidden):
        raise VisibilityViolationError("Disallowed predictor schema")
    toolbox = NrasMcpToolbox(store, task_name=task)
    result = {stage: {} for stage in STAGES}
    if task == NRAS:
        result[FULL] = {}
    for patient_id in patient_ids:
        ledger = store.init_ledger(task, patient_id, case_token="pilot_cv")
        for index, stage in enumerate(STAGES):
            if index:
                toolbox.call_tool(CLINICAL_TOOLS[index - 1], patient_id=patient_id, ledger=ledger)
            snapshot = build_agent_observed_features(ledger, feature_schema=schema)
            if snapshot["tool_call_count"] != COSTS[stage]:
                raise RuntimeError("Unexpected ledger acquisition cost")
            result[stage][patient_id] = snapshot["features"]
        if task == NRAS:
            baseline = build_full_baseline_features(store, task, patient_id)["features"]
            allowed_reference = set(schema) | {"slide_count"}
            if set(baseline) != allowed_reference or not allowed_reference.isdisjoint(forbidden):
                raise VisibilityViolationError("Unexpected full baseline feature schema")
            result[FULL][patient_id] = baseline
    return result


def fit_and_score(rows: dict, train_labels: dict[str, int], test_ids: list[str]) -> dict[str, float]:
    if any(pid in train_labels for pid in test_ids):
        raise VisibilityViolationError("Training labels overlap scoring cases")
    training = [rows[pid] for pid in train_labels]
    encoder = FoldEncoder(training)
    model = LogisticRegression([encoder.encode(row) for row in training], list(train_labels.values()))
    return {pid: model.score(encoder.encode(rows[pid])) for pid in test_ids}


def score_knn(retriever, rows: dict, test_ids: list[str], train_labels: dict) -> dict[str, float]:
    scores = {}
    for pid in test_ids:
        neighbors = retriever.retrieve(
            rows[pid], query_patient_id=pid, top_k=K, include_pool_labels=True,
        )
        if len(neighbors) != K or any(
            n["neighbor_pool_id"] not in train_labels or n["neighbor_pool_id"] == pid
            for n in neighbors
        ):
            raise VisibilityViolationError("Invalid NRAS retrieval pool membership")
        scores[pid] = sum(n["reference_labels"]["nras_status_raw"] for n in neighbors) / K
    return scores


def measure(scores: dict, labels: dict) -> dict:
    return binary_metrics(list(labels.values()), [scores[pid] for pid in labels])


def fold_summary(results: dict, tool_calls: int | None) -> dict:
    return {
        "n_evaluated": sum(value["n"] for value in results.values()),
        "positive_count": sum(value["positive_count"] for value in results.values()),
        "tool_calls_per_case": tool_calls,
        "mean": {
            metric: fmean(value[metric] for value in results.values())
            for metric in ("auroc", "accuracy", "balanced_accuracy")
        },
        "folds": results,
    }


def evaluate_nras(store: NrasDataStore, folds: list, rows: dict) -> dict:
    logistic = {stage: {} for stage in rows}
    modes = {"no_molecular": NO_MOL, "with_molecular_seq": WITH_MOL}
    knn = {mode: {} for mode in modes}
    for fold, train_ids, test_ids in folds:
        train_labels = {pid: store.get_target_labels(NRAS, pid)["nras_status_raw"] for pid in train_ids}
        retriever = StructuredSimilarityRetriever(
            store, task_name=NRAS, authorized_pool_ids=train_ids, forbidden_eval_ids=test_ids,
        )
        predictions = {
            stage: fit_and_score(features, train_labels, test_ids) for stage, features in rows.items()
        }
        knn_predictions = {
            mode: score_knn(retriever, rows[stage], test_ids, train_labels) for mode, stage in modes.items()
        }
        test_labels = {pid: store.get_target_labels(NRAS, pid)["nras_status_raw"] for pid in test_ids}
        for stage, scores in predictions.items():
            logistic[stage][fold] = measure(scores, test_labels)
        for mode, scores in knn_predictions.items():
            knn[mode][fold] = measure(scores, test_labels)
    return {
        "logistic_regression": {stage: fold_summary(values, COSTS.get(stage)) for stage, values in logistic.items()},
        "similarity_knn_k5": {
            mode: fold_summary(values, COSTS[modes[mode]] + 1) for mode, values in knn.items()
        },
    }


def eligible_os_labels(store, patient_ids, excluded_ids: set[str]) -> dict[str, int]:
    labels = {}
    for pid in patient_ids:
        if pid in excluded_ids:
            continue
        outcome = store.get_target_labels(OS, pid)
        label = landmark_label(outcome["os_event_raw"], outcome["os_months_raw"])
        if label is not None:
            labels[pid] = label
    return labels


def evaluate_os(root: Path, store: NrasDataStore, folds: list, rows: dict) -> dict:
    with (root / "data/processed/labels.jsonl").open(encoding="utf-8") as source:
        outliers = {row["patient_id"] for row in map(json.loads, source) if row["surv_calendar_outlier_flag"]}
    cohorts = {}
    for cohort_name, excluded in (("all_eligible", set()), ("excluding_calendar_outliers", outliers)):
        by_stage = {stage: {} for stage in STAGES}
        for fold, train_ids, test_ids in folds:
            train_labels = eligible_os_labels(store, train_ids, excluded)
            predictions = {
                stage: fit_and_score(features, train_labels, test_ids)
                for stage, features in rows.items()
            }
            test_labels = eligible_os_labels(store, test_ids, excluded)
            for stage, scores in predictions.items():
                by_stage[stage][fold] = measure(scores, test_labels)
        cohorts[cohort_name] = {
            stage: fold_summary(values, COSTS[stage]) for stage, values in by_stage.items()
        }
    return {"landmark_months": HORIZON, "flagged_calendar_outlier_count": len(outliers), **cohorts}


def run_evaluation(root: Path, track_a: dict) -> dict:
    store = NrasDataStore(root)
    patient_ids = store.list_patient_ids()
    folds = cv_folds(root, patient_ids)
    return {
        "schema_version": 1,
        "split_path": SPLITS.as_posix(),
        "cv": {"fold_count": len(folds), "patient_count": len(patient_ids), "folds": [
            {"fold": name, "train_count": len(train), "test_count": len(test),
             "train_test_overlap": len(set(train) & set(test))}
            for name, train, test in folds
        ]},
        "settings": {"l2": L2, "learning_rate": LEARNING_RATE, "iterations": ITERATIONS,
                     "knn_k": K, "prediction_threshold": 0.5, "aggregate": "unweighted_fold_mean"},
        "track_a": track_a,
        NRAS: evaluate_nras(store, folds, stage_features(store, NRAS, patient_ids)),
        OS: evaluate_os(root, store, folds, stage_features(store, OS, patient_ids)),
        "track_c": audit_chimera_contract(root),
    }


def render_report(metrics: dict) -> str:
    a, c = metrics["track_a"], metrics["track_c"]
    lines = [
        "# NRAS 适配先导试验", "",
        f"A2 与 A3 的注入冲突检出率分别为 {a['A2']['conflict_detection_rate']:.0%} 和 "
        f"{a['A3']['conflict_detection_rate']:.0%}。定向恢复每例调用 "
        f"{a['A2']['mean_targeted_calls']:.0f} 次，盲读 {a['A2']['mean_blind_calls']:.0f} 次。",
        "", "## Track A · 受控恢复", "",
        f"Fold 0 与全部 N1c 条件病例取并集，共 {a['selection']['union_count']} 例。"
        "副本使用合成编号，保留试验所需的原始证据值和注入值。",
        "", "| A1 阶段 | 可用字段覆盖率 | 每例工具调用 |",
        "|---|---:|---:|",
    ]
    for stage in a["A1"]["stages"]:
        lines.append(f"| {stage['stage']} | {stage['coverage']:.1%} | {stage['tool_calls_per_case']} |")
    lines += [
        "", "| 场景 | 例数 | 冲突检出 | 定向精确恢复 | 无工具精确恢复 | 盲读精确恢复 | 定向 / 盲读调用 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario in ("A2", "A3"):
        row = a[scenario]
        lines.append(
            f"| {scenario} | {row['case_count']} | {row['conflict_detection_rate']:.0%} | "
            f"{row['exact_recovery_rate']:.0%} | {row['no_recovery_exact_rate']:.0%} | "
            f"{row['blind_exact_recovery_rate']:.0%} | {row['mean_targeted_calls']:.0f} / {row['mean_blind_calls']:.0f} |"
        )
    lines += [
        "", "A2 按预先定义的 N1c 结构条件触发病理复核。A3 对一致的 TNM/pM 组合翻转 pM。"
        "两个场景只检验已知注入错误的恢复，真实矛盾的检出率和误报率仍待验证。",
        "", "## Track B · 五折患者级评估", "",
        f"固定五折覆盖 {metrics['cv']['patient_count']} 人，各折训练与验证患者交集均为 0。"
        "下表为五折等权均值，AUROC 对并列分数计半分，分类阈值为 0.5。",
        "", "| 任务 | 阶段 | 人数 | AUROC | Accuracy | Balanced Accuracy | 每例调用 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for section, stages in (
        ("NRAS 逻辑回归", metrics[NRAS]["logistic_regression"]),
        ("NRAS k-NN", metrics[NRAS]["similarity_knn_k5"]),
        ("OS 全部合格", metrics[OS]["all_eligible"]),
        ("OS 排除日历异常", metrics[OS]["excluding_calendar_outliers"]),
    ):
        for stage, result in stages.items():
            mean = result["mean"]
            calls = result["tool_calls_per_case"]
            lines.append(
                f"| {section} | {stage} | {result['n_evaluated']} | {mean['auroc']:.3f} | "
                f"{mean['accuracy']:.3f} | {mean['balanced_accuracy']:.3f} | {calls if calls is not None else '直接读取'} |"
            )
    lines += [
        "", "NRAS 的病理阶段对应 `nras_no_molecular`，分子阶段对应 `nras_with_molecular_seq`。"
        "分子消融假定 KRAS/BRAF/MMR 可在 NRAS 结果前独立获得。当前检测时序和部分编码语义待核实，"
        "同面板检测会引入共检测泄露。队列按 NRAS 状态富集，缺少 WSI，外部性能和临床适用性待验证。",
        "", "全基线参考额外使用允许的切片计数。k-NN 仅用训练折邻居的原始 1 标签比例打分，"
        "调用数包括一次检索，分数与可比较字段数均相同时沿用现有检索器的病例键排序。",
        "", "OS 阳性为 60 月内发生死亡事件，含恰好 60 月的事件。"
        "风险状态在 60 月前因删失而未知的病例排除。两种队列分别重拟合，"
        "分子阶段含 OS 配置授权的 NRAS。时间起点、删失定义和分子检测时序待确认。",
        "", "## Track C · CHIMERA 本地契约", "",
        f"只读检查 {c['case_count']} 份病例输入，完成 {c['tool_calls']} 次工具调用，"
        f"并与独立文件的 {c['isolated_label_count']} 条 NRAS 标签核对覆盖范围。"
        "`guideline_decision` 和 `multimodal_wsi_agent` 保持 BLOCKED。",
        "", "## 复现", "", "```sh",
        "export PYTHONDONTWRITEBYTECODE=1",
        "/usr/bin/python3 scripts/run_controlled_recovery_pilot.py",
        "/usr/bin/python3 scripts/run_minimal_pilot_eval.py",
        '/usr/bin/python3 -m unittest discover -s tests -p "test_*.py" -v',
        "```", "",
    ]
    return "\n".join(lines)


def main() -> None:
    track_a = json.loads((ROOT / OUTPUT / "summary.json").read_text(encoding="utf-8"))
    metrics = run_evaluation(ROOT, track_a)
    reports = ROOT / "reports"
    (reports / "pilot_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    (reports / "PILOT_ADAPTATION_RESULTS.md").write_text(render_report(metrics), encoding="utf-8")
    print("Tracks B and C: wrote reports/pilot_metrics.json and reports/PILOT_ADAPTATION_RESULTS.md.")


if __name__ == "__main__":
    main()
