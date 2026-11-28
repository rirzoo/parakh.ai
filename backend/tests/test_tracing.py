import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy import select

from parakh import tracing
from parakh.db import Span


def finished_spans():
    """A root span with one child, from a private provider (the global one is set only once)."""
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("test")
    with tracer.start_as_current_span("ask", attributes={"parakh.engine": "rag"}):
        with tracer.start_as_current_span("generate_content m") as span:
            span.set_attribute("gen_ai.response.finish_reasons", ("stop",))
    return exporter.get_finished_spans()


def test_rows_keep_the_tree_and_make_attributes_json_safe():
    child, root = tracing.rows(finished_spans())  # spans finish child first

    assert root["parent_id"] is None and child["parent_id"] == root["span_id"]
    assert child["trace_id"] == root["trace_id"] and len(root["trace_id"]) == 32
    assert root["attributes"] == {"parakh.engine": "rag"}
    assert child["attributes"] == {"gen_ai.response.finish_reasons": ["stop"]}
    assert 0 <= child["duration_ms"] <= root["duration_ms"]
    assert root["start_time"] <= child["start_time"] and root["status"] == "UNSET"


def test_cost_uses_the_list_price_of_the_model_family():
    assert tracing.cost("gemini-3.5-flash-lite", 1_000_000, 100_000) == pytest.approx(0.55)
    assert tracing.cost("gemini-3.5-flash-lite-001", 1000, 0) == tracing.cost(
        "gemini-3.5-flash-lite", 1000, 0
    )
    assert tracing.cost("some-other-model", 1000, 1000) is None


def test_exporter_writes_spans(session):
    spans = finished_spans()
    exporter = tracing.PostgresSpanExporter(session.bind)  # the test's rolled-back connection

    assert exporter.export(spans) == tracing.SpanExportResult.SUCCESS
    trace_id = tracing.rows(spans)[0]["trace_id"]
    stored = session.scalars(select(Span).where(Span.trace_id == trace_id)).all()
    assert sorted(s.name for s in stored) == ["ask", "generate_content m"]
    steps = tracing.tree(session, trace_id[:12])  # a prefix is enough
    assert [(depth, s.name) for depth, s in steps] == [(0, "ask"), (1, "generate_content m")]


def test_traced_marks_a_failed_ask_as_an_error(recorded):
    @tracing.traced("rag")
    def ask(question):
        raise ValueError("no answer")

    with pytest.raises(ValueError):
        ask("What was TCS's revenue?")

    (root,) = recorded.get_finished_spans()
    assert root.name == "ask" and root.status.status_code.name == "ERROR"
    assert root.attributes["parakh.question"] == "What was TCS's revenue?"


def ask_span(seconds, tokens_in, tokens_out, calls=1, status="UNSET", **extra):
    attributes = {
        "parakh.prompt_tokens": tokens_in,
        "parakh.output_tokens": tokens_out,
        "parakh.calls": calls,
        "parakh.refused": False,
        "parakh.cost_usd": tracing.cost("gemini-3.5-flash-lite", tokens_in, tokens_out),
    } | extra
    return Span(duration_ms=seconds * 1000, status=status, attributes=attributes)


def test_stats_summarise_the_answered_requests():
    asks = [
        ask_span(2, 1000, 100, **{"parakh.question": "a"}),
        ask_span(4, 3000, 100, calls=3, **{"parakh.question": "b"}),
        ask_span(1, 0, 0, status="ERROR", **{"parakh.question": "c"}),  # retried: answered next
        ask_span(10, 2000, 200, calls=2, **{"parakh.question": "c", "parakh.refused": True}),
        ask_span(60, 0, 0, status="ERROR", **{"parakh.question": "d"}),  # never answered
    ]

    s = tracing.stats(asks, model_ms=8000)

    assert s["questions"] == "4" and s["errors"] == "1" and s["refused"] == "1"
    assert (s["p50 s"], s["p95 s"]) == ("4.0", "10.0")
    assert (s["calls/q"], s["tokens/q"], s["out tokens/s"]) == ("2.00", "2133", "50")
    assert s["$/q"] == f"{(6000 * 0.30 + 400 * 2.50) / 3 / 1e6:.4f}"
