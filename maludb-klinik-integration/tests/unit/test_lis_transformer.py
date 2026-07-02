import json
import pytest
from ingestion_workers.lis_transformer import LISTransformer
from models.source_package import SourcePackage


class TestLISTransformer:
    @pytest.fixture
    def transformer(self):
        return LISTransformer()

    @pytest.fixture
    def labor_data(self):
        return {
            "fall_nr": "M20260702001",
            "auftrags_nr": "LAB-2026-0702-0042",
            "probe_id": "P-4221",
            "messzeit": "2026-07-02T16:15:00+02:00",
            "parameter_name": "Haemoglobin",
            "wert": 8.2,
            "einheit": "g/dL",
            "ref_bereich": "12.0-16.0",
            "flag": "L",
            "material": "Vollblut",
            "verfahren": "Photometrie",
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "lis_db2"

    def test_transform_basic(self, transformer, labor_data):
        pkg = transformer.transform(labor_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_type == "astm"
        assert pkg.content_hash is not None

    def test_transform_content(self, transformer, labor_data):
        pkg = transformer.transform(labor_data)
        content = json.loads(pkg.content_bytes)
        assert content["parameter"] == "Haemoglobin"
        assert content["value"] == 8.2
        assert content["unit"] == "g/dL"
        assert content["flag"] == "L"

    def test_transform_abnormal_partition(self, transformer, labor_data):
        pkg = transformer.transform(labor_data)
        assert "abnormal_lab" in pkg.partition_membership
        assert "laboratory" in pkg.partition_membership

    def test_transform_normal_partition(self, transformer):
        data = {
            "fall_nr": "M000",
            "messzeit": "2026-07-02T16:00:00+02:00",
            "parameter_name": "Glucose",
            "wert": 95,
            "einheit": "mg/dL",
            "ref_bereich": "70-110",
            "flag": "",
        }
        pkg = transformer.transform(data)
        assert "abnormal_lab" not in pkg.partition_membership
        assert "laboratory" in pkg.partition_membership

    def test_transform_abnormal_visibility(self, transformer, labor_data):
        pkg = transformer.transform(labor_data)
        assert pkg.security_labels["visibility"] == "clinical_staff"

    def test_transform_normal_visibility(self, transformer):
        data = {
            "fall_nr": "M000",
            "messzeit": "2026-07-02T16:00:00+02:00",
            "parameter_name": "Glucose",
            "wert": 95,
            "flag": "",
        }
        pkg = transformer.transform(data)
        assert pkg.security_labels["visibility"] == "staff"

    def test_transform_source_reference(self, transformer, labor_data):
        pkg = transformer.transform(labor_data)
        ref = pkg.source_reference
        assert ref["fall_nr"] == "M20260702001"
        assert ref["order_number"] == "LAB-2026-0702-0042"

    def test_transform_critical_high(self, transformer):
        data = {
            "fall_nr": "M-001",
            "messzeit": "2026-07-02T16:00:00+02:00",
            "parameter_name": "Troponin",
            "wert": 5.5,
            "einheit": "ng/mL",
            "ref_bereich": "<0.04",
            "flag": "H",
        }
        pkg = transformer.transform(data)
        assert "abnormal_lab" in pkg.partition_membership

    def test_transform_from_fixture(self, transformer):
        with open("tests/fixtures/sample_laborwert.json") as f:
            data = json.load(f)
        pkg = transformer.transform(data)
        assert pkg.source_system == "lis_db2"
        content = json.loads(pkg.content_bytes)
        assert content["parameter"] == "Haemoglobin"
        assert content["flag"] == "L"

    def test_transform_retention_class(self, transformer, labor_data):
        pkg = transformer.transform(labor_data)
        assert pkg.retention_class == "clinical_30y"

    def test_transform_idempotent(self, transformer, labor_data):
        pkg1 = transformer.transform(labor_data)
        pkg2 = transformer.transform(labor_data)
        assert pkg1.content_hash == pkg2.content_hash
