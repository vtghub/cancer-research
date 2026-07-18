# Architecture

## Goal

A modular, free-tools-only engine that pulls genomic, structural, and association
data for cancer-relevant genes/variants and computes an interpretable composite
signal score. Built for plug-and-play extensibility: new data sources, features, and
scoring strategies register into the system without modifying core code.

## Plugin/hook design

Mirrors the trait+registry pattern used by the sibling `mcp-native-core` project
(`StructuralExtractor`/`SearchBackend` traits + registries there; ABCs + registries
here).

- **Interfaces** (`core/interfaces.py`): `DataConnector`, `FeatureExtractor`
  (with `ImagingFeatureExtractor` as an unimplemented stub subclass -- see Roadmap),
  `SignalScorer`, `Reporter`. Each is a small ABC with one core method.
- **Registries** (`core/registry.py`): one name-keyed `Registry[T]` per interface,
  decorator-based registration (`@connector_registry.register("clinvar")`),
  last-registered-wins.
- **Third-party plugins** (`core/plugin_loader.py`): any installed package can
  register a connector/extractor/scorer/reporter via Python entry points
  (`cancer_research.connectors`, `.features`, `.scorers`, `.reporters`) without
  being in this repo at all.
- **Hooks** (`core/hooks.py`): `pluggy`-based lifecycle hooks (`pre_fetch`,
  `post_fetch`, `pre_score`, `post_score`, `on_error`) fired by the `Pipeline`
  around each stage. Registries answer "what runs"; hooks answer "what happens
  around each run" (logging, in `LoggingHooks`; a future plugin could add caching,
  metrics, or MEMORY.md auto-append here without touching the Pipeline).
- **Pipeline** (`core/pipeline.py`): orchestrates connectors -> extractors ->
  scorers -> reporters per entity. Per-connector/extractor/scorer failures are
  routed through `on_error` and do not abort the run for other entities.
- **Composition is config-driven**: `configs/pipeline.default.yaml` lists which
  registered components to instantiate, by name. Swapping components is a config
  edit (see `core/builder.py`), not a code change.

## Data flow (this pass)

```
gene symbol (e.g. "TP53")
  -> DataConnectors (clinvar, ensembl, uniprot, alphafold, open_targets) -> RawRecords
  -> FeatureExtractors (clinical_significance, alphafold_structural, association_strength) -> FeatureRecords
  -> SignalScorers (composite) -> SignalScore (+ explanation)
  -> Reporters (json, markdown) -> report text
```

## AlphaFold integration

`features/structural.py`'s `StructuralFeatureExtractor` downloads the AlphaFold DB
CIF file for a gene's canonical UniProt accession (resolved via `connectors/uniprot.py`,
looked up by `connectors/alphafold.py`), parses per-residue pLDDT confidence from the
CIF's B-factor column via `Bio.PDB.MMCIFParser`, and cross-references known ClinVar
variant residue positions against it.

**Important interpretation nuance**: AlphaFold's pLDDT is a *prediction-confidence*
score, not a stability score. A mutation in an already-disordered (low-pLDDT) region
is *less* informative than one in a high-confidence, well-structured region --
disordered regions are often genuinely flexible/mutation-tolerant. `scoring/composite.py`
therefore computes `structural_disruption_signal` as `(local_pLDDT / 100) *
clinical_significance_weight` -- a variant only reads as "structurally disruptive" if
it is *both* independently flagged pathogenic by ClinVar *and* sits in a well-resolved
region. Naively treating low pLDDT as "more disrupted" would get this backwards.

Multi-fragment AlphaFold entries (very long proteins like BRCA2 may be split across
multiple model fragments) are stitched by `uniprotStart` order; if fragments overlap
or don't tile cleanly, this is logged as a `structural_coverage_notes` feature rather
than silently guessed at.

ColabFold (on-demand folding of novel mutant sequences not in AlphaFold DB) is
deliberately not built in this pass -- see `docs/ROADMAP.md` Phase 5.

