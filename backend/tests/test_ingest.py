import csv
import hashlib

import pytest
from sqlalchemy import select

from parakh.db import Company, XbrlFact
from parakh.inbox import FIELDS
from parakh.ingest import COMPANIES, ingest

XBRL = """<xbrli:context id="FourD"><xbrli:period><xbrli:startdate>2025-04-01</xbrli:startdate>
<xbrli:enddate>2026-03-31</xbrli:enddate></xbrli:period></xbrli:context>
<ix:nonfraction name="in-capmkt:RevenueFromOperations" contextref="FourD" unitref="INR"
 scale="7">2,67,021.00</ix:nonfraction>"""


def write_data(tmp_path, symbol="TESTCO"):
    path = tmp_path / "raw" / symbol / "FY26_xbrl_consolidated.html"
    path.parent.mkdir(parents=True)
    path.write_text(XBRL)
    row = {
        "symbol": symbol,
        "fiscal_year": 2026,
        "doc_type": "xbrl_results",
        "statement": "consolidated",
        "path": path.relative_to(tmp_path),
        "source_url": "https://example.invalid/x.html",
        "sha256": hashlib.sha256(XBRL.encode()).hexdigest(),
    }
    with (tmp_path / "manifest.csv").open("w") as out:
        w = csv.DictWriter(out, FIELDS)
        w.writeheader()
        w.writerow(row)
    return path


def test_ingest_loads_facts_once(session, tmp_path, monkeypatch):
    monkeypatch.setitem(COMPANIES, "TESTCO", ("Test Co", "IT"))
    write_data(tmp_path)

    assert len(list(ingest(session, tmp_path))) == 1
    co = session.scalar(select(Company).where(Company.symbol == "TESTCO"))
    fact = session.scalar(select(XbrlFact).where(XbrlFact.company_id == co.id))
    assert (fact.concept, fact.statement, fact.fiscal_year) == (
        "RevenueFromOperations",
        "consolidated",
        2026,
    )
    assert fact.value == 2670210000000

    assert list(ingest(session, tmp_path)) == []  # already loaded: nothing to do


def test_ingest_refuses_a_changed_file(session, tmp_path, monkeypatch):
    monkeypatch.setitem(COMPANIES, "TESTCO", ("Test Co", "IT"))
    write_data(tmp_path).write_text(XBRL + " ")
    with pytest.raises(ValueError):
        list(ingest(session, tmp_path))


def test_embed_missing_fills_one_batch_at_a_time(session):
    from sqlalchemy import func

    from parakh.db import EMBEDDING_DIM, Chunk
    from parakh.embed import BATCH
    from parakh.ingest import embed_missing

    def missing():
        return session.scalar(select(func.count()).where(Chunk.embedding.is_(None)))

    calls = []

    def fake_embed(texts):
        calls.append(texts)
        return [[1.0] + [0.0] * (EMBEDDING_DIM - 1) for _ in texts]

    before = missing()
    if before == 0:
        pytest.skip("no unembedded chunks in this database")
    batches = embed_missing(session, fake_embed)
    n = next(batches)  # one batch only: the database may hold thousands of chunks
    assert n == len(calls[0]) <= BATCH
    assert missing() == before - n
