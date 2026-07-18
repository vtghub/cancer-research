from __future__ import annotations

from httpx import AsyncClient


async def test_register_creates_user_and_sets_cookie(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/register", json={"email": "a@example.com", "password": "supersecret"}
    )
    assert response.status_code == 201
    assert response.json()["email"] == "a@example.com"
    assert "cancer_research_session" in response.cookies


async def test_register_duplicate_email_conflicts(client: AsyncClient) -> None:
    payload = {"email": "dup@example.com", "password": "supersecret"}
    await client.post("/api/auth/register", json=payload)
    response = await client.post("/api/auth/register", json=payload)
    assert response.status_code == 409


async def test_login_with_correct_credentials_succeeds(client: AsyncClient) -> None:
    payload = {"email": "b@example.com", "password": "supersecret"}
    await client.post("/api/auth/register", json=payload)
    response = await client.post("/api/auth/login", json=payload)
    assert response.status_code == 200


async def test_login_with_wrong_password_fails(client: AsyncClient) -> None:
    await client.post(
        "/api/auth/register", json={"email": "c@example.com", "password": "supersecret"}
    )
    response = await client.post(
        "/api/auth/login", json={"email": "c@example.com", "password": "wrongpassword"}
    )
    assert response.status_code == 401


async def test_me_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/auth/me")
    assert response.status_code == 401


async def test_me_returns_current_user_after_register(client: AsyncClient) -> None:
    await client.post(
        "/api/auth/register", json={"email": "d@example.com", "password": "supersecret"}
    )
    response = await client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == "d@example.com"


async def test_logout_clears_session(client: AsyncClient) -> None:
    await client.post(
        "/api/auth/register", json={"email": "e@example.com", "password": "supersecret"}
    )
    await client.post("/api/auth/logout")
    response = await client.get("/api/auth/me")
    assert response.status_code == 401
