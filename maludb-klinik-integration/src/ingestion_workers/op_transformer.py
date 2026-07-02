from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class OPTransformer(BaseTransformer):
    SOURCE_SYSTEM = "op_mssql"

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        content = {
            "op_code": raw_row.get("op_code", raw_row.get("ops_code", "")),
            "op_title": raw_row.get("op_title", raw_row.get("ops_titel", "")),
            "protocol_text": raw_row.get("protocol_text", raw_row.get("protokoll_text", "")),
            "execution": raw_row.get("execution", raw_row.get("durchfuehrung", "")),
            "complications": raw_row.get("complications", raw_row.get("komplikationen")),
            "anesthesia": raw_row.get("anesthesia", raw_row.get("narkose_art", "")),
            "duration_min": raw_row.get("duration_min", raw_row.get("dauer_min")),
            "checklist_items": raw_row.get("checklist_items", []),
            "instrumentation": raw_row.get("instrumentation", []),
            "surgical_team": raw_row.get("surgical_team", []),
            "outcome": raw_row.get("outcome"),
        }

        has_complications = bool(content["complications"])

        partitions = ["surgery"]
        if has_complications:
            partitions.append("complications")
        if content["op_code"] and content["op_code"].startswith(("5-54", "5-53")):
            partitions.append("abdominal_surgery")
        if content["anesthesia"] in ("ITN", "Intubationsnarkose"):
            partitions.append("major_surgery")

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "freitext",
            "source_time": raw_row.get("op_end", raw_row.get("op_ende")),
            "content_bytes": content,
            "security_labels": {
                "department": "op_management",
                "visibility": "surgery_team" if has_complications else "clinical_staff",
            },
            "partition_membership": partitions,
            "source_reference": {
                "fall_nr": raw_row.get("fall_nr", ""),
                "op_id": raw_row.get("op_id", ""),
                "op_code": content["op_code"],
            },
            "retention_class": "clinical_30y",
        })
