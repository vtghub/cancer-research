# Backend image shared by the `api` and `worker` docker-compose services -- only
# the command differs (uvicorn vs celery worker), so one image covers both.
FROM python:3.12-slim

RUN pip install --no-cache-dir uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen

COPY . .
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
CMD ["uvicorn", "cancer_research.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
