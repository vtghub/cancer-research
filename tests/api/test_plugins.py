from __future__ import annotations

from httpx import AsyncClient


async def test_list_plugins_is_public_and_lists_real_registered_components(
    client: AsyncClient,
) -> None:
    response = await client.get("/api/plugins")
    assert response.status_code == 200
    body = response.json()
    assert "clinvar" in body["connectors"]
    assert "composite" in body["signal_scorers"]
    assert "markdown" in body["reporters"]


async def test_seed_genes_is_public_and_returns_seed_gene_list(client: AsyncClient) -> None:
    response = await client.get("/api/genes/seed")
    assert response.status_code == 200
    genes = response.json()["genes"]
    assert "TP53" in genes


async def test_health_check(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
