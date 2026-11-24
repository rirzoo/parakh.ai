from datetime import date
from decimal import Decimal

import pytest

from parakh.xbrl import parse_facts

CONTEXTS = """
<xbrli:context id="FourD" xmlns:xbrli="http://www.xbrl.org/2003/instance"><xbrli:entity/>
  <xbrli:period><xbrli:startdate>2025-04-01</xbrli:startdate>
  <xbrli:enddate>2026-03-31</xbrli:enddate></xbrli:period></xbrli:context>
<xbrli:context id="PY_I"><xbrli:period><xbrli:instant>2025-03-31</xbrli:instant></xbrli:period>
  </xbrli:context>
<xbrli:context id="D_Seg1"><xbrli:period><xbrli:startdate>2025-04-01</xbrli:startdate>
  <xbrli:enddate>2026-03-31</xbrli:enddate></xbrli:period><xbrli:scenario>
  <xbrldi:typedmember dimension="in-capmkt:SegmentAxis">Seg1</xbrldi:typedmember>
  </xbrli:scenario></xbrli:context>
"""


def fact(name, ctx, shown, scale="7", extra=""):
    return (
        f'<ix:nonfraction name="in-capmkt:{name}" contextref="{ctx}" unitref="INR" '
        f'scale="{scale}" decimals="-7" {extra}>{shown}</ix:nonfraction>'
    )


def test_parse_facts():
    html = CONTEXTS + "".join(
        [
            fact("RevenueFromOperations", "FourD", "2,67,021.00", extra='format="x"'),
            fact("ExceptionalItemsBeforeTax", "FourD", "4,526.00", extra='sign="-"'),
            fact("Cash", "PY_I", "1,234.5", scale="6"),
            fact("ProfitBeforeTax", "FourD", "65,487.00"),
            fact("ProfitBeforeTax", "FourD", "65,487.00"),  # filings repeat some facts
            fact("RevenueFromOperations", "D_Seg1", "100.00"),  # dimensional: skipped
        ]
    )
    facts = {f["concept"]: f for f in parse_facts(html)}

    assert len(facts) == 4
    rev = facts["RevenueFromOperations"]
    assert rev["value"] == Decimal("2670210000000")  # 2,67,021 crore in rupees
    assert (rev["period_start"], rev["period_end"], rev["fiscal_year"]) == (
        date(2025, 4, 1),
        date(2026, 3, 31),
        2026,
    )
    assert rev["unit"] == "INR"
    assert facts["ExceptionalItemsBeforeTax"]["value"] == Decimal("-45260000000")
    cash = facts["Cash"]
    assert (cash["value"], cash["period_start"], cash["fiscal_year"]) == (
        Decimal("1234500000"),
        None,
        2025,
    )


def test_conflicting_repeat_raises():
    html = CONTEXTS + fact("ProfitBeforeTax", "FourD", "1") + fact("ProfitBeforeTax", "FourD", "2")
    with pytest.raises(ValueError):
        parse_facts(html)
