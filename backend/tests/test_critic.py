from decimal import Decimal

import pytest

from parakh.agent import AgentReply, Claim
from parakh.answer import Citation
from parakh.critic import check
from parakh.figures import Figure
from parakh.retrieval import Passage

ROWS = {
    1: Passage(7, "TCS", 2026, 56, "Talent", "Attrition was 13.7% for FY 2026.", "https://x/ar"),
    2: Figure(
        42, "TCS", 2026, "consolidated", "RevenueFromOperations", "year",
        Decimal("2670210000000"), "INR", "https://x/xbrl",
    ),
}  # fmt: skip


def reply(claims, quotes=None, figures=(2,)):
    return AgentReply(
        claims=[Claim(text=t, source_ids=ids) for t, ids in claims],
        citations=[
            Citation(source_id=i, quote=q)
            for i, q in ({1: "13.7%"} if quotes is None else quotes).items()
        ],
        figures=list(figures),
        not_found=[],
    )


GOOD = [
    ("TCS's attrition was 13.7% in FY26.", [1]),
    ("TCS's FY26 consolidated revenue was Rs 2,67,021 crore.", [2]),
]


def test_a_supported_reply_passes():
    assert check(reply(GOOD), ROWS) == []


@pytest.mark.parametrize(
    ("claims", "quotes", "issue"),
    [
        (GOOD + [("More.", [9])], None, "Source 9 does not exist."),
        (GOOD + [("Uncited.", [])], None, "cites no source"),
        (GOOD, {1: "Attrition fell to 13.7%"}, "is not word for word in passage 1"),
        (GOOD, {}, "Passage 1 is cited without a quote."),
        ([GOOD[0], ("TCS's FY26 revenue was Rs 2,67,021 lakh crore.", [2])], None, "Figure 2"),
        ([GOOD[0], ("TCS's FY25 revenue was Rs 2,67,021 crore.", [2])], None, "names a year"),
        ([GOOD[0], ("Infosys's FY26 revenue was Rs 2,67,021 crore.", [2])], None, "a company"),
    ],
    ids=["bad id", "uncited", "quote", "no quote", "unit", "year", "company"],
)
def test_each_check_flags_its_problem(claims, quotes, issue):
    issues = check(reply(claims, quotes), ROWS)
    assert len(issues) == 1 and issue in issues[0]


def test_a_negative_figure_matches_a_loss_stated_in_words():
    loss = Figure(
        43, "TCS", 2026, "consolidated", "ShareOfProfitLossOfAssociates", "year",
        Decimal("-3351800000"), "INR", "https://x/xbrl",
    )  # fmt: skip
    claims = [("TCS's FY26 share of associates was a loss of Rs 335.18 crore.", [3])]
    assert check(reply(claims, {}, figures=[3]), ROWS | {3: loss}) == []
