# parakh web

The web app for parakh.ai. You ask a question, watch it get answered, and open every source. It uses Next.js 16, React 19, TypeScript and Tailwind CSS.

## Pages

| Page | What it shows |
|---|---|
| `/` | The question box and example questions |
| `/ask?q=…&engine=rag\|agent\|multi` | The live answer. Each step appears as it finishes. Then comes the answer with its figures table and citations. A citation opens the annual-report page with the quote highlighted. |
| `/traces/<id>` | How one answer was made: every search, model call and tool on a timeline, with time, tokens and cost |
| `/evals` | The latest eval scores, charts across runs, and every recorded run |
| `/coverage` | The 60 filings loaded, by sector and company, each linked to its BSE source |

## How it talks to the API

The browser only calls this app's own routes (`/api/ask`, `/api/documents/<id>/page/<n>`). The Next.js server calls the parakh API as one guest user. Visitors never sign in, and no token or API address reaches the browser. The code is in `src/lib/api.ts`.

The guest is a normal API user with a daily token budget. That budget caps what the public can spend. The API answers one question at a time per user. Two visitors asking at the same moment share one slot, so the second one is told to try again in a few seconds.

## Setup

Run the API first ([`backend/README.md`](../backend/README.md)). Then add the guest user from `backend/`:

```
uv run parakh user add guest@parakh.ai --daily-tokens 300000
```

Put the API's address and the guest's login in `web/.env.local` (gitignored):

```
API_URL=http://localhost:8000
GUEST_EMAIL=guest@parakh.ai
GUEST_PASSWORD=<the password you just set>
```

Then:

```
npm ci
npm run dev      # http://localhost:3000
```

Without `.env.local` the app still runs. `/ask` shows a sample answer, and `/evals` says the API isn't configured.

## Commands

```
npm run dev      # dev server with hot reload
npm test         # unit tests (node --test)
npm run lint     # ESLint
npm run build    # production build
npm start        # serve the production build
```

## Container

Build from the repo root. The `/coverage` page is built from `data/manifest.csv`, so the root is needed. `web/Dockerfile.dockerignore` lets in only the app's source and that file:

```
docker build -f web/Dockerfile -t parakh-web .
docker run --rm -p 8080:8080 --env-file web/.env.local parakh-web
```

Inside a container, `localhost` is the container itself. So point `API_URL` at an address the container can reach, or use `--network host` on Linux. The image listens on port 8080 and runs as a non-root user.
