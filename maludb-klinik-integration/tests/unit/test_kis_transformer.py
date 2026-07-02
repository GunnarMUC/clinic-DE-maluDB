import json
import pytest
from ingestion_workers.kis_transformer import KISTransformer
from models.source_package import SourcePackage


class TestKISTransformer:
    @pytest.fixture
    def transformer(self):
        return KISTransformer()

    @pytest.fixture
    def encounter_data(self):
        return {
            "resource_type": "Encounter",
            "fall_nr": "M20260702001",
            "patient_id": "P-12345",
            "station": "NA",
            "admission_time": "2026-07-02T15:23:00+02:00",
            "status": "in-progress",
            "class_code": "EMER",
            "priority": "URG",
            "diagnoses": ["D-001", "D-002"],
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "kis_oracle"

    def test_transform_encounter(self, transformer, encounter_data):
        pkg = transformer.transform(encounter_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_type == "hl7_fhir_adt"
        assert pkg.content_hash is not None

    def test_transform_encounter_content(self, transformer, encounter_data):
        pkg = transformer.transform(encounter_data)
        content = json.loads(pkg.content_bytes)
        assert content["resourceType"] == "Encounter"
        assert content["id"] == "M20260702001"
        assert content["status"] == "in-progress"

    def test_transform_encounter_department(self, transformer, encounter_data):
        pkg = transformer.transform(encounter_data)
        assert pkg.security_labels["department"] == "notaufnahme"

    def test_transform_encounter_non_na_station(self, transformer):
        data = {
            "resource_type": "Encounter",
            "fall_nr": "C-001",
            "station": "Chirurgie",
            "admission_time": "2026-07-02T16:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert pkg.security_labels["department"] == "Chirurgie"

    def test_transform_encounter_partitions_emergency(self, transformer, encounter_data):
        pkg = transformer.transform(encounter_data)
        assert "emergency" in pkg.partition_membership
        assert "admission" in pkg.partition_membership

    def test_transform_encounter_partitions_surgery(self, transformer):
        data = {
            "resource_type": "Encounter",
            "fall_nr": "S-001",
            "station": "Chirurgie",
            "admission_time": "2026-07-02T17:00:00+02:00",
            "surgery_planned": True,
        }
        pkg = transformer.transform(data)
        assert "surgery" in pkg.partition_membership

    def test_transform_patient(self, transformer):
        data = {
            "resource_type": "Patient",
            "patient_id": "P-12345",
            "birth_date": "1985-03-15",
            "gender": "female",
            "allergies": ["Penicillin"],
            "recorded_time": "2026-01-01T10:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert pkg.source_type == "hl7_fhir_patient"
        content = json.loads(pkg.content_bytes)
        assert content["resourceType"] == "Patient"
        assert content["birthDate"] == "1985-03-15"

    def test_transform_patient_partitions(self, transformer):
        data = {
            "resource_type": "Patient",
            "patient_id": "P-999",
            "recorded_time": "2026-01-01T10:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert "patient_data" in pkg.partition_membership

    def test_transform_generic(self, transformer):
        data = {
            "resource_type": "Condition",
            "source_time": "2026-07-02T18:00:00+02:00",
            "content": {"code": "ICD-10", "display": "S36.0 Milzverletzung"},
        }
        pkg = transformer.transform(data)
        assert pkg.source_type == "hl7_fhir_generic"
        assert "kis_generic" in pkg.partition_membership

    def test_transform_source_reference(self, transformer, encounter_data):
        pkg = transformer.transform(encounter_data)
        ref = pkg.source_reference
        assert ref["fall_nr"] == "M20260702001"
        assert ref["patient_id"] == "P-12345"

    def test_transform_fhir_period(self, transformer, encounter_data):
        pkg = transformer.transform(encounter_data)
        content = json.loads(pkg.content_bytes)
        period = content["period"]
        assert period["start"] == "2026-07-02T15:23:00+02:00"

    def test_can_handle(self, transformer):
        assert transformer.can_handle({}) is True
