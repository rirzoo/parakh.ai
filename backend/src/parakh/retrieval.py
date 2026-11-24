"""Find the annual-report passages that best match a question.

`search_passages` ranks chunks by cosine distance between their embedding and the question's
(pgvector `<=>`), optionally limited to some companies and years. Unfiltered searches use the
HNSW index (approximate, fast); filtered ones compare every matching chunk exactly.
"""

from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from parakh.db import Chunk, Company, Document
from parakh.embed import QUERY_PREFIX, Embedder


@dataclass
class Passage:
    chunk_id: int
    symbol: str
    fiscal_year: int
    page: int
    section: str | None
    text: str
    source_url: str


def embed_question(embedder: Embedder, question: str) -> list[float]:
    """The model was trained to match prefixed questions against plain passages."""
    return embedder([QUERY_PREFIX + question])[0]


def search_passages(
    session: Session,
    query_vec: list[float],
    *,
    symbols: list[str] | None = None,
    years: list[int] | None = None,
    k: int = 10,
) -> list[Passage]:
    """The k chunks nearest to `query_vec`, best first, from the given companies and fiscal
    years only (None means all)."""
    rows = (
        select(
            Chunk.id,
            Company.symbol,
            Document.fiscal_year,
            Chunk.page,
            Chunk.section,
            Chunk.text,
            Document.source_url,
            Chunk.embedding,
        )
        .join(Document, Chunk.document_id == Document.id)
        .join(Company, Document.company_id == Company.id)
    )
    if symbols:
        rows = rows.where(Company.symbol.in_(symbols))
    if years:
        rows = rows.where(Document.fiscal_year.in_(years))
    if symbols or years:
        # The HNSW index looks at only ~40 nearest candidates and the filters run after, so a
        # filtered search could return fewer than k rows (or none). A MATERIALIZED CTE has no
        # index, so the filtered rows are compared exactly: ~0.1 s even for all 21k chunks.
        rows = rows.cte("candidates").prefix_with("MATERIALIZED")
    else:
        # The index returns at most `ef_search` (default 40) rows; widen it for larger k.
        session.execute(text(f"SET LOCAL hnsw.ef_search = {max(40, int(k))}"))
        rows = rows.subquery()
    stmt = (
        select(*[c for c in rows.c if c.name != "embedding"])
        .order_by(rows.c.embedding.cosine_distance(query_vec))
        .limit(k)
    )
    return [Passage(*row) for row in session.execute(stmt)]
