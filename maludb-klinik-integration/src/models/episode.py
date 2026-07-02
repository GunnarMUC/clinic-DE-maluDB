from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class EpisodeObject:
    episode_name: str
    episode_type: str
    event_time: datetime
    valid_time_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    valid_time_end: datetime | None = None
    transaction_time_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    transaction_time_end: datetime | None = None
    source_package_ids: list[int] = field(default_factory=list)
    claim_ids: list[int] = field(default_factory=list)
    fact_ids: list[int] = field(default_factory=list)
    active_pool_id: str | None = None
    security_labels: dict[str, str] = field(default_factory=dict)
    partition_membership: list[str] = field(default_factory=list)
    stale_after: datetime | None = None
