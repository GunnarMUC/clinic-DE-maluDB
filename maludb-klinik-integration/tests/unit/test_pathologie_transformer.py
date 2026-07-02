import json
import pytest
from ingestion_workers.pathologie_transformer import PathologieTransformer
from models.source_package import SourcePackage


class TestPathologieTransformer:
    @pytest.fixture
    def transformer(self):
        return PathologieTransformer()

    @pytest.fixture
    def patho_data(self):
        return {
            "befundart": "histology",
            "organ": "Mamma",
            "tumor_typ": "invasiv duktal",
            "grading": "G2",
            "tnm_t": "pT2",
            "tnm_n": "pN1",
            "tnm_m": "cM0",
            "r_status": "R0",
            "lymphknoten": "2/15 positiv",
            "ihc": {"ER": "positiv", "PR": "positiv", "HER2": "negativ", "Ki67": "30%"},
            "text": "Invasiv duktales Mammakarzinom, G2, pT2 pN1(2/15) cM0 L0 V0 R0",
            "eingangs_nr": "P-2026-0702-001",
            "pathologist": "dr_schulz",
            "befund_datum": "2026-07-02T14:00:00+02:00",
            "fall_nr": "M20260702002",
        }

    def test_get_source_system(self, transformer):
        assert transformer.get_source_system() == "pathologie_api"

    def test_transform_basic(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        assert isinstance(pkg, SourcePackage)
        assert pkg.source_type == "freitext"
        assert pkg.content_hash is not None

    def test_transform_content(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        content = json.loads(pkg.content_bytes)
        assert content["report_type"] == "histology"
        assert content["organ"] == "Mamma"
        assert content["tumor_type"] == "invasiv duktal"

    def test_transform_cancer_staging(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        content = json.loads(pkg.content_bytes)
        assert content["tnm_t"] == "pT2"
        assert content["tnm_n"] == "pN1"
        assert content["tnm_m"] == "cM0"
        assert content["r_status"] == "R0"

    def test_transform_ihc_markers(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        content = json.loads(pkg.content_bytes)
        assert "ER" in content["ihc_markers"]
        assert content["ihc_markers"]["ER"] == "positiv"

    def test_transform_partitions_oncology(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        assert "pathology" in pkg.partition_membership
        assert "oncology" in pkg.partition_membership

    def test_transform_partitions_metastatic(self, transformer):
        data = {
            "befundart": "histology",
            "organ": "Leber",
            "tumor_typ": "Adenokarzinom",
            "tnm_t": "pT3",
            "tnm_n": "pN2",
            "tnm_m": "pM1",
            "befund_datum": "2026-07-02T15:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert "metastatic" in pkg.partition_membership

    def test_transform_no_tumor(self, transformer):
        data = {
            "befundart": "histology",
            "organ": "Appendix",
            "text": "Kein Malignitätsnachweis",
            "befund_datum": "2026-07-02T16:00:00+02:00",
        }
        pkg = transformer.transform(data)
        assert "oncology" not in pkg.partition_membership

    def test_transform_security_labels(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        assert pkg.security_labels["department"] == "pathologie"
        assert pkg.security_labels["visibility"] == "clinical_staff"

    def test_transform_source_reference(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        ref = pkg.source_reference
        assert ref["organ"] == "Mamma"
        assert ref["accession_number"] == "P-2026-0702-001"

    def test_transform_retention_class(self, transformer, patho_data):
        pkg = transformer.transform(patho_data)
        assert pkg.retention_class == "clinical_30y"

    def test_can_handle(self, transformer):
        assert transformer.can_handle({}) is True
