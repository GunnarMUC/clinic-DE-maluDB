from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _normalize_content(content: bytes) -> bytes:
    try:
        obj = json.loads(content.decode("utf-8"))
        normalized = json.dumps(obj, sort_keys=True, separators=(",", ":"))
        return normalized.encode("utf-8")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return content


def _compute_sha256(content: bytes) -> bytes:
    return hashlib.sha256(content).digest()


def _parse_datetime(value) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError(f"Cannot parse datetime from {type(value).__name__}: {value}")
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        pass
    for fmt in (
        "%Y-%m-%d %H:%M:%S%z",
        "%Y-%m-%d %H:%M:%S",
        "%d.%m.%Y %H:%M",
    ):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"Unknown datetime format: {value}")


@dataclass
class SourcePackage:
    source_system: str
    source_type: str
    source_time: datetime
    capture_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    content_hash: bytes = field(default=b"")
    retention_class: str = "clinical_30y"
    legal_hold: bool = False
    security_labels: dict[str, str] = field(default_factory=dict)
    partition_membership: list[str] = field(default_factory=list)
    source_reference: dict[str, Any] = field(default_factory=dict)
    _content: bytes = field(default=b"", repr=False)

    @property
    def content_bytes(self) -> bytes:
        return self._content

    @content_bytes.setter
    def content_bytes(self, value: bytes) -> None:
        self._content = value
        self.content_hash = _compute_sha256(_normalize_content(value))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourcePackage:
        content_bytes: bytes
        raw_content = data.get("content_bytes")
        if isinstance(raw_content, dict):
            content_bytes = json.dumps(raw_content, sort_keys=True).encode("utf-8")
        elif isinstance(raw_content, str):
            content_bytes = raw_content.encode("utf-8")
        elif isinstance(raw_content, bytes):
            content_bytes = raw_content
        else:
            content_bytes = json.dumps(raw_content or {}).encode("utf-8")

        source_time = _parse_datetime(data["source_time"])
        capture_time = _parse_datetime(data.get("capture_time")) if data.get("capture_time") else datetime.now(timezone.utc)

        pkg = cls(
            source_system=data["source_system"],
            source_type=data["source_type"],
            source_time=source_time,
            capture_time=capture_time,
            retention_class=data.get("retention_class", "clinical_30y"),
            legal_hold=data.get("legal_hold", False),
            security_labels=data.get("security_labels", {}),
            partition_membership=data.get("partition_membership", []),
            source_reference=data.get("source_reference", {}),
        )
        pkg.content_bytes = content_bytes
        return pkg

    def is_duplicate_of(self, other: SourcePackage) -> bool:
        return self.content_hash == other.content_hash

    def to_db_row(self) -> dict[str, Any]:
        return {
            "source_system": self.source_system,
            "source_type": self.source_type,
            "source_time": self.source_time,
            "capture_time": self.capture_time,
            "content_hash": self.content_hash,
            "content_bytes": self._content,
            "retention_class": self.retention_class,
            "legal_hold": self.legal_hold,
            "security_labels": self.security_labels,
            "partition_membership": self.partition_membership,
            "source_reference": self.source_reference,
        }
