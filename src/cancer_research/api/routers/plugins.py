"""Read-only introspection endpoints: what's registered, and the default gene set.

Mirrors cli.py's `list-plugins` command and `_default_genes()` helper exactly, just
returned as JSON instead of printed to stdout.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from fastapi import APIRouter

import cancer_research.connectors  # noqa: F401 - registers built-in connectors
import cancer_research.features  # noqa: F401 - registers built-in extractors
import cancer_research.reporting  # noqa: F401 - registers built-in reporters
import cancer_research.scoring  # noqa: F401 - registers built-in scorers
from cancer_research.api.schemas import PluginsResponse, SeedGenesResponse
from cancer_research.core.registry import (
    connector_registry,
    feature_registry,
    reporter_registry,
    scorer_registry,
)

router = APIRouter(prefix="/api", tags=["plugins"])

SEED_GENES_PATH = Path(__file__).resolve().parents[4] / "configs" / "genes.seed.yaml"


@router.get("/plugins", response_model=PluginsResponse)
async def list_plugins() -> PluginsResponse:
    return PluginsResponse(
        connectors=connector_registry.names(),
        feature_extractors=feature_registry.names(),
        signal_scorers=scorer_registry.names(),
        reporters=reporter_registry.names(),
    )


@router.get("/genes/seed", response_model=SeedGenesResponse)
async def seed_genes() -> SeedGenesResponse:
    if SEED_GENES_PATH.exists():
        data = yaml.safe_load(SEED_GENES_PATH.read_text()) or {}
        return SeedGenesResponse(genes=list(data.get("genes", [])))
    return SeedGenesResponse(genes=["TP53", "KRAS", "EGFR", "BRCA1", "BRCA2"])
