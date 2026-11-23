"""Sort hand-downloaded filings from data/inbox into data/raw/<SYMBOL>/ and record them in
data/manifest.csv (what each file is, where it came from, its sha256).

Files come from BSE by hand (exchange terms forbid scripted downloads):
- XBRL: the March-quarter "Integrated Filing (Finance)" page, saved from Chrome with
  "Webpage, Complete" so it keeps a `saved from url=` comment. Holds quarter + full-year figures.
- Annual report: the PDF BSE serves at xml-data/corpfiling/attachhis/<guid>.pdf.
"""

import csv
import hashlib
import re
import shutil
from datetime import date
from html import unescape
from pathlib import Path

import pymupdf

FIELDS = ["symbol", "fiscal_year", "doc_type", "statement", "path", "source_url", "sha256"]
BSE_ATTACHMENTS = "https://www.bseindia.com/xml-data/corpfiling/attachhis/"


def _nonnumeric(html: str, name: str) -> str | None:
    """Text of the first ix:nonNumeric fact called `name` (Chrome lowercases tag names)."""
    m = re.search(
        rf'<ix:nonnumeric[^>]*name="[^"]*:{name}"[^>]*>(.*?)</ix:nonnumeric>', html, re.S | re.I
    )
    return unescape(re.sub(r"<[^>]+>|\s+", " ", m.group(1))).strip() if m else None


def fiscal_year(d: date) -> int:
    """FY named by the year it ends in: FY25 = Apr 2024 to Mar 2025 -> 2025."""
    return d.year + (d.month > 3)


def identify_xbrl(html: str) -> dict | None:
    symbol = _nonnumeric(html, "Symbol")
    statement = _nonnumeric(html, "NatureOfReportStandaloneConsolidated")
    ends = re.findall(r"<xbrli:enddate>(\d{4}-\d{2}-\d{2})</xbrli:enddate>", html, re.I)
    url = re.search(r"saved from url=\(\d+\)(\S+?)\s*-->", html)
    if not (symbol and statement and ends):
        return None
    return {
        "symbol": symbol,
        "fiscal_year": fiscal_year(date.fromisoformat(max(ends))),
        "doc_type": "xbrl_results",
        "statement": statement.lower(),
        "source_url": url.group(1) if url else "",
    }


def identify_annual_report(path: Path, symbol: str | None = None) -> dict | None:
    """Read the symbol and year from the cover letter companies file with the report.
    Some letters (e.g. Infosys) don't print the symbol; `symbol` is used for those."""
    with pymupdf.open(path) as doc:
        text = " ".join(doc[i].get_text() for i in range(min(3, len(doc))))
    found = re.search(r"Symbol\s*[:\-–]?\s*([A-Z][A-Z0-9&-]+)", text)
    symbol = found.group(1) if found else symbol
    # "Annual Report 2024-25" / "Annual Report for financial year 2025-26". The letter's own
    # reference (e.g. TCS/SE/41/2025-26) is the filing year; the year must follow "Annual Report".
    year = re.search(r"Annual\s+Report\D{0,40}?20\d\d\s*[-–]\s*(\d\d)", text, re.I)
    if not (symbol and year):
        return None
    guid = re.fullmatch(r"[0-9a-f-]{36}\.pdf", path.name)
    return {
        "symbol": symbol,
        "fiscal_year": 2000 + int(year.group(1)),
        "doc_type": "annual_report",
        "statement": "",
        "source_url": BSE_ATTACHMENTS + path.name if guid else "",
    }


def sort_inbox(data_dir: Path, symbol: str | None = None) -> tuple[list[dict], list[Path]]:
    """Move every recognised inbox file into raw/ and append it to the manifest.
    `symbol` (the NSE symbol) names every file in this batch; files that name another
    company are skipped.
    Returns (rows added, files left in the inbox because they weren't recognised)."""
    inbox, manifest = data_dir / "inbox", data_dir / "manifest.csv"
    rows = list(csv.DictReader(manifest.open())) if manifest.exists() else []
    known = {r["sha256"] for r in rows}
    added, skipped = [], []
    for f in sorted(p for p in inbox.iterdir() if p.is_file()):
        if f.suffix == ".pdf":
            row = identify_annual_report(f, symbol)
        else:
            row = identify_xbrl(f.read_text(encoding="utf-8", errors="replace"))
        if row and symbol:
            # Files spell symbols their own way (BAJAJAUTO, M&M); `symbol` is the name we keep,
            # and a file naming a different company is left in the inbox.
            same = re.sub(r"[^A-Z0-9]", "", row["symbol"].upper()) == re.sub(
                r"[^A-Z0-9]", "", symbol.upper()
            )
            row = {**row, "symbol": symbol} if same else None
        if row is None:
            skipped.append(f)
            continue
        row["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        kind = "annual_report" if row["doc_type"] == "annual_report" else f"xbrl_{row['statement']}"
        dest = (
            data_dir / "raw" / row["symbol"] / f"FY{row['fiscal_year'] % 100:02d}_{kind}{f.suffix}"
        )
        row["path"] = str(dest.relative_to(data_dir))
        if row["sha256"] in known:  # same file downloaded twice
            f.unlink()
            continue
        if dest.exists():  # a different file for the same slot, e.g. a revised filing
            skipped.append(f)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(f, dest)
        shutil.rmtree(f.with_name(f.stem + "_files"), ignore_errors=True)  # Chrome's page assets
        known.add(row["sha256"])
        rows.append(row)
        added.append(row)
    rows.sort(key=lambda r: (r["symbol"], int(r["fiscal_year"]), r["doc_type"], r["statement"]))
    with manifest.open("w", newline="") as out:
        w = csv.DictWriter(out, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return added, skipped
