# cancer-research

A modular, free-tools-only engine for cancer research signal discovery: pulls
genomic, structural (AlphaFold), and gene-disease association data for
cancer-relevant genes and combines it into an interpretable composite risk signal.

Built for plug-and-play extensibility -- new data sources, features, and scoring
strategies register into the system without modifying core code. See
`docs/ARCHITECTURE.md` for the full design and `docs/ROADMAP.md` for what's next.

## Quickstart

```bash
uv sync --extra dev
uv run cancer-research list-plugins
uv run cancer-research run --genes TP53,KRAS,EGFR,BRCA1,BRCA2
uv run pytest
```

## What this is (and isn't) yet

This pass ships the full plugin architecture plus one real, working pipeline over
five live free data sources (ClinVar, Ensembl, UniProt, AlphaFold DB, Open Targets)
for a seed set of well-known pan-cancer driver genes. It does not yet include
trained ML classifiers on bulk datasets, cancer-type-specific tuning, imaging
models, or on-demand structure prediction for novel mutants -- those are explicit
roadmap phases (`docs/ROADMAP.md`), and the interfaces here (`core/interfaces.py`)
are designed so each plugs in later without reshaping the architecture.

**Live network note**: this pass was built in a sandbox that blocks outbound calls
to the APIs above, so the `run` command was validated with realistic mocked
fixtures (`tests/fixtures/`, `pytest`) rather than live data directly in that
environment. Live verification runs instead via
`.github/workflows/live-verification.yml` on GitHub's hosted runners (which have
normal internet access) -- see `docs/DATA_SOURCES.md` and `MEMORY.md`.

## Development

See `CLAUDE.md` for the mcp-native-core token-optimizer wiring used by Claude Code
sessions working on this repo, and `docs/DATA_SOURCES.md` for per-source details
(rate limits, auth, deferred sources).
