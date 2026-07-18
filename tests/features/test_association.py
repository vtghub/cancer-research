from __future__ import annotations

from cancer_research.core.models import RawRecord
from cancer_research.features.association import AssociationStrengthFeatureExtractor


def test_extract_picks_top_scoring_cancer_association() -> None:
    record = RawRecord(
        source="open_targets",
        entity_id="TP53",
        payload={
            "ensembl_gene_id": "ENSG00000141510",
            "cancer_associations": [
                {"disease": {"id": "EFO_1", "name": "neoplasm"}, "score": 0.91},
                {"disease": {"id": "EFO_2", "name": "lung carcinoma"}, "score": 0.60},
            ],
        },
    )

    features = AssociationStrengthFeatureExtractor().extract([record])
    by_name = {f.feature_name: f.value for f in features}

    assert by_name["association_top_score"] == 0.91
    assert by_name["association_top_disease"] == "neoplasm"
    assert by_name["association_cancer_disease_count"] == 2


def test_extract_skips_records_with_no_associations() -> None:
    record = RawRecord(source="open_targets", entity_id="TP53", payload={"cancer_associations": []})
    assert AssociationStrengthFeatureExtractor().extract([record]) == []
