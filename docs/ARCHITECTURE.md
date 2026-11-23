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
| `backend/src/parakh/inbox.py` | `sort_inbox()`: identifies downloaded filings, files them under `data/raw/`, records them in `data/manifest.csv` |
| `backend/src/parakh/xbrl.py` | `parse_facts()`: numeric facts from an iXBRL filing, in contexts without dimensions, value in rupees as filed (shown number × 10^`scale`, negated for `sign="-"`). Dimensional facts (segments, related parties) are skipped for now |
| `backend/src/parakh/chunking.py` | `chunk_pdf()`: annual-report PDF → passages of up to 2,000 characters, each on one page and tagged with the section heading it sits under |
| `backend/src/parakh/embed.py` | Gemini client (with retry/backoff) and `embed_documents()`: `gemini-embedding-001`, `RETRIEVAL_DOCUMENT`, 768 dimensions |
| `backend/src/parakh/ingest.py` | `ingest()`: loads manifest files not yet in `documents`, one transaction per file; `embed_missing()`: embeds chunks whose `embedding` is NULL, a batch at a time; `COMPANIES` holds each symbol's display name and sector |
| `backend/alembic.ini`, `backend/migrations/` | Alembic migrations; `env.py` takes the URL from `Settings` and diffs against `parakh.db.Base.metadata` |
| `docker-compose.yml` | Local Postgres 17 + pgvector (`db` service) |
| `.env.example` | Template for `.env` (gitignored): DB credentials, `DATABASE_URL`, `GEMINI_API_KEY` |
| `backend/tests/` | `pytest` tests |
| `data/` | Filings (gitignored, except `manifest.csv`). `inbox/`: fresh downloads. `raw/<SYMBOL>/FY<yy>_{annual_report.pdf, xbrl_standalone.html, xbrl_consolidated.html}`: sorted files. `manifest.csv`: one row per file. Location set by `Settings.data_dir` |

## Local services and configuration
- **Database:** `docker compose up -d --wait` starts `db` from the `pgvector/pgvector:pg17` image (Postgres 17 with the pgvector extension compiled in). Port 5432 is bound to `127.0.0.1` only, data lives in the named volume `pgdata` (survives `docker compose down`, removed by `down -v`), and the healthcheck runs `pg_isready` so `--wait` returns only once the DB accepts connections.
- **One `.env` for both sides:** Docker Compose reads the repo-root `.env` for `${POSTGRES_*}` substitution (`POSTGRES_PASSWORD` is required, `:?` aborts if missing). The backend reads the same file through `Settings`. Precedence: real environment variables > `.env` > field defaults. On Cloud Run there is no `.env`; values come from environment variables and Secret Manager.
- **`DATABASE_URL`** uses the SQLAlchemy form `postgresql+psycopg://user:pass@host:port/db` (`+psycopg` selects the psycopg 3 driver).

## Source data
- **Where from:** BSE, downloaded by hand in a browser. NSE's terms forbid automated collection, and its download links often fail. Both exchanges carry the same filings.
- **XBRL:** each company's March-quarter "Integrated Filing (Finance)" (BSE company page → Integrated Filing → Integrated Filing (Finance); the `Mar-Qtr` and `Mar-Yearly` rows open the same filing). It is inline XBRL: an HTML page whose numbers are wrapped in `ix:nonFraction` / `ix:nonNumeric` tags pointing at `xbrli:context` (period, dimensions) and unit definitions, in SEBI's `in-capmkt` taxonomy (versions dated 2025-01-31 and 2026-01-31). One filing holds both the quarter (Jan–Mar) and the full year (Apr–Mar). Standalone and consolidated are separate filings. Saved from Chrome as "Webpage, Complete", which lowercases tag names and adds a `<!-- saved from url=... -->` comment that gives the source URL.
- **Annual reports:** the PDF BSE serves at `xml-data/corpfiling/attachhis/<guid>.pdf`. It starts with the company's cover letter to the exchanges, which names the symbol and the report year.
- **`parakh inbox --symbol <NSE symbol>`** sorts one company at a time from `data/inbox/`. It recognises XBRL by its `Symbol` and `NatureOfReportStandaloneConsolidated` facts and its latest context end date, and PDFs by the cover letter's "Annual Report … 20xx-yy" (and "Symbol" line, when there is one). `--symbol` names every file in the batch, because files spell symbols their own way (`BAJAJAUTO`, `M&amp;M`) and some cover letters (Infosys) print none; a file whose own symbol differs from it, ignoring case and punctuation, stays in the inbox. Recognised files move to `data/raw/<SYMBOL>/`, Chrome's `_files` folder is deleted, and `manifest.csv` gets a row (`symbol, fiscal_year, doc_type, statement, path, source_url, sha256`). A file already in the manifest (same sha256) is dropped; one whose target path is taken stays in the inbox.
- **Current set:** 10 companies × FY25, FY26 × (annual report, standalone XBRL, consolidated XBRL) = 60 files, about 500 MB. IT: TCS, INFY, WIPRO, HCLTECH, TECHM. Auto: MARUTI, M&M, BAJAJ-AUTO, EICHERMOT, HEROMOTOCO.

