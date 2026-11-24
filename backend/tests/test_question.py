import pytest

from parakh.question import parse


@pytest.mark.parametrize(
    "question, symbols, years, statement",
    [
        ("What was TCS's revenue in FY26?", ["TCS"], [2026], "consolidated"),
        ("Infosys standalone profit, FY 2024-25", ["INFY"], [2025], "standalone"),
        ("Compare Wipro and HCL Tech in 2025-26", ["WIPRO", "HCLTECH"], [2026], "consolidated"),
        ("Tech Mahindra attrition in fiscal 2025", ["TECHM"], [2025], "consolidated"),
        ("Mahindra & Mahindra tractor sales", ["M&M"], [], "consolidated"),
        (
            "Did Hero MotoCorp mention Nexperia? Year ended March 31, 2026",
            ["HEROMOTOCO"],
            [2026],
            "consolidated",
        ),
        (
            "Which IT companies paid the most dividends in FY25 and FY26?",
            ["TCS", "INFY", "WIPRO", "HCLTECH", "TECHM"],
            [2025, 2026],
            "consolidated",
        ),
        ("What did it say about debt ratio 3-1?", [], [], "consolidated"),  # "it", not IT
    ],
)
def test_parse(question, symbols, years, statement):
    scope = parse(question)
    assert (scope.symbols, scope.years, scope.statement) == (symbols, years, statement)
