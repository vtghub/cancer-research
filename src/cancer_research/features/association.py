"""Derives gene-disease association-strength features from Open Targets RawRecords."""

from __future__ import annotations

from cancer_research.core.interfaces import FeatureExtractor
from cancer_research.core.models import FeatureRecord, RawRecord
from cancer_research.core.registry import feature_registry


@feature_registry.register("association_strength")
class AssociationStrengthFeatureExtractor(FeatureExtractor):
    name = "association_strength"
    requires = ["open_targets"]

    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        features: list[FeatureRecord] = []
        for record in records:
            associations = record.payload.get("cancer_associations", [])
            if not associations:
                continue
            top = max(associations, key=lambda row: row.get("score", 0.0))
            provenance = [f"open_targets:{record.payload.get('ensembl_gene_id', record.entity_id)}"]
            features.append(
                FeatureRecord(
                    entity_id=record.entity_id,
                    feature_name="association_top_score",
                    value=top.get("score", 0.0),
                    extractor=self.name,
                    provenance=provenance,
                )
            )
            features.append(
                FeatureRecord(
                    entity_id=record.entity_id,
                    feature_name="association_top_disease",
                    value=top.get("disease", {}).get("name", "unknown"),
                    extractor=self.name,
                    provenance=provenance,
                )
            )
            features.append(
                FeatureRecord(
                    entity_id=record.entity_id,
                    feature_name="association_cancer_disease_count",
                    value=len(associations),
                    extractor=self.name,
                    provenance=provenance,
                )
            )
        return features
