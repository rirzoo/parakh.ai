from parakh.db import EMBEDDING_DIM, Chunk, Company, Document
from parakh.retrieval import rrf, search_passages, text_search


def one_hot(i: int) -> list[float]:
    v = [0.0] * EMBEDDING_DIM
    v[i] = 1.0
    return v


TEXTS = {1: "Dividend policy of the board.", 2: "Attrition fell.", 3: "Chip shortage hit output."}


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
            Chunk(document_id=doc.id, page=p, text=TEXTS[p], embedding=one_hot(p)) for p in pages
        )
    session.flush()


def test_search_passages_ranks_and_filters(session):
    seed(session)
    # Real filings may share the table, so every search is limited to TESTCO.
    query = [0.0] * EMBEDDING_DIM
    query[2], query[1] = 0.9, 0.1  # nearest page 2, then page 1

    hits = search_passages(session, query, "", symbols=["TESTCO"], k=2, mode="vector")
    assert [h.page for h in hits] == [2, 1]
    assert hits[0].symbol == "TESTCO" and hits[0].fiscal_year == 2025

    hits = search_passages(session, query, "", symbols=["TESTCO"], years=[2026], mode="vector")
    assert [h.page for h in hits] == [3]


def test_text_search_matches_any_stemmed_word(session):
    seed(session)
    hits = text_search(session, "What was the dividend paid?", symbols=["TESTCO"])
    assert [h.page for h in hits] == [1]  # "dividend" matches although "paid" does not


def test_rrf_rewards_agreement():
    # 7 is second in both lists, so it beats 1 and 9, which each top only one list.
    assert rrf([[1, 7], [9, 7]]) == [7, 1, 9]
    assert rrf([[1], [2]]) == [1, 2]  # ties keep first-seen order


def test_hybrid_finds_a_word_the_vector_misses(session):
    seed(session)
    query = [0.0] * EMBEDDING_DIM
    query[2] = 1.0  # the vector points at page 2 only
    hits = search_passages(session, query, "chip shortage", symbols=["TESTCO"], k=2)
    assert {h.page for h in hits} == {2, 3}
