import json
import pytest
from ingestion_workers.wearables_adapter import WearablesAdapter
from models.source_package import SourcePackage


class TestWearablesAdapter:
    @pytest.fixture
    def transformer(self):
        return WearablesAdapter()

    @pytest.fixture
    def alarm_data(self):
        return {
            "alarm_type": "bradycardia",
            "severity": "critical",
            "parameter": "heart_rate",
            "current_value": 35,
            "threshold": 40,
            "device_id": "DEV-MON-042",
            "device_type": "patient_monitor",
            "measurement_unit": "bpm",
            "trend_direction": "falling",
            "acknowledged": False,
            "alarm_time": "2026-07-02T16:45:00+02:00",
            "fall_nr": "M20260702001",
            "alarm_id": "ALM-2026-0702-0042",
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "wearables_influxdb"

    def test_transform_basic(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_type == "alarm_event"
        assert pkg.content_hash is not None

    def test_transform_content(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        content = json.loads(pkg.content_bytes)
        assert content["alarm_type"] == "bradycardia"
        assert content["severity"] == "critical"
        assert content["current_value"] == 35

    def test_transform_critical_visibility(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        assert pkg.security_labels["visibility"] == "trauma_team"

    def test_transform_warning_visibility(self, transformer):
        data = {
            "alarm_type": "spo2_low",
            "severity": "warning",
            "parameter": "spo2",
            "current_value": 92,
            "device_id": "DEV-001",
            "alarm_time": "2026-07-02T17:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert pkg.security_labels["visibility"] == "clinical_staff"

    def test_transform_partitions(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        assert "wearables" in pkg.partition_membership
        assert "monitoring" in pkg.partition_membership

    def test_transform_source_reference(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        ref = pkg.source_reference
        assert ref["fall_nr"] == "M20260702001"
        assert ref["device_id"] == "DEV-MON-042"
        assert ref["alarm_id"] == "ALM-2026-0702-0042"

    def test_transform_trend_direction(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        content = json.loads(pkg.content_bytes)
        assert content["trend_direction"] == "falling"

    def test_transform_acknowledged(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        content = json.loads(pkg.content_bytes)
        assert content["acknowledged"] is False

    def test_transform_retention_class(self, transformer, alarm_data):
        pkg = transformer.transform(alarm_data)
        assert pkg.retention_class == "research_10y"

    def test_can_handle(self, transformer):
        assert transformer.can_handle({}) is True
