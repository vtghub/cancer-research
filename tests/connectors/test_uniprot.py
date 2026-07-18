from __future__ import annotations

import respx
from httpx import Response

from cancer_research.connectors.uniprot import BASE_URL, UniProtConnector, resolve_uniprot_accession


@respx.mock
def test_fetch_returns_top_result(http_client, fixture_json) -> None:
    respx.get(f"{BASE_URL}/uniprotkb/search").mock(
        return_value=Response(200, json=fixture_json("uniprot_tp53_search.json"))
    )

    connector = UniProtConnector(http=http_client(base_url=BASE_URL))
    records = connector.fetch("TP53")

    assert len(records) == 1
    assert records[0].payload["primaryAccession"] == "P04637"


@respx.mock
def test_resolve_uniprot_accession_uses_live_result(http_client, fixture_json) -> None:
    respx.get(f"{BASE_URL}/uniprotkb/search").mock(
        return_value=Response(200, json=fixture_json("uniprot_tp53_search.json"))
    )
    connector = UniProtConnector(http=http_client(base_url=BASE_URL))

    assert resolve_uniprot_accession("TP53", connector) == "P04637"


def test_resolve_uniprot_accession_falls_back_when_connector_raises(http_client) -> None:
    class BrokenConnector(UniProtConnector):
        def fetch(self, entity_id: str, **kwargs: object) -> list:
            raise RuntimeError("network unavailable")

    assert resolve_uniprot_accession("TP53", BrokenConnector()) == "P04637"


def test_resolve_uniprot_accession_returns_none_for_unknown_gene_when_offline() -> None:
    class BrokenConnector(UniProtConnector):
        def fetch(self, entity_id: str, **kwargs: object) -> list:
            raise RuntimeError("network unavailable")

    assert resolve_uniprot_accession("NOTAGENE", BrokenConnector()) is None
