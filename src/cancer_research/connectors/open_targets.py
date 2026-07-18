"""Open Targets Platform GraphQL connector (api.platform.opentargets.org). Free, no key.

Pulls gene-disease association scores and filters them down to cancer-relevant
diseases via a keyword match on disease name (a pragmatic MVP filter; a future pass
could instead filter by EFO/MONDO therapeutic-area IDs for precision).
"""

from __future__ import annotations

from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.interfaces import DataConnector
from cancer_research.core.models import RawRecord
from cancer_research.core.registry import connector_registry

BASE_URL = "https://api.platform.opentargets.org"
GRAPHQL_PATH = "/api/v4/graphql"

CANCER_KEYWORDS = (
    "cancer",
    "carcinoma",
    "neoplasm",
    "tumor",
    "tumour",
    "leukemia",
    "leukaemia",
    "lymphoma",
    "sarcoma",
    "melanoma",
    "blastoma",
    "malignant",
)

_TARGET_QUERY = """
query TargetAssociations($ensemblId: String!) {
  target(ensemblId: $ensemblId) {
    id
    approvedSymbol
    associatedDiseases(page: {index: 0, size: 100}) {
      count
      rows {
        disease { id name }
        score
      }
    }
  }
}
"""

_SEARCH_QUERY = """
query SearchTarget($q: String!) {
  search(queryString: $q, entityNames: ["target"], page: {index: 0, size: 1}) {
    hits { id name entity }
  }
}
"""


def _is_cancer_related(disease_name: str) -> bool:
    lowered = disease_name.lower()
    return any(keyword in lowered for keyword in CANCER_KEYWORDS)


@connector_registry.register("open_targets")
class OpenTargetsConnector(DataConnector):
    name = "open_targets"

    def __init__(self, http: CachingHttpClient | None = None) -> None:
        self.http = http or CachingHttpClient(base_url=BASE_URL)

    def health_check(self) -> bool:
        try:
            self.http.post_json(GRAPHQL_PATH, {"query": _SEARCH_QUERY, "variables": {"q": "TP53"}})
            return True
        except Exception:  # noqa: BLE001
            return False

    def _resolve_ensembl_id(self, entity_id: str) -> str | None:
        data = self.http.post_json(
            GRAPHQL_PATH, {"query": _SEARCH_QUERY, "variables": {"q": entity_id}}
        )
        hits = data.get("data", {}).get("search", {}).get("hits", [])
        for hit in hits:
            if hit.get("entity") == "target":
                return hit.get("id")
        return None

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        ensembl_id = kwargs.get("ensembl_gene_id") or self._resolve_ensembl_id(entity_id)
        if not ensembl_id:
            return []

        data = self.http.post_json(
            GRAPHQL_PATH, {"query": _TARGET_QUERY, "variables": {"ensemblId": ensembl_id}}
        )
        target = data.get("data", {}).get("target")
        if not target:
            return []

        rows = target.get("associatedDiseases", {}).get("rows", [])
        cancer_rows = [
            row for row in rows if _is_cancer_related(row.get("disease", {}).get("name", ""))
        ]
        if not cancer_rows:
            return []

        return [
            RawRecord(
                source=self.name,
                entity_id=entity_id,
                payload={"ensembl_gene_id": ensembl_id, "cancer_associations": cancer_rows},
            )
        ]
