from __future__ import annotations

from httpx import AsyncClient


async def _register(client: AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/auth/register", json={"email": email, "password": "supersecret"}
    )
    assert response.status_code == 201


async def test_create_run_executes_synchronously_under_eager_celery(client: AsyncClient) -> None:
    await _register(client, "runner@example.com")

    response = await client.post("/api/runs", json={"genes": ["tp53", "kras"]})
    assert response.status_code == 201
    run = response.json()
    assert run["gene_list"] == ["TP53", "KRAS"]
    # The create-run response reflects the row as of creation, before the task ran
    # (the task writes through a separate session/connection) -- "pending" here is
    # the correct contract for an async job API, matching real (non-eager) behavior.
    # Eager Celery means the task has already finished in-process by the time we
    # follow up with GET, so *that* read reflects the completed state.
    assert run["status"] == "pending"

    detail = await client.get(f"/api/runs/{run['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "completed"
    assert body["results"]["scores"][0]["scorer"] == "fake"
    assert body["results"]["scores"][0]["score"] == 0.42


async def test_create_run_rejects_empty_gene_list(client: AsyncClient) -> None:
    await _register(client, "empty@example.com")
    response = await client.post("/api/runs", json={"genes": []})
    assert response.status_code == 422


async def test_create_run_requires_authentication(client: AsyncClient) -> None:
    response = await client.post("/api/runs", json={"genes": ["TP53"]})
    assert response.status_code == 401


async def test_run_report_returns_configured_format(client: AsyncClient) -> None:
    await _register(client, "reporter@example.com")
    create_resp = await client.post("/api/runs", json={"genes": ["TP53"]})
    run_id = create_resp.json()["id"]

    markdown = await client.get(f"/api/runs/{run_id}/report", params={"format": "markdown"})
    assert markdown.status_code == 200
    assert markdown.json()["content"] == "markdown report: TP53"

    missing_format = await client.get(f"/api/runs/{run_id}/report", params={"format": "json"})
    assert missing_format.status_code == 200


async def test_run_isolation_between_users(client: AsyncClient) -> None:
    await _register(client, "alice@example.com")
    create_resp = await client.post("/api/runs", json={"genes": ["TP53"]})
    alice_run_id = create_resp.json()["id"]

    await _register(client, "bob@example.com")  # overwrites the session cookie -> now Bob

    list_resp = await client.get("/api/runs")
    assert list_resp.status_code == 200
    assert list_resp.json() == []

    detail_resp = await client.get(f"/api/runs/{alice_run_id}")
    assert detail_resp.status_code == 404


async def test_list_runs_orders_newest_first(client: AsyncClient) -> None:
    await _register(client, "lister@example.com")
    first = await client.post("/api/runs", json={"genes": ["TP53"]})
    second = await client.post("/api/runs", json={"genes": ["KRAS"]})

    list_resp = await client.get("/api/runs")
    ids = [run["id"] for run in list_resp.json()]
    assert ids[0] == second.json()["id"]
    assert ids[1] == first.json()["id"]
