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
| `backend/alembic.ini`, `backend/migrations/` | Alembic migrations; `env.py` takes the URL from `Settings` and diffs against `parakh.db.Base.metadata` |
| `docker-compose.yml` | Local Postgres 17 + pgvector (`db` service) |
| `.env.example` | Template for `.env` (gitignored): DB credentials and `DATABASE_URL` |
| `backend/tests/` | `pytest` tests |
| `data/` | Filings (gitignored, except `manifest.csv`). `inbox/`: fresh downloads. `raw/<SYMBOL>/FY<yy>_{annual_report.pdf, xbrl_standalone.html, xbrl_consolidated.html}`: sorted files. `manifest.csv`: one row per file. Location set by `Settings.data_dir` |
| `web/` | Next.js web app (TypeScript, npm). `DESIGN.md` beside it is the local design reference (gitignored) |
| `web/src/app/` | Routes: `page.tsx` (`/`), `ask/page.tsx` (`/ask`), `coverage/page.tsx` (`/coverage`); `layout.tsx` (font, nav, footer); `globals.css` (design tokens) |
| `web/src/components/` | Page components; `ui/` holds the shadcn components (popover, sheet, tabs) |
| `web/src/lib/` | `types.ts` (planned `/ask` response shape), `format.ts` (₹ crore and FY formatting), `companies.ts` (symbol → name, sector), `manifest.ts` (reads `data/manifest.csv`) |
| `web/src/fixtures/answer.ts` | The one sample answer the Ask page shows until the API exists |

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

## Data model
One Postgres database holds passages, vectors and figures, so a cited passage and a reported number can be checked against each other in SQL.

| Table | Holds | Notes |
|---|---|---|
| `companies` | One row per listed company | `symbol` = NSE symbol, unique |
| `documents` | One row per downloaded file | `doc_type` ∈ `annual_report`, `xbrl_results` (CHECK). `sha256` unique, so re-ingesting the same file is a no-op. `fiscal_year` = year the FY ends (FY25 = Apr 2024–Mar 2025 → `2025`). |
| `chunks` | Passages cut from annual-report PDFs | `page` (1-based) is what a citation opens. `embedding vector(768)` with an HNSW index (`vector_cosine_ops`) for semantic search. `tsv` is a generated `tsvector` (`to_tsvector('english', text)`, stored) with a GIN index for full-text search. Deleted with their document (`ON DELETE CASCADE`). |
| `xbrl_facts` | Reported figures parsed from XBRL | `statement` ∈ `standalone`, `consolidated` (CHECK). `value` is `numeric` exactly as filed (rupees for money, never pre-converted to crore/lakh); `unit` says what it is. `period_start` null for point-in-time (balance-sheet) facts. Unique per (`document_id`, `concept`, `context_ref`). |

Migrations: `uv run alembic upgrade head` applies them; `uv run alembic revision --autogenerate -m "<msg>"` drafts a new one from model changes (always review it: autogenerate can't see extensions, and `CREATE EXTENSION vector` is written by hand in the first migration); `uv run alembic check` fails if models and DB disagree.

## Web app
- **Stack:** Next.js 16 (App Router, React 19, TypeScript), Tailwind CSS v4, shadcn/ui on Radix for the popover, sheet and tabs only. `next.config.ts` sets `output: "standalone"` (a self-contained server for the Cloud Run image) and `cacheComponents: true`.
- **Design tokens:** colours, type scale and radii from `web/DESIGN.md` (Mercury's design language) live in `@theme` in `globals.css`, so classes are named after them (`bg-night`, `text-ink`, `text-h1`, `rounded-pill`). shadcn's own variables (`--color-popover`, `--color-ring`, …) point at the same tokens. Font: Inter (variable) via `next/font/google`, used at weights 360/420/480.
- **Rendering:** `/` is static. `/coverage` is static too: `getFilings()` reads `../data/manifest.csv` at build time inside `"use cache"`. `/ask` reads `?q=` from the URL, so its result renders inside `<Suspense>` at request time while the rest of the page is prerendered (Partial Prerendering). The question box is a GET form (`next/form`), so it also works without JavaScript.
- **Landing → Ask transition:** React `<ViewTransition>` (React 19.3, no Next config needed). The question box has `name="ask-box"` on both pages (on `/ask` it is `app/ask/query-box.tsx`, a client component reading `useSearchParams()` so it is filled in the first frame) and is 36rem wide on both, so it glides without stretching. The headline (`hero-copy`) and the answer (`answer`) use plain CSS `view-transition-name`s, because Next keeps visited pages mounted (hidden) and React's `enter`/`exit` would not fire on a second visit. Keyframes are in `globals.css`; `prefers-reduced-motion` turns them off. `/ask` sits on a lighter "dusk" gradient (`--color-dusk`), never white, and pins the box above the answer column.
- **Data until the API exists:** `/ask` always shows `sampleAnswer` from `web/src/fixtures/answer.ts`, typed by `web/src/lib/types.ts`. Its values come from the real filings in `data/raw/` (consolidated full-year XBRL facts; annual-report passages with their PDF page). For any other question the page says live answers aren't switched on yet. Citation links open the BSE document; passages add `#page=N`.
- **Commands** (from `web/`): `npm run dev`, `npm run build`, `npm run lint`, `npm test` (Node's test runner on `src/lib/*.test.ts`).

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
