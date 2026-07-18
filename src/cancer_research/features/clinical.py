"""Derives clinical-significance features from ClinVar RawRecords."""

from __future__ import annotations

from cancer_research.connectors.clinvar import classification_weight, review_status_stars
from cancer_research.core.hgvs import parse_protein_position
from cancer_research.core.interfaces import FeatureExtractor
from cancer_research.core.models import FeatureRecord, RawRecord
from cancer_research.core.registry import feature_registry


def _significance(entry: dict) -> tuple[str | None, str | None]:
    """ClinVar's esummary field was renamed from clinical_significance to
    germline_classification in later API versions; support both."""
    block = entry.get("germline_classification") or entry.get("clinical_significance") or {}
    return block.get("description"), block.get("review_status")


def _protein_position(entry: dict) -> tuple[int | None, str | None]:
    for variant in entry.get("variation_set", []):
        for key in ("variation_name", "cdna_change", "aa_change"):
            value = variant.get(key)
            if value:
                position = parse_protein_position(value)
                if position is not None:
                    return position, value
    return None, None


@feature_registry.register("clinical_significance")
class ClinicalSignificanceFeatureExtractor(FeatureExtractor):
    name = "clinical_significance"
    requires = ["clinvar"]

    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        features: list[FeatureRecord] = []
        for record in records:
            entry = record.payload
            significance, review_status = _significance(entry)
            weight = classification_weight(significance)
            stars = review_status_stars(review_status)
            position, hgvs_p = _protein_position(entry)

            provenance = [f"clinvar:{entry.get('uid', record.entity_id)}"]
            features.append(
                FeatureRecord(
                    entity_id=record.entity_id,
                    feature_name="clinvar_significance_weight",
                    value=weight,
                    extractor=self.name,
                    provenance=provenance,
                )
            )
            features.append(
                FeatureRecord(
                    entity_id=record.entity_id,
                    feature_name="clinvar_review_stars",
                    value=stars,
                    extractor=self.name,
                    provenance=provenance,
                )
            )
            if position is not None:
                features.append(
                    FeatureRecord(
                        entity_id=record.entity_id,
                        feature_name="clinvar_variant_residue",
                        value={"residue": position, "hgvs_p": hgvs_p, "significance": significance},
                        extractor=self.name,
                        provenance=provenance,
                    )
                )
        return features
