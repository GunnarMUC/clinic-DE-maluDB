from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Claim:
    subject: str
    verb: str
    predicate: dict[str, Any] = field(default_factory=dict)
    object_value: str | None = None
    source_package_id: int | None = None
    confidence: dict[str, float] = field(default_factory=dict)
    review_status: str = "unverified"
    valid_time_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    valid_time_end: datetime | None = None
    transaction_time_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    statement_text: str | None = None

    @property
    def aggregate_confidence(self) -> float:
        if not self.confidence:
            return 0.0
        return sum(self.confidence.values()) / len(self.confidence)
