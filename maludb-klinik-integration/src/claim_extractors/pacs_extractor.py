from __future__ import annotations

import json
import re
from typing import Any

from models.source_package import SourcePackage
from models.claim import Claim
from llm_gateway.provider import LLMProvider
from .base_extractor import BaseClaimExtractor


REPORT_EXTRACTION_PROMPT = """\
Extrahiere aus dem folgenden radiologischen Befund ALLE medizinischen Aussagen.
Gib die Antwort als JSON-Array mit SVO-Tripeln.

Format:
[{"subject": "Patient", "verb": "indicates", "object": "Milzruptur",
  "predicate": {"location": "Milz", "severity": "akut"},
  "confidence": {"extraction": 0.95}}]

Erforderliche Verben: indicates, reveals, rules_out, recommends, shows.

Befund:
{report_text}
"""


class PACSExtractor(BaseClaimExtractor):

    ANATOMY_PATTERNS = {
        "Milz": ["Milzruptur", "Milzhämatom", "Milzverletzung", "Milzlazeration"],
        "Leber": ["Leberruptur", "Leberhämatom", "Leberverletzung"],
        "Niere": ["Nierenruptur", "Nierenhämatom", "Nierenverletzung"],
        "Lunge": ["Pneumothorax", "Lungenkontusion", "Hämatothorax", "Lungenembolie"],
        "Becken": ["Beckenringfraktur", "Beckenfraktur", "Beckenschaufelfraktur"],
        "Thorax": ["Thoraxprellung", "Rippenfraktur", "Sternumfraktur"],
        "Wirbelsäule": ["Wirbelfraktur", "Wirbelkörperfraktur"],
        "Schädel": ["Schädelfraktur", "Hirnblutung", "Schädelhirntrauma"],
    }

    FINDING_PATTERNS = re.compile(
        r"(?P<finding>"
        r"Milzruptur|Milzhämatom|Milzlazeration|"
        r"Leberruptur|Leberhämatom|"
        r"Pneumothorax|Hämatothorax|Lungenkontusion|Rippenfraktur|Thoraxprellung|"
        r"Beckenringfraktur|Beckenfraktur|"
        r"Fraktur|Hämatom|Ruptur|Lazeration|Kontusion|Prellung|Blutung"
        r")",
        re.IGNORECASE,
    )

    def extract(self, source_package: SourcePackage) -> list[Claim]:
        report_text = self._extract_report_text(source_package)
        if not report_text:
            return []

        try:
            llm_claims = self._provider.extract_claims(source_package)
            if llm_claims:
                return llm_claims
        except Exception:
            pass

        claims = self._rule_based_extraction(report_text, source_package)
        return claims

    def _extract_report_text(self, source_package: SourcePackage) -> str:
        content_bytes = source_package.content_bytes
        try:
            obj = json.loads(content_bytes.decode("utf-8"))
            return obj.get("report_text") or obj.get("befund_text") or ""
        except (json.JSONDecodeError, UnicodeDecodeError):
            return content_bytes.decode("utf-8", errors="replace")

    def _rule_based_extraction(
        self, report_text: str, source_package: SourcePackage
    ) -> list[Claim]:
        claims: list[Claim] = []
        fall_nr = source_package.source_reference.get("fall_nr", "")

        for match in self.FINDING_PATTERNS.finditer(report_text):
            finding = match.group("finding")

            location = "unknown"
            for organ, patterns in self.ANATOMY_PATTERNS.items():
                if any(p.lower() in finding.lower() for p in patterns) or organ.lower() in report_text.lower():
                    location = organ
                    break

            claims.append(Claim(
                subject=f"Patient_{fall_nr}",
                verb="indicates",
                predicate={"finding": finding, "location": location, "source": "radiology_report"},
                object_value=finding,
                confidence={"extraction": 0.85, "source": 0.90},
                statement_text=f"{finding} in {location}",
            ))

        return claims
