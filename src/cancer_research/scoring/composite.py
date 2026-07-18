"""Combines per-entity FeatureRecords into one interpretable composite SignalScore.

Sub-signal derivation (see docs/ARCHITECTURE.md for the full rationale):

- clinical_significance_signal: ClinVar pathogenicity weight, scaled up by review-star
  confidence (0 stars -> 0.5x, 4 stars -> 1.0x) rather than zeroed at 0 stars, since
  most ClinVar submissions carry few stars but are not thereby worthless signal.
- structural_disruption_signal: local AlphaFold pLDDT confidence (normalized 0-1)
  *multiplied* by the clinical significance weight -- deliberately not pLDDT alone.
  A variant only reads as "structurally disruptive" here if it both (a) sits in a
  well-resolved, high-confidence region of the model and (b) is independently flagged
  pathogenic/likely-pathogenic by ClinVar. See features/structural.py module
  docstring for why raw low pLDDT must not be read as "more disrupted".
- association_strength_signal: Open Targets association_top_score, already 0-1.

Each entity's available sub-signals are combined via a weighted average (weights
from configs/scoring_weights.yaml), normalized over only the sub-signals that were
actually computed for that entity (missing data does not silently zero the score).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from cancer_research.core.interfaces import SignalScorer
from cancer_research.core.models import FeatureRecord, SignalScore
from cancer_research.core.registry import scorer_registry

DEFAULT_WEIGHTS_PATH = Path(__file__).resolve().parents[3] / "configs" / "scoring_weights.yaml"
DEFAULT_GENE_ROLES_PATH = Path(__file__).resolve().parents[3] / "data" / "gene_roles.yaml"


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open() as fh:
        return yaml.safe_load(fh) or {}


def _feature_map(features: list[FeatureRecord]) -> dict[str, list[FeatureRecord]]:
    grouped: dict[str, list[FeatureRecord]] = {}
    for feature in features:
        grouped.setdefault(feature.feature_name, []).append(feature)
    return grouped


@scorer_registry.register("composite")
class CompositeSignalScorer(SignalScorer):
    name = "composite"

    def __init__(
        self,
        weights_path: Path | None = None,
        gene_roles_path: Path | None = None,
    ) -> None:
        self.weights: dict[str, float] = (_load_yaml(weights_path or DEFAULT_WEIGHTS_PATH)).get(
            "weights", {}
        )
        self.gene_roles: dict[str, Any] = _load_yaml(gene_roles_path or DEFAULT_GENE_ROLES_PATH)

    def _clinical_significance_signal(
        self, grouped: dict[str, list[FeatureRecord]]
    ) -> float | None:
        weight_records = grouped.get("clinvar_significance_weight")
        star_records = grouped.get("clinvar_review_stars")
        if not weight_records:
            return None
        weight = max(float(r.value) for r in weight_records)  # type: ignore[arg-type]
        stars = max((float(r.value) for r in (star_records or [])), default=0.0)  # type: ignore[arg-type]
        confidence_multiplier = 0.5 + 0.125 * stars  # 0 stars -> 0.5x, 4 stars -> 1.0x
        return weight * confidence_multiplier

    def _structural_disruption_signal(
        self, grouped: dict[str, list[FeatureRecord]], clinical_signal: float | None
    ) -> float | None:
        confidence_records = grouped.get("structural_confidence_at_site")
        if not confidence_records or clinical_signal is None:
            return None
        local_confidence = max(float(r.value) for r in confidence_records)  # type: ignore[arg-type]
        return (local_confidence / 100.0) * clinical_signal

    def _association_strength_signal(self, grouped: dict[str, list[FeatureRecord]]) -> float | None:
        records = grouped.get("association_top_score")
        if not records:
            return None
        return max(float(r.value) for r in records)  # type: ignore[arg-type]

    def score(self, entity_id: str, features: list[FeatureRecord]) -> SignalScore:
        grouped = _feature_map([f for f in features if f.entity_id == entity_id])

        clinical_signal = self._clinical_significance_signal(grouped)
        structural_signal = self._structural_disruption_signal(grouped, clinical_signal)
        association_signal = self._association_strength_signal(grouped)

        sub_signals = {
            "clinical_significance_signal": clinical_signal,
            "structural_disruption_signal": structural_signal,
            "association_strength_signal": association_signal,
        }
        available = {k: v for k, v in sub_signals.items() if v is not None}

        explanation: dict[str, Any] = {"sub_signals": sub_signals}

        gene_role = self.gene_roles.get(entity_id)
        if gene_role:
            explanation["gene_role"] = gene_role

        if not available:
            return SignalScore(
                entity_id=entity_id,
                scorer=self.name,
                score=0.0,
                label="insufficient_data",
                explanation=explanation,
            )

        total_weight = sum(self.weights.get(k, 0.0) for k in available) or 1.0
        composite = sum(available[k] * self.weights.get(k, 0.0) for k in available) / total_weight
        composite = max(0.0, min(1.0, composite))

        explanation["weights_used"] = {k: self.weights.get(k, 0.0) for k in available}

        label = (
            "high_risk_signal"
            if composite >= 0.7
            else "moderate_risk_signal"
            if composite >= 0.4
            else "low_risk_signal"
        )

        return SignalScore(
            entity_id=entity_id,
            scorer=self.name,
            score=composite,
            label=label,
            explanation=explanation,
        )
