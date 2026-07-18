"""Celery task that actually runs the pipeline, off the request-handling path.

Reuses core.builder.build_pipeline()/Pipeline.run() completely unmodified -- this
is the only place the web layer touches the pipeline itself.
"""

from __future__ import annotations

from datetime import UTC, datetime

from celery import Celery
from pydantic import BaseModel

from cancer_research.api.config import settings
from cancer_research.api.db import get_sync_db
from cancer_research.api.models_db import Run, RunStatus
from cancer_research.core.builder import build_pipeline

celery_app = Celery("cancer_research", broker=settings.redis_url, backend=settings.redis_url)


def _serialize_result(result) -> dict:  # noqa: ANN001 - PipelineResult, avoid import cycle in signature
    def _dump(obj: BaseModel) -> dict:
        return obj.model_dump(mode="json")

    return {
        "scores": [_dump(s) for s in result.scores],
        "features": [_dump(f) for f in result.features],
        "reports": result.reports,
    }


@celery_app.task(name="cancer_research.run_pipeline")
def run_pipeline_task(run_id: str) -> None:
    db = get_sync_db()
    try:
        run = db.get(Run, run_id)
        if run is None:
            return

        run.status = RunStatus.RUNNING
        db.commit()

        try:
            pipeline = build_pipeline()
            result = pipeline.run(run.gene_list)
        except Exception as exc:  # noqa: BLE001 - surface any failure onto the Run row
            run.status = RunStatus.FAILED
            run.error_message = str(exc)
            run.completed_at = datetime.now(UTC)
            db.commit()
            return

        run.status = RunStatus.COMPLETED
        run.results = _serialize_result(result)
        run.completed_at = datetime.now(UTC)
        db.commit()
    finally:
        db.close()
