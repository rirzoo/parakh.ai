import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from parakh.db import EMBEDDING_DIM, Chunk, Company, Document, get_engine


@pytest.fixture
def session():
    """Session inside a transaction that is always rolled back: tests leave no rows behind."""
    try:
        conn = get_engine().connect()
    except OperationalError:
        pytest.skip("Postgres not running (docker compose up -d --wait)")
    trans = conn.begin()
    yield Session(bind=conn)
    trans.rollback()
    conn.close()


def one_hot(i: int) -> list[float]:
    v = [0.0] * EMBEDDING_DIM
    v[i] = 1.0
    return v


def test_vector_and_full_text_search(session):
    co = Company(symbol="TESTCO", name="Test Co", sector="Auto")
    session.add(co)
    session.flush()  # sends the INSERT so co.id is assigned
    doc = Document(
        company_id=co.id,
        fiscal_year=2025,
        doc_type="annual_report",
        source_url="https://example.invalid/ar.pdf",
        path="data/test.pdf",
        sha256="0" * 64,
    )
    session.add(doc)
    session.flush()
    session.add_all(
        [
            Chunk(
                document_id=doc.id,
                page=10,
                text="Semiconductor shortages hit supply chains.",
                embedding=one_hot(0),
            ),
            Chunk(
                document_id=doc.id,
                page=42,
                text="Contingent liabilities rose this year.",
                embedding=one_hot(1),
            ),
        ]
    )
    session.flush()

    # Semantic: nearest chunk by cosine distance to a query vector.
    nearest = session.scalar(
        select(Chunk.page).order_by(Chunk.embedding.cosine_distance(one_hot(1)))
    )
    assert nearest == 42

    # Lexical: Postgres full-text on the generated tsv column ("shortage" stems to match).
    pages = session.scalars(
        select(Chunk.page).where(Chunk.tsv.op("@@")(func.plainto_tsquery("english", "shortage")))
    ).all()
    assert pages == [10]
