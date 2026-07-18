"""ClinVar connector via NCBI E-utilities (eutils.ncbi.nlm.nih.gov).

Free, keyless. NCBI asks that callers identify themselves via `tool`/`email` params
and recommends (but does not require) a free NCBI API key to raise the rate limit
from 3 req/s to 10 req/s (set CANCER_RESEARCH_NCBI_API_KEY to use one).
"""

from __future__ import annotations

import os

from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.interfaces import DataConnector
from cancer_research.core.models import RawRecord
from cancer_research.core.registry import connector_registry

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
CONTACT_EMAIL = os.environ.get("CANCER_RESEARCH_CONTACT_EMAIL", "anonymous@example.com")

# ClinVar's own 4-tier review-status star system.
REVIEW_STATUS_STARS: dict[str, int] = {
    "practice guideline": 4,
    "reviewed by expert panel": 3,
    "criteria provided, multiple submitters, no conflicts": 2,
    "criteria provided, conflicting classifications": 1,
    "criteria provided, single submitter": 1,
    "no assertion criteria provided": 0,
    "no classification provided": 0,
    "no classification for the single variant": 0,
}


@connector_registry.register("clinvar")
class ClinVarConnector(DataConnector):
    name = "clinvar"

    def __init__(self, http: CachingHttpClient | None = None, max_variants: int = 20) -> None:
        params = {"tool": "cancer_research_engine", "email": CONTACT_EMAIL}
        api_key = os.environ.get("CANCER_RESEARCH_NCBI_API_KEY")
        if api_key:
            params["api_key"] = api_key
        self._extra_params = params
        self.http = http or CachingHttpClient(base_url=BASE_URL)
        self.max_variants = max_variants

    def health_check(self) -> bool:
        try:
            self.http.get_json(
                "/esearch.fcgi",
                params={
                    **self._extra_params,
                    "db": "clinvar",
                    "term": "TP53[gene]",
                    "retmode": "json",
                },
            )
            return True
        except Exception:  # noqa: BLE001
            return False

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        search = self.http.get_json(
            "/esearch.fcgi",
            params={
                **self._extra_params,
                "db": "clinvar",
                "term": f"{entity_id}[gene]",
                "retmode": "json",
                "retmax": self.max_variants,
            },
        )
        ids = search.get("esearchresult", {}).get("idlist", [])
        if not ids:
            return []

        summary = self.http.get_json(
            "/esummary.fcgi",
            params={
                **self._extra_params,
                "db": "clinvar",
                "id": ",".join(ids),
                "retmode": "json",
            },
        )
        result = summary.get("result", {})
        records: list[RawRecord] = []
        for uid in result.get("uids", []):
            entry = result.get(uid)
            if not entry:
                continue
            records.append(RawRecord(source=self.name, entity_id=entity_id, payload=entry))
        return records


def classification_weight(significance: str | None) -> float:
    """Maps a ClinVar clinical significance description to a [0,1] pathogenicity weight."""
    if not significance:
        return 0.5
    sig = significance.lower()
    if "pathogenic" in sig and "likely" not in sig and "benign" not in sig:
        return 1.0
    if "pathogenic" in sig and "benign" in sig:
        return 0.5  # conflicting interpretations
    if "likely pathogenic" in sig:
        return 0.75
    if "uncertain" in sig:
        return 0.5
    if "likely benign" in sig:
        return 0.25
    if "benign" in sig:
        return 0.0
    return 0.5


def review_status_stars(review_status: str | None) -> int:
    if not review_status:
        return 0
    return REVIEW_STATUS_STARS.get(review_status.strip().lower(), 0)
