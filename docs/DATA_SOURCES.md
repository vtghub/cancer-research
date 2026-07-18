# Data Sources

All sources are free; none require a paid tier. "Live" means the connector calls the
API directly (cached to disk under `.cache/`, never committed).

## Implemented this pass

| Connector | Base URL | Auth | Rate limit notes |
|---|---|---|---|
| `clinvar` | `eutils.ncbi.nlm.nih.gov/entrez/eutils` | None required; optional free NCBI API key (`CANCER_RESEARCH_NCBI_API_KEY`) raises the limit from 3 req/s to 10 req/s. NCBI asks callers to identify themselves via `tool`/`email` params (set `CANCER_RESEARCH_CONTACT_EMAIL`). | Retried with backoff on 429/5xx. |
| `ensembl` | `rest.ensembl.org` | None. | ~15 req/s documented; `X-RateLimit-*` headers present. Retried on 429/5xx. |
| `uniprot` | `rest.uniprot.org` | None. | No documented hard limit; polite client-side caching. |
| `alphafold` | `alphafold.ebi.ac.uk` | None. | No documented rate limit; self-throttled to ~2.5 req/s client-side, aggressively cached (entries are static per UniProt model version). |
| `open_targets` | `api.platform.opentargets.org/api/v4/graphql` | None. | GraphQL POST; no documented hard limit. |

## Documented, not implemented this pass

- **PubTator3** (`ncbi.nlm.nih.gov/research/pubtator3-api`) -- free, no key.
  Literature co-mention signal (gene + cancer term frequency in PubMed abstracts).
  Natural Phase 2 addition to feed a `literature_signal` (see commented-out weight
  in `configs/scoring_weights.yaml`).
- **MyVariant.info** -- free, no key. Aggregates ClinVar + dbSNP + CADD + more in a
  single call; could consolidate/replace the `clinvar` connector in a future pass.
- **cBioPortal public API** (`cbioportal.org/api`) -- free, no key, but oriented at
  bulk cohort/mutation-frequency queries across studies rather than single-gene live
  lookups; better fit for Phase 3 (bulk dataset) work.
- **KEGG REST** (`rest.kegg.jp`) -- free, but its usage terms around
  commercial/heavy use are ambiguous enough to resolve before relying on it; a
  candidate future pathway-context connector.

## Resilience notes

- `connectors/uniprot.py` has a small hardcoded `SEED_ACCESSIONS` fallback (the 5
  seed genes -> UniProt accession) used only if the live UniProt call fails, so the
  AlphaFold lookup can still proceed for this pass's worked example even without
  live network access. This is not a substitute for the live call for genes outside
  the seed set.
- All connectors cache raw HTTP responses to disk (`.cache/`, gitignored) keyed by
  URL+params, so repeated runs and the test suite never depend on live network
  availability.

## Live verification

The development sandbox this pass was built in blocks outbound HTTPS to these APIs
(only package registries and a small allowlist are reachable), so live end-to-end
verification could not be performed directly in that environment. Connectors were
built against documented API schemas and validated with realistic mocked fixtures
(`tests/fixtures/`) rather than live-captured responses.

Live verification instead runs on GitHub Actions, whose hosted runners have normal
internet access: `.github/workflows/live-verification.yml` runs
`tests/integration/test_live_smoke.py` (`@pytest.mark.live`, excluded from the
default `pytest` run) against the real APIs, triggerable manually
(`workflow_dispatch`) or on a weekly schedule to catch upstream schema drift. See
`MEMORY.md` for the discovery details and open follow-ups (e.g. adding a
multi-fragment BRCA2 live case).
