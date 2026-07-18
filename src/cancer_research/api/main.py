"""FastAPI application entry point: `uvicorn cancer_research.api.main:app`."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cancer_research.api.config import settings
from cancer_research.api.routers import auth, plugins, runs

app = FastAPI(title="Cancer Research Engine API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(runs.router)
app.include_router(plugins.router)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
