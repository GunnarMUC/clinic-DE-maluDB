from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class PACSTransformer(BaseTransformer):
    SOURCE_SYSTEM = "pacs_postgres"

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        metadata = {
            "study_uid": raw_row.get("study_uid", ""),
            "series_uid": raw_row.get("series_uid", ""),
            "modality": raw_row.get("modality", "CT"),
            "body_part": raw_row.get("body_part", ""),
            "contrast": raw_row.get("contrast", False),
            "report_text": raw_row.get("report_text", raw_row.get("befund_text", "")),
            "report_status": raw_row.get("report_status", raw_row.get("befund_status", "vorlaeufig")),
            "radiologist": raw_row.get("radiologist", raw_row.get("radiologe", "")),
            "pacs_url": raw_row.get("pacs_url", ""),
            "accession_number": raw_row.get("accession_number", ""),
            "study_description": raw_row.get("study_description", ""),
            "series_description": raw_row.get("series_description", ""),
            "image_count": raw_row.get("image_count"),
        }

        body_part = metadata["body_part"].lower()
        partitions = ["radiology"]
        if any(r in body_part for r in ("thorax", "chest", "abdomen", "pelvis")):
            partitions.append("trauma")
        if "head" in body_part or "brain" in body_part:
            partitions.append("neuro")

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "dicom_metadata",
            "source_time": raw_row.get("study_time", raw_row.get("source_time")),
            "content_bytes": metadata,
            "security_labels": {
                "department": "radiologie",
                "visibility": self._determine_visibility(raw_row, metadata),
            },
            "partition_membership": partitions,
            "source_reference": {
                "study_uid": metadata["study_uid"],
                "series_uid": metadata["series_uid"],
                "fall_nr": raw_row.get("fall_nr", ""),
                "accession_number": metadata["accession_number"],
            },
            "retention_class": "clinical_30y",
        })

    @staticmethod
    def _determine_visibility(raw_row: dict[str, Any], metadata: dict[str, Any]) -> str:
        if raw_row.get("urgency") == "emergency":
            return "trauma_team"
        if metadata.get("report_status") in ("final", "freigegeben"):
            return "clinical_staff"
        return "radiology_staff"
