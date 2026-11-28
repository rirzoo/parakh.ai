# parakh.ai

**Every number, with its source.**

Try it at https://parakh.sites.uprush.in. You don't need to sign in. It runs on a shared demo budget, so late in the day it may show a sample answer.

parakh.ai answers questions about Indian listed companies from their annual reports and exchange filings. Every claim in an answer links to the page or the reported figure it came from. When the filings don't say, it answers "not found in the filings" instead of guessing.

*Parakh* is Hindi for assaying: testing whether something is genuine, the way a jeweller tests gold.

## What it does

- **Answers with citations.** Ask "What was Infosys's consolidated revenue in FY26?" and get a short answer, a table of the figures it used, and numbered citations. Each citation opens the annual-report page with the quoted words highlighted, or the XBRL figure from the exchange filing.
- **Handles Indian filing conventions.** Figures are stored in rupees exactly as filed and shown in crore. Each one carries its company, financial year (April to March) and whether it is standalone or consolidated.
- **Checks its own answers.** In the `multi` engine, code (not a model) checks the draft before it is shown: every quote must be in its passage, every number must match the filed figure, and every cited source must be one the model was actually given. A draft that fails goes back once with the problems listed. The evals score every engine with the same checks.
- **Three ways to answer.** `rag`: one model call over hybrid search (vector + keyword). `agent`: a Google ADK agent that picks its own searches and figures. `multi`: a planner, parallel lookups, an answerer and a critic that sends a wrong answer back once.
- **Shows how each answer was made.** Every search, model call and tool call is traced with its time and tokens. The web app draws a timeline for each answer.
- **Measures itself.** A 30-question eval set scores numbers, cited pages, citation support and refusals. Results are in [`docs/EVALS.md`](docs/EVALS.md) and on the web app's Evals page.

## Coverage

10 companies, FY25 and FY26, 60 filings (annual reports and XBRL financial results from BSE):
Bajaj Auto, Eicher Motors, Hero MotoCorp, Mahindra & Mahindra, Maruti Suzuki, HCLTech, Infosys, TCS, Tech Mahindra and Wipro. The list is in [`data/manifest.csv`](data/manifest.csv).

## How it works

```mermaid
flowchart LR
  F[BSE filings<br/>PDF + XBRL] -->|parakh ingest| DB[(Postgres + pgvector<br/>passages, embeddings,<br/>XBRL figures)]
  Q[Question] --> W[Web app<br/>Next.js]
  W -->|guest user| API[API<br/>FastAPI, SSE]
  API --> E[rag / agent / multi]
  E -->|hybrid search| DB
  E -->|answer| G[Gemini]
  E --> C[Critic checks in code<br/>multi engine]
  C -->|cited answer| W
```

1. **Ingest.** `parakh ingest` cuts each annual report into passages with their page and section, embeds them locally (mxbai-embed-large-v1), and loads the XBRL figures into their own table.
2. **Retrieve.** Hybrid search runs a vector search and a Postgres full-text search, then merges them with reciprocal rank fusion. Figures are looked up by concept, company and year.
3. **Answer.** Gemini (`gemini-3.5-flash-lite`) answers only from what was retrieved, as claims, each tied to source ids.
4. **Check.** In `multi`, code verifies each claim before it is shown and sends a wrong draft back once.
5. **Serve.** The API streams each step as Server-Sent Events, then the cited answer. The web app calls it as a guest user, so visitors don't sign in.

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Every feature and its limits: [`docs/FEATURES.md`](docs/FEATURES.md).

## Results

Latest smoke-set run per engine (9 questions; full history in [`docs/EVALS.md`](docs/EVALS.md)):

| Engine | Numbers right | Passage answers right | Citations that hold up | Correct refusals | False refusals | p95 seconds | Tokens per question |
|---|---|---|---|---|---|---|---|
| `rag` | 100% (5/5) | 50% (1/2) | 100% (13/13) | 100% (2/2) | 0% (0/7) | 42.0 | 8,881 |
| `agent` | 100% (5/5) | 50% (1/2) | 90% (9/10) | 100% (2/2) | 0% (0/7) | 266.3 | 6,576 |
| `multi` | 100% (5/5) | 50% (1/2) | 100% (8/8) | 100% (2/2) | 0% (0/7) | 18.0 | 2,800 |

Passage questions are the weak spot: retrieval finds a gold page in the top 10 for 7 of the 8 passage questions in the full set, and the smoke runs miss one of two.

## Stack

| Part | Tools |
|---|---|
| Backend | Python 3.12, uv, Typer, SQLAlchemy 2, Alembic, PyMuPDF, OpenVINO |
| Agents | Google ADK, Gemini |
| Database | Postgres 17 + pgvector |
| API | FastAPI, Server-Sent Events, JWT login |
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Hosting | Google Cloud: Cloud Run, Cloud SQL, Cloud Storage, Secret Manager; deployed by GitHub Actions |

## Repository

| Path | What's there |
|---|---|
| [`backend/`](backend/) | The `parakh` Python package: ingestion, retrieval, agents, tracing, evals, the CLI and the API. [README](backend/README.md) |
| [`web/`](web/) | The Next.js web app. [README](web/README.md) |
| [`docs/`](docs/) | Architecture, features and eval results |
| [`infra/`](infra/) | One-time Google Cloud setup script |
| `.github/workflows/` | Build and deploy to Cloud Run on every push to `main` |
| `data/manifest.csv` | Every filing loaded, with its BSE source URL and sha256. The filings themselves aren't in the repo. |

## Running it locally

You need Docker (or Podman), [uv](https://docs.astral.sh/uv/), Node 22 and a Google AI Studio key (the free tier is enough).

1. Start Postgres, load the filings and run the API: [`backend/README.md`](backend/README.md).
2. Run the web app against it: [`web/README.md`](web/README.md).

The filings aren't redistributed here. Download them from BSE using the links in `data/manifest.csv`, then sort them with `parakh inbox`.
