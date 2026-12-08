"""Task-scoped data store and observation provenance ledger for NRAS data."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class TaskBlockedError(RuntimeError):
    """Raised when attempting to run a task marked BLOCKED in visibility config."""


class VisibilityViolationError(PermissionError):
    """Raised when accessing a target, forbidden posterior, or identity-leaking field."""


@dataclass
class ObservedEvidence:
    """Single observed clinical value with provenance and verification metadata."""

    field_name: str
    value: Any
    source: str
    acquisition_time: str
    semantic_verified: bool


@dataclass
class ObservationLedger:
    """Tracks ONLY the evidence actually acquired for a case under a given task.

    Ensures the restricted Predictor cannot bypass MCP acquisition by looking up
    unseen fields via patient_id.
    """

    task_name: str
    case_token: str
    allowed_fields: set[str]
    forbidden_fields: set[str]
    observations: dict[str, ObservedEvidence] = field(default_factory=dict)
    tool_call_history: list[dict[str, Any]] = field(default_factory=list)

    def record(
        self,
        field_name: str,
        value: Any,
        *,
        source: str,
        acquisition_time: str,
        semantic_verified: bool,
    ) -> None:
        if field_name in self.forbidden_fields:
            raise VisibilityViolationError(
                f"Field '{field_name}' is forbidden in task '{self.task_name}'"
            )
        if field_name not in self.allowed_fields:
            raise VisibilityViolationError(
                f"Field '{field_name}' is not whitelisted in task '{self.task_name}'"
            )
        self.observations[field_name] = ObservedEvidence(
            field_name=field_name,
            value=value,
            source=source,
            acquisition_time=acquisition_time,
            semantic_verified=semantic_verified,
        )

    def observed_values(self) -> dict[str, Any]:
        return {k: ev.value for k, ev in self.observations.items()}

    def provenance(self) -> dict[str, dict[str, Any]]:
        return {
            k: {
                "source": ev.source,
                "acquisition_time": ev.acquisition_time,
                "semantic_verified": ev.semantic_verified,
            }
            for k, ev in self.observations.items()
        }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class NrasDataStore:
    """Loads patients, slides, labels, dictionary, and task visibility rules."""

    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root)
        processed = self.project_root / "data" / "processed"
        configs = self.project_root / "configs"

        self.visibility_cfg: dict[str, Any] = json.loads(
            (configs / "experiment_visibility.json").read_text(encoding="utf-8")
        )
        dict_raw = json.loads(
            (configs / "data_dictionary.json").read_text(encoding="utf-8")
        )
        self.field_meta: dict[str, dict[str, Any]] = {
            item["std_name"]: item for item in dict_raw["fields"]
        }

        self._patients: dict[str, dict[str, Any]] = {
            r["patient_id"]: r for r in _load_jsonl(processed / "patients.jsonl")
        }
        self._labels: dict[str, dict[str, Any]] = {
            r["patient_id"]: r for r in _load_jsonl(processed / "labels.jsonl")
        }
        self._slides_by_patient: dict[str, list[dict[str, Any]]] = {}
        for s in _load_jsonl(processed / "slides.jsonl"):
            self._slides_by_patient.setdefault(s["patient_id"], []).append(s)

    def list_patient_ids(self) -> list[str]:
        return sorted(self._patients.keys())

    def get_task_config(self, task_name: str, *, allow_blocked: bool = False) -> dict[str, Any]:
        tasks = self.visibility_cfg["tasks"]
        if task_name not in tasks:
            raise KeyError(f"Unknown task '{task_name}'. Available: {sorted(tasks)}")
        cfg = tasks[task_name]
        if cfg["admission_status"] == "BLOCKED" and not allow_blocked:
            raise TaskBlockedError(
                f"Task '{task_name}' is BLOCKED: {cfg.get('clinical_rationale')}"
            )
        return cfg

    def allowed_input_fields(self, task_name: str) -> set[str]:
        cfg = self.get_task_config(task_name)
        allowed = set(cfg.get("prompt_visible_fields", []))
        for fields in cfg.get("tool_gated_fields", {}).values():
            allowed.update(fields)
        return allowed

    def forbidden_fields(self, task_name: str) -> set[str]:
        cfg = self.get_task_config(task_name, allow_blocked=True)
        forbidden = set(cfg.get("target_fields", []))
        forbidden.update(cfg.get("forbidden_posterior_fields", []))
        forbidden.update(cfg.get("forbidden_identity_fields", []))
        return forbidden

    def _raw_field_value(self, patient_id: str, field_name: str) -> Any:
        if patient_id not in self._patients:
            raise KeyError(f"Unknown patient_id: {patient_id}")
        p = self._patients[patient_id]
        if field_name in p:
            return p[field_name]
        lbl = self._labels[patient_id]
        if field_name in lbl:
            return lbl[field_name]
        raise KeyError(f"Unknown field '{field_name}' for patient '{patient_id}'")

    def _is_verified(self, field_name: str) -> bool:
        meta = self.field_meta.get(field_name)
        if meta is None:
            return False
        return bool(meta.get("semantic_verified", False))

    def init_ledger(self, task_name: str, patient_id: str, *, case_token: str | None = None) -> ObservationLedger:
        """Create an initial ObservationLedger containing ONLY prompt_visible_fields."""
        cfg = self.get_task_config(task_name)
        allowed = self.allowed_input_fields(task_name)
        forbidden = self.forbidden_fields(task_name)
        # Safety check: no overlap between allowed and forbidden
        overlap = allowed & forbidden
        if overlap:
            raise VisibilityViolationError(
                f"Config overlap between allowed and forbidden fields in {task_name}: {overlap}"
            )
        ledger = ObservationLedger(
            task_name=task_name,
            case_token=case_token or f"case_{len(patient_id)}_{abs(hash((task_name, patient_id))) % 100000:05d}",
            allowed_fields=allowed,
            forbidden_fields=forbidden,
        )
        for fname in cfg.get("prompt_visible_fields", []):
            val = self._raw_field_value(patient_id, fname)
            ledger.record(
                fname,
                val,
                source="initial_prompt",
                acquisition_time="UNKNOWN",
                semantic_verified=self._is_verified(fname),
            )
        return ledger

    def reveal_tool_fields(
        self,
        task_name: str,
        patient_id: str,
        tool_name: str,
        ledger: ObservationLedger | None = None,
    ) -> dict[str, Any]:
        """Reveal ONLY the fields authorized for (task_name, tool_name)."""
        cfg = self.get_task_config(task_name)
        tool_map = cfg.get("tool_gated_fields", {})
        if tool_name not in tool_map:
            raise VisibilityViolationError(
                f"Tool '{tool_name}' is not authorized for task '{task_name}'"
            )
        forbidden = self.forbidden_fields(task_name)
        fields = tool_map[tool_name]
        payload_fields: dict[str, Any] = {}
        unverified_fields: list[str] = []
        for fname in fields:
            if fname in forbidden:
                raise VisibilityViolationError(
                    f"Attempted access to forbidden field '{fname}' via tool '{tool_name}'"
                )
            val = self._raw_field_value(patient_id, fname)
            verified = self._is_verified(fname)
            if not verified and fname not in ("slide_count", "section_indices"):
                unverified_fields.append(fname)
            payload_fields[fname] = val
            if ledger is not None:
                ledger.record(
                    fname,
                    val,
                    source=f"mcp_tool:{tool_name}",
                    acquisition_time="UNKNOWN",
                    semantic_verified=verified,
                )
        if ledger is not None:
            ledger.tool_call_history.append({
                "tool_name": tool_name,
                "revealed_fields": list(fields),
            })
        return {
            "tool": tool_name,
            "task": task_name,
            "acquisition_time": "UNKNOWN",
            "fields": payload_fields,
            "unverified_caution_fields": unverified_fields,
            "image_available": False if tool_name == "get_slide_index" else None,
        }

    def get_full_allowed_baseline(self, task_name: str, patient_id: str) -> dict[str, Any]:
        """Return full allowed baseline features (strictly excluding targets/posterior/IDs)."""
        allowed = sorted(self.allowed_input_fields(task_name))
        forbidden = self.forbidden_fields(task_name)
        out: dict[str, Any] = {}
        for fname in allowed:
            if fname in forbidden:
                raise VisibilityViolationError(f"Forbidden field in allowed set: {fname}")
            out[fname] = self._raw_field_value(patient_id, fname)
        return out

    def get_target_labels(self, task_name: str, patient_id: str) -> dict[str, Any]:
        """Return target label dict ONLY for evaluation/training label lookup."""
        cfg = self.get_task_config(task_name)
        return {
            fname: self._raw_field_value(patient_id, fname)
            for fname in cfg.get("target_fields", [])
        }

    def get_patient_slides(self, patient_id: str) -> list[dict[str, Any]]:
        if patient_id not in self._patients:
            raise KeyError(f"Unknown patient_id: {patient_id}")
        return list(self._slides_by_patient.get(patient_id, []))
