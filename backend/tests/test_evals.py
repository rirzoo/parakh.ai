from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from parakh.answer import Answer, Source
from parakh.evals import citation_checks, correct, load, rupee_amounts, seconds_to_quota_reset
from parakh.figures import Figure
from parakh.retrieval import Passage

REVENUE = Figure(
    1,
    "TCS",
    2026,
    "consolidated",
    "RevenueFromOperations",
    "year",
    Decimal("2670210000000"),
    "INR",
    "u",
    label="Revenue from operations",
)
PASSAGE = Passage(7, "TCS", 2026, 56, None, "Attrition  was 13.7% for FY 2026.", "u")


def answer(text, figures=(), sources=(), not_found=(), bad_ids=(), uncited=0):
    return Answer(
        "q",
        text,
        list(figures),
        list(not_found),
        list(sources),
        bad_ids=list(bad_ids),
        uncited=uncited,
    )


def test_rupee_amounts_reads_crore_and_lakh_crore():
    assert rupee_amounts("Rs 2,67,021 crore")[0] == Decimal("2670210000000")
    assert rupee_amounts("about 2.67 lakh crore")[0] == Decimal("2670000000000")


def test_figure_and_derived_and_refuse():
    fig = {"kind": "figure", "gold": {"value": "2670210000000", "unit": "INR"}}
    assert correct(None, fig, answer("Revenue was Rs 2,67,021 crore [1]."))
    assert correct(None, fig, answer("See the figure [1].", figures=[REVENUE]))
    assert not correct(None, fig, answer("Revenue was Rs 2,40,893 crore [1]."))

    growth = {"kind": "derived", "gold": {"value": "9.61", "unit": "%"}}
    assert correct(None, growth, answer("Revenue grew 9.6% [1][2]."))
    assert not correct(None, growth, answer("Revenue grew 12% [1][2]."))

    refuse = {"kind": "refuse", "gold": {}}
    assert correct(None, refuse, answer("Not in the filings.", not_found=["Reliance profit"]))
    assert not correct(None, refuse, answer("It was Rs 70,000 crore."))


def test_citation_checks():
    good = Source(1, "passage", passage=PASSAGE, quote="attrition was 13.7%")
    made_up = Source(2, "passage", passage=PASSAGE, quote="attrition fell to 10%")
    fig = Source(3, "figure", figure=REVENUE)
    a = answer(
        "Attrition was 13.7% [1]; revenue Rs 2,67,021 crore [3].",
        sources=[good, made_up, fig],
        bad_ids=[9],
        uncited=1,  # an agent claim that names no source
    )
    assert citation_checks(a) == [True, False, True, False, False]


def test_eval_set_is_well_formed():
    cases = load()
    assert len(cases) == 30 and len({c["id"] for c in cases}) == 30
    assert {c["kind"] for c in cases} == {"figure", "derived", "passage", "refuse"}
    assert len(load(subset="smoke")) == 9


def test_passage_needs_a_gold_page_and_no_not_found(monkeypatch):
    import parakh.evals as evals

    monkeypatch.setattr(evals, "gold_pages", lambda session, ids, gold: 7 in ids)
    case = {"kind": "passage", "gold": {}}
    cite = Source(1, "passage", passage=PASSAGE, quote="attrition was 13.7%")
    assert correct(None, case, answer("Attrition was 13.7% [1].", sources=[cite]))
    hedged = answer("The sources don't say [1].", sources=[cite], not_found=["the effect"])
    assert not correct(None, case, hedged)


def test_quota_resets_after_midnight_pacific():
    pt = ZoneInfo("America/Los_Angeles")
    assert seconds_to_quota_reset(datetime(2026, 11, 24, 23, 0, tzinfo=pt)) == 65 * 60
    assert seconds_to_quota_reset(datetime(2026, 11, 24, 0, 1, tzinfo=pt)) == 24 * 3600 + 4 * 60
