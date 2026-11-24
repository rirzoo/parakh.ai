from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace

import parakh.agent as agent
from parakh.figures import Figure
from parakh.retrieval import Passage

PASSAGE = Passage(7, "TCS", 2026, 56, "Talent", "Attrition was 13.7% for FY 2026.", "https://x/ar")


def figure(symbol, year, statement, concept, period):
    if concept != "RevenueFromOperations":
        return None
    value = Decimal("2670210000000")
    return Figure(42, symbol, year, statement, concept, period, value, "INR", "https://x/xbrl")


def test_tools_register_sources_in_state(monkeypatch):
    monkeypatch.setattr(agent, "_session", lambda: nullcontext(None))
    monkeypatch.setattr(agent, "_embedder", lambda: lambda texts: [[0.0]])
    monkeypatch.setattr(agent, "search_passages", lambda *a, **kw: [PASSAGE])
    monkeypatch.setattr(agent, "get_figure", lambda session, *args: figure(*args))
    ctx = SimpleNamespace(state={})

    found = agent.search_filings("attrition", ctx, symbols=["TCS"])
    figs = agent.get_figures(["TCS"], [2026], ["RevenueFromOperations", "Goodwill"], ctx)
    again = agent.search_filings("attrition rate", ctx)

    assert found["passages"][0]["source_id"] == 1
    assert figs["figures"][0] == {
        "source_id": 2,
        "company": "TCS",
        "fiscal_year": 2026,
        "statement": "consolidated",
        "item": "Revenue from operations",
        "period": "year",
        "value": "Rs 2,67,021.00 crore",
    }
    assert figs["not_reported"] == ["TCS FY2026 consolidated Goodwill (year)"]
    assert again["passages"][0]["source_id"] == 1  # the same row keeps its id

    rows = agent.source_rows(ctx.state)  # state survives as JSON-safe values
    assert rows[1] == PASSAGE
    assert rows[2].value == Decimal("2670210000000")
    assert rows[2].label == "Revenue from operations"


def test_get_figures_rejects_an_unknown_period():
    assert "error" in agent.get_figures(["TCS"], [2026], ["Assets"], None, period="month")
