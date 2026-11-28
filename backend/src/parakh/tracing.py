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
from datetime import UTC, datetime

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from sqlalchemy import func, insert, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from parakh.db import Span, get_engine

log = logging.getLogger(__name__)
tracer = trace.get_tracer("parakh")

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


def setup() -> None:
    """Send this process's spans, ADK's included, to Postgres. Without it they go nowhere."""
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(PostgresSpanExporter(get_engine())))
    trace.set_tracer_provider(provider)  # TracerProvider flushes and shuts down at exit


def traced(engine: str) -> Callable:
    """Run an answerer's `ask` inside a root span `ask`, so every step it takes joins one trace.

    The span records the question, the engine and, once answered, the model, tokens, calls and
    cost; the answer gets the trace id. An exception marks the span as an error and goes on up.
    """

    def wrap(ask: Callable) -> Callable:
        signature = inspect.signature(ask)

        @functools.wraps(ask)
        def run(*args, **kwargs):
            question = signature.bind(*args, **kwargs).arguments["question"]
            attributes = {"parakh.engine": engine, "parakh.question": question}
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


def recent(session: Session, n: int = 10, engine: str | None = None) -> list[Span]:
    """The last `n` questions asked (their root `ask` spans), newest first."""
    query = select(Span).where(Span.parent_id.is_(None), Span.name == "ask")
    if engine:
        query = query.where(Span.attributes["parakh.engine"].astext == engine)
    return list(session.scalars(query.order_by(Span.start_time.desc()).limit(n)))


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
    """Request metrics from root `ask` spans; `model_ms` is the model time of the answered ones."""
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
