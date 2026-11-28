import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from parakh import tracing
from parakh.db import get_engine


@pytest.fixture
def session():
    """Session inside a transaction that is always rolled back: tests leave no rows behind."""
    try:
        conn = get_engine().connect()
    except ValidationError:
        pytest.skip("DATABASE_URL not set (copy .env.example to .env)")
    except OperationalError:
        pytest.skip("Postgres not running (docker compose up -d --wait)")
    trans = conn.begin()
    yield Session(bind=conn)
    trans.rollback()
    conn.close()


@pytest.fixture(scope="session")
def _recorder():
    # OpenTelemetry takes one global tracer provider per process, so it is set once here.
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    provider.add_span_processor(tracing.Steps())  # as tracing.setup() does: the API streams steps
    trace.set_tracer_provider(provider)
    return exporter


@pytest.fixture
def recorded(_recorder):
    """The spans finished during the test, ADK's included, kept in memory."""
    _recorder.clear()
    return _recorder
