from __future__ import annotations

import json
from typing import Any

from models.source_package import SourcePackage
from models.claim import Claim
from .base_extractor import BaseClaimExtractor


TREND_THRESHOLD = 0.20


class LISExtractor(BaseClaimExtractor):

    CRITICAL_PARAMETERS: dict[str, dict[str, float]] = {
        "Haemoglobin": {"low": 7.0, "high": 20.0},
        "Leukozyten": {"low": 1.0, "high": 50.0},
        "Thrombozyten": {"low": 30, "high": 1000},
        "INR": {"low": 0.8, "high": 4.0},
        "Kreatinin": {"low": 0.0, "high": 5.0},
        "CRP": {"low": 0.0, "high": 200.0},
        "Troponin": {"low": 0.0, "high": 1.0},
        "Laktat": {"low": 0.0, "high": 5.0},
    }

    def extract(self, source_package: SourcePackage) -> list[Claim]:
        content = self._parse_content(source_package)
        if not content:
            return []

        claims: list[Claim] = []
        fall_nr = source_package.source_reference.get("fall_nr", "")
        patient_id = source_package.source_reference.get("patient_id", f"Patient_{fall_nr}")
        parameter = content.get("parameter", "")
        value = content.get("value")
        ref_range = content.get("reference_range", "")
        flag = content.get("flag", "")

        if flag and flag.upper() in {"H", "L", "*", "HH", "LL", "A", "AA"}:
            claims.append(self._create_claim(
                patient_id, parameter, value, ref_range, flag, fall_nr
            ))

        if critical := self._check_critical(parameter, value):
            claims.append(critical)

        return claims

    def extract_with_trend(
        self, source_package: SourcePackage, historical_values: list[dict[str, Any]]
    ) -> list[Claim]:
        claims = self.extract(source_package)
        content = self._parse_content(source_package)
        if not content or not historical_values:
            return claims

        parameter = content.get("parameter", "")
        current_value = content.get("value")
        if not isinstance(current_value, (int, float)):
            return claims
        current_value = float(current_value)

        previous = historical_values[-1]
        prev_value = previous.get("value")
        if not isinstance(prev_value, (int, float)):
            return claims
        prev_value = float(prev_value)

        if prev_value != 0:
            delta_pct = abs(current_value - prev_value) / abs(prev_value)
            if delta_pct >= TREND_THRESHOLD:
                fall_nr = source_package.source_reference.get("fall_nr", "")
                direction = "rising" if current_value > prev_value else "falling"
                claims.append(Claim(
                    subject=f"Patient_{fall_nr}",
                    verb="indicates",
                    predicate={
                        "parameter": parameter,
                        "current": current_value,
                        "previous": prev_value,
                        "delta_percent": round(delta_pct * 100, 1),
                        "direction": direction,
                    },
                    object_value=f"{parameter}_trend_{direction}",
                    confidence={"extraction": 1.0, "source": 0.95},
                    statement_text=f"{parameter} {direction} from {prev_value} to {current_value}",
                ))

        return claims

    @staticmethod
    def _parse_content(source_package: SourcePackage) -> dict[str, Any] | None:
        content_bytes = source_package.content_bytes
        try:
            obj = json.loads(content_bytes.decode("utf-8"))
            if isinstance(obj, dict):
                return obj
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
        return None

    def _create_claim(
        self, patient_id: str, parameter: str, value: Any,
        ref_range: str, flag: str, fall_nr: str,
    ) -> Claim:
        return Claim(
            subject=patient_id,
            verb="indicates",
            predicate={
                "parameter": parameter,
                "value": value,
                "reference_range": ref_range,
                "severity": "abnormal",
                "flag": flag,
            },
            object_value=f"{parameter}_{flag}",
            confidence={"extraction": 1.0, "source": 0.95},
            statement_text=f"{parameter} abnormal: {value} (ref: {ref_range})",
        )

    def _check_critical(self, parameter: str, value: Any) -> Claim | None:
        if parameter not in self.CRITICAL_PARAMETERS:
            return None
        if not isinstance(value, (int, float)):
            return None
        value = float(value)
        thresholds = self.CRITICAL_PARAMETERS[parameter]
        if value < thresholds["low"]:
            return Claim(
                subject="LabAlertSystem",
                verb="indicates",
                predicate={"parameter": parameter, "value": value, "severity": "critical_low"},
                object_value=f"{parameter}_critical_low",
                confidence={"extraction": 1.0},
                statement_text=f"CRITICAL: {parameter} {value} below threshold {thresholds['low']}",
            )
        if value > thresholds["high"]:
            return Claim(
                subject="LabAlertSystem",
                verb="indicates",
                predicate={"parameter": parameter, "value": value, "severity": "critical_high"},
                object_value=f"{parameter}_critical_high",
                confidence={"extraction": 1.0},
                statement_text=f"CRITICAL: {parameter} {value} above threshold {thresholds['high']}",
            )
"""LIS claim extractor for laboratory values."""
