"""Abstract base contracts every plugin (connector/extractor/scorer/reporter) implements.

Mirrors the trait+registry pattern used by mcp-native-core's StructuralExtractor and
SearchBackend traits: a small ABC per role, registered by name in core.registry, and
composed at runtime by core.pipeline.Pipeline.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from cancer_research.core.models import FeatureRecord, RawRecord, SignalScore


class DataConnector(ABC):
    """Fetches raw data for one entity (e.g. a gene symbol) from one external source."""

    name: str

    @abstractmethod
    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        """Return zero or more RawRecords for the given entity. Must not raise on
        "not found" (return an empty list); may raise on transport/parse failure,
        which the Pipeline will route through the on_error hook."""

    @abstractmethod
    def health_check(self) -> bool:
        """Cheap liveness check against the upstream source (e.g. a HEAD request)."""


class FeatureExtractor(ABC):
    """Derives FeatureRecords from the RawRecords a pipeline run has collected so far."""

    name: str
    requires: list[str] = []  # connector names whose RawRecords this extractor consumes

    @abstractmethod
    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        """records is pre-filtered by the Pipeline to those from `requires` sources
        (or all records, if `requires` is empty)."""


class ImagingFeatureExtractor(FeatureExtractor):
    """Stub interface only (Phase 4 roadmap item) — no concrete implementation yet.

    Establishes the contract now (consuming imaging RawRecords, e.g. whole-slide or
    DICOM references) so the pipeline/registry never need to change shape when a real
    histopathology extractor is added later.
    """

    @abstractmethod
    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        raise NotImplementedError


class SignalScorer(ABC):
    """Combines FeatureRecords for one entity into a single interpretable SignalScore."""

    name: str

    @abstractmethod
    def score(self, entity_id: str, features: list[FeatureRecord]) -> SignalScore: ...


class Reporter(ABC):
    """Renders a finished pipeline run (scores + supporting features) as output text."""

    name: str

    @abstractmethod
    def render(self, scores: list[SignalScore], features: list[FeatureRecord]) -> str: ...
