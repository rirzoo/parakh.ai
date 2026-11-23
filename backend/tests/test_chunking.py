import pymupdf

from parakh.chunking import MAX_CHARS, chunk_pdf

PARA = "Revenue grew on strong demand from banking clients in North America. " * 6


def test_chunk_pdf(tmp_path):
    path = tmp_path / "report.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 60), "Board's Report", fontsize=20)
        for i in range(8):
            page.insert_textbox((72, 90 + i * 85, 520, 170 + i * 85), PARA, fontsize=9)
        page = doc.new_page()  # no heading: the section carries over
        page.insert_textbox((72, 72, 520, 400), PARA, fontsize=9)
        page = doc.new_page()
        page.insert_text((300, 800), "12", fontsize=20)  # big page number: not a heading
        page.insert_text((72, 90), "Risk Management", fontsize=20)
        page.insert_textbox((72, 110, 520, 400), PARA, fontsize=9)
        doc.save(path)

    chunks = chunk_pdf(path)

    assert {c["page"] for c in chunks} == {1, 2, 3}
    assert all(len(c["text"]) <= MAX_CHARS for c in chunks)
    assert len([c for c in chunks if c["page"] == 1]) > 1  # page 1 holds more than MAX_CHARS
    assert {c["section"] for c in chunks if c["page"] in (1, 2)} == {"Board's Report"}
    assert [c["section"] for c in chunks if c["page"] == 3] == ["Risk Management"]
