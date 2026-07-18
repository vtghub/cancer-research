"""Pydantic request/response models for the web API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    # 72 bytes is bcrypt's hard limit (see api/security.py) -- reject longer
    # passwords at the API boundary instead of a 500 at hash time.
    password: str = Field(min_length=8, max_length=72)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    created_at: datetime


class RunCreate(BaseModel):
    genes: list[str] = Field(min_length=1, max_length=50)


class RunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    gene_list: list[str]
    status: str
    created_at: datetime
    completed_at: datetime | None


class RunDetail(RunSummary):
    results: dict[str, Any] | None
    error_message: str | None


class PluginsResponse(BaseModel):
    connectors: list[str]
    feature_extractors: list[str]
    signal_scorers: list[str]
    reporters: list[str]


class SeedGenesResponse(BaseModel):
    genes: list[str]
