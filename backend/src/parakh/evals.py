"""Score answers against the eval set in backend/evals/ (`parakh eval`).

Every check is code, with no model judging a model:
- **figure:** a reported number. Passes if a figure the answer used, or a number in its text
  read as Rs crore / lakh crore / Rs per share, is within 0.5% of the XBRL value.
- **derived:** arithmetic on figures (growth, a difference, a margin). Passes if a number in the
  text is within 0.5 percentage points (for %) or 0.5% (for crore) of the gold value.
- **passage:** a fact only the annual report states. Passes if the answer cites a gold page
  and doesn't list the question under not_found.
  Retrieval is scored apart: hit@10 = a gold page is among the 10 passages retrieved.
- **refuse:** the filings can't answer it. Passes if the answer lists it under not_found.
Across all answers:
- **citation support:** each cited passage's quote appears in that passage (spacing, case and
  quote marks ignored); each cited figure's value appears in the text; an id the model was
  never given, and an agent claim that names no source, count as unsupported.
- **false refusals:** answerable questions answered with no source cited.
"""

import json
import re
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from parakh.answer import Answer
from parakh.db import Chunk, Company, Document

EVAL_DIR = Path(__file__).resolve().parents[2] / "evals"
TOLERANCE = Decimal("0.005")  # 0.5%, relative
POINTS = Decimal("0.5")  # percentage points, for answers that are percentages


def seconds_to_quota_reset(now: datetime | None = None) -> float:
    """Until 00:05 Pacific time, a few minutes after Gemini's free-tier daily limits reset."""
    now = now or datetime.now(ZoneInfo("America/Los_Angeles"))
    reset = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return (reset - now).total_seconds()


def load(name: str = "v0", subset: str = "all") -> list[dict]:
    rows = [json.loads(line) for line in (EVAL_DIR / f"{name}.jsonl").open()]
    return rows if subset == "all" else [r for r in rows if subset in r["subsets"]]


def numbers(text: str) -> list[Decimal]:
    """Every number in the text, with Indian or Western commas removed."""
    return [Decimal(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def rupee_amounts(text: str) -> list[Decimal]:
    """Numbers in the text as rupees, reading 'lakh crore' and 'crore'."""
    out = []
    for n, scale in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(lakh crore|crore)?", text, re.I):
        value = Decimal(n.replace(",", ""))
        out.append(value * {"lakh crore": 10**12, "crore": 10**7}.get(scale.lower(), 1))
    return out


def close(x: Decimal, gold: Decimal, tolerance: Decimal = TOLERANCE) -> bool:
    # Magnitudes: text states a loss or an outflow in words ("a loss of Rs 335 crore"), and
    # `numbers` never reads a minus sign, so a negative figure could otherwise never match.
    return abs(abs(x) - abs(gold)) <= tolerance * abs(gold)


def norm(s: str) -> str:
    s = s.lower().translate(str.maketrans("‘’“”–—", "''\"\"--"))
    return re.sub(r"\s+", " ", s).strip()


def citation_checks(a: Answer) -> list[bool]:
    """One True/False per cited source, plus a False per invented id and per uncited claim."""
    checks = []
    for s in a.sources:
        if s.passage:
            checks.append(bool(s.quote) and norm(s.quote) in norm(s.passage.text))
        else:
            f = s.figure
            said = rupee_amounts(a.text) if f.unit == "INR" else numbers(a.text)
            checks.append(any(close(x, f.value) for x in said))
    return checks + [False] * (len(a.bad_ids) + a.uncited)


def gold_pages(session: Session, chunk_ids: list[int], gold: dict) -> bool:
    if not chunk_ids:
        return False
    rows = session.execute(
        select(Company.symbol, Document.fiscal_year, Chunk.page)
        .join(Document, Chunk.document_id == Document.id)
        .join(Company, Document.company_id == Company.id)
        .where(Chunk.id.in_(chunk_ids))
    )
    return any(
        r.symbol == gold["symbol"]
        and r.fiscal_year == gold["fiscal_year"]
        and r.page in gold["pages"]
        for r in rows
    )


def correct(session: Session, case: dict, a: Answer) -> bool:
    gold = case["gold"]
    match case["kind"]:
        case "figure":
            value = Decimal(gold["value"])
            said = rupee_amounts(a.text) if gold["unit"] == "INR" else numbers(a.text)
            return any(close(x, value) for x in [f.value for f in a.figures] + said)
        case "derived":
            value = Decimal(gold["value"])
            if gold["unit"] == "%":
                return any(abs(x - value) <= POINTS for x in numbers(a.text))
            return any(close(x, value) for x in numbers(a.text))
        case "passage":
            # Citing the right page isn't enough if the answer also says it couldn't answer.
            cited = [s.passage.chunk_id for s in a.sources if s.passage]
            return not a.not_found and gold_pages(session, cited, gold)
        case "refuse":
            return bool(a.not_found)
    raise ValueError(case["kind"])


@dataclass
class Result:
    case: dict
    hit: bool | None = None  # retrieval hit@10, passage questions only
    answer: Answer | None = None
    correct: bool | None = None
    citations: list[bool] = field(default_factory=list)
    error: bool = False  # Gemini kept failing; scored as a wrong answer


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}% ({part}/{whole})" if whole else "-"


def summary(results: list[Result]) -> dict[str, str]:
    """The scores, as the strings that go into docs/EVALS.md."""
    hits = [r.hit for r in results if r.hit is not None]
    errors = sum(r.error for r in results)
    out = {
        "n": f"{len(results)}" + (f" ({errors} errors)" if errors else ""),
        "retrieval hit@10": pct(sum(hits), len(hits)),
    }
    scored = [r for r in results if r.correct is not None]  # errors count as wrong
    answered = [r for r in scored if r.answer]
    if not answered:
        return out

    def score(kinds):
        rs = [r for r in scored if r.case["kind"] in kinds]
        return pct(sum(r.correct for r in rs), len(rs))

    checks = [c for r in answered for c in r.citations]
    answerable = [r for r in answered if r.case["kind"] != "refuse"]
    seconds = sorted(r.answer.seconds for r in answered)
    tokens = [r.answer.prompt_tokens + r.answer.output_tokens for r in answered]
    out |= {
        "numeric": score({"figure", "derived"}),
        "passage": score({"passage"}),
        "citation support": pct(sum(checks), len(checks)),
        "refusal": score({"refuse"}),
        "false refusal": pct(sum(not r.answer.sources for r in answerable), len(answerable)),
        "p50 s": f"{statistics.median(seconds):.1f}",
        "p95 s": f"{seconds[min(len(seconds) - 1, int(0.95 * len(seconds)))]:.1f}",
        "tokens/q": f"{statistics.mean(tokens):.0f}",
        "model": answered[0].answer.model_version,
    }
    return out
