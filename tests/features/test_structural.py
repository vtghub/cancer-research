from __future__ import annotations

from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.models import RawRecord
from cancer_research.features.structural import StructuralFeatureExtractor


class FakeCifHttpClient(CachingHttpClient):
    """Returns a fixed local mmCIF fixture regardless of the requested URL, so the
    test never needs a live download from AlphaFold DB."""

    def __init__(self, cif_text: str) -> None:
        super().__init__()
        self._cif_bytes = cif_text.encode("utf-8")

    def get_bytes(self, url: str, use_cache: bool = True) -> bytes:
        return self._cif_bytes


def _alphafold_record(fragments: list[dict]) -> RawRecord:
    return RawRecord(
        source="alphafold",
        entity_id="TP53",
        payload={"uniprot_accession": "P04637", "fragments": fragments},
    )


def _clinvar_record(entry: dict) -> RawRecord:
    return RawRecord(source="clinvar", entity_id="TP53", payload=entry)


def test_extract_computes_confidence_dip_and_disorder_at_known_hotspot(
    fixture_text, fixture_json
) -> None:
    cif_text = fixture_text("alphafold_p04637_fragment1.cif")
    extractor = StructuralFeatureExtractor(http=FakeCifHttpClient(cif_text))

    alphafold_record = _alphafold_record(
        [{"cifUrl": "https://example/fake.cif", "uniprotStart": 1}]
    )
    clinvar_entry = fixture_json("clinvar_tp53_esummary.json")["result"]["12345"]
    clinvar_record = _clinvar_record(clinvar_entry)

    features = extractor.extract([alphafold_record, clinvar_record])
    by_name = {f.feature_name: f.value for f in features}

    assert by_name["structural_confidence_at_site"] == 95.3
    assert round(by_name["structural_plddt_dip"], 1) == 49.9
    assert by_name["structural_disorder_overlap"] is False


def test_extract_emits_protein_level_summary_when_no_variants_known(fixture_text) -> None:
    alphafold_record = _alphafold_record(
        [{"cifUrl": "https://example/fake.cif", "uniprotStart": 1}]
    )

    extractor = StructuralFeatureExtractor(
        http=FakeCifHttpClient(fixture_text("alphafold_p04637_fragment1.cif"))
    )
    features = extractor.extract([alphafold_record])
    by_name = {f.feature_name: f.value for f in features}

    assert "structural_median_confidence" in by_name
    assert "structural_confidence_at_site" not in by_name


def test_extract_returns_empty_without_alphafold_records() -> None:
    clinvar_record = _clinvar_record({"uid": "1", "variation_set": []})
    extractor = StructuralFeatureExtractor(http=FakeCifHttpClient(""))
    assert extractor.extract([clinvar_record]) == []
