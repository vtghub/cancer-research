"""Web API settings, loaded from environment variables (see .env.example)."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CANCER_RESEARCH_", env_file=".env")

    database_url: str = (
        "postgresql+psycopg://cancer_research:cancer_research@localhost:5432/cancer_research"
    )
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    cookie_name: str = "cancer_research_session"
    cookie_secure: bool = False  # set True behind HTTPS in real deployments

    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
