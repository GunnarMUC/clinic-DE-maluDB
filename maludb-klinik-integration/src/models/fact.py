from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Fact:
    claim_id: int
    subject: str
    verb: str
    predicate: dict[str, Any] = field(default_factory=dict)
    object_value: str | None = None
    confidence: dict[str, float] = field(default_factory=dict)
    verified_by: str | None = None
    verification_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    valid_time_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    valid_time_end: datetime | None = None
    transaction_time_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    transaction_time_end: datetime | None = None
    source_package_ids: list[int] = field(default_factory=list)
    derivation_ledger_ids: list[int] = field(default_factory=list)

    @property
    def aggregate_confidence(self) -> float:
        if not self.confidence:
            return 0.0
        return sum(self.confidence.values()) / len(self.confidence)
