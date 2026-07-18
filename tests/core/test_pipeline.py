from __future__ import annotations

from cancer_research.core.hooks import build_hook_manager, hookimpl
from cancer_research.core.interfaces import DataConnector, FeatureExtractor, Reporter, SignalScorer
from cancer_research.core.models import FeatureRecord, RawRecord, SignalScore
from cancer_research.core.pipeline import Pipeline


class WorkingConnector(DataConnector):
    name = "working"

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        return [RawRecord(source=self.name, entity_id=entity_id, payload={"ok": True})]

    def health_check(self) -> bool:
        return True


class FailingConnector(DataConnector):
    name = "failing"

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        raise RuntimeError("upstream is down")

    def health_check(self) -> bool:
        return False


class EchoExtractor(FeatureExtractor):
    name = "echo"

    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        return [
            FeatureRecord(
                entity_id=r.entity_id, feature_name="seen", value=True, extractor=self.name
            )
            for r in records
        ]


class ConstantScorer(SignalScorer):
    name = "constant"

    def score(self, entity_id: str, features: list[FeatureRecord]) -> SignalScore:
        return SignalScore(entity_id=entity_id, scorer=self.name, score=0.5, label="const")


class JoinReporter(Reporter):
    name = "join"

    def render(self, scores: list[SignalScore], features: list[FeatureRecord]) -> str:
        return ",".join(s.entity_id for s in scores)


class RecordingHooks:
    def __init__(self) -> None:
        self.events: list[tuple] = []

    @hookimpl
    def pre_fetch(self, entity_id: str, connector_name: str) -> None:
        self.events.append(("pre_fetch", entity_id, connector_name))

    @hookimpl
    def post_fetch(self, entity_id: str, connector_name: str, records: list) -> None:
        self.events.append(("post_fetch", entity_id, connector_name, len(records)))

    @hookimpl
    def on_error(self, stage: str, entity_id: str, error: Exception) -> None:
        self.events.append(("on_error", stage, entity_id, str(error)))

    @hookimpl
    def pre_score(self, entity_id: str, features: list) -> None:
        self.events.append(("pre_score", entity_id))

    @hookimpl
    def post_score(self, entity_id: str, score) -> None:
        self.events.append(("post_score", entity_id, score.score))


def _build_pipeline(connectors, recording_hooks):
    hooks = build_hook_manager()
    hooks.register(recording_hooks)
    return Pipeline(
        connectors=connectors,
        extractors=[EchoExtractor()],
        scorers=[ConstantScorer()],
        reporters=[JoinReporter()],
        hooks=hooks,
    )


def test_pipeline_happy_path_fires_hooks_in_order() -> None:
    recording = RecordingHooks()
    pipeline = _build_pipeline([WorkingConnector()], recording)

    result = pipeline.run(["TP53"])

    assert result.scores[0].entity_id == "TP53"
    assert result.reports["join"] == "TP53"
    kinds = [e[0] for e in recording.events]
    assert kinds == ["pre_fetch", "post_fetch", "pre_score", "post_score"]


def test_pipeline_isolates_connector_failure_and_continues() -> None:
    recording = RecordingHooks()
    pipeline = _build_pipeline([FailingConnector(), WorkingConnector()], recording)

    result = pipeline.run(["TP53"])

    # The failing connector's error was routed through on_error, not raised.
    error_events = [e for e in recording.events if e[0] == "on_error"]
    assert len(error_events) == 1
    assert error_events[0][1] == "fetch"

    # The working connector's data still made it all the way to a score.
    assert len(result.scores) == 1
    assert result.scores[0].entity_id == "TP53"


def test_pipeline_handles_multiple_entities_independently() -> None:
    recording = RecordingHooks()
    pipeline = _build_pipeline([WorkingConnector()], recording)

    result = pipeline.run(["TP53", "KRAS"])

    assert {s.entity_id for s in result.scores} == {"TP53", "KRAS"}
