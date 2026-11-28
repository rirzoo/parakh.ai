"""Database schema (SQLAlchemy 2 ORM) and engine.

Units: `xbrl_facts.value` is stored exactly as filed in the XBRL (rupees for money);
conversion to crore/lakh happens at display time, never in storage.
Fiscal years are named by the year they end in: FY25 = 1 Apr 2024 to 31 Mar 2025 -> 2025.
"""

from datetime import date, datetime
from decimal import Decimal

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from parakh.config import get_settings

# gemini-embedding-001 truncated to 768 dims (Matryoshka); pgvector HNSW caps `vector` at 2000.
EMBEDDING_DIM = 768


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(unique=True)  # NSE symbol, e.g. TATAMOTORS
    name: Mapped[str]
    sector: Mapped[str]


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("doc_type IN ('annual_report', 'xbrl_results')", name="doc_type_known"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    fiscal_year: Mapped[int]
    doc_type: Mapped[str]
    source_url: Mapped[str]
    path: Mapped[str]  # local path under data/ (GCS URI when hosted)
    sha256: Mapped[str] = mapped_column(unique=True)  # makes re-ingestion idempotent
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        Index(
            "chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("chunks_tsv_gin", "tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    page: Mapped[int]  # 1-based PDF page, what citations open
    section: Mapped[str | None]
    text: Mapped[str]
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    tsv: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', text)", persisted=True)
    )


class XbrlFact(Base):
    __tablename__ = "xbrl_facts"
    __table_args__ = (
        CheckConstraint("statement IN ('standalone', 'consolidated')", name="statement_known"),
        UniqueConstraint("document_id", "concept", "context_ref"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    fiscal_year: Mapped[int]
    statement: Mapped[str]
    concept: Mapped[str]  # XBRL element, e.g. RevenueFromOperations
    context_ref: Mapped[str]  # XBRL context id: period + dimensions
    period_start: Mapped[date | None]  # null for point-in-time (balance sheet) facts
    period_end: Mapped[date]
    value: Mapped[Decimal] = mapped_column(Numeric)
    unit: Mapped[str]  # INR, shares, pure, ...


class Span(Base):
    """One step of answering a question, as an OpenTelemetry span (see parakh.tracing)."""

    __tablename__ = "spans"

    span_id: Mapped[str] = mapped_column(primary_key=True)  # 16 hex digits
    trace_id: Mapped[str] = mapped_column(index=True)  # 32 hex digits, shared by a question's steps
    parent_id: Mapped[str | None]  # null for the root span
    name: Mapped[str]  # ask, retrieve, invoke_agent planner, generate_content <model>, ...
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[float]
    status: Mapped[str]  # UNSET, OK or ERROR
    attributes: Mapped[dict] = mapped_column(JSONB)  # tokens, model, agent, question, ...


class User(Base):
    """Someone who may call the API. Users are added with `parakh user add`; nobody signs up."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]  # scrypt$<salt hex>$<hash hex>, see parakh.auth
    symbols: Mapped[list[str] | None] = mapped_column(ARRAY(String))  # null: every company
    daily_tokens: Mapped[int] = mapped_column(default=50_000)  # model tokens a day (UTC)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def get_engine() -> Engine:
    return create_engine(get_settings().database_url)
