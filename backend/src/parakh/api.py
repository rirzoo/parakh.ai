"""The HTTP API: `uv run uvicorn parakh.api:app`. Every route but /health and /auth/token
needs a login token (`Authorization: Bearer <token>`)."""

import asyncio
import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from functools import cache
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.sse import EventSourceResponse, ServerSentEvent
from opentelemetry.sdk.trace import ReadableSpan
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from parakh import auth, tracing
from parakh.answer import Answer
from parakh.config import get_settings
from parakh.db import Chunk, User, get_engine
from parakh.question import parse

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    tracing.setup()  # every answer is traced; the budget is counted from the traces
    yield


app = FastAPI(title="parakh.ai", lifespan=lifespan)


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


@app.post("/auth/token")
def login(body: Login, session: DB) -> dict:
    user = session.scalar(select(User).where(User.email == body.email))
    # One answer for a wrong email and a wrong password: no telling which emails exist.
    if not user or not auth.check_password(body.password, user.password_hash):
        raise HTTPException(401, "wrong email or password")
    return {"access_token": auth.make_token(user.email, secret()), "token_type": "bearer"}


@app.get("/me")
def me(user: CurrentUser) -> dict:
    return {"email": user.email, "symbols": user.symbols, "dailyTokens": user.daily_tokens}


class Ask(BaseModel):
    question: str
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


@app.post("/ask", response_class=EventSourceResponse)
async def ask(
    body: Annotated[Ask, Depends(may_ask)], user: CurrentUser, session: DB
) -> AsyncIterator[ServerSentEvent]:
    """Stream `step` events as the answer is made (one per finished step: retrieval, model
    call, agent, tool), then one `answer` event, or an `error` event."""
    loop = asyncio.get_running_loop()
    steps: asyncio.Queue[dict | None] = asyncio.Queue()

    def step(span: ReadableSpan) -> None:  # called on the worker thread as each step ends
        ms = (span.end_time - span.start_time) / 1e6
        loop.call_soon_threadsafe(steps.put_nowait, {"name": span.name, "ms": round(ms)})

    async def work() -> Answer:
        # Set inside this task, so they stay with this request (a task copies the context).
        tracing.user_email.set(user.email)
        tracing.on_step.set(step)
        return await asyncio.to_thread(run_engine, body.engine, body.question)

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
