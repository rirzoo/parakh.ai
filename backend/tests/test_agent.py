from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace

import pytest
from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.genai import types

import parakh.agent as agent
from parakh.figures import Figure
from parakh.retrieval import Passage

PASSAGE = Passage(7, "TCS", 2026, 56, "Talent", "Attrition was 13.7% for FY 2026.", "https://x/ar")


def figure(symbol, year, statement, concept, period):
    if concept != "RevenueFromOperations":
        return None
    value = Decimal("2670210000000")
    return Figure(42, symbol, year, statement, concept, period, value, "INR", "https://x/xbrl")


def test_tools_register_sources_in_state(monkeypatch):
    monkeypatch.setattr(agent, "_session", lambda: nullcontext(None))
    monkeypatch.setattr(agent, "_embedder", lambda: lambda texts: [[0.0]])
    monkeypatch.setattr(agent, "search_passages", lambda *a, **kw: [PASSAGE])
    monkeypatch.setattr(agent, "get_figure", lambda session, *args: figure(*args))
    ctx = SimpleNamespace(state={})

    found = agent.search_filings("attrition", ctx, symbols=["TCS"])
    figs = agent.get_figures(["TCS"], [2026], ["RevenueFromOperations", "Goodwill"], ctx)
    again = agent.search_filings("attrition rate", ctx)

    assert found["passages"][0]["source_id"] == 1
    assert figs["figures"][0] == {
        "source_id": 2,
        "company": "TCS",
        "fiscal_year": 2026,
        "statement": "consolidated",
        "item": "Revenue from operations",
        "period": "year",
        "value": "Rs 2,67,021.00 crore",
    }
    assert figs["not_reported"] == ["TCS FY2026 consolidated Goodwill (year)"]
    assert again["passages"][0]["source_id"] == 1  # the same row keeps its id

    rows = agent.source_rows(ctx.state)  # state survives as JSON-safe values
    assert rows[1] == PASSAGE
    assert rows[2].value == Decimal("2670210000000")
    assert rows[2].label == "Revenue from operations"


def test_get_figures_rejects_an_unknown_period():
    assert "error" in agent.get_figures(["TCS"], [2026], ["Assets"], None, period="month")


class ScriptedLlm(BaseLlm):
    """Plays back model turns in order, so the agent loop runs with no network."""

    turns: list[LlmResponse]
    requests: list[LlmRequest] = []

    async def generate_content_async(self, llm_request, stream=False):
        self.requests.append(llm_request)
        yield self.turns[len(self.requests) - 1]


def call(name, **args) -> LlmResponse:
    part = types.Part(function_call=types.FunctionCall(name=name, args=args))
    usage = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=100, candidates_token_count=10
    )
    return LlmResponse(
        content=types.Content(role="model", parts=[part]),
        usage_metadata=usage,
        model_version="m-1",
    )


def test_ask_runs_tools_and_maps_claims_to_rows(monkeypatch):
    monkeypatch.setattr(agent, "_session", lambda: nullcontext(None))
    monkeypatch.setattr(agent, "_embedder", lambda: lambda texts: [[0.0]])
    monkeypatch.setattr(agent, "search_passages", lambda *a, **kw: [PASSAGE])
    monkeypatch.setattr(agent, "get_figure", lambda session, *args: figure(*args))
    monkeypatch.setattr(agent, "loaded_years", lambda: [2025, 2026])
    reply = {
        "claims": [
            {"text": "Revenue was Rs 2,67,021 crore.", "source_ids": [2]},
            {"text": "Attrition was 13.7%.", "source_ids": [1, 99]},
            {"text": "Margins held up.", "source_ids": []},
        ],
        "citations": [{"source_id": 1, "quote": "Attrition was 13.7%"}],
        "figures": [2],
        "not_found": [],
    }
    llm = ScriptedLlm(
        model="fake",
        turns=[
            call("search_filings", query="attrition", symbols=["TCS"]),
            call(
                "get_figures",
                symbols=["TCS"],
                fiscal_years=[2026],
                concepts=["RevenueFromOperations"],
            ),
            call("set_model_response", **reply),
        ],
    )

    a = agent.ask("TCS revenue and attrition in FY26?", llm)

    assert "Fiscal years: 2025, 2026" in llm.requests[0].config.system_instruction
    assert a.text == (
        "Revenue was Rs 2,67,021 crore. [2] Attrition was 13.7%. [1, 99] Margins held up."
    )
    assert [s.id for s in a.sources] == [1, 2]
    assert a.sources[0].quote == "Attrition was 13.7%"
    assert a.figures[0].value == Decimal("2670210000000")  # from the row, not the model
    assert (a.bad_ids, a.uncited, a.retrieved) == ([99], 1, [7])
    assert (a.prompt_tokens, a.output_tokens, a.model_version) == (300, 30, "m-1")


def test_ask_without_a_reply_raises(monkeypatch):
    monkeypatch.setattr(agent, "loaded_years", lambda: [2026])
    monkeypatch.setattr(agent, "MAX_CALLS", 1)
    llm = ScriptedLlm(model="fake", turns=[call("search_filings", query="x")] * 2)
    monkeypatch.setattr(agent, "_session", lambda: nullcontext(None))
    monkeypatch.setattr(agent, "_embedder", lambda: lambda texts: [[0.0]])
    monkeypatch.setattr(agent, "search_passages", lambda *a, **kw: [])
    with pytest.raises(agent.NoAnswer):
        agent.ask("x", llm)


def test_find_figures_reads_no_companies_or_years_as_all(monkeypatch):
    asked = []
    monkeypatch.setattr(agent, "_session", nullcontext)
    monkeypatch.setattr(agent, "loaded_years", lambda: [2025, 2026])
    monkeypatch.setattr(agent, "get_figure", lambda _, *key: asked.append(key[:2]))

    rows, missing = agent.find_figures([], [], ["Rev"], "consolidated", "year")

    assert set(asked) == {(s, y) for s in agent.COMPANIES for y in (2025, 2026)}
    assert rows == [] and len(missing) == len(asked)
