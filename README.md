# cancer-research

A modular, free-tools-only engine for cancer research signal discovery: pulls
genomic, structural (AlphaFold), and gene-disease association data for
cancer-relevant genes and combines it into an interpretable composite risk signal.

Built for plug-and-play extensibility -- new data sources, features, and scoring
strategies register into the system without modifying core code. See
`docs/ARCHITECTURE.md` for the full design and `docs/ROADMAP.md` for what's next.

## Quickstart (CLI)

```bash
uv sync --extra dev
uv run cancer-research list-plugins
uv run cancer-research run --genes TP53,KRAS,EGFR,BRCA1,BRCA2
uv run pytest
```

## Quickstart (multi-user web app)

Requires Postgres and Redis (either running locally, or via `docker compose up`
for the full stack including the frontend).

```bash
cp .env.example .env               # adjust CANCER_RESEARCH_JWT_SECRET_KEY etc.
uv sync --extra dev
uv run alembic upgrade head
uv run uvicorn cancer_research.api.main:app --reload &
uv run celery -A cancer_research.api.tasks worker --loglevel=info &
cd frontend && npm install && npm run dev
```

Then open http://localhost:5173, register an account, and submit a gene list --
each user only ever sees their own runs. See `docs/ARCHITECTURE.md` ("Web API &
Frontend" section) for how the pieces fit together, and `docker-compose.yml` for a
one-command deployment (`docker compose up`).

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
