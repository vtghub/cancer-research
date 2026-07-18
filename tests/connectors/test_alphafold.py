from __future__ import annotations

import respx
from httpx import Response

from cancer_research.connectors.alphafold import BASE_URL, AlphaFoldConnector
from cancer_research.connectors.uniprot import UniProtConnector


class StubUniProtConnector(UniProtConnector):
    """Avoids a live UniProt call in this connector's own test -- accession
    resolution is covered separately in test_uniprot.py."""

    def fetch(self, entity_id: str, **kwargs: object) -> list:
        return []  # forces resolve_uniprot_accession's SEED_ACCESSIONS fallback


@respx.mock
def test_fetch_resolves_accession_and_returns_fragments(http_client, fixture_json) -> None:
    respx.get(f"{BASE_URL}/api/prediction/P04637").mock(
        return_value=Response(200, json=fixture_json("alphafold_p04637_prediction.json"))
    )

    connector = AlphaFoldConnector(
        http=http_client(base_url=BASE_URL), uniprot_connector=StubUniProtConnector()
    )
    records = connector.fetch("TP53")

    assert len(records) == 1
    assert records[0].payload["uniprot_accession"] == "P04637"
    assert len(records[0].payload["fragments"]) == 1
    assert records[0].payload["fragments"][0]["entryId"] == "AF-P04637-F1"


def test_fetch_returns_empty_when_accession_unresolvable(http_client) -> None:
    class UnresolvableUniProt(UniProtConnector):
        def fetch(self, entity_id: str, **kwargs: object) -> list:
            return []

    connector = AlphaFoldConnector(
        http=http_client(base_url=BASE_URL), uniprot_connector=UnresolvableUniProt()
    )
    assert connector.fetch("NOTAGENE") == []
