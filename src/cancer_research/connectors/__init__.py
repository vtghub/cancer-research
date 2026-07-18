"""Importing this package registers all built-in DataConnectors."""

from cancer_research.connectors import (  # noqa: F401
    alphafold,
    clinvar,
    ensembl,
    open_targets,
    uniprot,
)
