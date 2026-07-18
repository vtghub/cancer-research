from __future__ import annotations

from cancer_research.core.models import RawRecord
from cancer_research.features.clinical import ClinicalSignificanceFeatureExtractor


def _clinvar_record(entity_id: str, entry: dict) -> RawRecord:
    return RawRecord(source="clinvar", entity_id=entity_id, payload=entry)


def test_extract_pulls_significance_stars_and_residue(fixture_json) -> None:
    entry = fixture_json("clinvar_tp53_esummary.json")["result"]["12345"]
    record = _clinvar_record("TP53", entry)

    features = ClinicalSignificanceFeatureExtractor().extract([record])
    by_name = {f.feature_name: f.value for f in features}

    assert by_name["clinvar_significance_weight"] == 1.0
    assert by_name["clinvar_review_stars"] == 2
    assert by_name["clinvar_variant_residue"]["residue"] == 175


def test_extract_handles_legacy_clinical_significance_key() -> None:
    entry = {
        "uid": "999",
        "clinical_significance": {
            "description": "Likely benign",
            "review_status": "criteria provided, single submitter",
        },
        "variation_set": [],
    }
    features = ClinicalSignificanceFeatureExtractor().extract([_clinvar_record("KRAS", entry)])
    by_name = {f.feature_name: f.value for f in features}

    assert by_name["clinvar_significance_weight"] == 0.25
    assert by_name["clinvar_review_stars"] == 1
    assert "clinvar_variant_residue" not in by_name
