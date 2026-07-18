"""Live smoke tests against the real free APIs -- excluded by default (see
pyproject.toml's `addopts = "-m 'not live'"`), run explicitly via `pytest -m live`.

This sandbox's dev environment blocks outbound access to these APIs (see
MEMORY.md), so these tests were written against documented schemas and could not
be exercised here. They are designed to run on GitHub Actions (see
.github/workflows/live-verification.yml), whose hosted runners have normal
internet access, to catch upstream API schema drift that mocked fixture-based
tests can't detect by themselves.
"""

from __future__ import annotations

import pytest

from cancer_research.connectors.alphafold import AlphaFoldConnector
from cancer_research.connectors.clinvar import ClinVarConnector
from cancer_research.connectors.ensembl import EnsemblConnector
from cancer_research.connectors.open_targets import OpenTargetsConnector
from cancer_research.connectors.uniprot import UniProtConnector
from cancer_research.core.builder import build_pipeline

pytestmark = pytest.mark.live


def test_clinvar_returns_variants_for_tp53() -> None:
    records = ClinVarConnector().fetch("TP53")
    assert records, "expected at least one ClinVar variant for TP53"
    entry = records[0].payload
    assert "germline_classification" in entry or "clinical_significance" in entry


def test_ensembl_resolves_tp53_gene_id() -> None:
    records = EnsemblConnector().fetch("TP53")
    assert records
    assert records[0].payload["id"].startswith("ENSG")


def test_uniprot_resolves_tp53_accession() -> None:
    records = UniProtConnector().fetch("TP53")
    assert records
    assert records[0].payload["primaryAccession"] == "P04637"


def test_alphafold_returns_model_for_tp53() -> None:
    records = AlphaFoldConnector().fetch("TP53")
    assert records
    fragments = records[0].payload["fragments"]
    assert fragments
    assert fragments[0]["cifUrl"].startswith("https://alphafold.ebi.ac.uk/files/")


def test_open_targets_returns_cancer_associations_for_tp53() -> None:
    records = OpenTargetsConnector().fetch("TP53")
    assert records
    assert records[0].payload["cancer_associations"]


def test_full_pipeline_produces_scores_for_seed_genes() -> None:
    pipeline = build_pipeline()
    result = pipeline.run(["TP53", "KRAS", "EGFR", "BRCA1", "BRCA2"])

    assert result.scores, "expected at least one composite score across the seed genes"
    for score in result.scores:
        assert 0.0 <= score.score <= 1.0
        assert score.label is not None

    assert "markdown" in result.reports
    assert result.reports["markdown"].strip()
