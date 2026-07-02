from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RetrievalEnvelope:
    intent: str = "specific_recall"
    subject: str | None = None
    verb: str | None = None
    predicate: dict[str, Any] = field(default_factory=dict)
    time_mode: str = "current_valid"
    detail_depth: int = 1
    evidence_requirement: str = "derivation_ledger"
    confidence_threshold: float = 0.85
    partitions: list[str] = field(default_factory=list)
    query_hints: dict[str, Any] = field(default_factory=dict)
