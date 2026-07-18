"""Renders pipeline results as JSON."""

from __future__ import annotations

import json

from cancer_research.core.interfaces import Reporter
from cancer_research.core.models import FeatureRecord, SignalScore
from cancer_research.core.registry import reporter_registry


@reporter_registry.register("json")
class JsonReporter(Reporter):
    name = "json"

    def render(self, scores: list[SignalScore], features: list[FeatureRecord]) -> str:
        payload = {
            "scores": [s.model_dump() for s in scores],
            "features": [f.model_dump() for f in features],
        }
        return json.dumps(payload, indent=2, default=str)
