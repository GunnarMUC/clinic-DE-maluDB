from __future__ import annotations

from typing import Any

from models.retrieval_envelope import RetrievalEnvelope
from .base_client import MC2DBBaseClient


class ChirurgieDashboard(MC2DBBaseClient):

    def get_surgery_plan(self, fall_nr: str) -> dict[str, Any]:
        return self._build_request("maludb.retrieval.search", {
            "intent": "specific_recall",
            "subject": f"Patient_{fall_nr}",
            "verb": "requires",
            "predicate": {"category": "surgery"},
            "time_mode": "current_valid",
            "partitions": ["surgery", "trauma", "radiology"],
            "detail_depth": 3,
            "evidence_requirement": "derivation_ledger",
        })

    def get_similar_cases(self, fall_nr: str, limit: int = 5) -> dict[str, Any]:
        query = RetrievalEnvelope(
            intent="similarity_recall",
            subject=f"Patient_{fall_nr}",
            time_mode="current_valid",
            detail_depth=2,
            confidence_threshold=0.75,
            partitions=["surgery", "trauma"],
            query_hints={
                "preferred_paths": ["vector", "graph"],
                "minimum_precision": {"temporal": 0.9, "entity": 0.8},
            },
        )
        return self._build_request("maludb.retrieval.search", {
            **query.__dict__,
            "limit": limit,
        })

    def get_op_waitlist(self, department: str = "Chirurgie") -> dict[str, Any]:
        return self._build_request("maludb.retrieval.search", {
            "intent": "set_scan",
            "predicate": {"department": department, "requires_surgery": True},
            "partitions": ["surgery", "admission"],
            "limit": 30,
        })

    def get_skill_package(self, skill_name: str) -> dict[str, Any]:
        return self._build_request("maludb.skills.get", {
            "skill_name": skill_name,
            "include_workflow_traces": True,
        })
