from decimal import Decimal
from types import SimpleNamespace

import parakh.answer as answer
from parakh.answer import Citation, Reply, indian
from parakh.figures import Figure
from parakh.retrieval import Passage

PASSAGE = Passage(7, "TCS", 2026, 56, "Talent", "Attrition was 13.7% for FY 2026.", "https://x/ar")
FIGURE = Figure(
    42,
    "TCS",
    2026,
    "consolidated",
    "RevenueFromOperations",
    "year",
    Decimal("2670210000000"),
    "INR",
    "https://x/xbrl",
    label="Revenue from operations",
)


class FakeModels:
    def generate_content(self, model, contents, config):
        self.contents, self.config = contents, config
        reply = Reply(
            text="Revenue was Rs 2,67,021 crore [2] and attrition 13.7% [1][99].",
            citations=[Citation(source_id=1, quote="Attrition was 13.7%")],
            figures=[2],
            not_found=[],
        )
        usage = SimpleNamespace(
            prompt_token_count=900, candidates_token_count=40, thoughts_token_count=10
        )
        return SimpleNamespace(parsed=reply, text="", usage_metadata=usage, model_version="m-1")


def test_ask_maps_cited_ids_back_to_rows(monkeypatch):
    monkeypatch.setattr(answer, "search_passages", lambda *a, **kw: [PASSAGE])
    monkeypatch.setattr(answer, "headline_figures", lambda *a, **kw: [FIGURE])
    client = SimpleNamespace(models=FakeModels())

    a = answer.ask(None, lambda texts: [[0.0]], client, "TCS revenue FY26?", model="m")

    # Passages are numbered first, then figures; money is shown in crore.
    assert "[1] passage | TCS FY26 annual report, page 56" in client.models.contents
    assert "[2] figure | TCS FY26 consolidated | Revenue from operations" in client.models.contents
    assert "Rs 2,67,021.00 crore" in client.models.contents
    assert client.models.config.system_instruction == answer.SYSTEM

    assert [s.id for s in a.sources] == [1, 2]
    assert a.sources[0].quote == "Attrition was 13.7%"
    assert a.figures == [FIGURE]  # the value comes from the database row
    assert a.bad_ids == [99]  # cited, but never given to the model
    assert a.retrieved == [7]
    assert (a.prompt_tokens, a.output_tokens, a.model_version) == (900, 50, "m-1")


def test_indian_grouping():
    assert indian(Decimal("267021")) == "2,67,021.00"
    assert indian(Decimal("-1234567.891")) == "-12,34,567.89"
    assert indian(Decimal("12.5")) == "12.50"
