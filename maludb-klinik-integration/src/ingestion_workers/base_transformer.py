from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from models.source_package import SourcePackage


class BaseTransformer(ABC):

    @abstractmethod
    def transform(self, raw_row: dict[str, Any]) -> SourcePackage:
        ...

    @abstractmethod
    def get_source_system(self) -> str:
        ...

    def can_handle(self, raw_row: dict[str, Any]) -> bool:
        return True
