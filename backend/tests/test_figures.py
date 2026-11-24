from datetime import date
from decimal import Decimal

from parakh.db import Company, Document, XbrlFact
from parakh.figures import get_figure, headline_figures


def test_get_figure_and_headline(session):
    co = Company(symbol="TESTCO", name="Test Co", sector="Auto")
    session.add(co)
    session.flush()
    doc = Document(
        company_id=co.id,
        fiscal_year=2026,
        doc_type="xbrl_results",
        source_url="https://example.invalid/x.html",
        path="data/x.html",
        sha256="f" * 64,
    )
    session.add(doc)
    session.flush()
    facts = [  # (concept, context, value)
        ("RevenueFromOperations", "FourD", "2670210000000"),
        ("RevenueFromOperations", "OneD", "706980000000"),
        ("Assets", "OneI", "1000"),
        ("Goodwill", "FourD", "5"),  # not a headline figure
    ]
    session.add_all(
        XbrlFact(
            document_id=doc.id,
            company_id=co.id,
            fiscal_year=2026,
            statement="consolidated",
            concept=concept,
            context_ref=ctx,
            period_start=None,
            period_end=date(2026, 3, 31),
            value=Decimal(value),
            unit="INR",
        )
        for concept, ctx, value in facts
    )
    session.flush()

    year = get_figure(session, "TESTCO", 2026, "consolidated", "RevenueFromOperations")
    assert year.value == Decimal("2670210000000") and year.period == "year"
    q4 = get_figure(session, "TESTCO", 2026, "consolidated", "RevenueFromOperations", "quarter")
    assert q4.value == Decimal("706980000000")
    assert get_figure(session, "TESTCO", 2026, "standalone", "RevenueFromOperations") is None

    got = {
        (f.concept, f.period, f.label)
        for f in headline_figures(session, ["TESTCO"], [2026], "consolidated")
    }
    assert got == {
        ("RevenueFromOperations", "year", "Revenue from operations"),
        ("RevenueFromOperations", "quarter", "Revenue from operations"),
        ("Assets", "year_end", "Total assets"),
    }
