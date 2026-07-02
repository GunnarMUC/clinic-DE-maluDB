import json
import pytest
from models.source_package import SourcePackage, _compute_sha256, _normalize_content


class TestSourcePackage:
    def test_from_dict_basic(self):
        data = {
            "source_system": "notaufnahme_pg",
            "source_type": "freitext",
            "source_time": "2026-07-02T15:25:00+02:00",
            "content_bytes": {"triage_level": "red", "chief_complaint": "Polytrauma"},
        }
        pkg = SourcePackage.from_dict(data)
        assert pkg.source_system == "notaufnahme_pg"
        assert pkg.source_type == "freitext"
        assert pkg.retention_class == "clinical_30y"
        assert pkg.legal_hold is False
        assert pkg.content_hash is not None
        assert len(pkg.content_hash) == 32

    def test_from_dict_with_string_content(self):
        data = {
            "source_system": "test",
            "source_type": "text",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": "plain text content",
        }
        pkg = SourcePackage.from_dict(data)
        assert pkg.content_bytes == b"plain text content"
        assert len(pkg.content_hash) == 32

    def test_from_dict_with_bytes_content(self):
        data = {
            "source_system": "test",
            "source_type": "binary",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": b"binary data",
        }
        pkg = SourcePackage.from_dict(data)
        assert pkg.content_bytes == b"binary data"

    def test_from_dict_json_content_stable_hash(self):
        data1 = {
            "source_system": "test",
            "source_type": "json",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {"b": 2, "a": 1},
        }
        data2 = {
            "source_system": "test",
            "source_type": "json",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {"a": 1, "b": 2},
        }
        pkg1 = SourcePackage.from_dict(data1)
        pkg2 = SourcePackage.from_dict(data2)
        assert pkg1.content_hash == pkg2.content_hash

    def test_is_duplicate_same_hash(self):
        data = {
            "source_system": "test",
            "source_type": "json",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {"key": "value"},
        }
        pkg1 = SourcePackage.from_dict(data)
        pkg2 = SourcePackage.from_dict(data)
        assert pkg1.is_duplicate_of(pkg2)

    def test_is_duplicate_different_hash(self):
        pkg1 = SourcePackage.from_dict({
            "source_system": "test",
            "source_type": "json",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {"key": "value1"},
        })
        pkg2 = SourcePackage.from_dict({
            "source_system": "test",
            "source_type": "json",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {"key": "value2"},
        })
        assert not pkg1.is_duplicate_of(pkg2)

    def test_to_db_row(self):
        data = {
            "source_system": "notaufnahme_pg",
            "source_type": "freitext",
            "source_time": "2026-07-02T15:25:00+02:00",
            "content_bytes": {"test": True},
            "security_labels": {"department": "notaufnahme"},
        }
        pkg = SourcePackage.from_dict(data)
        row = pkg.to_db_row()
        assert row["source_system"] == "notaufnahme_pg"
        assert row["content_hash"] is not None
        assert row["content_bytes"] is not None
        assert row["security_labels"] == {"department": "notaufnahme"}

    def test_default_values(self):
        data = {
            "source_system": "test",
            "source_type": "test",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {},
        }
        pkg = SourcePackage.from_dict(data)
        assert pkg.retention_class == "clinical_30y"
        assert pkg.legal_hold is False
        assert pkg.security_labels == {}
        assert pkg.partition_membership == []
        assert pkg.source_reference == {}

    def test_content_setter_updates_hash(self):
        data = {
            "source_system": "test",
            "source_type": "test",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {},
        }
        pkg = SourcePackage.from_dict(data)
        old_hash = pkg.content_hash
        pkg.content_bytes = b'{"new": "content"}'
        new_hash = pkg.content_hash
        assert old_hash != new_hash
        assert len(new_hash) == 32

    def test_normalize_content_json(self):
        content = b'{"b":2,"a":1}'
        normalized = _normalize_content(content)
        obj = json.loads(normalized)
        assert list(obj.keys()) == ["a", "b"]

    def test_normalize_content_binary(self):
        content = b"\x00\x01\x02not json"
        normalized = _normalize_content(content)
        assert normalized == content

    def test_compute_sha256(self):
        h = _compute_sha256(b"test")
        assert len(h) == 32
        assert h != _compute_sha256(b"different")
