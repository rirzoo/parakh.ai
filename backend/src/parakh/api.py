"""The HTTP API: `uv run uvicorn parakh.api:app`. Every route but /health and /auth/token
needs a login token (`Authorization: Bearer <token>`)."""

import asyncio
import logging
import secrets
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from functools import cache
from itertools import dropwhile, takewhile
from typing import Annotated, Literal

import pymupdf
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.sse import EventSourceResponse, ServerSentEvent
from opentelemetry import propagate
from opentelemetry.context import Context
from opentelemetry.propagators.textmap import TextMapPropagator
from opentelemetry.sdk.trace import ReadableSpan
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from parakh import auth, tracing
from parakh.answer import Answer
from parakh.config import ROOT, get_settings
from parakh.db import Chunk, Company, Document, User, get_engine
from parakh.question import parse

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    secret()  # no JWT_SECRET, or a short one: fail now, not at the first login
    tracing.setup()  # every answer is traced; the budget is counted from the traces
    # Load the embedding model now, before the server takes requests, not inside the first
    # question: on Cloud Run that load reads ~0.3 GB through the bucket mount.
    await asyncio.to_thread(_embedder)
    yield


app = FastAPI(title="parakh.ai", lifespan=lifespan)


class OwnTrace(TextMapPropagator):
    """Every request starts its own trace: none joins one named by its `traceparent` header.

    Cloud Run's front end sends most requests in with that header's "sampled" flag off, and spans
    under an unsampled parent record nothing: no steps would stream and no tokens would count.
    Nor may a caller pick a trace id, such as someone else's. (An empty `CompositePropagator`,
    or OTEL_PROPAGATORS=none, would hand FastAPI a None context.)
    """

    def extract(self, carrier, context=None, getter=None) -> Context:
        return context or Context()

    def inject(self, carrier, context=None, setter=None) -> None:
        pass

    @property
    def fields(self) -> set[str]:
        return set()


propagate.set_global_textmap(OwnTrace())


@cache
def _engine() -> Engine:
    return get_engine()  # one connection pool per process


def get_session() -> Iterator[Session]:
    with Session(_engine()) as session:
        yield session


@cache
def secret() -> str:
    key = get_settings().jwt_secret
    if not key or len(key) < 32:  # HS256 wants a key at least as long as its 32-byte hash
        raise RuntimeError("set JWT_SECRET to 32+ random characters: it signs login tokens")
    return key


DB = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)


