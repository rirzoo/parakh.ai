# Decisions

Append-only. A reversal is a new entry that says "Supersedes D<k>".

### D1. Name the product parakh.ai (2026-11-20)
The working name was Footing.ai. We use parakh.ai instead. *Parakh* means testing whether something is genuine, the way a jeweller tests gold. No domain is bought; the product lives on Google Cloud's default URLs.

### D2. One Postgres database with pgvector (2026-11-20)
Options were Chroma + SQLite, SQLite + sqlite-vec, or Postgres + pgvector. We chose Postgres + pgvector. Passages, vectors, XBRL figures, users, traces and eval results all sit in one database, so the critic can check a cited number against `xbrl_facts` in a single query. Postgres also has full-text search for hybrid retrieval, real roles for access control, and a managed version on Google Cloud (Cloud SQL). The cost is running Docker locally and managing migrations.

### D3. Host everything on Google Cloud (2026-11-20)
Options were all Google Cloud, Vercel + Google Cloud, or Cloud Run + Neon. We chose all Google Cloud: Cloud Run for the API and the web app, Cloud SQL, Cloud Storage, Vertex AI and Secret Manager. One platform means one set of permissions and secrets, and a private connection to the database. Expected cost at demo traffic is about $10–15 a month, mostly Cloud SQL.

### D4. Next.js + TypeScript for the web app (2026-11-20)
Chosen as the most widely used, well-supported React stack. Streamlit was faster to build but limits the analyst and operator views.

### D5. Google ADK for agents (2026-11-20)
Chosen over LangGraph and CrewAI. It fits Gemini and Google Cloud, and has built-in sequential, parallel and loop agents for the planner, retriever and critic.

### D6. Store money exactly as filed, in rupees (2026-11-20)
`xbrl_facts.value` is a `numeric` holding the value from the XBRL file unchanged. Conversion to crore or lakh happens only when showing a number. Storing converted values risks rounding and off-by-100 mistakes, which is the error the product exists to prevent.

### D7. Name fiscal years by the year they end (2026-11-20)
FY25 (1 April 2024 to 31 March 2025) is stored as `2025`. This matches how Indian companies label their years.

### D8. 768-dimension embeddings (2026-11-20)
`gemini-embedding-001` can return 3072, 1536 or 768 dimensions. pgvector's HNSW index supports at most 2000 dimensions for the `vector` type. We use 768: smaller and faster, with little quality loss for this model. We can revisit after the Phase 3 evals.
