"""Stub only (Phase 4 roadmap item) -- no histopathology/imaging model implemented yet.

Establishes the interface now so the plugin architecture doesn't need reshaping when a
real imaging extractor lands, e.g. against free datasets like TCGA diagnostic slide
images or PatchCamelyon, most likely via a lightweight free torchvision CNN.
"""

from __future__ import annotations

from cancer_research.core.interfaces import ImagingFeatureExtractor
from cancer_research.core.models import FeatureRecord, RawRecord


class HistopathologyFeatureExtractor(ImagingFeatureExtractor):
    """Not implemented in this pass. See docs/ROADMAP.md Phase 4.

    Deliberately not registered in feature_registry yet -- registering a
    NotImplementedError-raising extractor would let it be selected via
    configs/pipeline.default.yaml and fail at runtime instead of at wiring-time.
    Register it once a concrete implementation exists.
    """

    name = "histopathology_imaging"
    requires = ["imaging_slides"]  # placeholder source name for a future DataConnector

    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        raise NotImplementedError(
            "Imaging feature extraction is a Phase 4 roadmap item; no model is "
            "implemented in this pass. See docs/ROADMAP.md."
        )
