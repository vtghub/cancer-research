"""Shared pytest fixtures: fixture-file loading + a clean per-test HTTP cache dir so
respx mocks are always exercised (a stale on-disk cache would otherwise let a test
pass without ever hitting the mocked route)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cancer_research.core.http_client import CachingHttpClient

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text())


def load_fixture_text(name: str) -> str:
    return (FIXTURES_DIR / name).read_text()


@pytest.fixture
def cache_dir(tmp_path: Path) -> Path:
    return tmp_path / ".cache"


@pytest.fixture
def http_client(cache_dir: Path):
    def _make(base_url: str = "", headers: dict | None = None) -> CachingHttpClient:
        return CachingHttpClient(base_url=base_url, headers=headers, cache_dir=cache_dir)

    return _make


@pytest.fixture
def fixture_json():
    return load_fixture


@pytest.fixture
def fixture_text():
    return load_fixture_text
