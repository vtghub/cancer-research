"""Name-keyed registries for each plugin role, analogous to mcp-native-core's
ExtractorRegistry / SearchBackendRegistry (last-registered-wins per name)."""

from __future__ import annotations

from typing import Generic, TypeVar

from cancer_research.core.interfaces import (
    DataConnector,
    FeatureExtractor,
    Reporter,
    SignalScorer,
)

T = TypeVar("T")


class Registry(Generic[T]):
    def __init__(self, kind: str) -> None:
        self._kind = kind
        self._items: dict[str, type[T]] = {}

    def register(self, name: str):
        def _decorator(cls: type[T]) -> type[T]:
            self._items[name] = cls
            return cls

        return _decorator

    def get(self, name: str) -> type[T]:
        try:
            return self._items[name]
        except KeyError as exc:
            available = ", ".join(sorted(self._items)) or "(none registered)"
            raise KeyError(
                f"No {self._kind} registered under {name!r}. Available: {available}"
            ) from exc

    def all(self) -> dict[str, type[T]]:
        return dict(self._items)

    def names(self) -> list[str]:
        return sorted(self._items)


connector_registry: Registry[DataConnector] = Registry("connector")
feature_registry: Registry[FeatureExtractor] = Registry("feature extractor")
scorer_registry: Registry[SignalScorer] = Registry("signal scorer")
reporter_registry: Registry[Reporter] = Registry("reporter")
