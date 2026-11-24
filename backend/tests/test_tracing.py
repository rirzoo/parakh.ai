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


def test_traced_marks_a_failed_ask_as_an_error(recorded):
    @tracing.traced("rag")
    def ask(question):
        raise ValueError("no answer")

    with pytest.raises(ValueError):
        ask("What was TCS's revenue?")

    (root,) = recorded.get_finished_spans()
    assert root.name == "ask" and root.status.status_code.name == "ERROR"
    assert root.attributes["parakh.question"] == "What was TCS's revenue?"
