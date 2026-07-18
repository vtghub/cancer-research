"""CLI entry point: `cancer-research run --genes TP53,KRAS,...`"""

from __future__ import annotations

import logging
from pathlib import Path

import typer
import yaml

from cancer_research.core.builder import DEFAULT_CONFIG_PATH, build_pipeline
from cancer_research.core.registry import (
    connector_registry,
    feature_registry,
    reporter_registry,
    scorer_registry,
)

app = typer.Typer(help="Modular, free-tools-only cancer research signal engine.")

SEED_GENES_PATH = Path(__file__).resolve().parents[2] / "configs" / "genes.seed.yaml"


def _default_genes() -> list[str]:
    if SEED_GENES_PATH.exists():
        data = yaml.safe_load(SEED_GENES_PATH.read_text()) or {}
        return list(data.get("genes", []))
    return ["TP53", "KRAS", "EGFR", "BRCA1", "BRCA2"]


@app.command()
def run(
    genes: str = typer.Option(
        None, "--genes", help="Comma-separated gene symbols. Defaults to configs/genes.seed.yaml."
    ),
    config: Path = typer.Option(DEFAULT_CONFIG_PATH, "--config", help="Pipeline config YAML path."),
    reporter: str = typer.Option(
        "markdown", "--reporter", help="Which reporter's output to print."
    ),
    verbose: bool = typer.Option(
        False, "--verbose", help="Enable debug logging of pipeline hooks."
    ),
) -> None:
    """Run the pipeline over a set of genes and print the chosen report."""
    if verbose:
        logging.basicConfig(level=logging.DEBUG)

    entity_ids = [g.strip().upper() for g in genes.split(",")] if genes else _default_genes()
    typer.echo(f"Running pipeline for: {', '.join(entity_ids)}", err=True)

    pipeline = build_pipeline(config_path=config)
    result = pipeline.run(entity_ids)

    if reporter not in result.reports:
        available = ", ".join(sorted(result.reports)) or "(none configured)"
        raise typer.BadParameter(f"Reporter {reporter!r} not in configured reporters: {available}")
    typer.echo(result.reports[reporter])


@app.command("list-plugins")
def list_plugins() -> None:
    """Show every connector/extractor/scorer/reporter currently registered."""
    import cancer_research.connectors  # noqa: F401
    import cancer_research.features  # noqa: F401
    import cancer_research.reporting  # noqa: F401
    import cancer_research.scoring  # noqa: F401

    typer.echo("Connectors: " + ", ".join(connector_registry.names()))
    typer.echo("Feature extractors: " + ", ".join(feature_registry.names()))
    typer.echo("Signal scorers: " + ", ".join(scorer_registry.names()))
    typer.echo("Reporters: " + ", ".join(reporter_registry.names()))


if __name__ == "__main__":
    app()
