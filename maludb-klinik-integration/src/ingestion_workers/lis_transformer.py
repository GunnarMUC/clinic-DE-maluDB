from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class LISTransformer(BaseTransformer):
    SOURCE_SYSTEM = "lis_db2"

    ABNORMAL_FLAGS = {"H", "L", "*", "HH", "LL", "A", "AA"}

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        content = {
            "parameter": raw_row.get("parameter_name", ""),
            "value": raw_row.get("value", raw_row.get("wert")),
            "unit": raw_row.get("unit", raw_row.get("einheit", "")),
            "reference_range": raw_row.get("reference_range", raw_row.get("ref_bereich", "")),
            "flag": raw_row.get("flag", ""),
            "material": raw_row.get("material", ""),
            "method": raw_row.get("method", raw_row.get("verfahren", "")),
            "order_number": raw_row.get("order_number", raw_row.get("auftrags_nr", "")),
        }

        flag = content["flag"]
        is_abnormal = flag.upper() in self.ABNORMAL_FLAGS

        partitions = ["laboratory"]
        if is_abnormal:
            partitions.append("abnormal_lab")

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "astm",
            "source_time": raw_row.get("measurement_time", raw_row.get("messzeit")),
            "content_bytes": content,
            "security_labels": {
                "department": "labor",
                "visibility": "clinical_staff" if is_abnormal else "staff",
            },
            "partition_membership": partitions,
            "source_reference": {
                "fall_nr": raw_row.get("fall_nr", ""),
                "order_number": content["order_number"],
                "sample_id": raw_row.get("sample_id", raw_row.get("probe_id", "")),
                "parameter": content["parameter"],
            },
            "retention_class": "clinical_30y",
        })
