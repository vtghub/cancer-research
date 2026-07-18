from __future__ import annotations

import respx
from httpx import Response

from cancer_research.connectors.open_targets import BASE_URL, GRAPHQL_PATH, OpenTargetsConnector


@respx.mock
def test_fetch_filters_to_cancer_related_diseases(http_client, fixture_json) -> None:
    search_response = fixture_json("open_targets_search_tp53.json")
    target_response = fixture_json("open_targets_target_tp53.json")

    route = respx.post(f"{BASE_URL}{GRAPHQL_PATH}")
    route.side_effect = [
        Response(200, json=search_response),
        Response(200, json=target_response),
    ]

    connector = OpenTargetsConnector(http=http_client(base_url=BASE_URL))
    records = connector.fetch("TP53")

    assert len(records) == 1
    associations = records[0].payload["cancer_associations"]
    assert len(associations) == 1  # "cardiovascular disease" row filtered out
    assert associations[0]["disease"]["name"] == "neoplasm"


@respx.mock
def test_fetch_returns_empty_when_gene_not_found(http_client) -> None:
    respx.post(f"{BASE_URL}{GRAPHQL_PATH}").mock(
        return_value=Response(200, json={"data": {"search": {"hits": []}}})
    )

    connector = OpenTargetsConnector(http=http_client(base_url=BASE_URL))
    assert connector.fetch("NOTAGENE") == []
