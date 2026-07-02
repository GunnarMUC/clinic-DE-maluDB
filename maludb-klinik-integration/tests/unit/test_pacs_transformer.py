import json
import pytest
from ingestion_workers.pacs_transformer import PACSTransformer
from models.source_package import SourcePackage


class TestPACSTransformer:
    @pytest.fixture
    def transformer(self):
        return PACSTransformer()

    @pytest.fixture
    def pacs_data(self):
        return {
            "study_uid": "1.2.840.113619.2.55.3.2831164357.1234",
            "series_uid": "1.2.840.113619.2.55.3.2831164358.5678",
            "modality": "CT",
            "body_part": "CHEST,ABDOMEN",
            "contrast": True,
            "report_text": "CT Thorax/Abdomen: Milzruptur mit perisplenischem Hämatom. Beckenringfraktur Typ C.",
            "report_status": "vorlaeufig",
            "radiologist": "dr_mueller",
            "fall_nr": "M20260702001",
            "study_time": "2026-07-02T15:30:00+02:00",
            "accession_number": "ACC-12345",
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "pacs_postgres"

    def test_transform_basic(self, transformer, pacs_data):
        pkg = transformer.transform(pacs_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_system == "pacs_postgres"
        assert pkg.source_type == "dicom_metadata"
        assert pkg.content_hash is not None

    def test_transform_security_labels(self, transformer, pacs_data):
        pkg = transformer.transform(pacs_data)
        assert pkg.security_labels["department"] == "radiologie"
        assert "visibility" in pkg.security_labels

    def test_transform_emergency_visibility(self, transformer, pacs_data):
        pacs_data["urgency"] = "emergency"
        pkg = transformer.transform(pacs_data)
        assert pkg.security_labels["visibility"] == "trauma_team"

    def test_transform_final_report_visibility(self, transformer, pacs_data):
        pacs_data["report_status"] = "final"
        pkg = transformer.transform(pacs_data)
        assert pkg.security_labels["visibility"] == "clinical_staff"

    def test_transform_content_contains_metadata(self, transformer, pacs_data):
        pkg = transformer.transform(pacs_data)
        content = json.loads(pkg.content_bytes)
        assert content["study_uid"] == pacs_data["study_uid"]
        assert content["modality"] == "CT"
        assert content["contrast"] is True
        assert "Milzruptur" in content["report_text"]

    def test_transform_source_reference(self, transformer, pacs_data):
        pkg = transformer.transform(pacs_data)
        ref = pkg.source_reference
        assert ref["study_uid"] == pacs_data["study_uid"]
        assert ref["fall_nr"] == "M20260702001"
        assert ref["accession_number"] == "ACC-12345"

    def test_transform_partitions_trauma(self, transformer, pacs_data):
        pkg = transformer.transform(pacs_data)
        assert "trauma" in pkg.partition_membership
        assert "radiology" in pkg.partition_membership

    def test_transform_partitions_neuro(self, transformer):
        data = {
            "study_uid": "neuro-1",
            "series_uid": "neuro-s1",
            "body_part": "head/brain",
            "report_text": "Schädel-CT unauffaellig",
            "fall_nr": "N-001",
            "study_time": "2026-07-02T16:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert "neuro" in pkg.partition_membership

    def test_transform_partitions_default(self, transformer):
        data = {
            "study_uid": "misc-1",
            "series_uid": "misc-s1",
            "body_part": "hand",
            "report_text": "Hand-Röntgen",
            "fall_nr": "H-001",
            "study_time": "2026-07-02T17:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert "radiology" in pkg.partition_membership
        assert "trauma" not in pkg.partition_membership

    def test_transform_from_fixture(self, transformer):
        with open("tests/fixtures/sample_pacs_befund.json") as f:
            data = json.load(f)
        pkg = transformer.transform(data)
        assert pkg.source_system == "pacs_postgres"
        content = json.loads(pkg.content_bytes)
        assert "Milzruptur" in content["report_text"]
        assert content["modality"] == "CT"

    def test_transform_retention_class(self, transformer, pacs_data):
        pkg = transformer.transform(pacs_data)
        assert pkg.retention_class == "clinical_30y"

    def test_transform_idempotent(self, transformer, pacs_data):
        pkg1 = transformer.transform(pacs_data)
        pkg2 = transformer.transform(pacs_data)
        assert pkg1.content_hash == pkg2.content_hash

    def test_can_handle(self, transformer):
        assert transformer.can_handle({}) is True
