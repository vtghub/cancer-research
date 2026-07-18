"""Loads out-of-tree plugins via Python entry points, so a third-party package can add
a connector/extractor/scorer/reporter without modifying this repo at all.

A plugin package declares, in its own pyproject.toml:

    [project.entry-points."cancer_research.connectors"]
    my_source = "my_package.connectors:MySourceConnector"

and calling `load_entry_point_plugins()` here will import and register it into the
matching core.registry.Registry, exactly as if it had been decorated in-tree with
`@connector_registry.register("my_source")`.
"""

from __future__ import annotations

from importlib.metadata import entry_points

from cancer_research.core.registry import (
    Registry,
    connector_registry,
    feature_registry,
    reporter_registry,
    scorer_registry,
)

ENTRY_POINT_GROUPS: dict[str, Registry] = {
    "cancer_research.connectors": connector_registry,
    "cancer_research.features": feature_registry,
    "cancer_research.scorers": scorer_registry,
    "cancer_research.reporters": reporter_registry,
}


def load_entry_point_plugins() -> list[str]:
    """Discovers and registers all installed third-party plugins. Returns the list of
    "group:name" strings that were registered, for logging/diagnostics."""
    loaded: list[str] = []
    for group, registry in ENTRY_POINT_GROUPS.items():
        for ep in entry_points(group=group):
            plugin_cls = ep.load()
            registry.register(ep.name)(plugin_cls)
            loaded.append(f"{group}:{ep.name}")
    return loaded
