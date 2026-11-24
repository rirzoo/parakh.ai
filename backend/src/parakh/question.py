"""Read which companies, fiscal years and statement a question is about.

Plain pattern matching, no model call: the result only narrows retrieval, and a miss widens it
(no company named means every company). Phase 4's agent replaces this with tool arguments.
"""

import re
from dataclasses import dataclass
from typing import Literal

from parakh.ingest import COMPANIES

# How people name each company. Word-bounded and case-insensitive.
ALIASES = {
    "TCS": [r"tcs", r"tata consultancy"],
    "INFY": [r"infosys", r"infy"],
    "WIPRO": [r"wipro"],
    "HCLTECH": [r"hcl\s*tech\w*", r"hcl"],
    "TECHM": [r"tech\s*mahindra", r"techm"],
    "MARUTI": [r"maruti"],
    "M&M": [r"m\s*&\s*m", r"mahindra\s+(?:&|and)\s+mahindra", r"(?<!tech )(?<!tech)mahindra"],
    "BAJAJ-AUTO": [r"bajaj"],
    "EICHERMOT": [r"eicher", r"royal enfield"],
    "HEROMOTOCO": [r"hero\s*moto\s*corp", r"hero"],
}
SECTORS = {
    "IT": re.compile(r"\bIT\b|\b(?:software|tech|technology) (?:companies|firms|services)\b"),
    "Auto": re.compile(
        r"(?i)\b(?:auto|automobile|automotive|carmakers?|automakers?|"
        r"two-wheelers?|vehicle makers?)\b"
    ),
}
# "FY 2025-26", "2025-26", "FY25-26": the year it ends.
YEAR_RANGE = re.compile(r"(?i)\b(?:fy\s*'?)?(?:20)?(\d{2})\s*[-–/]\s*(?:20)?(\d{2})\b")
# "FY26", "FY 2026", "fiscal 2026", "financial year 2026", "March 31, 2026", "March 2026".
YEAR_ONE = re.compile(
    r"(?i)\b(?:fy\s*'?|fiscal(?: year)?\s+|financial year\s+|march(?:\s+31,?)?\s+)(\d{4}|\d{2})\b"
)


@dataclass
class Scope:
    symbols: list[str]  # empty: not narrowed
    years: list[int]  # fiscal years by the year they end; empty: not narrowed
    statement: Literal["standalone", "consolidated"]


def parse(question: str) -> Scope:
    symbols = [
        s for s, pats in ALIASES.items() if any(re.search(rf"(?i)\b{p}\b", question) for p in pats)
    ]
    if not symbols:
        for sector, pattern in SECTORS.items():
            if pattern.search(question):
                symbols += [s for s, (_, sec) in COMPANIES.items() if sec == sector]

    years = set()
    rest = question
    for m in YEAR_RANGE.finditer(question):
        start, end = int(m[1]), int(m[2])
        if end == (start + 1) % 100:  # 2025-26, not a date range or a ratio
            years.add(2000 + end)
            rest = rest.replace(m[0], " ")
    for m in YEAR_ONE.finditer(rest):
        y = int(m[1])
        years.add(y if y > 999 else 2000 + y)

    statement = "standalone" if re.search(r"(?i)\bstandalone\b", question) else "consolidated"
    return Scope(symbols, sorted(years), statement)
