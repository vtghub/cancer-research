"""Typed data contracts passed between connectors, extractors, scorers, and reporters."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


def _utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


class RawRecord(BaseModel):
    """Unprocessed payload fetched from a single DataConnector."""

    source: str
    entity_id: str
    payload: dict[str, Any]
    fetched_at: str = Field(default_factory=_utcnow_iso)
    schema_version: str = "1.0"


class FeatureRecord(BaseModel):
    """A single derived signal/feature for an entity, with provenance back to raw data."""

    entity_id: str
    feature_name: str
    value: float | str | bool | dict[str, Any]
    extractor: str
    provenance: list[str] = Field(default_factory=list)


class SignalScore(BaseModel):
    """A composite or sub-score produced by a SignalScorer, with an interpretable breakdown."""

    entity_id: str
    scorer: str
    score: float
    label: str | None = None
    explanation: dict[str, Any] = Field(default_factory=dict)
