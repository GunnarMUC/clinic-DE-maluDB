from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from .base_transformer import BaseTransformer


class KISTransformer(BaseTransformer):
    SOURCE_SYSTEM = "kis_oracle"

    def get_source_system(self) -> str:
        return self.SOURCE_SYSTEM

    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        resource_type = raw_row.get("resource_type", "Encounter")

        if resource_type == "Encounter":
            return self._transform_encounter(raw_row)
        elif resource_type == "Patient":
            return self._transform_patient(raw_row)
        else:
            return self._transform_generic(raw_row)

    def _transform_encounter(self, raw_row: dict[str, Any]) -> SourcePackage:
        fall_nr = raw_row.get("fall_nr", raw_row.get("encounter_id", ""))
        patient_id = raw_row.get("patient_id", "")
        station = raw_row.get("station", raw_row.get("department", ""))

        fhir_encounter = {
            "resourceType": "Encounter",
            "id": fall_nr,
            "status": raw_row.get("status", "in-progress"),
            "class": {"code": raw_row.get("class_code", "EMER")},
            "subject": {"reference": f"Patient/{patient_id}"},
            "period": {
                "start": raw_row.get("admission_time", raw_row.get("aufnahmezeit")),
                "end": raw_row.get("discharge_time"),
            },
            "serviceProvider": {"display": station},
        }

        if raw_row.get("diagnoses"):
            fhir_encounter["diagnosis"] = [
                {"condition": {"reference": f"Condition/{d}"}}
                for d in raw_row["diagnoses"]
            ]

        if raw_row.get("priority"):
            fhir_encounter["priority"] = {
                "coding": [{"code": raw_row["priority"]}]
            }

        department = "notaufnahme" if station in ("NA", "Notaufnahme") else station

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "hl7_fhir_adt",
            "source_time": raw_row.get("admission_time", raw_row.get("aufnahmezeit")),
            "content_bytes": fhir_encounter,
            "security_labels": {
                "department": department,
                "visibility": "clinical_staff",
            },
            "partition_membership": self._determine_partitions(fall_nr, station, raw_row),
            "source_reference": {
                "fall_nr": fall_nr,
                "patient_id": patient_id,
                "encounter_id": raw_row.get("encounter_id", fall_nr),
                "resource_type": "Encounter",
            },
            "retention_class": "clinical_30y",
        })

    def _transform_patient(self, raw_row: dict[str, Any]) -> SourcePackage:
        patient_id = raw_row.get("patient_id", "")
        fhir_patient = {
            "resourceType": "Patient",
            "id": patient_id,
            "active": raw_row.get("active", True),
            "birthDate": raw_row.get("birth_date"),
            "gender": raw_row.get("gender", "unknown"),
        }

        if raw_row.get("allergies"):
            fhir_patient["allergy"] = raw_row["allergies"]

        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "hl7_fhir_patient",
            "source_time": raw_row.get("recorded_time", raw_row.get("source_time")),
            "content_bytes": fhir_patient,
            "security_labels": {
                "department": "kis",
                "visibility": "clinical_staff",
            },
            "partition_membership": ["patient_data"],
            "source_reference": {
                "patient_id": patient_id,
                "resource_type": "Patient",
            },
            "retention_class": "clinical_30y",
        })

    def _transform_generic(self, raw_row: dict[str, Any]) -> SourcePackage:
        return SourcePackage.from_dict({
            "source_system": self.SOURCE_SYSTEM,
            "source_type": "hl7_fhir_generic",
            "source_time": raw_row.get("source_time", raw_row.get("recorded_time")),
            "content_bytes": raw_row.get("content", raw_row),
            "security_labels": {
                "department": "kis",
                "visibility": "clinical_staff",
            },
            "partition_membership": ["kis_generic"],
            "source_reference": raw_row.get("source_reference", {
                "resource_type": raw_row.get("resource_type", "Generic"),
            }),
            "retention_class": "clinical_30y",
        })

    @staticmethod
    def _determine_partitions(
        fall_nr: str, station: str, raw_row: dict[str, Any]
    ) -> list[str]:
        partitions = ["admission"]
        if fall_nr.startswith("E") or raw_row.get("class_code") == "EMER":
            partitions.append("emergency")
        if station in ("NA", "Notaufnahme"):
            partitions.append("notaufnahme")
        if station in ("ITS", "ICU", "Intensiv"):
            partitions.append("icu")
        if raw_row.get("surgery_planned"):
            partitions.append("surgery")
        return partitions
