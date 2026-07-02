import json
import pytest
from ingestion_workers.op_transformer import OPTransformer
from models.source_package import SourcePackage


class TestOPTransformer:
    @pytest.fixture
    def transformer(self):
        return OPTransformer()

    @pytest.fixture
    def op_data(self):
        return {
            "ops_code": "5-541.0",
            "ops_titel": "Explorative Laparotomie",
            "protokoll_text": "Milzexstirpation nach Milzruptur Grad IV",
            "durchfuehrung": "offen chirurgisch",
            "komplikationen": ["Blutverlust 1.2L", "transiente Hypotension"],
            "narkose_art": "ITN",
            "dauer_min": 95,
            "fall_nr": "M20260702001",
            "op_id": "OP-2026-0702-001",
            "op_ende": "2026-07-02T18:15:00+02:00",
            "checklist_items": ["Team-Time-Out", "Instrumentenzählung"],
            "instrumentation": ["Skalpell", "Klemmen", "Ligatur"],
            "surgical_team": ["dr_schmidt", "dr_mueller"],
            "outcome": "stabil",
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "op_mssql"

    def test_transform_basic(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_type == "freitext"
        assert pkg.content_hash is not None

    def test_transform_content(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        content = json.loads(pkg.content_bytes)
        assert content["op_code"] == "5-541.0"
        assert "Milzexstirpation" in content["protocol_text"]
        assert content["duration_min"] == 95

    def test_transform_with_complications(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        assert "complications" in pkg.partition_membership
        assert pkg.security_labels["visibility"] == "surgery_team"

    def test_transform_without_complications(self, transformer):
        data = {
            "ops_code": "5-001",
            "ops_titel": "Routineeingriff",
            "op_ende": "2026-07-02T17:00:00+02:00",
            "fall_nr": "M-001",
        }
        pkg = transformer.transform(data)
        assert "complications" not in pkg.partition_membership
        assert pkg.security_labels["visibility"] == "clinical_staff"

    def test_transform_abdominal_surgery_partition(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        assert "abdominal_surgery" in pkg.partition_membership

    def test_transform_major_surgery_partition(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        assert "major_surgery" in pkg.partition_membership

    def test_transform_source_reference(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        ref = pkg.source_reference
        assert ref["fall_nr"] == "M20260702001"
        assert ref["op_id"] == "OP-2026-0702-001"
        assert ref["op_code"] == "5-541.0"

    def test_transform_surgical_team(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        content = json.loads(pkg.content_bytes)
        assert "dr_schmidt" in content["surgical_team"]

    def test_transform_retention_class(self, transformer, op_data):
        pkg = transformer.transform(op_data)
        assert pkg.retention_class == "clinical_30y"

    def test_can_handle(self, transformer):
        assert transformer.can_handle({}) is True
