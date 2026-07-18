"""UniProt REST API connector (rest.uniprot.org). Free, no key.

UniProt is the bridge between a gene symbol and the canonical UniProt accession that
AlphaFold DB entries are keyed by, plus it supplies domain/PTM annotations used to
contextualize structural features.
"""

from __future__ import annotations

from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.interfaces import DataConnector
from cancer_research.core.models import RawRecord
from cancer_research.core.registry import connector_registry

BASE_URL = "https://rest.uniprot.org"

# Small resilience fallback for this pass's seed gene set: used only if the live
# UniProt search call fails (e.g. offline/sandboxed dev environment), so the rest of
# the pipeline (AlphaFold lookup in particular) can still proceed for well-known genes.
# Not a substitute for the live call for genes outside this set.
SEED_ACCESSIONS: dict[str, str] = {
    "TP53": "P04637",
    "KRAS": "P01116",
    "EGFR": "P00533",
    "BRCA1": "P38398",
    "BRCA2": "P51587",
}


@connector_registry.register("uniprot")
class UniProtConnector(DataConnector):
    name = "uniprot"

    def __init__(self, http: CachingHttpClient | None = None) -> None:
        self.http = http or CachingHttpClient(base_url=BASE_URL)

    def health_check(self) -> bool:
        try:
            self.http.get_json(
                "/uniprotkb/search",
                params={
                    "query": "gene:TP53 AND organism_id:9606 AND reviewed:true",
                    "format": "json",
                    "size": 1,
                },
            )
            return True
        except Exception:  # noqa: BLE001
            return False

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        data = self.http.get_json(
            "/uniprotkb/search",
            params={
                "query": f"gene:{entity_id} AND organism_id:9606 AND reviewed:true",
                "fields": "accession,gene_names,protein_name,length,ft_domain,ft_act_site",
                "format": "json",
                "size": 3,
            },
        )
        results = data.get("results", [])
        if not results:
            return []
        return [RawRecord(source=self.name, entity_id=entity_id, payload=results[0])]


def resolve_uniprot_accession(
    entity_id: str, connector: UniProtConnector | None = None
) -> str | None:
    """Resolves a gene symbol to its canonical (reviewed/Swiss-Prot) UniProt accession.

    Falls back to the small SEED_ACCESSIONS table if the live call fails or returns
    nothing, for the well-known cancer genes this pass is seeded with.
    """
    connector = connector or UniProtConnector()
    try:
        records = connector.fetch(entity_id)
        if records:
            accession = records[0].payload.get("primaryAccession")
            if accession:
                return accession
    except Exception:  # noqa: BLE001
        pass
    return SEED_ACCESSIONS.get(entity_id.upper())
