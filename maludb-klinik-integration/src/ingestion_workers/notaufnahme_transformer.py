from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class NotaufnahmeTransformer(BaseTransformer):
    SOURCE_SYSTEM = "notaufnahme_pg"

    TRIAGE_VISIBILITY_MAP: dict[str, str] = {
        "red": "trauma_team",
        "yellow": "emergency_staff",
        "green": "emergency_staff",
        "blue": "staff",
    }

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        patient_id = raw_row.get("patient_id")
        fall_nr = raw_row.get("fall_nr", "")
        if not patient_id:
            patient_id = f"ANONYM_{fall_nr}"

        triage_level = raw_row.get("triage_level", "green")
        visibility = self.TRIAGE_VISIBILITY_MAP.get(triage_level, "staff")

        content = {
            "patient_id": patient_id,
            "fall_nr": fall_nr,
            "triage_level": triage_level,
            "chief_complaint": raw_row.get("chief_complaint", ""),
            "vitals": {
                "bp": raw_row.get("bp", ""),
                "hr": raw_row.get("hr"),
                "spo2": raw_row.get("spo2"),
                "rr": raw_row.get("rr"),
            },
            "suspected_diagnoses": raw_row.get("suspected_diagnoses", []),
            "anamnesis": raw_row.get("anamnesis", ""),
        }

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "freitext",
            "source_time": raw_row.get("triage_time", raw_row.get("source_time")),
            "content_bytes": content,
            "security_labels": {
                "department": "notaufnahme",
                "visibility": visibility,
            },
            "partition_membership": ["trauma"] if triage_level in ("red", "yellow") else ["emergency"],
            "source_reference": {
                "fall_nr": fall_nr,
                "patient_id": patient_id,
                "bay": raw_row.get("bay"),
            },
            "retention_class": "clinical_30y",
        })
