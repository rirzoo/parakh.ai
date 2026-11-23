# parakh backend

The Python package behind parakh.ai: ingestion, retrieval, agents, and the API. [uv](https://docs.astral.sh/uv/) manages it.

## Setup

From the repo root:

```
cp .env.example .env          # then set POSTGRES_PASSWORD and the same password in DATABASE_URL,
                              # and GEMINI_API_KEY (aistudio.google.com) for embeddings
docker compose up -d --wait   # Postgres 17 + pgvector on localhost:5432
cd backend
uv sync
```

Then create the tables with `uv run alembic upgrade head`. Tests that need the database skip themselves when Postgres isn't running.

`uv sync` creates `.venv` with Python 3.12 and installs the exact versions in `uv.lock`, plus `parakh` itself in editable mode. Settings come from environment variables first, then from the repo-root `.env`.

## Commands

```
uv run parakh --help     # list commands
uv run parakh version    # print the installed version
uv run parakh inbox --symbol INFY   # sort one company's downloads from data/inbox into data/raw
uv run parakh ingest     # load data/manifest.csv into Postgres and embed the passages (re-runs resume)
uv run pytest            # tests
uv run ruff check        # lint
uv run ruff format       # format
```

`docs/ARCHITECTURE.md` explains the packaging under "Packaging & runtime".