## Ingestion
`parakh ingest` reads `data/manifest.csv` and, for each file whose sha256 is not yet in `documents`:
1. Checks the file's sha256 against the manifest (stops on a mismatch: the file changed after it was recorded).
2. Creates the company on first sight, with the name and sector from `parakh.ingest.COMPANIES` (filings spell names inconsistently, e.g. `HERO MOTOCORP LIMITED`).
3. Inserts the `documents` row and its contents, then commits: for XBRL, every fact from `parse_facts()` into `xbrl_facts`; for an annual report, every passage from `chunk_pdf()` into `chunks`, with `embedding` left NULL. One transaction per file, so a failure leaves earlier files loaded and the failed one absent; re-running picks up from there.

`xbrl_facts.fiscal_year` comes from each fact's own period end, so the prior-year balance sheet (`PY_I`) in an FY26 filing is labelled 2025. Context ids are the same in every filing: `OneD` = Jan–Mar quarter, `FourD` = full year, `OneI` = year-end instant, `PY_I` = prior year-end. A full load of the 40 XBRL files gives 9,592 facts in about 5 s.

**Chunking annual reports** (`chunk_pdf()`): plain PyMuPDF text with font sizes (`page.get_text("dict")`), one process, about 2 s per report; all 20 give 21,329 chunks (about 1,300 characters on average) in about 40 s. pymupdf4llm gives better markdown but takes about 1 s per page, too heavy for a shared laptop.
- **Headings** are found by font size: the first one to three lines of a text block, set at least 1.25× the report's most common (body) size, with at least three letters. A block that is large all the way down (a cover letter, a pull quote) is text, not a heading. This finds section titles (`Board's Report`, `Notes to the Consolidated Financial Statements`) but not bold sub-headings at body size, and some design pages yield slogans as headings.
- **`section`** is the last heading seen, carried across pages. It is NULL before the first heading.
- **Packing:** text blocks are joined into chunks of up to 2,000 characters (about 500 tokens). A chunk never crosses a page, because the page is what a citation opens. A new heading starts a new chunk unless the current one is under 400 characters. A block longer than 2,000 characters (a large table) is cut at line breaks.
- **Not kept:** table structure (tables come out as lines of text; XBRL holds the statement figures) and the position on the page (bbox).

**Embedding** (`embed_missing()`, the last step of `parakh ingest`): selects chunks with `embedding IS NULL`, 50 at a time (`embed.BATCH`, about 16k tokens, under the free tier's per-minute token budget), embeds them with `gemini-embedding-001` as `RETRIEVAL_DOCUMENT` at 768 dimensions, writes the vectors and commits each batch. The SDK retries 429 and 5xx responses with exponential backoff (8 attempts, up to 90 s apart). If it still fails (daily quota, network), the command stops with exit code 1 and the next run carries on from the chunks still NULL. Without `GEMINI_API_KEY` the step is skipped and the count of unembedded chunks is printed. Questions will be embedded with the same model as `RETRIEVAL_QUERY`, so the model must not change without re-embedding every chunk.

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
