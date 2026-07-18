"""Builds a Pipeline from a YAML config (configs/pipeline.default.yaml by default),
resolving component names against the registries. Importing connectors/features/
scoring/reporting triggers their registration decorators as a side effect.
"""

from __future__ import annotations

from pathlib import Path

import yaml

import cancer_research.connectors  # noqa: F401 - registers built-in connectors
import cancer_research.features  # noqa: F401 - registers built-in extractors
import cancer_research.reporting  # noqa: F401 - registers built-in reporters
import cancer_research.scoring  # noqa: F401 - registers built-in scorers
from cancer_research.core.hooks import LoggingHooks, build_hook_manager, hookimpl
from cancer_research.core.pipeline import Pipeline
from cancer_research.core.plugin_loader import load_entry_point_plugins
from cancer_research.core.registry import (
    connector_registry,
    feature_registry,
    reporter_registry,
    scorer_registry,
)

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs" / "pipeline.default.yaml"

_HOOK_PLUGINS = {"logging": LoggingHooks}


def build_pipeline(
    config_path: Path | None = None, load_third_party_plugins: bool = True
) -> Pipeline:
    if load_third_party_plugins:
        load_entry_point_plugins()

    config = yaml.safe_load((config_path or DEFAULT_CONFIG_PATH).read_text())

    connectors = [connector_registry.get(name)() for name in config.get("connectors", [])]
    extractors = [feature_registry.get(name)() for name in config.get("extractors", [])]
    scorers = [scorer_registry.get(name)() for name in config.get("scorers", [])]
    reporters = [reporter_registry.get(name)() for name in config.get("reporters", [])]

    hooks = build_hook_manager()
    for hook_name in config.get("hooks", []):
        plugin_cls = _HOOK_PLUGINS.get(hook_name)
        if plugin_cls is not None:
            hooks.register(plugin_cls())

    return Pipeline(connectors, extractors, scorers, reporters, hooks)


__all__ = ["build_pipeline", "DEFAULT_CONFIG_PATH", "hookimpl"]
