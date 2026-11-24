"""Find the annual-report passages that best match a question.

Two rankings, optionally limited to some companies and years:
- **vector:** cosine distance between chunk and question embeddings (pgvector `<=>`). Unfiltered
  searches use the HNSW index (approximate, fast); filtered ones compare every matching chunk
  exactly. Good at meaning ("supply problems" finds "chip shortage").
- **text:** Postgres full-text search on `chunks.tsv`. Good at exact words the embedding blurs:
  names, rare terms, numbers.
`search_passages(mode="hybrid")` merges the two with Reciprocal Rank Fusion.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Select, String, func, select, text
from sqlalchemy.orm import Session

from parakh.db import Chunk, Company, Document
from parakh.embed import QUERY_PREFIX, Embedder

RRF_K = 60  # damping constant from the RRF paper; larger flattens the gap between ranks
CANDIDATES = 50  # rows each ranking contributes to the fusion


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


def _rows(symbols: list[str] | None, years: list[int] | None) -> Select:
    """Chunks with what a Passage needs, plus embedding and tsv, limited by the filters."""
    stmt = (
        select(
            Chunk.id,
            Company.symbol,
            Document.fiscal_year,
            Chunk.page,
            Chunk.section,
            Chunk.text,
            Document.source_url,
            Chunk.embedding,
            Chunk.tsv,
        )
        .join(Document, Chunk.document_id == Document.id)
        .join(Company, Document.company_id == Company.id)
    )
    if symbols:
        stmt = stmt.where(Company.symbol.in_(symbols))
    if years:
        stmt = stmt.where(Document.fiscal_year.in_(years))
    return stmt


def _passages(session: Session, stmt: Select) -> list[Passage]:
    return [Passage(*row[:7]) for row in session.execute(stmt)]


def vector_search(
    session: Session,
    query_vec: list[float],
    symbols: list[str] | None = None,
    years: list[int] | None = None,
    k: int = 10,
) -> list[Passage]:
    rows = _rows(symbols, years)
    if symbols or years:
        # The HNSW index looks at only ~40 nearest candidates and the filters run after, so a
        # filtered search could return fewer than k rows (or none). A MATERIALIZED CTE has no
        # index, so the filtered rows are compared exactly: ~0.1 s even for all 21k chunks.
        rows = rows.cte("candidates").prefix_with("MATERIALIZED")
    else:
        # The index returns at most `ef_search` (default 40) rows; widen it for larger k.
        session.execute(text(f"SET LOCAL hnsw.ef_search = {max(40, int(k))}"))
        rows = rows.subquery()
    return _passages(
        session, select(rows).order_by(rows.c.embedding.cosine_distance(query_vec)).limit(k)
    )


def text_search(
    session: Session,
    question: str,
    symbols: list[str] | None = None,
    years: list[int] | None = None,
    k: int = 10,
) -> list[Passage]:
    # plainto_tsquery stems the words and drops stopwords, but ANDs them: a long question
    # would match almost nothing. Swapping & for | matches any word; ts_rank_cd then ranks
    # chunks with more of the words, closer together, higher.
    # ponytail: ts_rank_cd has no IDF, so a common word ("export") can outrank a rare one
    # ("Nexperia"). Move to BM25 (e.g. the pg_search extension) if the evals show lexical misses.
    query = func.to_tsquery(
        "english", func.replace(func.plainto_tsquery("english", question).cast(String), "&", "|")
    )
    rows = _rows(symbols, years).where(Chunk.tsv.op("@@")(query))
    return _passages(session, rows.order_by(func.ts_rank_cd(Chunk.tsv, query).desc()).limit(k))


def rrf(rankings: list[list[int]], k: int = RRF_K) -> list[int]:
    """Reciprocal Rank Fusion: each list gives an id 1/(k + rank); ids are sorted by the sum.
    Only ranks are used, so a cosine distance and a ts_rank score never need to be compared."""
    score: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, id_ in enumerate(ranking, start=1):
            score[id_] += 1 / (k + rank)
    return sorted(score, key=lambda id_: -score[id_])


def search_passages(
    session: Session,
    query_vec: list[float],
    question: str,
    *,
    symbols: list[str] | None = None,
    years: list[int] | None = None,
    k: int = 10,
    mode: Literal["vector", "hybrid"] = "hybrid",
) -> list[Passage]:
    """The k best chunks for the question, best first, from the given companies and fiscal
    years only (None means all)."""
    if mode == "vector":
        return vector_search(session, query_vec, symbols, years, k)
    by_id = {}
    rankings = []
    for found in (
        vector_search(session, query_vec, symbols, years, CANDIDATES),
        text_search(session, question, symbols, years, CANDIDATES),
    ):
        by_id.update((p.chunk_id, p) for p in found)
        rankings.append([p.chunk_id for p in found])
    return [by_id[i] for i in rrf(rankings)[:k]]
