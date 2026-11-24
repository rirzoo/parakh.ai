# The parakh API (and, with another command, the ingest job). Build from the repo root:
#   podman build -t parakh .        (or docker build)
# Filings and the embedding model aren't in the image: mount them at /data.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv
# Compile .pyc files now, not on every cold start; copy files out of uv's cache, not hard-link.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

WORKDIR /app/backend
# Dependencies first, alone: this layer is reused until uv.lock changes.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
# Then the project itself, which changes far more often.
COPY backend/README.md backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/src ./src
RUN uv sync --frozen --no-dev
# GET /evals reads it; config.ROOT is /app, two levels above src/.
COPY docs/EVALS.md /app/docs/EVALS.md

ENV PATH=/app/backend/.venv/bin:$PATH \
    DATA_DIR=/data \
    EMBEDDING_MODEL_DIR=/data/models/mxbai-embed-large-v1-int8 \
    EMBEDDING_DEVICE=CPU \
    PORT=8080
# Not root: a hole in the app shouldn't own the container.
RUN useradd --uid 10001 --no-create-home parakh
USER parakh

# Cloud Run sets PORT; the shell form lets $PORT expand.
CMD exec uvicorn parakh.api:app --host 0.0.0.0 --port $PORT