## Signal design

See `scoring/composite.py` docstring for the full sub-signal derivation. Summary:

- `clinical_significance_signal`: ClinVar pathogenicity weight x review-star
  confidence multiplier (0 stars -> 0.5x, 4 stars -> 1.0x).
- `structural_disruption_signal`: see AlphaFold nuance above.
- `association_strength_signal`: Open Targets gene-disease association score,
  already 0-1.

Combined via a weighted average (`configs/scoring_weights.yaml`) over only the
sub-signals actually available for a given entity -- missing data is excluded from
the average, not treated as zero. Gene role (tumor suppressor vs. oncogene, from
`data/gene_roles.yaml`) is attached as contextual explanation, not a numeric weight.

**Phase 3 extension point**: `SignalScorer` is a one-method ABC, so a future
`TrainedClassifierScorer` (trained on bulk TCGA/GEO data) registers under the same
`scorer_registry` and swaps in via config -- no `Pipeline` changes required.

## MCP wiring (mcp-native-core as token optimizer)

See `CLAUDE.md`. `.mcp.json` registers the sibling `mcp-native-core` binary as a
development-time MCP server; it is never imported or called by the pipeline itself.

## Web API & Frontend

A multi-user web app wraps the pipeline for interactive use, without changing the
pipeline itself -- `api/tasks.py`'s Celery task calls `core.builder.build_pipeline()`
exactly as `cli.py` does.

**Backend** (`src/cancer_research/api/`): FastAPI + PostgreSQL (via SQLAlchemy 2.0's
`psycopg` dialect, which supports both sync and async against the same URL) + Celery/Redis.

- `models_db.py`: `User` and `Run` (one row per submitted analysis, `user_id`-scoped).
  `Run.results` stores the serialized `PipelineResult` as one JSON blob rather than
  normalizing into per-score tables -- simplest thing that supports "view my past
  runs"; revisit if cross-run score querying is ever needed.
- `routers/runs.py`: `POST /api/runs` creates a `Run` (`status=pending`) and enqueues
  `run_pipeline_task.delay(run_id)` -- returns immediately without waiting on the 5
  live API calls per gene. Every read (`GET /api/runs/{id}`, list, report) is scoped
  to `current_user`; a run that exists but isn't yours 404s rather than 403s, so its
  existence isn't leaked. This isolation is the core multi-user guarantee, covered by
  `tests/api/test_runs.py::test_run_isolation_between_users`.
- `api/tasks.py`: the Celery task that actually runs the pipeline, off the
  request-handling path. Runs asynchronously against a real worker in production;
  `tests/api/conftest.py` sets `task_always_eager=True` so it runs synchronously
  in-process during tests (no Redis needed there).
- Auth (`security.py`): bcrypt password hashing (direct `bcrypt` calls, not
  `passlib` -- see MEMORY.md for why), JWT in an httpOnly cookie set on
  login/register. No email verification/SMTP -- self-registration with immediate
  login, a pragmatic default for a self-hosted tool.
- Migrations: Alembic (`alembic/`), one initial revision creating `users` + `runs`.

**Frontend** (`frontend/`): React + Vite + TypeScript SPA, TanStack Query for data
fetching (with `refetchInterval` polling a run until it reaches a terminal status --
how the UI "watches" a Celery job without WebSockets), react-router-dom for routing,
Tailwind for styling. The Vite dev server proxies `/api` to the backend
(`vite.config.ts`) so the session cookie stays same-origin; the production nginx
container (`frontend/Dockerfile`, `frontend/nginx.conf`) does the same.

**Deployment**: `docker-compose.yml` runs `db` (Postgres), `redis`, `api` (uvicorn,
runs `alembic upgrade head` on start), `worker` (Celery), and `frontend` (nginx
serving the built SPA). One root `Dockerfile` serves both `api` and `worker` --
only the command differs.

