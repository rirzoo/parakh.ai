"""Cut an annual-report PDF into passages (chunks) for retrieval.

Each chunk stays on one page, because the page is what a citation opens, and carries the
section heading it sits under. Headings are found by font size: the first one to three lines of
a text block, set at least HEADING_RATIO times larger than the report's body text. That catches
section titles ("CERTIFICATION BY CEO AND CFO") but not bold sub-headings in body size.
ponytail: tables come out as plain lines, no grid; XBRL already holds the statement figures.
Add page.find_tables() if the evals miss answers that live in tables.
"""

from collections import Counter
from pathlib import Path

import pymupdf

MAX_CHARS = 2000  # about 500 tokens
MIN_CHARS = 400  # a smaller piece joins the next section instead of standing alone
HEADING_RATIO = 1.25
MAX_HEADING_CHARS = 150

# One block of text on a page: its lines as (text, font size).
type Block = list[tuple[str, float]]


def _read(path: Path) -> list[list[Block]]:
    pages = []
    with pymupdf.open(path) as doc:
        for page in doc:
            blocks = []
            for b in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
                lines = []
                for line in b["lines"]:
                    spans = [s for s in line["spans"] if s["text"].strip()]
                    if spans:
                        text = "".join(s["text"] for s in line["spans"]).strip()
                        lines.append((text.replace("\x00", ""), min(s["size"] for s in spans)))
                if lines:
                    blocks.append(lines)
            pages.append(blocks)
    return pages


def _split(text: str) -> list[str]:
    """Pieces of at most MAX_CHARS, cut at line breaks where possible (long tables)."""
    pieces, cur = [], ""
    for line in text.split("\n"):
        while len(line) > MAX_CHARS:  # one huge line: hard cut
            pieces.append(line[:MAX_CHARS])
            line = line[MAX_CHARS:]
        if cur and len(cur) + 1 + len(line) > MAX_CHARS:
            pieces.append(cur)
            cur = ""
        cur = f"{cur}\n{line}" if cur else line
    return pieces + [cur] if cur else pieces


def chunk_pdf(path: Path) -> list[dict]:
    """[{page (1-based), section, text}], in reading order."""
    pages = _read(path)
    sizes = Counter()
    for blocks in pages:
        for lines in blocks:
            for text, size in lines:
                sizes[round(size)] += len(text)
    heading_size = sizes.most_common(1)[0][0] * HEADING_RATIO if sizes else 0

    chunks, section = [], None  # section carries over from page to page
    for page_no, blocks in enumerate(pages, start=1):
        # Text blocks packed into chunks of up to MAX_CHARS. A new section starts a new chunk,
        # unless the current one is still under MIN_CHARS.
        cur, cur_section = [], None
        for lines in blocks:
            # A heading is a block's first one to three lines in a large font. A block that is
            # large all the way down (a cover letter, a pull quote) is text, not a heading.
            n = 0
            while n < len(lines) and lines[n][1] >= heading_size:
                n += 1
            heading = " ".join(t for t, _ in lines[:n])
            words = sum(c.isalpha() for c in heading) >= 3  # not a page number or "19.8%"
            if 0 < n <= 3 and len(heading) <= MAX_HEADING_CHARS and words:
                section = heading
                if cur and len("\n\n".join(cur)) < MIN_CHARS:
                    cur_section = section  # a scrap before the heading joins the new section
            for piece in _split("\n".join(t for t, _ in lines)):
                too_big = len("\n\n".join([*cur, piece])) > MAX_CHARS
                new_section = section != cur_section and len("\n\n".join(cur)) >= MIN_CHARS
                if cur and (too_big or new_section):
                    chunks.append(
                        {"page": page_no, "section": cur_section, "text": "\n\n".join(cur)}
                    )
                    cur = []
                if not cur:
                    cur_section = section
                cur.append(piece)
        if cur:
            chunks.append({"page": page_no, "section": cur_section, "text": "\n\n".join(cur)})
    return chunks
