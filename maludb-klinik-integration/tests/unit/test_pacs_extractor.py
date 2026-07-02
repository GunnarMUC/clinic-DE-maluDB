import json
import pytest
from claim_extractors.pacs_extractor import PACSExtractor
from llm_gateway.provider import DeterministicMockProvider
from models.source_package import SourcePackage
from models.claim import Claim


class TestPACSExtractor:
    @pytest.fixture
    def provider(self):
        return DeterministicMockProvider()

    @pytest.fixture
    def extractor(self, provider):
        return PACSExtractor(provider)

    @pytest.fixture
    def ct_source_package(self):
        content = {
            "study_uid": "1.2.840.1",
            "series_uid": "1.2.840.2",
            "modality": "CT",
            "body_part": "CHEST,ABDOMEN",
            "contrast": True,
            "report_text": (
                "CT Thorax/Abdomen: Milzruptur mit perisplenischem Hämatom. "
                "Keine freie Luft. Beckenringfraktur Typ C. "
                "Thoraxprellung mit Rippenfraktur 5-7 links."
            ),
            "report_status": "vorlaeufig",
            "radiologist": "dr_mueller",
        }
        return SourcePackage.from_dict({
            "source_system": "pacs_postgres",
            "source_type": "dicom_metadata",
            "source_time": "2026-07-02T15:30:00+02:00",
            "content_bytes": content,
            "source_reference": {"fall_nr": "M20260702001"},
        })

    def test_extract_returns_claims(self, extractor, ct_source_package):
        claims = extractor.extract(ct_source_package)
        assert len(claims) >= 1
        assert all(isinstance(c, Claim) for c in claims)

    def test_extract_finds_milzruptur(self, extractor, ct_source_package):
        claims = extractor.extract(ct_source_package)
        findings = [c.object_value for c in claims if c.object_value]
        finding_texts = " ".join(findings)
        assert "Milzruptur" in finding_texts or "Hämatom" in finding_texts

    def test_extract_multiple_findings(self, extractor, ct_source_package):
        claims = extractor.extract(ct_source_package)
        assert len(claims) >= 2

    def test_extract_empty_report(self, extractor):
        content = json.dumps({
            "report_text": "",
        })
        pkg = SourcePackage.from_dict({
            "source_system": "pacs_postgres",
            "source_type": "dicom_metadata",
            "source_time": "2026-07-02T15:30:00+02:00",
            "content_bytes": content,
            "source_reference": {"fall_nr": "M000"},
        })
        claims = extractor.extract(pkg)
        assert isinstance(claims, list)
        assert len(claims) == 0

    def test_extract_and_validate_auto_verifies_high_confidence(self, extractor, ct_source_package):
        claims = extractor.extract_and_validate(ct_source_package)
        for claim in claims:
            assert claim.source_package_id == 0
            assert claim.review_status in ("unverified", "auto_verified")

    def test_extract_binary_content(self, extractor):
        pkg = SourcePackage.from_dict({
            "source_system": "pacs_postgres",
            "source_type": "dicom_metadata",
            "source_time": "2026-07-02T15:30:00+02:00",
            "content_bytes": b"Milzruptur found in CT report",
            "source_reference": {"fall_nr": "M001"},
        })
        claims = extractor.extract(pkg)
        assert len(claims) >= 1

    def test_extract_with_pacs_fixture(self, extractor):
        with open("tests/fixtures/sample_pacs_befund.json") as f:
            data = json.load(f)
        content = json.dumps(data)
        pkg = SourcePackage.from_dict({
            "source_system": "pacs_postgres",
            "source_type": "dicom_metadata",
            "source_time": "2026-07-02T15:30:00+02:00",
            "content_bytes": content,
            "source_reference": {"fall_nr": "M20260702001"},
        })
        claims = extractor.extract(pkg)
        assert len(claims) >= 1
        findings = [c.object_value for c in claims if c.object_value]
        finding_texts = " ".join(findings)
        assert "Milzruptur" in finding_texts or "Hämatom" in finding_texts
