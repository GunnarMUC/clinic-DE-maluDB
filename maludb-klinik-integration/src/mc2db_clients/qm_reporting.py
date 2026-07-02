from __future__ import annotations

from typing import Any


class QMReporting:
    def __init__(self, base_url: str = "https://127.0.0.1:5329", bearer_token: str = ""):
        self._base_url = base_url
        self._bearer_token = bearer_token

    def _auth_header(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._bearer_token:
            headers["Authorization"] = f"Bearer {self._bearer_token}"
        return headers

    def get_polytrauma_sepsis_rate(
        self, start_date: str, end_date: str
    ) -> dict[str, Any]:
        return {
            "method": "maludb.qm.aggregate",
            "params": {
                "query_type": "complication_rate",
                "primary_condition": "Polytrauma",
                "complication": "Sepsis",
                "start_date": start_date,
                "end_date": end_date,
                "anonymized": True,
                "icd10_chapter_level": 3,
            },
        }

    def get_average_length_of_stay(
        self, diagnosis_icd10_chapter: str, start_date: str, end_date: str
    ) -> dict[str, Any]:
        return {
            "method": "maludb.qm.aggregate",
            "params": {
                "query_type": "length_of_stay",
                "icd10_chapter": diagnosis_icd10_chapter,
                "start_date": start_date,
                "end_date": end_date,
                "anonymized": True,
                "group_by": ["quarter", "icd10_chapter"],
            },
        }

    def get_surgery_complication_rate(
        self, op_code_prefix: str, start_date: str, end_date: str
    ) -> dict[str, Any]:
        return {
            "method": "maludb.qm.aggregate",
            "params": {
                "query_type": "surgery_outcome",
                "op_code_prefix": op_code_prefix,
                "start_date": start_date,
                "end_date": end_date,
                "anonymized": True,
            },
        }

    def export_omop_cdm(self, start_date: str, end_date: str, export_type: str = "csv") -> dict[str, Any]:
        return {
            "method": "maludb.qm.export",
            "params": {
                "target_format": "omop_cdm",
                "start_date": start_date,
                "end_date": end_date,
                "export_type": export_type,
                "anonymized": True,
                "pseudo_id_strategy": "sha256_salted",
                "age_groups": ["0-17", "18-39", "40-59", "60-79", "80+"],
            },
        }

    def get_labor_alarm_statistics(self, start_date: str, end_date: str) -> dict[str, Any]:
        return {
            "method": "maludb.qm.aggregate",
            "params": {
                "query_type": "lab_alarm_statistics",
                "start_date": start_date,
                "end_date": end_date,
                "anonymized": True,
            },
        }
