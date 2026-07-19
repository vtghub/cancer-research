# MEMORY.md — Cancer Research Engine Dev Log

## Purpose

Running log of decisions, discoveries, and open questions during implementation.
Update this file in the SAME commit as the change it documents. Append, don't
rewrite history.

## Decisions Log

- 2026-07-18: Chose **Python 3.12 + uv** over Poetry/other stacks — standard
  bioinformatics ecosystem (Biopython, scikit-learn, pandas), uv is a fast
  single-binary free tool with no separate Python install dependency.
- 2026-07-18: Chose **pluggy** (pytest's own plugin library) for pre/post lifecycle
  hooks, layered on top of plain dict-based registries for
  connector/extractor/scorer/reporter lookup — registries answer "what runs",
  hooks answer "what happens around each run" (logging, error routing). This
  mirrors mcp-native-core's trait+registry pattern while adding the "hooks"
  mechanism the user explicitly asked for.
- 2026-07-18: Implemented 5 connectors this pass (ClinVar, Ensembl, UniProt,
  AlphaFold DB, Open Targets) instead of a 6th (PubTator3/MyVariant), keeping scope
  to sources with simple, well-documented live single-gene lookups. PubTator3 and
  MyVariant.info documented as Phase 2 candidates in `docs/DATA_SOURCES.md`.
- 2026-07-18: **Structural signal design nuance** — `structural_disruption_signal`
  is `(local_pLDDT / 100) * clinical_significance_weight`, NOT raw pLDDT and NOT
  "100 - pLDDT". AlphaFold's pLDDT is a prediction-confidence score, not a
  stability score; a pathogenic variant in a well-resolved (high-confidence) region
  is the stronger disruption signal, not one in an already-disordered region. Get
  this backwards and the signal actively misleads. See `features/structural.py`
  and `scoring/composite.py` docstrings.
- 2026-07-18: Review-star confidence multiplier for ClinVar significance is
  `0.5 + 0.125 * stars` (0 stars -> 0.5x, 4 stars -> 1.0x) rather than
  `stars / 4` (which would zero out the large fraction of ClinVar entries with 0-1
  stars, even when their classification is otherwise informative).
- 2026-07-18: Missing sub-signals are excluded from `CompositeSignalScorer`'s
  weighted average (renormalized over only what's available), not treated as 0 —
  so a gene with no AlphaFold structural data available still gets a meaningful
  score from its other sub-signals instead of being penalized for missing data.
- 2026-07-18: `features/imaging.py` (`HistopathologyFeatureExtractor`) and
  `scoring/ml.py` (`TrainedClassifierScorer`) are real ABC-conforming stub classes
  that raise `NotImplementedError`, deliberately **not registered** in their
  respective registries — so they can't be silently selected via
  `configs/pipeline.default.yaml` and fail at pipeline run-time. They'll be
  registered once real implementations land (Phase 3/4).
- 2026-07-18: **Multi-user FastAPI + React web app added** (user-requested,
  separate from the CLI-only pass above). Confirmed via user Q&A: PostgreSQL (not
  SQLite) for "production multi-user" grade; Celery+Redis (not in-process
  background tasks) since each run makes 5 sequential live API calls per gene;
  React+Vite+TypeScript SPA (not server-rendered); httpOnly session cookie (not a
  client-held Bearer token). See `docs/ARCHITECTURE.md` "Web API & Frontend"
  section for the resulting design.
- 2026-07-18: `Run.results` stores the serialized `PipelineResult` as one JSON
  blob per run (SQLAlchemy generic `JSON`, not Postgres `JSONB`, so the same
  models work against SQLite in tests) rather than normalizing scores into
  per-row tables — simplest thing that supports "view my past runs". Revisit if
  cross-run score querying (e.g. "show me every run where TP53 scored >0.7")
  becomes a real requirement.
- 2026-07-18: **Dropped `passlib` for password hashing, call `bcrypt` directly.**
  `passlib[bcrypt]==1.7.4`'s `CryptContext` is incompatible with `bcrypt>=4.1`:
  its bundled backend-detection self-test hashes a long internal string that
  trips bcrypt's now-strict 72-byte limit (`ValueError: password cannot be longer
  than 72 bytes`), and it also fails to read `bcrypt.__about__.__version__`
  (removed in modern bcrypt). `passlib` hasn't had a release since 2020 and this
  incompatibility is a known, unresolved ecosystem issue — calling `bcrypt.hashpw`/
  `bcrypt.checkpw` directly (`api/security.py`) sidesteps it entirely.
  `schemas.UserCreate.password` is capped at 72 chars to match bcrypt's real
  limit, so a too-long password 422s at the API boundary instead of 500ing at
  hash time.
- 2026-07-18: `Run.created_at`/`User.created_at` use a Python-side
  `default=lambda: datetime.now(UTC)` rather than `server_default=func.now()`.
  SQLite's `CURRENT_TIMESTAMP` (what `func.now()` maps to there) only has
  second resolution, so two rows created within the same second tied on
  `created_at` and made `ORDER BY created_at DESC` non-deterministic in tests
  (`test_list_runs_orders_newest_first` flaked on this before the fix). Postgres
  itself has microsecond resolution, so this was purely a SQLite-testing
  artifact, but the Python-side default fixes it uniformly on both.
- 2026-07-18: The create-run endpoint returns the `Run` row **as of creation**
  (`status="pending"`), not post-task state — even under Celery's eager-test mode,
  the task writes through a separate DB session, so the in-memory ORM object the
  endpoint already fetched doesn't reflect it. This is the *correct* contract for
  an async job API (real workers process asynchronously; polling
  `GET /api/runs/{id}` is how the client observes completion), not a bug — an
  early test wrongly assumed otherwise and was corrected rather than the endpoint.

## Data Source Quirks & Rate Limits

- **ClinVar (NCBI E-utilities)**: esummary's significance field was renamed from
  `clinical_significance` to `germline_classification` in a later API version;
  `features/clinical.py` checks both keys defensively. No API key required but
  NCBI's usage policy asks for `tool`/`email` params (set via
  `CANCER_RESEARCH_CONTACT_EMAIL` env var) and recommends a free API key
  (`CANCER_RESEARCH_NCBI_API_KEY`) to raise the rate limit 3 -> 10 req/s.
- **Ensembl**: ~15 req/s per IP with `X-RateLimit-*` response headers; connector
  relies on `tenacity` retry/backoff on 429/5xx rather than reading those headers
  directly (simpler, sufficient for this pass's low request volume).
- **AlphaFold DB**: per-residue pLDDT is NOT in the `/api/prediction/{accession}`
  metadata JSON — it's in the B-factor column of the downloaded CIF/PDB file
  itself. No documented rate limit, but self-throttled to ~2.5 req/s client-side
  and cached aggressively since entries are static per UniProt model version.
  Multi-fragment entries (very long proteins like BRCA2) are stitched by
  `uniprotStart` order; if this doesn't tile cleanly it's logged as a
  `structural_coverage_notes` feature rather than silently guessed at — **not yet
  empirically verified against a real BRCA2 AlphaFold response** (see Open
  Questions).
- **Open Targets**: cancer-relevance filtering is a plain keyword match on disease
  name (`cancer`, `carcinoma`, `neoplasm`, etc.) rather than a curated EFO/MONDO ID
  list — simpler for this pass, but coarser; could produce false positives/negatives
  on disease names that don't contain an obvious keyword.
- **Sandbox network restriction (important)**: this build's dev sandbox blocks
  outbound HTTPS to all five of the above APIs (proxy allowlist only covers
  package registries + anthropic.com) — confirmed via `curl` and the proxy's
  `/__agentproxy/status` endpoint (`connect_rejected`, gateway 403 on CONNECT to
  `rest.ensembl.org:443` and `rest.uniprot.org:443`). Every connector was therefore
  built and tested against **documented API schemas reconstructed from
  training knowledge**, not live-captured fixtures. They are internally consistent
  and pass realistic mocked tests, but have **not been confirmed against real API
  responses**. Next session/environment with open network access should run:
  `uv run cancer-research run --genes TP53,KRAS,EGFR,BRCA1,BRCA2 --verbose`
  and diff actual response shapes against `tests/fixtures/*.json`, fixing any
  schema drift found.
- **mcp-native-core binary**: ~~panics on stdin EOF while a response is still
  flushing~~ **FIXED (2026-07-18)** — merged upstream via PR #11 ("Fix response
  loss on stdin EOF during in-flight requests", commit `3bfed1b`): `main()` was
  returning as soon as `read_line` hit EOF, dropping the Tokio runtime and
  cancelling in-flight request-handling/writer tasks before they flushed. Fixed by
  tracking in-flight tasks in a `JoinSet`, draining them, then closing the writer
  channel and awaiting the writer task before returning from `main`. Pulled into
  this repo's `mcp-native-core` checkout (fast-forwarded onto `develop`, which
  already had it merged), rebuilt, and re-verified with the exact same
  `binary < file.jsonl > out.jsonl` reproduction that used to panic — now returns
  both responses cleanly with no stderr output.

## Open Questions

- [ ] BRCA2 (and any other >2700 aa protein) multi-fragment AlphaFold stitching
  logic in `features/structural.py` has not been verified against a real
  multi-fragment API response — only single-fragment (TP53) has a captured-shape
  fixture. `tests/integration/test_live_smoke.py` only exercises TP53; a
  BRCA2-specific live case would need to be added to actually cover this path.
- [ ] Open Targets keyword-based cancer filtering may need to become an EFO/MONDO
  ID allowlist if false positives/negatives show up in real usage.
- [ ] `data/gene_roles.yaml` is a hand-curated table for only the 5 seed genes;
  needs to grow alongside `configs/genes.seed.yaml` as more genes are added.

## Next Steps

- [ ] Watch the first scheduled/manual run of `.github/workflows/live-verification.yml`
  and fix any schema drift it surfaces against the reconstructed fixtures in
  `tests/fixtures/`.
- [ ] Add a BRCA2 (multi-fragment) case to `tests/integration/test_live_smoke.py`
  once the single-fragment path has been confirmed live at least once.
- [ ] Phase 2: PubTator3 connector + `literature_signal` feature, cancer-type-specific
  scoring weight profiles.
- [ ] The web app has no email verification and no password reset flow (no free
  SMTP infra assumed) -- fine for a self-hosted tool, but note before exposing it
  publicly.
- [ ] No refresh-token rotation -- the session cookie is a single 7-day JWT.
  Acceptable for this pass; a real hardening pass would add refresh tokens with
  shorter-lived access tokens.
- [ ] `docker compose up`/`build` could not be run in this sandbox at all -- its
  egress policy blocks Docker Hub's image CDN outright (see Environment Notes).
  Run it in a normal Docker-capable environment (a dev laptop, a CI runner with
  registry access) to confirm the full containerized stack (nginx proxy,
  migrations-on-boot, etc.) before relying on it -- `docker compose config` is
  the only check that has actually run here.

## Environment Notes

- This sandbox's Docker **daemon** can actually be started (`dockerd &`,
  undocumented but works -- it's just not started by default), and
  `docker compose config` validates the compose file syntactically. But
  `docker compose build`/`up` cannot pull any base image: every layer pull from
  `docker.io` (via `production.cloudfront.docker.com`, Docker Hub's blob CDN)
  gets a **403 from this session's own egress proxy** (`connect_rejected`,
  confirmed via `/__agentproxy/status` and reproduced with a plain
  `docker pull hello-world`) -- an organization policy denial, not a bug in this
  project's Dockerfiles/compose file, and per the proxy's own guidance such
  denials should be reported rather than retried or routed around. Practical
  effect: this sandbox can validate compose *syntax* but can never actually run
  the containerized stack; do the real `docker compose up` smoke test in an
  environment with normal Docker Hub access.
- Separately, this sandbox has `postgresql-16` and `redis-server` installed
  natively and Node 22/npm available. The web app's full backend (FastAPI + real
  Postgres + real Redis + Celery worker) and frontend (Vite dev server, and a
  production `npm run build`) were both verified this way instead -- including a
  real headless-browser (Playwright) run through register -> submit a run ->
  poll to completion -> view results, and a curl-driven cross-user isolation
  check -- but the Docker Compose deployment path itself (`docker compose up`)
  has only been syntax-validated (`docker compose config`), not actually run,
  since the egress policy blocks Docker Hub image pulls entirely (see above).

## Session Index

- 2026-07-18 (initial build): Scaffolded the full project — plugin architecture
  (`core/`), 5 connectors, AlphaFold structural extractor with the pLDDT
  interpretation nuance encoded, composite scorer, JSON/Markdown reporters, CLI,
  30 passing tests (ruff/mypy clean), GitHub Actions CI, `.mcp.json` + `CLAUDE.md`
  MCP wiring (verified working via named-pipe JSON-RPC test), and
  `docs/{ARCHITECTURE,DATA_SOURCES,ROADMAP}.md`. Live end-to-end verification
  blocked by sandbox network policy — see Data Source Quirks above.
- 2026-07-18 (live-verification follow-up): Pulled the upstream mcp-native-core
  stdin-EOF fix (see Data Source Quirks) into this repo's sibling checkout,
  rebuilt, and re-verified. Added `tests/integration/test_live_smoke.py` (6 tests,
  `@pytest.mark.live`, excluded from default runs) and
  `.github/workflows/live-verification.yml` (manual `workflow_dispatch` + weekly
  schedule) to run real-API verification on GitHub-hosted runners, which have
  normal internet access unlike this dev sandbox — this is the actual resolution
  path for the live-verification gap noted above, rather than a manual local run.
- 2026-07-18 (multi-user web app): Added `src/cancer_research/api/` (FastAPI +
  PostgreSQL + Celery/Redis + JWT-in-httpOnly-cookie auth), Alembic migrations,
  16 new API tests (SQLite + eager Celery, no real infra needed), and a
  `frontend/` React+Vite+TypeScript SPA (TanStack Query polling, react-router,
  Tailwind). Fixed a real passlib/bcrypt incompatibility found along the way
  (see Decisions Log) by dropping passlib. Verified end-to-end in this sandbox
  without Docker: real local Postgres 16 + Redis + Celery worker + uvicorn,
  curl-driven auth/run/isolation checks, and a full Playwright browser run
  (register -> submit -> poll to completion -> view scores + rendered report).
  Added `docker-compose.yml`/`Dockerfile`s for real deployment (syntax-validated
  only, not run in this sandbox at the time -- see Environment Notes) and a
  `frontend` job in CI. `docs/ARCHITECTURE.md` gained a "Web API & Frontend"
  section; `CLAUDE.md` gained api/-specific conventions.
- 2026-07-19 (docker compose attempt): Tried `docker compose up` as requested.
  Discovered the Docker daemon actually *can* be started here (`dockerd &`) --
  the earlier "no Docker daemon" note was about it not running by default, not
  about it being unable to run. But `docker compose build` failed immediately:
  every base image pull (`python:3.12-slim`, `node:22-alpine`, `postgres:16-alpine`,
  `redis:7-alpine`, `nginx:alpine`) 403s from this session's own egress proxy on
  `production.cloudfront.docker.com` (Docker Hub's blob CDN) -- confirmed as a
  policy denial via `/__agentproxy/status`, and reproduced with a plain
  `docker pull hello-world`. Per the proxy's own guidance, policy denials get
  reported, not retried/routed around -- stopped there, tore the daemon back
  down, and restored the native Postgres/Redis/uvicorn/Celery/Vite stack so the
  app stayed demoable. See Environment Notes for the corrected, fuller picture.
