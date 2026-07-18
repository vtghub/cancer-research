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
