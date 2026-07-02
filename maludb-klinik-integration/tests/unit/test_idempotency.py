import json
import pytest
from ingestion_workers.idempotency import (
    IdempotencyChecker,
    InMemoryIdempotencyStore,
)
from models.source_package import SourcePackage


class TestInMemoryIdempotencyStore:
    @pytest.fixture
    def store(self):
        return InMemoryIdempotencyStore()

    @pytest.mark.asyncio
    async def test_exists_returns_false_initially(self, store):
        assert await store.exists(b"test") is False

    @pytest.mark.asyncio
    async def test_exists_returns_true_after_mark(self, store):
        await store.mark_seen(b"test")
        assert await store.exists(b"test") is True

    @pytest.mark.asyncio
    async def test_different_hash_is_not_seen(self, store):
        await store.mark_seen(b"hash1")
        assert await store.exists(b"hash2") is False


class TestIdempotencyChecker:
    @pytest.fixture
    def store(self):
        return InMemoryIdempotencyStore()

    @pytest.fixture
    def checker(self, store):
        return IdempotencyChecker(store)

    @pytest.fixture
    def sample_package(self):
        return SourcePackage.from_dict({
            "source_system": "test",
            "source_type": "test",
            "source_time": "2026-07-02T15:25:00+02:00",
            "content_bytes": {"test": "data"},
        })

    @pytest.mark.asyncio
    async def test_first_check_is_not_duplicate(self, checker, sample_package):
        assert await checker.check_and_mark(sample_package) is False

    @pytest.mark.asyncio
    async def test_second_check_is_duplicate(self, checker, sample_package):
        await checker.check_and_mark(sample_package)
        assert await checker.check_and_mark(sample_package) is True

    @pytest.mark.asyncio
    async def test_is_duplicate_before_mark(self, checker, sample_package):
        assert await checker.is_duplicate(sample_package) is False

    @pytest.mark.asyncio
    async def test_is_duplicate_after_mark(self, checker, sample_package):
        await checker.check_and_mark(sample_package)
        assert await checker.is_duplicate(sample_package) is True

    def test_compute_content_hash(self, checker):
        h1 = checker.compute_content_hash(b"test")
        h2 = checker.compute_content_hash(b"test")
        h3 = checker.compute_content_hash(b"other")
        assert h1 == h2
        assert h1 != h3
        assert len(h1) == 32

    @pytest.mark.asyncio
    async def test_different_packages_not_duplicate(self, checker):
        pkg1 = SourcePackage.from_dict({
            "source_system": "test",
            "source_type": "test",
            "source_time": "2026-07-02T15:25:00+02:00",
            "content_bytes": {"id": 1},
        })
        pkg2 = SourcePackage.from_dict({
            "source_system": "test",
            "source_type": "test",
            "source_time": "2026-07-02T15:25:00+02:00",
            "content_bytes": {"id": 2},
        })
        assert await checker.check_and_mark(pkg1) is False
        assert await checker.check_and_mark(pkg2) is False
