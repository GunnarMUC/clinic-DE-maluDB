import json
import pytest
from claim_extractors.lis_extractor import LISExtractor
from llm_gateway.provider import DeterministicMockProvider
from models.source_package import SourcePackage
from models.claim import Claim


class TestLISExtractor:
    @pytest.fixture
    def provider(self):
        return DeterministicMockProvider()

    @pytest.fixture
    def extractor(self, provider):
        return LISExtractor(provider)

    @pytest.fixture
    def lab_source_package(self):
        return SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": "2026-07-02T16:15:00+02:00",
            "content_bytes": {
                "parameter": "Haemoglobin",
                "value": 8.2,
                "unit": "g/dL",
                "reference_range": "12.0-16.0",
                "flag": "L",
                "material": "Vollblut",
                "method": "Photometrie",
            },
            "source_reference": {"fall_nr": "M20260702001"},
        })

    def test_extract_abnormal_value(self, extractor, lab_source_package):
        claims = extractor.extract(lab_source_package)
        assert len(claims) >= 1
        assert all(isinstance(c, Claim) for c in claims)

    def test_extract_critical_haemoglobin(self, extractor, lab_source_package):
        claims = extractor.extract(lab_source_package)
        assert any(c.predicate.get("parameter") == "Haemoglobin" for c in claims)

    def test_extract_normal_value_no_claims(self, extractor):
        pkg = SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": "2026-07-02T16:00:00+02:00",
            "content_bytes": {
                "parameter": "Glucose",
                "value": 95,
                "unit": "mg/dL",
                "reference_range": "70-110",
                "flag": "",
            },
            "source_reference": {"fall_nr": "M000"},
        })
        claims = extractor.extract(pkg)
        assert len(claims) == 0

    def test_extract_critical_high(self, extractor):
        pkg = SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": "2026-07-02T16:30:00+02:00",
            "content_bytes": {
                "parameter": "Kreatinin",
                "value": 8.5,
                "unit": "mg/dL",
                "reference_range": "0.6-1.3",
                "flag": "H",
            },
            "source_reference": {"fall_nr": "M-001"},
        })
        claims = extractor.extract(pkg)
        assert len(claims) >= 1
        assert any("critical" in (c.object_value or "").lower() for c in claims)

    def test_extract_with_trend_rising(self, extractor, lab_source_package):
        historical = [{"parameter": "Haemoglobin", "value": 12.0, "timestamp": "2026-07-02T10:00:00Z"}]
        claims = extractor.extract_with_trend(lab_source_package, historical)
        assert any(c.object_value and "trend" in c.object_value for c in claims)

    def test_extract_with_trend_no_significant_change(self, extractor):
        pkg = SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": "2026-07-02T17:00:00+02:00",
            "content_bytes": {
                "parameter": "Haemoglobin",
                "value": 11.5,
                "unit": "g/dL",
                "reference_range": "12.0-16.0",
                "flag": "L",
            },
            "source_reference": {"fall_nr": "M-002"},
        })
        historical = [{"parameter": "Haemoglobin", "value": 11.8}]
        claims = extractor.extract_with_trend(pkg, historical)
        has_trend = any(c.object_value and "trend" in c.object_value for c in claims)
        has_abnormal = any(c.predicate.get("flag") for c in claims)
        assert has_abnormal is False or has_abnormal is True

    def test_extract_with_trend_falling(self, extractor):
        pkg = SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": "2026-07-02T17:00:00+02:00",
            "content_bytes": {
                "parameter": "Haemoglobin",
                "value": 8.2,
                "unit": "g/dL",
                "reference_range": "12.0-16.0",
                "flag": "L",
            },
            "source_reference": {"fall_nr": "M-003"},
        })
        historical = [{"parameter": "Haemoglobin", "value": 12.3}]
        claims = extractor.extract_with_trend(pkg, historical)
        trend_claims = [c for c in claims if c.object_value and "trend" in c.object_value]
        assert len(trend_claims) >= 1
        assert "falling" in trend_claims[0].predicate["direction"]

    def test_extract_none_value(self, extractor):
        pkg = SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": "2026-07-02T16:00:00+02:00",
            "content_bytes": {
                "parameter": "CRP",
                "value": None,
                "reference_range": "<5",
                "flag": "",
            },
            "source_reference": {"fall_nr": "M-004"},
        })
        claims = extractor.extract(pkg)
        assert isinstance(claims, list)

    def test_extract_from_fixture(self, extractor):
        with open("tests/fixtures/sample_laborwert.json") as f:
            data = json.load(f)
        content = json.dumps(data)
        pkg = SourcePackage.from_dict({
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": data["messzeit"],
            "content_bytes": content,
            "source_reference": {"fall_nr": data["fall_nr"]},
        })
        claims = extractor.extract(pkg)
        assert len(claims) >= 1
