from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class PathologieTransformer(BaseTransformer):
    SOURCE_SYSTEM = "pathologie_api"

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        report_type = raw_row.get("report_type", raw_row.get("befundart", "histology"))

        content = {
            "report_type": report_type,
            "organ": raw_row.get("organ", ""),
            "tumor_type": raw_row.get("tumor_type", raw_row.get("tumor_typ", "")),
            "grading": raw_row.get("grading"),
            "tnm_t": raw_row.get("tnm_t"),
            "tnm_n": raw_row.get("tnm_n"),
            "tnm_m": raw_row.get("tnm_m"),
            "r_status": raw_row.get("r_status"),
            "lymph_nodes": raw_row.get("lymph_nodes", raw_row.get("lymphknoten")),
            "ihc_markers": raw_row.get("ihc_markers", raw_row.get("ihc", {})),
            "molecular_pathology": raw_row.get("molecular_pathology", {}),
            "report_text": raw_row.get("report_text", raw_row.get("text", "")),
            "diagnosis": raw_row.get("diagnosis", ""),
            "accession_number": raw_row.get("accession_number", raw_row.get("eingangs_nr", "")),
            "pathologist": raw_row.get("pathologist", ""),
            "report_date": raw_row.get("report_date", raw_row.get("befund_datum")),
        }

        partitions = ["pathology"]
        if content["tumor_type"]:
            partitions.append("oncology")
        tnm_m = (content.get("tnm_m") or "").upper()
        if tnm_m and ("M1" in tnm_m or tnm_m == "1"):
            partitions.append("metastatic")

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "freitext",
            "source_time": raw_row.get("report_date", raw_row.get("befund_datum")),
            "content_bytes": content,
            "security_labels": {
                "department": "pathologie",
                "visibility": "clinical_staff",
            },
            "partition_membership": partitions,
            "source_reference": {
                "fall_nr": raw_row.get("fall_nr", ""),
                "accession_number": content["accession_number"],
                "organ": content["organ"],
            },
            "retention_class": "clinical_30y",
        })
