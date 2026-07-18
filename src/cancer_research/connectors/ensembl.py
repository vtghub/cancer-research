"""Ensembl REST API connector (rest.ensembl.org). Free, no key, no registration.

Rate limit is documented as roughly 15 req/s per client with `X-RateLimit-*` response
headers; our CachingHttpClient's retry/backoff on 429/5xx plus disk caching keeps
this connector well inside that budget for repeated/test runs.
"""

from __future__ import annotations

from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.interfaces import DataConnector
from cancer_research.core.models import RawRecord
from cancer_research.core.registry import connector_registry

BASE_URL = "https://rest.ensembl.org"


@connector_registry.register("ensembl")
class EnsemblConnector(DataConnector):
    name = "ensembl"

    def __init__(self, http: CachingHttpClient | None = None) -> None:
        self.http = http or CachingHttpClient(
            base_url=BASE_URL, headers={"Content-Type": "application/json"}
        )

    def health_check(self) -> bool:
        try:
            self.http.get_json(
                "/lookup/symbol/homo_sapiens/TP53", params={"content-type": "application/json"}
            )
            return True
        except Exception:  # noqa: BLE001
            return False

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        gene = self.http.get_json(
            f"/lookup/symbol/homo_sapiens/{entity_id}",
            params={"content-type": "application/json", "expand": 1},
        )
        records = [RawRecord(source=self.name, entity_id=entity_id, payload=gene)]

        ensembl_gene_id = gene.get("id")
        if ensembl_gene_id:
            xrefs = self.http.get_json(
                f"/xrefs/id/{ensembl_gene_id}",
                params={"content-type": "application/json", "external_db": "Uniprot/SWISSPROT"},
            )
            if xrefs:
                records.append(
                    RawRecord(
                        source=self.name,
                        entity_id=entity_id,
                        payload={"kind": "uniprot_xrefs", "xrefs": xrefs},
                    )
                )
        return records

    def vep_consequences(self, hgvs_notation: str) -> list[dict]:
        """Looks up variant consequences for an HGVS notation (e.g. 'NM_000546.6:c.524G>A')."""
        return self.http.get_json(
            f"/vep/human/hgvs/{hgvs_notation}",
            params={"content-type": "application/json"},
        )
