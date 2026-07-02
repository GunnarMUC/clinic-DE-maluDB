from __future__ import annotations

from typing import Any

from models.retrieval_envelope import RetrievalEnvelope
from .base_client import MC2DBBaseClient


class NotarztDashboard(MC2DBBaseClient):

    def get_active_bay_patients(self, bay: str) -> dict[str, Any]:
        query = RetrievalEnvelope(
            intent="specific_recall",
            subject=None,
            time_mode="current_valid",
            detail_depth=2,
            confidence_threshold=0.70,
            partitions=["trauma", "emergency", "notaufnahme"],
            query_hints={
                "preferred_paths": ["temporal", "graph"],
                "active_pool_filter": f"bay_{bay}",
            },
        )
        return self._build_request("maludb.retrieval.search", query.__dict__)

    def get_episode_summary(self, fall_nr: str) -> dict[str, Any]:
        return self._build_request("maludb.episodes.get", {
            "fall_nr": fall_nr,
            "detail_depth": 2,
            "include_sources": True,
            "include_facts": True,
        })

    def get_triage_timeline(self, bay: str, limit: int = 10) -> dict[str, Any]:
        return self._build_request("maludb.prompts.render", {
            "prompt_name": "triage-timeline",
            "parameters": {
                "bay": bay,
                "limit": limit,
                "partitions": ["trauma", "emergency"],
            },
        })

    def get_vital_signs_current(self, fall_nr: str) -> dict[str, Any]:
        return self._build_request("maludb.retrieval.search", {
            "intent": "specific_recall",
            "subject": f"Patient_{fall_nr}",
            "verb": "documented",
            "predicate": {"source_type": "vital_signs"},
            "time_mode": "current_valid",
        })

    def get_all_triage_red_patients(self) -> dict[str, Any]:
        return self._build_request("maludb.retrieval.search", {
            "intent": "set_scan",
            "predicate": {"triage_level": "red"},
            "time_mode": "current_valid",
            "partitions": ["trauma", "emergency"],
            "limit": 50,
        })