def current_user(
    session: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    email = credentials and auth.read_token(credentials.credentials, secret())
    user = email and session.scalar(select(User).where(User.email == email))
    if not user:
        raise HTTPException(401, "log in first", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(current_user)]


class Login(BaseModel):
    email: str
    password: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


# Checked against when the email is unknown, so that failure takes as long as a wrong password.
NO_USER = auth.hash_password(secrets.token_urlsafe())


@app.post("/auth/token")
def login(body: Login, session: DB) -> dict:
    user = session.scalar(select(User).where(User.email == body.email))
    # One answer, in the same time, for a wrong email and a wrong password: no telling which
    # emails exist.
    stored = user.password_hash if user else NO_USER
    if not auth.check_password(body.password, stored) or not user:
        raise HTTPException(401, "wrong email or password")
    return {"access_token": auth.make_token(user.email, secret()), "token_type": "bearer"}


@app.get("/me")
def me(user: CurrentUser, session: DB) -> dict:
    return {
        "email": user.email,
        "symbols": user.symbols,
        "dailyTokens": user.daily_tokens,
        "tokensToday": tracing.tokens_today(session, user.email),  # what /ask's budget check counts
    }


class Ask(BaseModel):
    # The web app asks for anyone who visits, so the API bounds what they can send.
    question: str = Field(min_length=1, max_length=500)
    engine: Literal["rag", "agent", "multi"] = "rag"


def may_ask(body: Ask, user: CurrentUser, session: DB) -> Ask:
    """Refuse before anything streams: a company the user can't see, or a spent budget."""
    if user.symbols is not None:
        named = parse(body.question).symbols
        if not named:
            raise HTTPException(403, f"name a company you can see: {', '.join(user.symbols)}")
        if not auth.allowed(user, named):
            raise HTTPException(403, f"you can ask about {', '.join(user.symbols)} only")
        # rag searches only the companies the question names, all checked above. The agents
        # choose their own companies, so restricted users don't get them.
        if body.engine != "rag":
            raise HTTPException(403, "the agent engines need access to every company")
    if tracing.tokens_today(session, user.email) >= user.daily_tokens:
        raise HTTPException(
            429, f"daily budget of {user.daily_tokens} tokens used; resets 00:00 UTC"
        )
    return body


@cache
def _embedder():
    from parakh.embed import Embedder

    # One question at a time gains nothing from a GPU, and servers have none.
    return Embedder(get_settings().embedding_model_dir, "CPU")


@cache
def _client():
    from parakh.answer import make_client

    return make_client(get_settings().gemini_api_key)


def run_engine(engine: str, question: str) -> Answer:
    """Answer with the chosen engine. Blocking: the API runs it in a worker thread."""
    model = get_settings().answer_model
    if engine == "rag":
        from parakh.answer import ask

        with Session(_engine()) as session:
            return ask(session, _embedder(), _client(), question, model=model)
    from parakh import agent, multi_agent

    return (agent if engine == "agent" else multi_agent).ask(question, model)


def answer_json(a: Answer, document_ids: dict[int, int]) -> dict:
    """The answer in the shape of web/src/lib/types.ts `Answer`, plus how it was made."""
    sources, figure_source = [], {}
    for s in a.sources:
        if s.passage:
            p = s.passage
            sources.append(
                {
                    "id": s.id,
                    "kind": "passage",
                    "symbol": p.symbol,
                    "fiscalYear": p.fiscal_year,
                    "url": f"{p.source_url}#page={p.page}",
                    "documentId": document_ids.get(p.chunk_id),  # for /documents/{id}/page/{n}
                    "page": p.page,
                    "section": p.section or "",
                    "quote": s.quote,
                }
            )
        else:
            f = s.figure
            figure_source[f.fact_id] = s.id
            sources.append(
                {
                    "id": s.id,
                    "kind": "figure",
                    "symbol": f.symbol,
                    "fiscalYear": f.fiscal_year,
                    "url": f.source_url,
                    "statement": f.statement,
                    "concept": f.concept,
                }
            )
    figures = [
        {
            "symbol": f.symbol,
            "fiscalYear": f.fiscal_year,
            "statement": f.statement,
            "item": f.label or f.concept,
            "period": f.period,
            "value": float(f.value),  # as filed: rupees, or rupees per share
            "unit": f.unit,
            "crore": float(f.value) / 1e7 if f.unit == "INR" else None,
            "sourceId": figure_source.get(f.fact_id),
        }
        for f in a.figures
    ]
    urls = {s["url"].split("#")[0] for s in sources}
    return {
        "question": a.question,
        "text": a.text,
        "figures": figures,
        "notFound": a.not_found,
        "sources": sources,
        "filingsRead": len(urls),
        "traceId": a.trace_id,
        "model": a.model_version,
        "tokens": a.prompt_tokens + a.output_tokens,
        "seconds": round(a.seconds, 1),
    }


# Who is being answered right now. One question at a time per user, so a budget check can't be
# passed by many questions sent together, before any of them has used tokens.
# ponytail: per process; with N instances a user can have N answers running at once.
answering: set[str] = set()


@app.post("/ask", response_class=EventSourceResponse)
async def ask(
    body: Annotated[Ask, Depends(may_ask)], user: CurrentUser, session: DB
) -> AsyncIterator[ServerSentEvent]:
    """Stream `step` events as the answer is made (one per finished step: retrieval, model
    call, agent, tool), then one `answer` event, or an `error` event."""
    if user.email in answering:  # checked and set with no await between: no other request runs
        detail = "one question at a time: wait for your last answer"
        yield ServerSentEvent(event="error", data={"status": 429, "detail": detail})
        return
    answering.add(user.email)
    try:
        async for event in _answer(body, user, session):
            yield event
    finally:  # also when the client goes away mid-answer
        answering.discard(user.email)


async def _answer(body: Ask, user: User, session: Session) -> AsyncIterator[ServerSentEvent]:
    loop = asyncio.get_running_loop()
    steps: asyncio.Queue[dict | None] = asyncio.Queue()

    def step(span: ReadableSpan) -> None:  # called on the worker thread as each step ends
        ms = (span.end_time - span.start_time) / 1e6
        loop.call_soon_threadsafe(steps.put_nowait, {"name": span.name, "ms": round(ms)})

    async def work() -> Answer:
        # Set inside this task, so they stay with this request (a task copies the context).
        tracing.user_email.set(user.email)
        tracing.on_step.set(step)
        try:
            return await asyncio.to_thread(run_engine, body.engine, body.question)
        finally:  # store this answer's spans now, not in the next batch: the budget reads them
            await asyncio.to_thread(tracing.flush)

    # The checks are done: give the connection back while the answer runs (seconds to minutes),
    # or every streaming answer would hold one while its engine takes another from the same pool.
    session.close()  # the session reconnects for the lookup after the answer
    task = asyncio.create_task(work())
    task.add_done_callback(lambda _: steps.put_nowait(None))
    while (item := await steps.get()) is not None:
        yield ServerSentEvent(event="step", data=item)

    try:
        a = task.result()
    except Exception as e:
        log.exception("could not answer %r", body.question)
        # Only the kind of failure: exception text can carry SQL or upstream details.
        detail = f"could not answer ({type(e).__name__})"
        yield ServerSentEvent(event="error", data={"status": 502, "detail": detail})
        return
    cited = {s.passage.symbol if s.passage else s.figure.symbol for s in a.sources}
    if not auth.allowed(user, cited | {f.symbol for f in a.figures}):
        # The checks above should make this impossible; never send what the user can't see.
        log.error("answer to %r cited companies outside %s's access", body.question, user.email)
        yield ServerSentEvent(event="error", data={"status": 403, "detail": "access denied"})
        return
    chunk_ids = [s.passage.chunk_id for s in a.sources if s.passage]
    document_ids = dict(
        session.execute(select(Chunk.id, Chunk.document_id).where(Chunk.id.in_(chunk_ids))).all()
    )
    yield ServerSentEvent(event="answer", data=answer_json(a, document_ids))


@app.get("/documents/{document_id}/page/{page}")
def page_image(
    document_id: int,
    page: int,
    user: CurrentUser,
    session: DB,
    highlight: Annotated[str | None, Query(max_length=1000)] = None,
) -> Response:
    """One page of an annual report as a PNG: what a passage citation opens. With `highlight`
    (the cited quote), each place it appears on the page is painted over, like a marker pen."""
    row = session.execute(
        select(Document.path, Company.symbol)
        .join(Company)
        .where(Document.id == document_id, Document.doc_type == "annual_report")
    ).first()
    if not row:
        raise HTTPException(404, "no such annual report")
    if not auth.allowed(user, [row.symbol]):
        raise HTTPException(403, f"you can see {', '.join(user.symbols)} only")
    with pymupdf.open(get_settings().data_dir / row.path) as pdf:
        if not 1 <= page <= pdf.page_count:
            raise HTTPException(404, f"the report has pages 1 to {pdf.page_count}")
        pdf_page = pdf[page - 1]
        # Quotes skip words with "…", so each piece is looked for on its own. The annotation
        # lives only in this open copy; nothing is saved.
        for piece in (highlight or "").split("…"):
            if len(piece.strip()) >= 3 and (found := pdf_page.search_for(piece.strip())):
                pdf_page.add_highlight_annot(found)
        png = pdf_page.get_pixmap(dpi=144).tobytes("png")  # 2x the PDF's 72 dpi
    # Filed reports never change, so the browser may keep the page; "private": not proxies.
    return Response(
        png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"}
    )


@app.get("/traces")
def traces(user: CurrentUser, session: DB, n: int = Query(20, ge=1, le=100)) -> list[dict]:
    """This user's latest questions, newest first."""
    return [
        {
            "traceId": s.trace_id,
            "time": s.start_time.isoformat(),
            "engine": s.attributes.get("parakh.engine"),
            "question": s.attributes.get("parakh.question"),
            "seconds": round(s.duration_ms / 1000, 1),
            "tokens": s.attributes.get("parakh.prompt_tokens", 0)
            + s.attributes.get("parakh.output_tokens", 0),
            "costUsd": s.attributes.get("parakh.cost_usd"),
            "status": s.status,
        }
        for s in tracing.recent(session, n, user=user.email)
    ]


@app.get("/traces/{trace_id}")
def trace_steps(
    trace_id: Annotated[str, Path(pattern="^[0-9a-f]{32}$")], user: CurrentUser, session: DB
) -> list[dict]:
    """Every step of one of this user's answers, in order, with its depth in the tree."""
    steps = tracing.tree(session, trace_id)  # the full id: a prefix could match someone else's
    if not any(s.attributes.get("parakh.user") == user.email for _, s in steps):
        raise HTTPException(404, "no such trace of yours")  # 404 either way: no probing for ids
    return [
        {
            "depth": depth,
            "name": s.name,
            "start": s.start_time.isoformat(),
            "ms": round(s.duration_ms),
            "status": s.status,
            "attributes": s.attributes,  # tokens, model, and the prompts and replies themselves
        }
        for depth, s in steps
    ]


def eval_runs(markdown: str) -> list[dict]:
    """The "Runs" table of docs/EVALS.md as one dict per row, keyed by its header."""
    lines = markdown.split("\n## Runs\n", 1)[1].splitlines()
    table = list(
        takewhile(
            lambda line: line.startswith("|"),
            dropwhile(lambda line: not line.startswith("|"), lines),
        )
    )

    def cells(line: str) -> list[str]:
        return [c.strip().strip("`") for c in line.strip("|").split("|")]

    header = cells(table[0])
    return [dict(zip(header, cells(line), strict=True)) for line in table[2:]]


@app.get("/evals")
def evals(user: CurrentUser) -> list[dict]:
    """Every recorded eval run (docs/EVALS.md, the record PRs are judged by), oldest first."""
    return eval_runs((ROOT / "docs" / "EVALS.md").read_text())
