"""CHIMERA-compatible MCP ToolSpec registry and toolbox for NRAS data."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from nras_adapter.datastore import NrasDataStore, ObservationLedger, VisibilityViolationError
from nras_adapter.similarity import StructuredSimilarityRetriever


@dataclass(frozen=True)
class ToolSpec:
    """Specification for a clinical evidence acquisition tool."""

    name: str
    description: str
    fields: tuple[str, ...]


PATHOLOGY_FEATURES_TOOL = ToolSpec(
    name="get_pathology_features",
    description=(
        "Retrieve surgical pathology findings for the patient: perineural invasion "
        "(Perineuralinvasion), tumor deposits count (TD), and binary regional lymph node "
        "status (LymphNode)."
    ),
    fields=("perineural_invasion_raw", "tumor_deposits_count_raw", "lymph_node_positive_raw"),
)

STAGING_INFO_TOOL = ToolSpec(
    name="get_staging_info",
    description=(
        "Retrieve AJCC staging summary for the patient: pNstage (0/1/2), pMstage (0/1), "
        "and overall TNMstage (1-4). Note: pT stage is not recorded in this dataset."
    ),
    fields=("pn_stage_raw", "pm_stage_raw", "tnm_stage_raw"),
)

MOLECULAR_TESTING_TOOL = ToolSpec(
    name="get_molecular_testing",
    description=(
        "Retrieve available non-target molecular pathology markers authorized for the active "
        "task (e.g., KRASstaus, BRAFtest, MMRMSItest; and NRASstaus only in prognosis tasks "
        "where it is not the prediction target)."
    ),
    fields=("kras_status_raw", "braf_test_raw", "mmr_msi_status_raw", "nras_status_raw"),
)

SLIDE_INDEX_TOOL = ToolSpec(
    name="get_slide_index",
    description=(
        "Retrieve pathology slide index metadata for the patient (slide_count, section_indices, "
        "image_available). Actual WSI images are not present in this dataset."
    ),
    fields=("slide_count", "section_indices"),
)

CORE_TOOL_SPECS: dict[str, ToolSpec] = {
    t.name: t
    for t in (
        PATHOLOGY_FEATURES_TOOL,
        STAGING_INFO_TOOL,
        MOLECULAR_TESTING_TOOL,
        SLIDE_INDEX_TOOL,
    )
}


class NrasMcpToolbox:
    """Executes task-scoped clinical evidence tools and updates an ObservationLedger."""

    def __init__(
        self,
        store: NrasDataStore,
        *,
        task_name: str,
        similarity_retriever: StructuredSimilarityRetriever | None = None,
        allow_neighbor_labels: bool = False,
    ):
        self.store = store
        self.task_name = task_name
        self.cfg = store.get_task_config(task_name)
        self.similarity_retriever = similarity_retriever
        self.allow_neighbor_labels = allow_neighbor_labels

    def available_tools(self) -> list[ToolSpec]:
        authorized = set(self.cfg.get("tool_gated_fields", {}).keys())
        specs = [spec for name, spec in CORE_TOOL_SPECS.items() if name in authorized]
        if self.similarity_retriever is not None:
            specs.append(
                ToolSpec(
                    name="search_similar_cases",
                    description=(
                        "Retrieve top-k similar historical patients strictly from the authorized "
                        "training pool using currently observed features."
                    ),
                    fields=(),
                )
            )
        return specs

    def call_tool(
        self,
        tool_name: str,
        *,
        patient_id: str,
        ledger: ObservationLedger,
        top_k: int = 5,
    ) -> str:
        """Invoke an authorized MCP tool for *patient_id*, updating *ledger*."""
        if ledger.task_name != self.task_name:
            raise VisibilityViolationError(
                f"Ledger task '{ledger.task_name}' != toolbox task '{self.task_name}'"
            )
        if tool_name == "search_similar_cases":
            if self.similarity_retriever is None:
                return json.dumps({"error": "Similarity retriever not configured."})
            neighbors = self.similarity_retriever.retrieve(
                ledger,
                query_patient_id=patient_id,
                top_k=top_k,
                include_pool_labels=self.allow_neighbor_labels,
            )
            ledger.tool_call_history.append({
                "tool_name": "search_similar_cases",
                "top_k": top_k,
                "returned_count": len(neighbors),
            })
            return json.dumps(
                {
                    "tool": "search_similar_cases",
                    "task": self.task_name,
                    "neighbors": neighbors,
                },
                ensure_ascii=False,
            )

        payload = self.store.reveal_tool_fields(
            self.task_name, patient_id, tool_name, ledger=ledger
        )
        return json.dumps(payload, ensure_ascii=False)


def register_fastmcp_tools(mcp: Any, toolbox: NrasMcpToolbox, active_ledgers: dict[str, ObservationLedger]) -> None:
    """Optionally bind NrasMcpToolbox onto a CHIMERA FastMCP server instance."""
    for spec in toolbox.available_tools():
        tname = spec.name

        def _make_fn(tool_name: str, doc: str):
            def fn(patient_id: str) -> str:
                ledger = active_ledgers.get(patient_id)
                if ledger is None:
                    ledger = toolbox.store.init_ledger(toolbox.task_name, patient_id)
                    active_ledgers[patient_id] = ledger
                return toolbox.call_tool(tool_name, patient_id=patient_id, ledger=ledger)

            fn.__name__ = tool_name
            fn.__doc__ = doc
            return fn

        mcp.tool()(_make_fn(tname, spec.description))
