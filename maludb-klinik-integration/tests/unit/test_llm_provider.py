import json
import hashlib
import pytest
from models.source_package import SourcePackage
from models.claim import Claim
from llm_gateway.provider import LlamaCppQwenProvider, DeterministicMockProvider


class TestLlamaCppQwenProvider:
    def test_constructor_defaults(self):
        provider = LlamaCppQwenProvider()
        assert provider.model_alias == "qwen-2.5-7b-instruct"
        assert provider.model_version == "v1.2"

    def test_decode_content_json(self):
        content = json.dumps({"key": "value"}).encode("utf-8")
        text = LlamaCppQwenProvider._decode_content(content)
        assert "key" in text
        assert "value" in text

    def test_decode_content_binary(self):
        content = b"plain text content"
        text = LlamaCppQwenProvider._decode_content(content)
        assert text == "plain text content"

    def test_decode_content_invalid_utf8(self):
        content = b"\xff\xfeinvalid"
        text = LlamaCppQwenProvider._decode_content(content)
        assert "invalid" in text or len(text) > 0

    def test_parse_json_response_array(self):
        response = json.dumps([
            {"subject": "Patient_X", "verb": "indicates", "object": "Milzruptur"}
        ])
        result = LlamaCppQwenProvider._parse_json_response(response)
        assert len(result) == 1
        assert result[0]["object"] == "Milzruptur"

    def test_parse_json_response_with_markdown_fence(self):
        response = '```json\n[{"subject": "P", "verb": "has", "object": "Fever"}]\n```'
        result = LlamaCppQwenProvider._parse_json_response(response)
        assert len(result) == 1
        assert result[0]["object"] == "Fever"

    def test_parse_json_response_claims_key(self):
        response = json.dumps({"claims": [{"subject": "X", "verb": "Y", "object": "Z"}]})
        result = LlamaCppQwenProvider._parse_json_response(response)
        assert len(result) == 1
        assert result[0]["subject"] == "X"

    def test_parse_json_response_null(self):
        result = LlamaCppQwenProvider._parse_json_response("null")
        assert result == []

    def test_parse_json_response_invalid(self):
        result = LlamaCppQwenProvider._parse_json_response("not json at all")
        assert result == []

    def test_parse_json_response_single_object(self):
        response = json.dumps({"subject": "X", "verb": "Y", "object": "Z"})
        result = LlamaCppQwenProvider._parse_json_response(response)
        assert len(result) == 1
        assert result[0]["subject"] == "X"


class TestDeterministicMockProvider:
    @pytest.fixture
    def provider(self):
        return DeterministicMockProvider()

    @pytest.fixture
    def trauma_source_package(self):
        content = {
            "patient_id": "ANONYM_M20260702001",
            "fall_nr": "M20260702001",
            "triage_level": "red",
            "chief_complaint": "Polytrauma Motorrad",
            "suspected_diagnoses": [
                "Verdacht_Milzruptur",
                "Verdacht_Beckenringfraktur",
            ],
        }
        return SourcePackage.from_dict({
            "source_system": "notaufnahme_pg",
            "source_type": "freitext",
            "source_time": "2026-07-02T15:25:00+02:00",
            "content_bytes": content,
            "source_reference": {
                "patient_id": "ANONYM_M20260702001",
                "fall_nr": "M20260702001",
            },
        })

    def test_extract_claims_finds_diagnoses(self, provider, trauma_source_package):
        claims = provider.extract_claims(trauma_source_package)
        assert len(claims) >= 1
        subjects = [c.subject for c in claims]
        assert "ANONYM_M20260702001" in subjects or any("Milzruptur" in c.object_value for c in claims if c.object_value)

    def test_extract_claims_returns_claim_objects(self, provider, trauma_source_package):
        claims = provider.extract_claims(trauma_source_package)
        for claim in claims:
            assert isinstance(claim, Claim)
            assert claim.verb == "indicates"
            assert claim.confidence is not None

    def test_extract_claims_empty_content(self, provider):
        pkg = SourcePackage.from_dict({
            "source_system": "test",
            "source_type": "text",
            "source_time": "2026-01-01T00:00:00Z",
            "content_bytes": {"nothing": "here"},
            "source_reference": {"patient_id": "UNKNOWN"},
        })
        claims = provider.extract_claims(pkg)
        assert isinstance(claims, list)

    def test_model_attributes(self, provider):
        assert provider.model_alias == "deterministic-mock"
        assert provider.model_version == "v1.0"

    def test_extract_claims_with_pacs_content(self):
        provider = DeterministicMockProvider()
        content = json.dumps({
            "befund_text": "CT: Milzruptur mit perisplenischem Hämatom. Beckenringfraktur."
        })
        pkg = SourcePackage.from_dict({
            "source_system": "pacs_postgres",
            "source_type": "dicom_metadata",
            "source_time": "2026-07-02T15:30:00+02:00",
            "content_bytes": content,
            "source_reference": {"patient_id": "ANONYM_M20260702001"},
        })
        claims = provider.extract_claims(pkg)
        assert len(claims) >= 1
