"""Phase 3 roadmap placeholder -- no trained model in this pass.

Once bulk-trained classifiers exist (trained on TCGA/GEO data per docs/ROADMAP.md
Phase 3), a `TrainedClassifierScorer(SignalScorer)` implementation goes here. Because
`SignalScorer` is a single-method ABC (`score(entity_id, features) -> SignalScore`),
that scorer registers under the same scorer_registry and can be swapped in for, or
ensembled alongside, `scoring.composite.CompositeSignalScorer` purely via a
configs/pipeline.default.yaml edit -- no Pipeline code changes required.

Deliberately not registered in scorer_registry yet, for the same reason
features.imaging.HistopathologyFeatureExtractor is not registered: an unimplemented
scorer selectable via config would fail at pipeline run-time rather than at
wiring-time.
"""

from __future__ import annotations

from cancer_research.core.interfaces import SignalScorer
from cancer_research.core.models import FeatureRecord, SignalScore


class TrainedClassifierScorer(SignalScorer):
    name = "ml_classifier_v1"

    def __init__(self, model_path: str) -> None:
        raise NotImplementedError(
            "ML-trained scoring is a Phase 3 roadmap item (requires bulk TCGA/GEO "
            "training data, out of scope for this pass). See docs/ROADMAP.md."
        )

    def score(self, entity_id: str, features: list[FeatureRecord]) -> SignalScore:
        raise NotImplementedError
