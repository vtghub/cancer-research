"""Submit and inspect pipeline runs. Ownership is enforced on every read: a run
not owned by the current user 404s rather than 403s, so its existence isn't leaked.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cancer_research.api.db import get_db
from cancer_research.api.models_db import Run, User
from cancer_research.api.schemas import RunCreate, RunDetail, RunSummary
from cancer_research.api.security import get_current_user
from cancer_research.api.tasks import run_pipeline_task

router = APIRouter(prefix="/api/runs", tags=["runs"])


async def _get_owned_run(run_id: str, db: AsyncSession, user: User) -> Run:
    run = await db.get(Run, run_id)
    if run is None or run.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    return run


@router.post("", response_model=RunSummary, status_code=status.HTTP_201_CREATED)
async def create_run(
    payload: RunCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Run:
    genes = [g.strip().upper() for g in payload.genes if g.strip()]
    if not genes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "At least one gene is required")

    run = Run(user_id=current_user.id, gene_list=genes)
    db.add(run)
    await db.commit()
    await db.refresh(run)

    run_pipeline_task.delay(run.id)
    return run


@router.get("", response_model=list[RunSummary])
async def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Run]:
    result = await db.execute(
        select(Run)
        .where(Run.user_id == current_user.id)
        .order_by(Run.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


@router.get("/{run_id}", response_model=RunDetail)
async def get_run(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Run:
    return await _get_owned_run(run_id, db, current_user)


@router.get("/{run_id}/report")
async def get_run_report(
    run_id: str,
    format: str = Query(default="markdown", pattern="^(markdown|json)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    run = await _get_owned_run(run_id, db, current_user)
    if run.results is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Run is not complete yet (status={run.status})"
        )

    report = run.results.get("reports", {}).get(format)
    if report is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"No '{format}' reporter was configured for this run"
        )
    return {"format": format, "content": report}
