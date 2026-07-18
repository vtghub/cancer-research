"""Pluggy-based lifecycle hooks fired around each pipeline stage.

Registries (core.registry) answer "what runs"; hooks answer "what happens around each
run" — logging, caching, metrics, error routing. Any plugin can implement a subset of
these via @hookimpl; the PipelineHookManager below fires all registered implementations
at each point.
"""

from __future__ import annotations

import pluggy

from cancer_research.core.models import FeatureRecord, RawRecord, SignalScore

HOOK_NAMESPACE = "cancer_research"

hookspec = pluggy.HookspecMarker(HOOK_NAMESPACE)
hookimpl = pluggy.HookimplMarker(HOOK_NAMESPACE)


class PipelineHookSpecs:
    @hookspec
    def pre_fetch(self, entity_id: str, connector_name: str) -> None:
        """Called immediately before a connector's fetch() is invoked."""

    @hookspec
    def post_fetch(self, entity_id: str, connector_name: str, records: list[RawRecord]) -> None:
        """Called after a connector's fetch() succeeds."""

    @hookspec
    def pre_score(self, entity_id: str, features: list[FeatureRecord]) -> None:
        """Called before a scorer's score() is invoked."""

    @hookspec
    def post_score(self, entity_id: str, score: SignalScore) -> None:
        """Called after a scorer's score() succeeds."""

    @hookspec
    def on_error(self, stage: str, entity_id: str, error: Exception) -> None:
        """Called whenever a connector/extractor/scorer raises; the Pipeline continues
        on to the next entity/component rather than aborting the whole run."""


def build_hook_manager() -> pluggy.PluginManager:
    manager = pluggy.PluginManager(HOOK_NAMESPACE)
    manager.add_hookspecs(PipelineHookSpecs)
    return manager


class LoggingHooks:
    """Built-in reference hookimpl: logs each pipeline stage transition."""

    def __init__(self) -> None:
        import logging

        self._log = logging.getLogger("cancer_research.pipeline")

    @hookimpl
    def pre_fetch(self, entity_id: str, connector_name: str) -> None:
        self._log.debug("fetch start entity=%s connector=%s", entity_id, connector_name)

    @hookimpl
    def post_fetch(self, entity_id: str, connector_name: str, records: list[RawRecord]) -> None:
        self._log.debug(
            "fetch done entity=%s connector=%s records=%d",
            entity_id,
            connector_name,
            len(records),
        )

    @hookimpl
    def pre_score(self, entity_id: str, features: list[FeatureRecord]) -> None:
        self._log.debug("score start entity=%s features=%d", entity_id, len(features))

    @hookimpl
    def post_score(self, entity_id: str, score: SignalScore) -> None:
        self._log.debug(
            "score done entity=%s scorer=%s value=%.3f", entity_id, score.scorer, score.score
        )

    @hookimpl
    def on_error(self, stage: str, entity_id: str, error: Exception) -> None:
        self._log.warning("error stage=%s entity=%s: %s", stage, entity_id, error)
