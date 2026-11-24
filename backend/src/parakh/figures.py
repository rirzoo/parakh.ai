"""Reported figures from `xbrl_facts`, by company, fiscal year, statement and period."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from parakh.db import Company, Document, XbrlFact

Period = Literal["year", "quarter", "year_end"]
# Context ids are the same in every filing (see docs/ARCHITECTURE.md, Ingestion).
CONTEXTS: dict[Period, str] = {"year": "FourD", "quarter": "OneD", "year_end": "OneI"}

# The figures put in front of the model for every company and year a question names.
# ponytail: a fixed list. Phase 4's agent asks get_figure for exactly the concepts it needs.
HEADLINE: list[tuple[str, Period, str]] = [
    ("RevenueFromOperations", "year", "Revenue from operations"),
    ("OtherIncome", "year", "Other income"),
    ("Income", "year", "Total income"),
    ("Expenses", "year", "Total expenses"),
    ("CostOfMaterialsConsumed", "year", "Cost of materials consumed"),
    ("EmployeeBenefitExpense", "year", "Employee benefit expense"),
    ("FinanceCosts", "year", "Finance costs"),
    ("DepreciationDepletionAndAmortisationExpense", "year", "Depreciation and amortisation"),
    ("ProfitBeforeTax", "year", "Profit before tax"),
    ("TaxExpense", "year", "Tax expense"),
    ("ProfitLossForPeriod", "year", "Profit for the year"),
    ("ProfitOrLossAttributableToOwnersOfParent", "year", "Profit attributable to owners"),
    ("BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations", "year", "Basic EPS"),
    ("DilutedEarningsLossPerShareFromContinuingAndDiscontinuedOperations", "year", "Diluted EPS"),
    ("CashFlowsFromUsedInOperatingActivities", "year", "Net cash from operating activities"),
    ("CashFlowsFromUsedInInvestingActivities", "year", "Net cash from investing activities"),
    ("CashFlowsFromUsedInFinancingActivities", "year", "Net cash from financing activities"),
    (
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
        "year",
        "Purchase of property, plant and equipment",
    ),
    ("DividendsPaidClassifiedAsFinancingActivities", "year", "Dividends paid"),
    ("RevenueFromOperations", "quarter", "Revenue from operations"),
    ("Income", "quarter", "Total income"),
    ("ProfitBeforeTax", "quarter", "Profit before tax"),
    ("ProfitLossForPeriod", "quarter", "Profit for the period"),
    ("BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations", "quarter", "Basic EPS"),
    ("Assets", "year_end", "Total assets"),
    ("Liabilities", "year_end", "Total liabilities"),
    ("Equity", "year_end", "Total equity"),
    ("EquityShareCapital", "year_end", "Equity share capital"),
    ("CashAndCashEquivalents", "year_end", "Cash and cash equivalents"),
    ("BorrowingsNoncurrent", "year_end", "Non-current borrowings"),
    ("BorrowingsCurrent", "year_end", "Current borrowings"),
    ("Inventories", "year_end", "Inventories"),
    ("TradeReceivablesCurrent", "year_end", "Trade receivables"),
]
PERIOD_LABELS: dict[Period, str] = {
    "year": "full year (Apr-Mar)",
    "quarter": "Q4 (Jan-Mar)",
    "year_end": "as at 31 March",
}


@dataclass
class Figure:
    fact_id: int
    symbol: str
    fiscal_year: int
    statement: str
    concept: str
    period: Period
    value: Decimal  # as filed: rupees for money, rupees per share for EPS
    unit: str
    source_url: str
    label: str = ""


def _select():
    return (
        select(
            XbrlFact.id,
            Company.symbol,
            XbrlFact.fiscal_year,
            XbrlFact.statement,
            XbrlFact.concept,
            XbrlFact.context_ref,
            XbrlFact.value,
            XbrlFact.unit,
            Document.source_url,
        )
        .join(Company, XbrlFact.company_id == Company.id)
        .join(Document, XbrlFact.document_id == Document.id)
    )


def _figure(row, label: str = "") -> Figure:
    period = next(p for p, c in CONTEXTS.items() if c == row.context_ref)
    return Figure(*row[:5], period, *row[6:], label=label)


def get_figure(
    session: Session,
    symbol: str,
    fiscal_year: int,
    statement: str,
    concept: str,
    period: Period = "year",
) -> Figure | None:
    """One reported figure, or None if that filing doesn't report it."""
    row = session.execute(
        _select().where(
            Company.symbol == symbol,
            XbrlFact.fiscal_year == fiscal_year,
            XbrlFact.statement == statement,
            XbrlFact.concept == concept,
            XbrlFact.context_ref == CONTEXTS[period],
        )
    ).first()
    return _figure(row) if row else None


def headline_figures(
    session: Session, symbols: list[str], years: list[int] | None, statement: str
) -> list[Figure]:
    """Every HEADLINE figure the filings report for these companies and years (None: all
    years), in one query."""
    labels = {(c, CONTEXTS[p]): label for c, p, label in HEADLINE}
    stmt = _select().where(
        Company.symbol.in_(symbols),
        XbrlFact.statement == statement,
        XbrlFact.concept.in_({c for c, _, _ in HEADLINE}),
        XbrlFact.context_ref.in_(CONTEXTS.values()),
    )
    if years:
        stmt = stmt.where(XbrlFact.fiscal_year.in_(years))
    rows = session.execute(stmt.order_by(Company.symbol, XbrlFact.fiscal_year, XbrlFact.id))
    return [
        _figure(r, labels[r.concept, r.context_ref])
        for r in rows
        if (r.concept, r.context_ref) in labels
    ]
