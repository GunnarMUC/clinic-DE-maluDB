from __future__ import annotations

import hashlib
from typing import Protocol, runtime_checkable

from models.source_package import SourcePackage


@runtime_checkable
class IdempotencyStore(Protocol):
    async def exists(self, content_hash: bytes) -> bool:
        ...

    async def mark_seen(self, content_hash: bytes) -> None:
        ...


class InMemoryIdempotencyStore:
    def __init__(self):
        self._seen: set[bytes] = set()

    async def exists(self, content_hash: bytes) -> bool:
        return content_hash in self._seen

    async def mark_seen(self, content_hash: bytes) -> None:
        self._seen.add(content_hash)


class IdempotencyChecker:
    def __init__(self, store: IdempotencyStore):
        self._store = store

    async def is_duplicate(self, source_package: SourcePackage) -> bool:
        return await self._store.exists(source_package.content_hash)

    async def check_and_mark(self, source_package: SourcePackage) -> bool:
        if await self.is_duplicate(source_package):
            return True
        await self._store.mark_seen(source_package.content_hash)
        return False

    @staticmethod
    def compute_content_hash(content_bytes: bytes) -> bytes:
        return hashlib.sha256(content_bytes).digest()
