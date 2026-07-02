import json
import pytest
from ingestion_workers.notaufnahme_transformer import NotaufnahmeTransformer
from models.source_package import SourcePackage


class TestNotaufnahmeTransformer:
    @pytest.fixture
    def transformer(self):
        return NotaufnahmeTransformer()

    @pytest.fixture
    def triage_data(self):
        return {
            "fall_nr": "M20260702001",
            "triage_time": "2026-07-02T15:25:00+02:00",
            "triage_level": "red",
            "chief_complaint": "Polytrauma Motorrad",
            "bp": "90/60",
            "hr": 120,
            "spo2": 88,
            "rr": 24,
            "suspected_diagnoses": [
                "Verdacht_Milzruptur",
                "Verdacht_Beckenringfraktur",
                "Verdacht_Thoraxprellung",
            ],
            "anamnesis": "Patient bewusstlos, keine Ausweispapiere",
            "bay": "3",
            "patient_id": None,
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "notaufnahme_pg"

    def test_transform_basic(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_system == "notaufnahme_pg"
        assert pkg.source_type == "freitext"
        assert pkg.content_hash is not None
        assert len(pkg.content_hash) == 32

    def test_transform_red_triage_visibility(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        assert pkg.security_labels["visibility"] == "trauma_team"
        assert pkg.security_labels["department"] == "notaufnahme"

    def test_transform_yellow_triage_visibility(self, transformer):
        data = {
            "fall_nr": "M20260702002",
            "triage_time": "2026-07-02T16:00:00+02:00",
            "triage_level": "yellow",
            "chief_complaint": "Schmerzen Abdomen",
            "bp": "120/80",
            "hr": 90,
            "spo2": 98,
            "rr": 16,
            "suspected_diagnoses": [],
            "anamnesis": "",
            "bay": "5",
        }
        pkg = transformer.transform(data)
        assert pkg.security_labels["visibility"] == "emergency_staff"

    def test_transform_green_triage_visibility(self, transformer):
        data = {
            "fall_nr": "M20260702003",
            "triage_time": "2026-07-02T16:30:00+02:00",
            "triage_level": "green",
            "chief_complaint": "Leichte Kopfschmerzen",
            "bp": "130/85",
            "hr": 72,
            "spo2": 99,
            "rr": 14,
            "suspected_diagnoses": [],
            "anamnesis": "",
        }
        pkg = transformer.transform(data)
        assert pkg.security_labels["visibility"] == "emergency_staff"

    def test_transform_unknown_triage_level(self, transformer):
        data = {
            "fall_nr": "M20260702004",
            "triage_time": "2026-07-02T17:00:00+02:00",
            "triage_level": "custom",
            "chief_complaint": "Unbekannt",
            "bp": "",
            "hr": None,
            "spo2": None,
            "rr": None,
            "suspected_diagnoses": [],
            "anamnesis": "",
        }
        pkg = transformer.transform(data)
        assert pkg.security_labels["visibility"] == "staff"

    def test_transform_anonymous_patient(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        content = json.loads(pkg.content_bytes)
        assert content["patient_id"] == "ANONYM_M20260702001"

    def test_transform_named_patient(self, transformer):
        data = {
            "fall_nr": "M20260702005",
            "triage_time": "2026-07-02T18:00:00+02:00",
            "triage_level": "red",
            "chief_complaint": "Schlaganfall",
            "bp": "180/110",
            "hr": 65,
            "spo2": 95,
            "rr": 18,
            "suspected_diagnoses": ["Verdacht_Schlaganfall"],
            "anamnesis": "",
            "patient_id": "P-12345",
        }
        pkg = transformer.transform(data)
        content = json.loads(pkg.content_bytes)
        assert content["patient_id"] == "P-12345"

    def test_transform_partition_membership_red(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        assert "trauma" in pkg.partition_membership

    def test_transform_partition_membership_green(self, transformer):
        data = {
            "fall_nr": "M20260702006",
            "triage_time": "2026-07-02T19:00:00+02:00",
            "triage_level": "green",
            "chief_complaint": "Erkaeltung",
            "bp": "120/80",
            "hr": 70,
            "spo2": 99,
            "rr": 14,
            "suspected_diagnoses": [],
            "anamnesis": "",
        }
        pkg = transformer.transform(data)
        assert "emergency" in pkg.partition_membership

    def test_transform_source_reference(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        ref = pkg.source_reference
        assert ref["fall_nr"] == "M20260702001"
        assert ref["patient_id"] == "ANONYM_M20260702001"
        assert ref["bay"] == "3"

    def test_transform_json_content_contains_vitals(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        content = json.loads(pkg.content_bytes)
        assert content["vitals"]["bp"] == "90/60"
        assert content["vitals"]["hr"] == 120
        assert content["vitals"]["spo2"] == 88
        assert content["vitals"]["rr"] == 24

    def test_transform_json_content_contains_diagnoses(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        content = json.loads(pkg.content_bytes)
        assert "Verdacht_Milzruptur" in content["suspected_diagnoses"]
        assert len(content["suspected_diagnoses"]) == 3

    def test_transform_retention_class(self, transformer, triage_data):
        pkg = transformer.transform(triage_data)
        assert pkg.retention_class == "clinical_30y"

    def test_transform_from_fixture(self, transformer):
        with open("tests/fixtures/sample_triage.json") as f:
            data = json.load(f)
        pkg = transformer.transform(data)
        assert pkg.source_system == "notaufnahme_pg"
        assert pkg.security_labels["visibility"] == "trauma_team"
        assert pkg.source_reference["fall_nr"] == "M20260702001"
        assert pkg.content_hash is not None
        assert len(pkg.content_hash) == 32

    def test_can_handle_always_true(self, transformer):
        assert transformer.can_handle({}) is True

    def test_transform_idempotent(self, transformer, triage_data):
        pkg1 = transformer.transform(triage_data)
        pkg2 = transformer.transform(triage_data)
        assert pkg1.content_hash == pkg2.content_hash
        assert pkg1.is_duplicate_of(pkg2)
