"""Traces: every step of answering a question, stored in Postgres as OpenTelemetry spans.

ADK already opens a span for each step it runs (`invoke_workflow`, `invoke_agent`, `invoke_node`,
`execute_tool`, `generate_content <model>` with token counts). This module adds the exporter that
writes those spans to the `spans` table. A span ends up there a moment after it ends: a background
thread writes them in batches, and the rest go when the process exits.
"""

import functools
import inspect
import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from sqlalchemy import insert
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
