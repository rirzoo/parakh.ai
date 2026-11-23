"""Parse the numeric facts out of an inline-XBRL (iXBRL) results filing saved from BSE.

A fact is an `ix:nonFraction` tag: the shown number plus attributes saying what it is
(`name`), which period it covers (`contextref`), its unit (`unitref`), how far the shown
number is scaled (`scale="7"`: shown in crore) and whether it is negative (`sign="-"`).
Chrome's "Webpage, Complete" save lowercases tag and attribute names, so matching ignores case.
"""

import re
from datetime import date
from decimal import Decimal

from parakh.inbox import fiscal_year

_CONTEXT = re.compile(r'<xbrli:context id="([^"]+)"[^>]*>(.*?)</xbrli:context>', re.S | re.I)
_FACT = re.compile(r"<ix:nonfraction([^>]*)>(.*?)</ix:nonfraction>", re.S | re.I)


def _attr(tag: str, name: str) -> str | None:
    m = re.search(rf'\b{name}="([^"]*)"', tag, re.I)
    return m.group(1) if m else None


def _date(body: str, tag: str) -> date | None:
    m = re.search(rf"<xbrli:{tag}>\s*(\d{{4}}-\d{{2}}-\d{{2}})\s*</xbrli:{tag}>", body, re.I)
    return date.fromisoformat(m.group(1)) if m else None


def parse_contexts(html: str) -> dict[str, tuple[date | None, date]]:
    """Context id -> (period start, period end); start is None for an instant (balance sheet).
    ponytail: contexts with dimensions (segments, related parties, auditors) are dropped; their
    facts only mean something next to the nonNumeric labels in the same context. Add them, with a
    dimensions column, when the evals ask for segment figures."""
    out = {}
    for cid, body in _CONTEXT.findall(html):
        if re.search(r"<xbrli:(scenario|segment)", body, re.I):
            continue
        if instant := _date(body, "instant"):
            out[cid] = (None, instant)
        else:
            out[cid] = (_date(body, "startdate"), _date(body, "enddate"))
    return out


def parse_facts(html: str) -> list[dict]:
    """Every numeric fact in a non-dimensional context, value in base units (rupees for money,
    exactly as filed: shown number x 10^scale)."""
    contexts = parse_contexts(html)
    facts: dict[tuple[str, str], dict] = {}
    for tag, shown in _FACT.findall(html):
        ctx = _attr(tag, "contextref")
        if ctx not in contexts:
            continue
        concept = _attr(tag, "name").split(":")[-1]
        number = Decimal(re.sub(r"<[^>]+>|[,\s]", "", shown))  # Indian grouping: 2,67,021.00
        value = number.scaleb(int(_attr(tag, "scale") or 0))
        if _attr(tag, "sign") == "-":
            value = -value
        start, end = contexts[ctx]
        fact = {
            "concept": concept,
            "context_ref": ctx,
            "period_start": start,
            "period_end": end,
            "fiscal_year": fiscal_year(end),
            "value": value,
            "unit": _attr(tag, "unitref"),
        }
        seen = facts.setdefault((concept, ctx), fact)
        if seen["value"] != value:  # filings repeat some facts (e.g. ProfitBeforeTax); must agree
            raise ValueError(f"{concept} in {ctx} filed as both {seen['value']} and {value}")
    return list(facts.values())
