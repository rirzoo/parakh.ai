"""The Phase 4 answerer: one ADK agent that picks its own searches and figures.

Phase 3 (`answer.py`) decides up front what the model sees. Here the model calls tools:
- `search_filings` finds annual-report passages;
- `get_figures` reads reported numbers from `xbrl_facts`.
Both hand every row they return a source id and record it in the session state, under
"sources". The ids the model cites are mapped back to those rows, as in `answer.py`.
"""

from contextlib import contextmanager
from dataclasses import asdict
from decimal import Decimal
from functools import cache
from typing import Literal

from google.adk.tools import ToolContext
from sqlalchemy.orm import Session

from parakh.answer import show_value
from parakh.config import get_settings
from parakh.db import get_engine
from parakh.embed import Embedder
from parakh.figures import CONTEXTS, HEADLINE, Figure, get_figure
from parakh.retrieval import Passage, embed_question, search_passages

LABELS = {concept: label for concept, _, label in HEADLINE}


@cache
def _embedder() -> Embedder:
    # One question at a time gains nothing from the iGPU (see cli.ask).
    return Embedder(get_settings().embedding_model_dir, "CPU")


@cache
def _engine():
    return get_engine()


@contextmanager
def _session():
    with Session(_engine()) as session:
        yield session


def _register(tool_context: ToolContext, row: dict) -> int:
    """The source id for this row, the same one if a tool returned it before."""
    # Reassign the dict rather than change it in place: ADK records a state change only when a
    # key is set, so an in-place edit would never reach the session.
    sources = dict(tool_context.state.get("sources", {}))
    for i, seen in sources.items():  # keys are strings: state is stored as JSON
        if seen == row:
            return int(i)
    i = len(sources) + 1
    sources[str(i)] = row
    tool_context.state["sources"] = sources
    return i


def search_filings(
    query: str,
    tool_context: ToolContext,
    symbols: list[str] | None = None,
    fiscal_years: list[int] | None = None,
) -> dict:
    """Search the annual reports for passages about a topic.

    Args:
        query: What to look for, in plain words, e.g. "employee attrition".
        symbols: NSE symbols to search, e.g. ["TCS"]. Leave out to search every company.
        fiscal_years: Fiscal years by the year they end, e.g. [2026]. Leave out for all years.

    Returns:
        The 10 best passages, each with a source_id to cite.
    """
    with _session() as session:
        found = search_passages(
            session,
            embed_question(_embedder(), query),
            query,
            symbols=symbols or None,
            years=fiscal_years or None,
            k=10,
        )
    return {
        "passages": [
            {
                "source_id": _register(tool_context, {"kind": "passage", **asdict(p)}),
                "company": p.symbol,
                "fiscal_year": p.fiscal_year,
                "page": p.page,
                "section": p.section,
                "text": p.text,
            }
            for p in found
        ]
    }


def get_figures(
    symbols: list[str],
    fiscal_years: list[int],
    concepts: list[str],
    tool_context: ToolContext,
    statement: Literal["consolidated", "standalone"] = "consolidated",
    period: Literal["year", "quarter", "year_end"] = "year",
) -> dict:
    """Read reported figures from the companies' XBRL results filings.

    Every combination of symbol, fiscal year and concept is looked up in one call.

    Args:
        symbols: NSE symbols, e.g. ["TCS", "INFY"].
        fiscal_years: Fiscal years by the year they end, e.g. [2025, 2026].
        concepts: XBRL concept names, e.g. ["RevenueFromOperations", "ProfitLossForPeriod"].
        statement: "consolidated" (the group) or "standalone" (the company alone).
        period: "year" (April-March), "quarter" (Q4, January-March) or "year_end" (balance
            sheet items as at 31 March).

    Returns:
        The figures found, each with a source_id to cite, and the ones not reported.
    """
    if period not in CONTEXTS:
        return {"error": f"period must be one of {list(CONTEXTS)}"}
    figures, missing = [], []
    with _session() as session:
        for symbol in symbols:
            for year in fiscal_years:
                for concept in concepts:
                    f = get_figure(session, symbol, year, statement, concept, period)
                    if f is None:
                        missing.append(f"{symbol} FY{year} {statement} {concept} ({period})")
                        continue
                    f.label = LABELS.get(concept, concept)
                    row = {"kind": "figure", **asdict(f), "value": str(f.value)}
                    figures.append(
                        {
                            "source_id": _register(tool_context, row),
                            "company": symbol,
                            "fiscal_year": year,
                            "statement": statement,
                            "item": f.label,
                            "period": period,
                            "value": show_value(f),
                        }
                    )
    return {"figures": figures, "not_reported": missing}


def source_rows(state: dict) -> dict[int, Passage | Figure]:
    """The rows behind the source ids in a session's state."""
    out = {}
    for i, row in state.get("sources", {}).items():
        fields = {k: v for k, v in row.items() if k != "kind"}
        if row["kind"] == "passage":
            out[int(i)] = Passage(**fields)
        else:
            out[int(i)] = Figure(**fields | {"value": Decimal(fields["value"])})
    return out
