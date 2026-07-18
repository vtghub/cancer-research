from __future__ import annotations

import respx
from httpx import Response

from cancer_research.connectors.clinvar import (
    BASE_URL,
    ClinVarConnector,
    classification_weight,
    review_status_stars,
)


@respx.mock
def test_fetch_returns_raw_record_per_variant(http_client, fixture_json) -> None:
    respx.get(f"{BASE_URL}/esearch.fcgi").mock(
        return_value=Response(200, json=fixture_json("clinvar_tp53_esearch.json"))
    )
    respx.get(f"{BASE_URL}/esummary.fcgi").mock(
        return_value=Response(200, json=fixture_json("clinvar_tp53_esummary.json"))
    )

    connector = ClinVarConnector(http=http_client(base_url=BASE_URL))
    records = connector.fetch("TP53")

    assert len(records) == 1
    assert records[0].source == "clinvar"
    assert records[0].entity_id == "TP53"
    assert records[0].payload["germline_classification"]["description"] == "Pathogenic"


@respx.mock
def test_fetch_returns_empty_list_when_no_hits(http_client) -> None:
    respx.get(f"{BASE_URL}/esearch.fcgi").mock(
        return_value=Response(200, json={"esearchresult": {"idlist": []}})
    )

    connector = ClinVarConnector(http=http_client(base_url=BASE_URL))
    assert connector.fetch("NOTAGENE") == []


def test_classification_weight_mapping() -> None:
    assert classification_weight("Pathogenic") == 1.0
    assert classification_weight("Likely pathogenic") == 0.75
    assert classification_weight("Uncertain significance") == 0.5
    assert classification_weight("Likely benign") == 0.25
    assert classification_weight("Benign") == 0.0
    assert classification_weight(None) == 0.5


def test_review_status_stars_mapping() -> None:
    assert review_status_stars("practice guideline") == 4
    assert review_status_stars("reviewed by expert panel") == 3
    assert review_status_stars("criteria provided, multiple submitters, no conflicts") == 2
    assert review_status_stars("no assertion criteria provided") == 0
    assert review_status_stars(None) == 0
    assert review_status_stars("something unrecognized") == 0
