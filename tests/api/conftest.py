"""API test fixtures: a throwaway SQLite DB per test (shared between the async
FastAPI session and the sync session the Celery task uses), Celery in eager mode
(no real Redis/broker needed -- tasks run in-process, synchronously, on `.delay()`),
and a fake pipeline (no live network calls) swapped in for the real
`build_pipeline()`.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

from cancer_research.api import tasks as tasks_module
from cancer_research.api.db import Base, get_db
from cancer_research.api.main import app
from cancer_research.core.hooks import build_hook_manager
from cancer_research.core.interfaces import DataConnector, FeatureExtractor, Reporter, SignalScorer
from cancer_research.core.models import FeatureRecord, RawRecord, SignalScore
from cancer_research.core.pipeline import Pipeline


class FakeConnector(DataConnector):
    name = "fake"

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        return [RawRecord(source=self.name, entity_id=entity_id, payload={"ok": True})]

    def health_check(self) -> bool:
        return True


class FakeExtractor(FeatureExtractor):
    name = "fake"

    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        return [
            FeatureRecord(
                entity_id=r.entity_id, feature_name="fake_feature", value=1.0, extractor=self.name
            )
            for r in records
        ]


class FakeScorer(SignalScorer):
    name = "fake"

    def score(self, entity_id: str, features: list[FeatureRecord]) -> SignalScore:
        return SignalScore(entity_id=entity_id, scorer=self.name, score=0.42, label="test_signal")


class FakeReporter(Reporter):
    def __init__(self, name: str) -> None:
        self.name = name

    def render(self, scores: list[SignalScore], features: list[FeatureRecord]) -> str:
        return f"{self.name} report: " + ", ".join(s.entity_id for s in scores)


def _fake_build_pipeline(*args: object, **kwargs: object) -> Pipeline:
    return Pipeline(
        connectors=[FakeConnector()],
        extractors=[FakeExtractor()],
        scorers=[FakeScorer()],
        reporters=[FakeReporter("markdown"), FakeReporter("json")],
        hooks=build_hook_manager(),
    )


@pytest.fixture(autouse=True)
def _patch_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tasks_module, "build_pipeline", _fake_build_pipeline)


@pytest.fixture(autouse=True)
def _celery_eager() -> None:
    tasks_module.celery_app.conf.update(task_always_eager=True, task_eager_propagates=True)


@pytest_asyncio.fixture
async def client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[AsyncClient]:
    db_path = tmp_path / "test.db"
    async_engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", future=True)
    sync_engine = create_engine(f"sqlite:///{db_path}", future=True)

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    test_async_session = async_sessionmaker(async_engine, expire_on_commit=False)
    test_sync_session = sessionmaker(sync_engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator:
        async with test_async_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(tasks_module, "get_sync_db", lambda: test_sync_session())

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await async_engine.dispose()
