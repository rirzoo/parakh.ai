from parakh.db import EMBEDDING_DIM, Chunk, Company, Document
from parakh.retrieval import search_passages


def one_hot(i: int) -> list[float]:
    v = [0.0] * EMBEDDING_DIM
    v[i] = 1.0
    return v


def seed(session) -> None:
    """TESTCO with an FY25 and an FY26 report; page p's chunk points along axis p."""
    co = Company(symbol="TESTCO", name="Test Co", sector="Auto")
    session.add(co)
    session.flush()
    for fy, pages in [(2025, [1, 2]), (2026, [3])]:
        doc = Document(
            company_id=co.id,
            fiscal_year=fy,
            doc_type="annual_report",
            source_url=f"https://example.invalid/{fy}.pdf",
            path=f"data/test{fy}.pdf",
            sha256=str(fy) * 16,
        )
        session.add(doc)
        session.flush()
        session.add_all(
            Chunk(document_id=doc.id, page=p, text=f"page {p}", embedding=one_hot(p)) for p in pages
        )
    session.flush()


def test_search_passages_ranks_and_filters(session):
    seed(session)
    # Real filings may share the table, so every search is limited to TESTCO.
    query = [0.0] * EMBEDDING_DIM
    query[2], query[1] = 0.9, 0.1  # nearest page 2, then page 1

    hits = search_passages(session, query, symbols=["TESTCO"], k=2)
    assert [h.page for h in hits] == [2, 1]
    assert hits[0].symbol == "TESTCO" and hits[0].fiscal_year == 2025

    hits = search_passages(session, query, symbols=["TESTCO"], years=[2026])
    assert [h.page for h in hits] == [3]
