# parakh.ai architecture

Current state of the system. Edited in place as it changes.

## Layout

| Path | What it is |
|---|---|
| `backend/` | Python project (package `parakh`), managed by `uv` |
| `backend/src/parakh/` | Package source (src layout) |
| `backend/src/parakh/cli.py` | `parakh` command-line entry point (Typer) |
| `backend/src/parakh/config.py` | `Settings` (pydantic-settings): typed config from environment variables, falling back to the repo-root `.env` |
| `backend/src/parakh/db.py` | Schema as SQLAlchemy 2 ORM models + `get_engine()` |
| `backend/alembic.ini`, `backend/migrations/` | Alembic migrations; `env.py` takes the URL from `Settings` and diffs against `parakh.db.Base.metadata` |
| `docker-compose.yml` | Local Postgres 17 + pgvector (`db` service) |
| `.env.example` | Template for `.env` (gitignored): DB credentials and `DATABASE_URL` |
| `backend/tests/` | `pytest` tests |

## Local services and configuration
- **Database:** `docker compose up -d --wait` starts `db` from the `pgvector/pgvector:pg17` image (Postgres 17 with the pgvector extension compiled in). Port 5432 is bound to `127.0.0.1` only, data lives in the named volume `pgdata` (survives `docker compose down`, removed by `down -v`), and the healthcheck runs `pg_isready` so `--wait` returns only once the DB accepts connections.
- **One `.env` for both sides:** Docker Compose reads the repo-root `.env` for `${POSTGRES_*}` substitution (`POSTGRES_PASSWORD` is required, `:?` aborts if missing). The backend reads the same file through `Settings`. Precedence: real environment variables > `.env` > field defaults. On Cloud Run there is no `.env`; values come from environment variables and Secret Manager.
- **`DATABASE_URL`** uses the SQLAlchemy form `postgresql+psycopg://user:pass@host:port/db` (`+psycopg` selects the psycopg 3 driver).

## Data model
One Postgres database holds passages, vectors and figures, so a cited passage and a reported number can be checked against each other in SQL.

| Table | Holds | Notes |
|---|---|---|
| `companies` | One row per listed company | `symbol` = NSE symbol, unique |
| `documents` | One row per downloaded file | `doc_type` ∈ `annual_report`, `xbrl_results` (CHECK). `sha256` unique, so re-ingesting the same file is a no-op. `fiscal_year` = year the FY ends (FY25 = Apr 2024–Mar 2025 → `2025`). |
| `chunks` | Passages cut from annual-report PDFs | `page` (1-based) is what a citation opens. `embedding vector(768)` with an HNSW index (`vector_cosine_ops`) for semantic search. `tsv` is a generated `tsvector` (`to_tsvector('english', text)`, stored) with a GIN index for full-text search. Deleted with their document (`ON DELETE CASCADE`). |
| `xbrl_facts` | Reported figures parsed from XBRL | `statement` ∈ `standalone`, `consolidated` (CHECK). `value` is `numeric` exactly as filed (rupees for money, never pre-converted to crore/lakh); `unit` says what it is. `period_start` null for point-in-time (balance-sheet) facts. Unique per (`document_id`, `concept`, `context_ref`). |

Migrations: `uv run alembic upgrade head` applies them; `uv run alembic revision --autogenerate -m "<msg>"` drafts a new one from model changes (always review it: autogenerate can't see extensions, and `CREATE EXTENSION vector` is written by hand in the first migration); `uv run alembic check` fails if models and DB disagree.

## Packaging & runtime

### Files that define the package
| File | Role |
|---|---|
| `backend/pyproject.toml` | Single source of project config (PEP 621). `[project]`: name, version, `requires-python = ">=3.12"`, runtime `dependencies`. `[project.scripts]`: console commands. `[dependency-groups] dev`: tools needed only for development (`ruff`, `pytest`, PEP 735). `[build-system]`: which build backend turns the source into a wheel (`uv_build`). `[tool.ruff]`: lint/format settings. |
| `backend/.python-version` | Interpreter `uv` uses for this project (`3.12`). `uv` downloads it if the machine lacks it. |
| `backend/uv.lock` | Exact resolved version + hashes of every package, direct and transitive, for every platform. Committed, so every machine and the Docker image get identical dependencies. Never edited by hand. |
| `backend/.venv/` | The project's virtual environment. Generated, gitignored. |

### What `uv` does
- **`uv add <pkg>` / `uv add --dev <pkg>`**: writes the requirement into `pyproject.toml` (runtime or `dev` group), re-resolves, updates `uv.lock`, then syncs `.venv`.
- **`uv lock`**: resolves the requirements in `pyproject.toml` to exact versions and writes `uv.lock`. `uv lock --check` fails if the lockfile is stale; the commit-and-push checks run it.
- **`uv sync`**: makes `.venv` match `uv.lock` exactly: creates it with the pinned Python if missing, installs/removes packages, and installs `parakh` itself in **editable** mode. Editable means `.venv/lib/python3.12/site-packages/parakh.pth` contains the path `backend/src`, so Python imports the live source; edits need no reinstall. Only metadata (`parakh-0.1.0.dist-info`) is copied in.
- **`uv run <cmd>`**: syncs first (cheap no-op when up to date), then runs `<cmd>` inside `.venv`. Replaces `source .venv/bin/activate`; nothing ever runs against a stale environment.
- **`uv build`**: calls the build backend (`uv_build`) to produce `dist/parakh-0.1.0-py3-none-any.whl` (installable archive: the package + metadata) and `parakh-0.1.0.tar.gz` (source distribution). Not needed for deployment; shows what "the package" is.

### How `parakh` becomes a command
`[project.scripts] parakh = "parakh.cli:app"` tells the installer to generate `.venv/bin/parakh`, a tiny Python script that does `from parakh.cli import app; sys.exit(app())` using the venv's interpreter. `app` is a Typer application; calling it parses `sys.argv` and dispatches to a subcommand. `uv run parakh version` therefore runs `version()` in `cli.py`, which reads the version from the installed package metadata (`importlib.metadata`), i.e. from `pyproject.toml` at install time.

### Why the src layout
Code lives in `src/parakh/`, not `parakh/` at the project root, so tests and scripts can only import the *installed* package, never the folder they happen to run from. A packaging mistake (missing file, wrong entry point) fails locally instead of in production.

### In production (Phase 7)
The Docker image copies `pyproject.toml` + `uv.lock` first and runs `uv sync --frozen --no-dev` (install exactly the lockfile, fail rather than re-resolve, skip the dev group) so the dependency layer is cached between builds; then it copies `src/` and installs the project. Cloud Run starts the API from that environment.
