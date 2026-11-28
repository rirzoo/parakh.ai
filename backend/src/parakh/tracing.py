"""Traces: every step of answering a question, stored in Postgres as OpenTelemetry spans.

ADK already opens a span for each step it runs (`invoke_workflow`, `invoke_agent`, `invoke_node`,
`execute_tool`, `generate_content <model>` with token counts). This module adds the exporter that
writes those spans to the `spans` table. A span ends up there a moment after it ends: a background
thread writes them in batches, and the rest go when the process exits.
"""

import functools
import inspect
import logging
import math
import statistics
from collections import defaultdict
from collections.abc import Callable, Sequence
from contextvars import ContextVar
from datetime import UTC, datetime, time

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from sqlalchemy import Integer, func, insert, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, aliased

from parakh.db import Span, get_engine

log = logging.getLogger(__name__)
tracer = trace.get_tracer("parakh")

# Set by the API for the request it is serving. Context variables follow the request into the
# worker thread and ADK's tasks (both copy the context), so every step of the answer sees them.
user_email: ContextVar[str | None] = ContextVar("user_email", default=None)
on_step: ContextVar[Callable[[ReadableSpan], None] | None] = ContextVar("on_step", default=None)

# List price in USD per million tokens (input, output), from ai.google.dev/gemini-api/docs/pricing
# on 2026-11-25. The free key costs nothing: this is what the same request would cost on a paid one.
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50)}


def cost(model: str, tokens_in: int, tokens_out: int) -> float | None:
    """A request's list price in USD; None for a model with no known price."""
    # Longest match first, so a versioned name ("…-flash-lite-001") finds its family's price.
    for name in sorted(PRICES, key=len, reverse=True):
        if model.startswith(name):
            price_in, price_out = PRICES[name]
            return (tokens_in * price_in + tokens_out * price_out) / 1_000_000
    return None


def _time(ns: int) -> datetime:
    return datetime.fromtimestamp(ns / 1e9, UTC)


def rows(spans: Sequence[ReadableSpan]) -> list[dict]:
    """Finished spans as `spans` table rows. OpenTelemetry ids are integers; stored as hex."""
    return [
        {
            "span_id": format(s.context.span_id, "016x"),
            "trace_id": format(s.context.trace_id, "032x"),
            "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
            "name": s.name,
            "start_time": _time(s.start_time),
            "end_time": _time(s.end_time),
            "duration_ms": (s.end_time - s.start_time) / 1e6,
            "status": s.status.status_code.name,
            # Attribute values are str, bool, int, float, or tuples of those: JSON takes lists.
            "attributes": {
                k: list(v) if isinstance(v, tuple) else v for k, v in (s.attributes or {}).items()
            },
        }
        for s in spans
    ]


class PostgresSpanExporter(SpanExporter):
    def __init__(self, engine: Engine):
        self.engine = engine

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            with Session(self.engine) as session, session.begin():
                session.execute(insert(Span), rows(spans))
        except Exception:  # a lost trace must never cost the answer
            log.exception("could not store %d spans", len(spans))
            return SpanExportResult.FAILURE
        return SpanExportResult.SUCCESS


class Steps(SpanProcessor):
    """Tells whoever is waiting on an answer (`on_step`) each time one of its steps finishes.

    `on_end` runs in the thread and context that ended the span, so it sees that request's
    `on_step`; spans from other requests, or with no one waiting, are ignored.
    """

    def on_end(self, span: ReadableSpan) -> None:
        if callback := on_step.get():
            callback(span)


def setup() -> None:
    """Send this process's spans, ADK's included, to Postgres. Without it they go nowhere."""
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(PostgresSpanExporter(get_engine())))
    provider.add_span_processor(Steps())
    trace.set_tracer_provider(provider)  # TracerProvider flushes and shuts down at exit


def flush() -> None:
    """Store the spans that have ended now, rather than with the next batch."""
    provider = trace.get_tracer_provider()
    if isinstance(provider, TracerProvider):  # not the no-op one used before setup()
        provider.force_flush()


def traced(engine: str) -> Callable:
    """Run an answerer's `ask` inside a span `ask`, so every step it takes joins one trace.

    The span records the question, the engine and, once answered, the model, tokens, calls and
    cost; the answer gets the trace id. An exception marks the span as an error and goes on up.
    """

    def wrap(ask: Callable) -> Callable:
        signature = inspect.signature(ask)

        @functools.wraps(ask)
        def run(*args, **kwargs):
            question = signature.bind(*args, **kwargs).arguments["question"]
            attributes = {"parakh.engine": engine, "parakh.question": question}
            if email := user_email.get():  # asked through the API: whose budget it counts on
                attributes["parakh.user"] = email
            with tracer.start_as_current_span("ask", attributes=attributes) as span:
                a = ask(*args, **kwargs)
                span.set_attributes(
                    {
                        "parakh.model": a.model_version,
                        "parakh.prompt_tokens": a.prompt_tokens,
                        "parakh.output_tokens": a.output_tokens,
                        "parakh.calls": a.calls,
                        "parakh.sources": len(a.sources),
                        "parakh.refused": not a.sources,  # nothing cited: a "not found"
                    }
                )
                price = cost(a.model_version, a.prompt_tokens, a.output_tokens)
                if price is not None:
                    span.set_attribute("parakh.cost_usd", price)
                if span.get_span_context().is_valid:  # no provider registered: no trace
                    a.trace_id = format(span.get_span_context().trace_id, "032x")
                return a

        return run

    return wrap


