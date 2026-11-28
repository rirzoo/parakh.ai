# parakh backend

The Python package behind parakh.ai. It handles ingestion, retrieval, agents and the API. [uv](https://docs.astral.sh/uv/) manages it.

## Setup

From the repo root:

```
cp .env.example .env          # then set POSTGRES_PASSWORD and the same password in DATABASE_URL
docker compose up -d --wait   # Postgres 17 + pgvector on localhost:5432
cd backend
uv sync
```

Then create the tables with `uv run alembic upgrade head`. Tests that need the database skip themselves when Postgres isn't running.

`uv sync` creates `.venv` with Python 3.12. It installs the exact versions in `uv.lock`, plus `parakh` itself in editable mode. Settings are read from environment variables first, then from the repo-root `.env`.

## Embedding model

`parakh ingest` embeds passages on this machine with mxbai-embed-large-v1. Export the model once, from the repo root, to an int8 OpenVINO model in `data/models/`. The export downloads about 0.7 GB of weights. It also needs PyTorch, but only for the export. `uvx` keeps both out of the project.

```
uvx --index-strategy unsafe-best-match --index https://download.pytorch.org/whl/cpu \
  --from "optimum-intel[openvino]" --with torch optimum-cli export openvino \
  --model mixedbread-ai/mxbai-embed-large-v1 --task feature-extraction --weight-format int8 \
  data/models/mxbai-embed-large-v1-int8
```

The model runs on an Intel iGPU by default. On a machine without one, set `EMBEDDING_DEVICE=CPU` in `.env`.

## Answering questions

`parakh ask` makes one Gemini request per question. Put a Google AI Studio key in `.env` as `GEMINI_API_KEY`. The free tier is enough. The model is `gemini-3.5-flash-lite` unless `ANSWER_MODEL` in `.env` names another. Each run also loads the embedding model, which takes about 10 s.

`parakh ask --engine agent` answers with a Google ADK agent instead. The agent picks its own passage searches and XBRL figures. It makes about 2 Gemini requests per question, at most 5. To watch it step by step, run `uv run adk web adk_agents` and open http://localhost:8000. Every message sent there is a real Gemini request.

`parakh ask --engine multi` splits the work across two Gemini requests, with code in between. A planner turns the question into lookups. The lookups run in parallel. An answerer then writes the reply from what they found. Code checks the reply against the sources. If a quote, number, company or year doesn't match, the reply goes back once. Each answer takes 2 requests, or 3 when the reply is sent back. It takes 1 when there is nothing to look up. `adk web` lists it as `multi`.

Every `parakh ask` and `parakh eval` question is traced. Each step (search, model call, agent, tool, workflow node) is saved to the `spans` table in Postgres, with its time and tokens. The answer ends with its trace id. `parakh trace` lists recent questions. `parakh trace <id>` shows one answer's steps as a tree, with tokens and cost per model call. `parakh stats` prints p50/p95 latency, output tokens per second and cost per question for each engine. The cost is what the tokens would cost at Gemini's paid list price. The free key itself costs nothing.

## The API

`uv run uvicorn parakh.api:app` serves the HTTP API on port 8000. It needs `JWT_SECRET` (32+ random characters) in its environment. To add a user, run `uv run parakh user add you@example.com --symbols TCS,INFY`. Leave out `--symbols` and the user can ask about every company. Users log in with `POST /auth/token`. Then they call `POST /ask` and pass the token as `Authorization: Bearer <token>`. The answer streams back as Server-Sent Events. A `step` event arrives each time a step finishes, and the cited answer comes last. Each user has a daily token budget, set by `--daily-tokens`. The default is 50,000. Usage is counted from their traces.

```
curl -N localhost:8000/ask -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"question": "What was TCS consolidated revenue in FY26?"}'
```

Besides `/ask`, the API serves a few more endpoints. `GET /me` returns the user's companies, daily budget and tokens used today. `GET /documents/{id}/page/{n}` returns an annual-report page as a PNG. Add `?highlight=<quote>` to mark the quoted words. `GET /traces` and `GET /traces/{id}` return the user's own answers, step by step. `GET /evals` returns the runs recorded in `docs/EVALS.md`. The web app in `web/` calls these as a single guest user. Every endpoint and its limits are in `docs/FEATURES.md`.

## Commands

```
uv run parakh --help     # list commands
uv run parakh version    # print the installed version
uv run parakh inbox --symbol INFY   # sort one company's downloads from data/inbox into data/raw
uv run parakh ingest     # load data/manifest.csv into Postgres and embed the passages (re-runs resume)
uv run parakh ask "What was TCS's revenue in FY26?"   # a cited answer from the filings
uv run parakh ask --engine agent "What was TCS's revenue in FY26?"   # the same, answered by the ADK agent
uv run parakh ask --engine multi "What was TCS's revenue in FY26?"   # the same, answered by the planner/answerer workflow
uv run adk web adk_agents   # ADK's dev UI: chat with the agent and inspect each step
uv run parakh eval --subset smoke   # score answers on the eval set (docs/EVALS.md)
uv run parakh trace      # recent questions; `parakh trace <id>` shows one answer step by step
uv run parakh stats      # p50/p95 latency, tokens/s and cost per question, per engine
uv run parakh user add you@example.com --symbols TCS   # an API user who may ask about TCS only
uv run uvicorn parakh.api:app   # the HTTP API on port 8000 (needs JWT_SECRET)
uv run pytest            # tests
uv run ruff check        # lint
uv run ruff format       # format
```

`docs/ARCHITECTURE.md` explains the packaging under "Packaging & runtime".
