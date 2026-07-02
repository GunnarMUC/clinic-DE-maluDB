from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class WearablesAdapter(BaseTransformer):
    SOURCE_SYSTEM = "wearables_influxdb"

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        alarm_type = raw_row.get("alarm_type", "unknown")
        severity = raw_row.get("severity", "warning")

        content = {
            "alarm_type": alarm_type,
            "severity": severity,
            "parameter": raw_row.get("parameter", ""),
            "current_value": raw_row.get("current_value", raw_row.get("wert")),
            "threshold": raw_row.get("threshold"),
            "device_id": raw_row.get("device_id", ""),
            "device_type": raw_row.get("device_type", ""),
            "measurement_unit": raw_row.get("measurement_unit", ""),
            "trend_direction": raw_row.get("trend_direction"),
            "acknowledged": raw_row.get("acknowledged", False),
            "acknowledged_by": raw_row.get("acknowledged_by"),
        }

        visibility = "trauma_team" if severity == "critical" else "clinical_staff"

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "alarm_event",
            "source_time": raw_row.get("alarm_time", raw_row.get("source_time")),
            "content_bytes": content,
            "security_labels": {
                "department": "notaufnahme",
                "visibility": visibility,
            },
            "partition_membership": ["wearables", "monitoring"],
            "source_reference": {
                "fall_nr": raw_row.get("fall_nr", ""),
                "device_id": content["device_id"],
                "alarm_id": raw_row.get("alarm_id", ""),
            },
            "retention_class": "research_10y",
        })