def recent(
    session: Session, n: int = 10, engine: str | None = None, user: str | None = None
) -> list[Span]:
    """The last `n` questions asked (their `ask` spans), newest first."""
    # Not "parent_id is null": through the API, `ask` sits under FastAPI's `POST /ask` span.
    query = select(Span).where(Span.name == "ask")
    if engine:
        query = query.where(Span.attributes["parakh.engine"].astext == engine)
    if user:
        query = query.where(Span.attributes["parakh.user"].astext == user)
    return list(session.scalars(query.order_by(Span.start_time.desc()).limit(n)))


def tokens_today(session: Session, email: str) -> int:
    """Model tokens (prompt + output) this user's questions have used since 00:00 UTC.

    Summed over every model call (`generate_content` spans) in the traces of the user's `ask`
    spans, so an answer that failed after calling the model still counts.
    """
    call, ask = Span, aliased(Span)
    tokens = call.attributes["gen_ai.usage.input_tokens"].astext.cast(Integer) + call.attributes[
        "gen_ai.usage.output_tokens"
    ].astext.cast(Integer)
    midnight = datetime.combine(datetime.now(UTC).date(), time(), UTC)
    return session.scalar(
        select(func.coalesce(func.sum(tokens), 0))
        .join(ask, ask.trace_id == call.trace_id)
        .where(
            call.name.startswith("generate_content"),
            ask.name == "ask",
            ask.attributes["parakh.user"].astext == email,
            ask.start_time >= midnight,
        )
    )


def tree(session: Session, trace_id: str) -> list[tuple[int, Span]]:
    """A trace's spans in the order they started, each with its depth below the root.

    A unique prefix of the trace id is enough, as with git commit hashes.
    """
    spans = session.scalars(
        select(Span).where(Span.trace_id.startswith(trace_id)).order_by(Span.start_time)
    ).all()
    children = defaultdict(list)
    for s in spans:
        children[s.parent_id].append(s)
    out = []

    def walk(parent_id: str | None, depth: int) -> None:
        for s in children[parent_id]:
            out.append((depth, s))
            walk(s.span_id, depth + 1)

    walk(None, 0)
    return out


def model_ms(session: Session, trace_ids: list[str]) -> float:
    """Time spent waiting on model calls in these traces, in milliseconds."""
    return session.scalar(
        select(func.coalesce(func.sum(Span.duration_ms), 0.0)).where(
            Span.trace_id.in_(trace_ids), Span.name.startswith("generate_content")
        )
    )


def stats(asks: list[Span], model_ms: float) -> dict[str, str]:
    """Request metrics from `ask` spans; `model_ms` is the model time of the answered ones."""
    answered = [s for s in asks if s.status != "ERROR"]
    # A retry (evals retry after an outage or a quota wait) is a new `ask` span for the same
    # question: count questions, and as errors only those that never got an answer.
    questions = {s.attributes.get("parakh.question") for s in asks}
    errors = questions - {s.attributes.get("parakh.question") for s in answered}
    if not answered:
        return {"questions": str(len(questions)), "errors": str(len(errors))}
    seconds = sorted(s.duration_ms / 1000 for s in answered)

    def total(key: str) -> list:
        return [s.attributes.get(key, 0) for s in answered]

    costs = [s.attributes["parakh.cost_usd"] for s in answered if "parakh.cost_usd" in s.attributes]
    tokens = [
        i + o
        for i, o in zip(total("parakh.prompt_tokens"), total("parakh.output_tokens"), strict=True)
    ]
    return {
        "questions": str(len(questions)),
        "errors": str(len(errors)),
        "refused": str(sum(total("parakh.refused"))),
        "p50 s": f"{statistics.median(seconds):.1f}",
        "p95 s": f"{seconds[math.ceil(0.95 * len(seconds)) - 1]:.1f}",  # nearest rank
        "calls/q": f"{statistics.mean(total('parakh.calls')):.2f}",
        "tokens/q": f"{statistics.mean(tokens):.0f}",
        # How fast the model writes: output tokens over the time spent in model calls.
        "out tokens/s": f"{sum(total('parakh.output_tokens')) / (model_ms / 1000):.0f}"
        if model_ms
        else "-",
        "$/q": f"{statistics.mean(costs):.4f}" if costs else "-",
    }
