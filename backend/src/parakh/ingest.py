"""Load the filings listed in data/manifest.csv into Postgres.

Each file becomes one `documents` row, and its contents go in with it in the same transaction:
XBRL facts into `xbrl_facts`, annual-report passages into `chunks` (embedded later).
A file whose sha256 is already in `documents` is skipped, so re-running only loads what is new.
"""

import csv
import hashlib
from collections.abc import Callable, Iterator
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from parakh.chunking import chunk_pdf
from parakh.db import Chunk, Company, Document, XbrlFact
from parakh.embed import BATCH
from parakh.xbrl import parse_facts

# NSE symbol -> (name, sector). Filings spell names inconsistently (e.g. "HERO MOTOCORP LIMITED").
COMPANIES = {
    "TCS": ("Tata Consultancy Services", "IT"),
    "INFY": ("Infosys", "IT"),
    "WIPRO": ("Wipro", "IT"),
    "HCLTECH": ("HCL Technologies", "IT"),
    "TECHM": ("Tech Mahindra", "IT"),
    "MARUTI": ("Maruti Suzuki India", "Auto"),
    "M&M": ("Mahindra & Mahindra", "Auto"),
    "BAJAJ-AUTO": ("Bajaj Auto", "Auto"),
    "EICHERMOT": ("Eicher Motors", "Auto"),
    "HEROMOTOCO": ("Hero MotoCorp", "Auto"),
}


def _company(session: Session, symbol: str) -> Company:
    company = session.scalar(select(Company).where(Company.symbol == symbol))
    if company is None:
        if symbol not in COMPANIES:
            raise KeyError(f"{symbol} is not in parakh.ingest.COMPANIES; add its name and sector")
        name, sector = COMPANIES[symbol]
        company = Company(symbol=symbol, name=name, sector=sector)
        session.add(company)
        session.flush()  # assigns company.id
    return company


def ingest(session: Session, data_dir: Path) -> Iterator[str]:
    """Load every manifest file not yet in the database, committing one file at a time.
    Yields a line per file loaded."""
    loaded = set(session.scalars(select(Document.sha256)))
    for row in csv.DictReader((data_dir / "manifest.csv").open()):
        if row["sha256"] in loaded:
            continue
        data = (data_dir / row["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"{row['path']} changed since it was added to the manifest")
        company = _company(session, row["symbol"])
        doc = Document(
            company_id=company.id,
            fiscal_year=int(row["fiscal_year"]),
            doc_type=row["doc_type"],
            source_url=row["source_url"],
            path=row["path"],
            sha256=row["sha256"],
        )
        session.add(doc)
        session.flush()  # assigns doc.id
        if row["doc_type"] == "annual_report":
            chunks = chunk_pdf(data_dir / row["path"])
            session.add_all(Chunk(document_id=doc.id, **c) for c in chunks)
            what = f"{len(chunks)} chunks"
        else:
            facts = parse_facts(data.decode("utf-8", errors="replace"))
            session.add_all(
                XbrlFact(document_id=doc.id, company_id=company.id, statement=row["statement"], **f)
                for f in facts
            )
            what = f"{len(facts)} facts"
        session.commit()
        yield f"loaded  {row['path']}  {what}"


def embed_missing(
    session: Session, embed: Callable[[list[str]], list[list[float]]]
) -> Iterator[int]:
    """Embed chunks that have no embedding yet, BATCH at a time, committing each batch.
    Yields the batch size. If it stops, a re-run carries on from there."""
    while rows := session.execute(
        select(Chunk.id, Chunk.text)
        .where(Chunk.embedding.is_(None))
        .order_by(Chunk.id)  # one report after another, so partial runs cover whole reports
        .limit(BATCH)
    ).all():
        vectors = embed([r.text for r in rows])
        session.execute(
            update(Chunk),
            [{"id": r.id, "embedding": v} for r, v in zip(rows, vectors, strict=True)],
        )
        session.commit()
        yield len(rows)
