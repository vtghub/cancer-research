"""The Pipeline chains connectors -> extractors -> scorers -> reporters per entity,
firing lifecycle hooks at each stage and isolating per-entity/per-connector failures
so one bad upstream response doesn't abort an entire run.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pluggy

from cancer_research.core.interfaces import DataConnector, FeatureExtractor, Reporter, SignalScorer
from cancer_research.core.models import FeatureRecord, RawRecord, SignalScore


@dataclass
class PipelineResult:
    entity_ids: list[str]
    raw_records: list[RawRecord] = field(default_factory=list)
    features: list[FeatureRecord] = field(default_factory=list)
    scores: list[SignalScore] = field(default_factory=list)
    reports: dict[str, str] = field(default_factory=dict)


class Pipeline:
    def __init__(
        self,
        connectors: list[DataConnector],
        extractors: list[FeatureExtractor],
        scorers: list[SignalScorer],
        reporters: list[Reporter],
        hooks: pluggy.PluginManager,
    ) -> None:
        self.connectors = connectors
        self.extractors = extractors
        self.scorers = scorers
        self.reporters = reporters
        self.hooks = hooks

    def _fetch_all(self, entity_id: str) -> list[RawRecord]:
        raw: list[RawRecord] = []
        for connector in self.connectors:
            self.hooks.hook.pre_fetch(entity_id=entity_id, connector_name=connector.name)
            try:
                records = connector.fetch(entity_id)
            except Exception as exc:  # noqa: BLE001 - deliberately broad: isolate per-connector failures
                self.hooks.hook.on_error(stage="fetch", entity_id=entity_id, error=exc)
                continue
            self.hooks.hook.post_fetch(
                entity_id=entity_id, connector_name=connector.name, records=records
            )
            raw.extend(records)
        return raw

    def _extract_all(self, raw: list[RawRecord]) -> list[FeatureRecord]:
        features: list[FeatureRecord] = []
        for extractor in self.extractors:
            relevant = [r for r in raw if not extractor.requires or r.source in extractor.requires]
            if not relevant:
                continue
            try:
                features.extend(extractor.extract(relevant))
            except Exception as exc:  # noqa: BLE001
                entity_id = relevant[0].entity_id if relevant else "unknown"
                self.hooks.hook.on_error(stage="extract", entity_id=entity_id, error=exc)
        return features

    def _score_all(self, entity_id: str, features: list[FeatureRecord]) -> list[SignalScore]:
        scores: list[SignalScore] = []
        for scorer in self.scorers:
            self.hooks.hook.pre_score(entity_id=entity_id, features=features)
            try:
                score = scorer.score(entity_id, features)
            except Exception as exc:  # noqa: BLE001
                self.hooks.hook.on_error(stage="score", entity_id=entity_id, error=exc)
                continue
            self.hooks.hook.post_score(entity_id=entity_id, score=score)
            scores.append(score)
        return scores

    def run(self, entity_ids: list[str]) -> PipelineResult:
        result = PipelineResult(entity_ids=entity_ids)
        for entity_id in entity_ids:
            raw = self._fetch_all(entity_id)
            result.raw_records.extend(raw)

            features = self._extract_all(raw)
            result.features.extend(features)

            entity_features = [f for f in features if f.entity_id == entity_id]
            scores = self._score_all(entity_id, entity_features)
            result.scores.extend(scores)

        for reporter in self.reporters:
            result.reports[reporter.name] = reporter.render(result.scores, result.features)

        return result
