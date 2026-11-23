import csv

import pymupdf

from parakh.inbox import sort_inbox

XBRL = """<!-- saved from url=(0040)https://www.bseindia.com/XBRLFILES/x.html -->
<html><body>
<ix:nonnumeric name="in-capmkt:Symbol" contextref="c1">TCS</ix:nonnumeric>
<ix:nonnumeric name="in-capmkt:NatureOfReportStandaloneConsolidated" contextref="c1">
  <span>Consolidated</span></ix:nonnumeric>
<xbrli:context id="q"><xbrli:period><xbrli:startdate>2026-01-01</xbrli:startdate>
  <xbrli:enddate>2026-03-31</xbrli:enddate></xbrli:period></xbrli:context>
</body></html>"""

COVER = "TCS/SE/25/2026-27\nSymbol - TCS\nIntegrated Annual Report for financial year 2025-26"


def test_sort_inbox_files_and_manifest(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "Company Results.html").write_text(XBRL)
    (inbox / "Company Results_files").mkdir()
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), COVER)
        doc.save(inbox / "ad42e748-d73c-4c79-8c52-bcf1b1399bc1.pdf")
    (inbox / "notes.txt").write_text("not a filing")

    added, skipped = sort_inbox(tmp_path)

    assert sorted(r["path"] for r in added) == [
        "raw/TCS/FY26_annual_report.pdf",
        "raw/TCS/FY26_xbrl_consolidated.html",
    ]
    assert [f.name for f in skipped] == ["notes.txt"]
    assert not (inbox / "Company Results_files").exists()
    rows = list(csv.DictReader((tmp_path / "manifest.csv").open()))
    assert {r["source_url"] for r in rows} == {
        "https://www.bseindia.com/XBRLFILES/x.html",
        "https://www.bseindia.com/xml-data/corpfiling/attachhis/ad42e748-d73c-4c79-8c52-bcf1b1399bc1.pdf",
    }
    assert all(r["fiscal_year"] == "2026" for r in rows)

    # Downloading the same file again adds nothing.
    (inbox / "again.html").write_text(XBRL)
    assert sort_inbox(tmp_path) == ([], [inbox / "notes.txt"])


def test_symbol_option_names_reports_without_one(tmp_path):
    (tmp_path / "inbox").mkdir()
    with pymupdf.open() as doc:
        doc.new_page().insert_text(
            (72, 72), "Integrated Annual Report for the Financial Year 2024-25"
        )
        doc.save(tmp_path / "inbox" / "r.pdf")
    assert sort_inbox(tmp_path)[0] == []
    assert [r["path"] for r in sort_inbox(tmp_path, "INFY")[0]] == [
        "raw/INFY/FY25_annual_report.pdf"
    ]


def test_xbrl_symbol_is_unescaped():
    from parakh.inbox import identify_xbrl

    assert identify_xbrl(XBRL.replace(">TCS<", ">M&amp;M<"))["symbol"] == "M&M"


def test_symbol_option_renames_and_guards(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a.html").write_text(XBRL.replace(">TCS<", ">BAJAJAUTO<"))
    (inbox / "b.html").write_text(XBRL.replace("Consolidated", "Standalone"))  # still TCS
    added, skipped = sort_inbox(tmp_path, "BAJAJ-AUTO")
    assert [r["path"] for r in added] == ["raw/BAJAJ-AUTO/FY26_xbrl_consolidated.html"]
    assert [f.name for f in skipped] == ["b.html"]
