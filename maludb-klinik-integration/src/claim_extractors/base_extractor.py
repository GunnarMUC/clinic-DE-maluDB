from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from models.source_package import SourcePackage
from models.claim import Claim
from llm_gateway.provider import LLMProvider


class BaseClaimExtractor(ABC):

    def __init__(self, provider: LLMProvider):
        self._provider = provider

    @abstractmethod
    def extract(self, source_package: SourcePackage) -> list[Claim]:
        ...

    def extract_and_validate(self, source_package: SourcePackage) -> list[Claim]:
        claims = self.extract(source_package)
        for claim in claims:
            claim.source_package_id = 0
            if claim.review_status == "unverified" and claim.aggregate_confidence >= 0.95:
                claim.review_status = "auto_verified"
        return claims
