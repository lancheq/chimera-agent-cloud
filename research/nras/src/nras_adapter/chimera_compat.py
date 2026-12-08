"""Read-only bridge for local CHIMERA NRAS and OS pilot contracts."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any

from .datastore import NrasDataStore, ObservationLedger, TaskBlockedError, VisibilityViolationError
from .mcp_tools import CORE_TOOL_SPECS, NrasMcpToolbox, ToolSpec

TASK = "nras_prediction"
CONTRACT_TASK = "nras_prediction_pilot"
PILOT_PATH = Path("data/chimera_adapter/nras_pilot")
PROMPT_FIELDS = ("age_ge_50_flag_raw", "gender_raw", "tumor_location_code_raw", "emr_flag_raw")
TOOL_SECTIONS = {
    "get_pathology_features": "pathology_features",
    "get_staging_info": "staging_info",
    "get_molecular_testing": "molecular_testing",
    "get_slide_index": "slide_index",
}
TOOL_FIELDS = {
    tool: tuple(field for field in CORE_TOOL_SPECS[tool].fields if field != "nras_status_raw")
    for tool in TOOL_SECTIONS
}
OS_TOOL_FIELDS = {
    tool: tuple(CORE_TOOL_SPECS[tool].fields)
    for tool in TOOL_SECTIONS
}

TASK_CONTRACTS: dict[str, dict[str, Any]] = {
    "nras_prediction": {
        "contract_task": "nras_prediction_pilot",
        "pilot_path": Path("data/chimera_adapter/nras_pilot"),
        "tool_fields": TOOL_FIELDS,
        "gt_keys": ("case_id", "nras_status_raw"),
    },
    "os_prognosis": {
        "contract_task": "os_prognosis_pilot",
        "pilot_path": Path("data/chimera_adapter/os_pilot"),
        "tool_fields": OS_TOOL_FIELDS,
        "gt_keys": (
            "case_id",
            "os_event_raw",
            "os_months_raw",
            "os_60m_landmark_label",
            "surv_calendar_outlier_flag",
        ),
    },
}
CONTRACT_ALIAS = {
    "nras_prediction_pilot": "nras_prediction",
    "os_prognosis_pilot": "os_prognosis",
}


def _read_json(path: Path) -> Any:
    def unique_object(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise VisibilityViolationError("Duplicate keys in CHIMERA JSON")
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def _expect_keys(record: Any, expected) -> None:
    if not isinstance(record, dict) or set(record) != set(expected):
        raise VisibilityViolationError("Unexpected fields in CHIMERA contract")


def _valid_case_id(case_id: str) -> bool:
    return isinstance(case_id, str) and re.fullmatch(r"[A-Za-z0-9_-]+", case_id) is not None


def _validate_fields(record: dict, fields) -> None:
    for field in fields:
        value = record[field]
        if value is None or type(value) is int:
            if field != "section_indices":
                continue
        if field == "section_indices" and isinstance(value, list) and all(
            isinstance(index, str) and re.fullmatch(r"[0-9]+", index) for index in value
        ):
            continue
        raise VisibilityViolationError("Invalid CHIMERA clinical field value")


class ChimeraPilotCaseStore(NrasDataStore):
    """Adapt exported CHIMERA pilot case files to the existing ledger and toolbox APIs."""

    def __init__(self, project_root: str | Path, *, task_name: str = TASK):
        self.project_root = Path(project_root).resolve()
        configs = self.project_root / "configs"
        self.visibility_cfg = _read_json(configs / "experiment_visibility.json")
        self.field_meta = {
            field["std_name"]: field for field in _read_json(configs / "data_dictionary.json")["fields"]
        }
        canonical = CONTRACT_ALIAS.get(task_name, task_name)
        self.task_name = canonical
        self._contract = TASK_CONTRACTS.get(canonical, TASK_CONTRACTS[TASK])
        self.pilot_dir = self.project_root / self._contract["pilot_path"]
        self.get_task_config(task_name)

    def get_task_config(self, task_name: str, *, allow_blocked: bool = False) -> dict:
        canonical = CONTRACT_ALIAS.get(task_name, task_name)
        # Keep blocked-task rejection at the central admission check.
        cfg = super().get_task_config(canonical)
        if canonical != self.task_name or canonical not in TASK_CONTRACTS:
            raise VisibilityViolationError(
                f"CHIMERA pilot store bound to '{self.task_name}' cannot serve '{task_name}'"
            )
        tool_fields = self._contract["tool_fields"]
        required = set(PROMPT_FIELDS).union(*tool_fields.values())
        if (
            set(cfg["prompt_visible_fields"]) != set(PROMPT_FIELDS)
            or {tool: set(fields) for tool, fields in cfg["tool_gated_fields"].items()}
            != {tool: set(fields) for tool, fields in tool_fields.items()}
            or not required.isdisjoint(
                cfg["target_fields"] + cfg["forbidden_posterior_fields"] + cfg["forbidden_identity_fields"]
            )
        ):
            raise VisibilityViolationError("CHIMERA pilot contract and task visibility disagree")
        return cfg

    def _case_file(self, case_id: str, filename: str) -> Path:
        if not _valid_case_id(case_id):
            raise VisibilityViolationError("Invalid CHIMERA case locator")
        agent_dir = self.pilot_dir / "agent_input"
        path = agent_dir / case_id / filename
        if path.resolve() != path:
            raise VisibilityViolationError("CHIMERA case file resolves outside its contract path")
        return path

    def list_patient_ids(self) -> list[str]:
        return sorted(
            case.name for case in (self.pilot_dir / "agent_input").iterdir()
            if case.is_dir() and _valid_case_id(case.name)
        )

    def load_prompt(self, case_id: str) -> dict:
        record = _read_json(self._case_file(case_id, "prompt.json"))
        _expect_keys(record, (*PROMPT_FIELDS, "case_id", "task", "acquisition_time"))
        if (record["case_id"], record["task"], record["acquisition_time"]) != (
            case_id, self._contract["contract_task"], "UNKNOWN"
        ):
            raise VisibilityViolationError("Invalid CHIMERA prompt metadata")
        _validate_fields(record, PROMPT_FIELDS)
        return record

    def load_clinical(self, case_id: str) -> dict:
        """Load backing evidence for the tool runner."""
        record = _read_json(self._case_file(case_id, "clinical.json"))
        _expect_keys(record, ("case_id", *TOOL_SECTIONS.values()))
        if record["case_id"] != case_id:
            raise VisibilityViolationError("CHIMERA clinical case locator mismatch")
        tool_fields = self._contract["tool_fields"]
        for tool, section in TOOL_SECTIONS.items():
            fields = tool_fields[tool]
            extras = ("image_available",) if tool == "get_slide_index" else ()
            _expect_keys(record[section], (*fields, *extras))
            _validate_fields(record[section], fields)
            if extras and record[section]["image_available"] is not False:
                raise VisibilityViolationError("Invalid CHIMERA image availability metadata")
        return record

    def _raw_field_value(self, patient_id: str, field_name: str) -> Any:
        if field_name in PROMPT_FIELDS:
            return self.load_prompt(patient_id)[field_name]
        for tool, fields in self._contract["tool_fields"].items():
            if field_name in fields:
                return self.load_clinical(patient_id)[TOOL_SECTIONS[tool]][field_name]
        raise VisibilityViolationError("Field is unavailable in the CHIMERA case input")

    def load_ground_truth(self) -> dict[str, dict[str, Any]]:
        """Evaluation-only access to the isolated label file."""
        source = self.pilot_dir / "ground_truth.json"
        if source.resolve() != source:
            raise VisibilityViolationError("Unexpected CHIMERA ground-truth path")
        rows = _read_json(source)
        if not isinstance(rows, list):
            raise VisibilityViolationError("Invalid CHIMERA ground-truth collection")
        labels: dict[str, dict[str, Any]] = {}
        gt_keys = self._contract["gt_keys"]
        for row in rows:
            _expect_keys(row, gt_keys)
            case_id = row["case_id"]
            if not _valid_case_id(case_id) or case_id in labels:
                raise VisibilityViolationError("Invalid CHIMERA ground-truth entry")
            if self.task_name == "nras_prediction":
                label = row["nras_status_raw"]
                if type(label) is not int or label not in (0, 1):
                    raise VisibilityViolationError("Invalid CHIMERA NRAS ground-truth entry")
                labels[case_id] = {"nras_status_raw": label}
            else:
                ev = row["os_event_raw"]
                months = row["os_months_raw"]
                lm = row["os_60m_landmark_label"]
                outlier = row["surv_calendar_outlier_flag"]
                if (
                    type(ev) is not int
                    or ev not in (0, 1)
                    or not isinstance(months, (int, float))
                    or type(months) is bool
                    or not math.isfinite(float(months))
                    or float(months) < 0
                    or (lm is not None and (type(lm) is not int or lm not in (0, 1)))
                    or type(outlier) is not bool
                ):
                    raise VisibilityViolationError("Invalid CHIMERA OS ground-truth entry")
                labels[case_id] = {
                    "os_event_raw": ev,
                    "os_months_raw": float(months),
                    "os_60m_landmark_label": lm,
                    "surv_calendar_outlier_flag": outlier,
                }
        return labels

    def get_target_labels(self, task_name: str, patient_id: str) -> dict[str, Any]:
        self.get_task_config(task_name)
        labels = self.load_ground_truth()
        if patient_id not in labels:
            raise VisibilityViolationError("Missing CHIMERA ground truth for case")
        return labels[patient_id]

    def get_patient_slides(self, patient_id: str) -> list[dict]:
        raise VisibilityViolationError("The CHIMERA pilot exposes slide index metadata through MCP")


class ChimeraPilotToolRunner:
    """Bind MCP dispatch and its observation ledger to a single exported case."""

    def __init__(self, store: ChimeraPilotCaseStore, case_id: str, *, task_name: str | None = None):
        bound_task = task_name if task_name is not None else store.task_name
        store.get_task_config(bound_task)
        self._store = store
        self._case_id = case_id
        self._tool_fields = store._contract["tool_fields"]
        self._toolbox = NrasMcpToolbox(store, task_name=store.task_name)
        self.ledger: ObservationLedger = store.init_ledger(
            store.task_name, case_id, case_token=f"chimera_{store.task_name}"
        )

    def available_tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                spec.name,
                f"Retrieve authorized {TOOL_SECTIONS[spec.name]} fields.",
                self._tool_fields[spec.name],
            )
            for spec in self._toolbox.available_tools()
        ]

    def call_tool(self, tool_name: str) -> str:
        if tool_name not in self._tool_fields:
            raise VisibilityViolationError("Tool is unavailable in the CHIMERA pilot")
        return self._toolbox.call_tool(tool_name, patient_id=self._case_id, ledger=self.ledger)


def audit_chimera_contract(project_root: Path, *, task_name: str = TASK) -> dict[str, int]:
    """Check all case inputs and dispatches before explicitly loading evaluation labels."""
    store = ChimeraPilotCaseStore(project_root, task_name=task_name)
    case_ids = store.list_patient_ids()
    calls = 0
    for case_id in case_ids:
        runner = ChimeraPilotToolRunner(store, case_id)
        for spec in runner.available_tools():
            response = json.loads(runner.call_tool(spec.name))
            _expect_keys(response["fields"], spec.fields)
            calls += 1
    labels = store.load_ground_truth()
    if set(labels) != set(case_ids):
        raise VisibilityViolationError("CHIMERA inputs and evaluation labels cover different cases")
    rejected = 0
    for task in ("guideline_decision", "multimodal_wsi_agent"):
        try:
            store.get_task_config(task)
        except TaskBlockedError:
            rejected += 1
        else:
            raise VisibilityViolationError("Blocked task unexpectedly admitted to the CHIMERA pilot")
    return {
        "case_count": len(case_ids),
        "tool_calls": calls,
        "isolated_label_count": len(labels),
        "blocked_tasks_rejected": rejected,
    }
