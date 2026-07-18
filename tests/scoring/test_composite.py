from __future__ import annotations

from cancer_research.core.models import FeatureRecord
from cancer_research.scoring.composite import CompositeSignalScorer


def _features(entity_id: str, **kwargs: object) -> list[FeatureRecord]:
    return [
        FeatureRecord(entity_id=entity_id, feature_name=name, value=value, extractor="test")
        for name, value in kwargs.items()
    ]


def test_high_confidence_pathogenic_variant_scores_high() -> None:
    scorer = CompositeSignalScorer()
    features = _features(
        "TP53",
        clinvar_significance_weight=1.0,
        clinvar_review_stars=3,
        structural_confidence_at_site=95.3,
        association_top_score=0.91,
    )

    result = scorer.score("TP53", features)

    assert result.label == "high_risk_signal"
    assert result.score > 0.7
    assert result.explanation["gene_role"]["role"] == "tumor_suppressor"


def test_low_confidence_region_dampens_structural_signal_even_if_pathogenic() -> None:
    """The key nuance: a pathogenic variant landing in a low-pLDDT (disordered)
    region should NOT read as more disruptive than one in a well-resolved region --
    structural_disruption_signal is confidence * significance, not (100 - confidence)."""
    scorer = CompositeSignalScorer()

    high_confidence_features = _features(
        "TP53",
        clinvar_significance_weight=1.0,
        clinvar_review_stars=3,
        structural_confidence_at_site=95.0,
        association_top_score=0.5,
    )
    low_confidence_features = _features(
        "TP53",
        clinvar_significance_weight=1.0,
        clinvar_review_stars=3,
        structural_confidence_at_site=20.0,
        association_top_score=0.5,
    )

    high_conf_score = scorer.score("TP53", high_confidence_features)
    low_conf_score = scorer.score("TP53", low_confidence_features)

    high_structural = high_conf_score.explanation["sub_signals"]["structural_disruption_signal"]
    low_structural = low_conf_score.explanation["sub_signals"]["structural_disruption_signal"]
    assert high_structural > low_structural


def test_benign_variant_scores_low() -> None:
    scorer = CompositeSignalScorer()
    features = _features(
        "KRAS",
        clinvar_significance_weight=0.0,
        clinvar_review_stars=2,
        association_top_score=0.1,
    )

    result = scorer.score("KRAS", features)
    assert result.label == "low_risk_signal"


def test_no_features_yields_insufficient_data_label() -> None:
    scorer = CompositeSignalScorer()
    result = scorer.score("UNKNOWN", [])
    assert result.label == "insufficient_data"
    assert result.score == 0.0


def test_missing_structural_data_does_not_zero_the_score() -> None:
    """Missing sub-signals are excluded from the weighted average, not treated as 0."""
    scorer = CompositeSignalScorer()
    features = _features(
        "BRCA1",
        clinvar_significance_weight=1.0,
        clinvar_review_stars=4,
    )
    result = scorer.score("BRCA1", features)
    assert "structural_disruption_signal" not in result.explanation["weights_used"]
    assert result.score > 0.0
