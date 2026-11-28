import json
import threading
from dataclasses import asdict
from decimal import Decimal

from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.genai import types

import parakh.multi_agent as multi
from parakh.figures import Figure
from parakh.retrieval import Passage

PASSAGE = Passage(7, "TCS", 2026, 56, "Talent", "Attrition was 13.7% for FY 2026.", "https://x/ar")
REVENUE = Figure(
    42, "TCS", 2026, "consolidated", "RevenueFromOperations", "year",
    Decimal("2670210000000"), "INR", "https://x/xbrl", "Revenue from operations",
)  # fmt: skip


class ScriptedLlm(BaseLlm):
    """Plays back JSON replies in order, so the workflow runs with no network."""

    turns: list[dict]
    requests: list[LlmRequest] = []

    async def generate_content_async(self, llm_request, stream=False):
        self.requests.append(llm_request)
        text = json.dumps(self.turns[len(self.requests) - 1])
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text=text)]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=100, candidates_token_count=10
            ),
            model_version="m-1",
        )


def task(kind, **kw):
    return {
        "kind": kind,
        "query": "",
        "symbols": ["TCS"],
        "fiscal_years": [2026],
        "concepts": [],
    } | kw


def stub_lookups(monkeypatch, parallel=1):
    # Every lookup waits until `parallel` of them are running: a serial run would time out.
    barrier = threading.Barrier(parallel, timeout=5)

    def passages(query, symbols, years):
        barrier.wait()
        return [{"kind": "passage", **asdict(PASSAGE)}]

    def figures(symbols, years, concepts, statement, period):
        barrier.wait()
        return [{"kind": "figure", **asdict(REVENUE), "value": str(REVENUE.value)}], ["TCS x"]

    monkeypatch.setattr(multi, "find_passages", passages)
    monkeypatch.setattr(multi, "find_figures", figures)
    monkeypatch.setattr(multi, "loaded_years", lambda: [2025, 2026])


REPLY = {
    "claims": [
        {"text": "TCS's attrition was 13.7% in FY26.", "source_ids": [1]},
        {"text": "Its FY26 revenue was Rs 2,67,021 crore.", "source_ids": [2]},
    ],
    "citations": [{"source_id": 1, "quote": "Attrition was 13.7%"}],
    "figures": [2],
    "not_found": [],
}


def test_planner_tasks_run_in_parallel_and_the_answer_maps_to_rows(monkeypatch):
    stub_lookups(monkeypatch, parallel=3)
    plan = {
        "tasks": [
            task("passages", query="attrition"),
            task("figures", concepts=["RevenueFromOperations"]),
            task("passages", query="attrition rate"),  # finds the same row: numbered once
        ],
        "not_found": ["TCS's share price next year"],
    }
    llm = ScriptedLlm(model="fake", turns=[plan, REPLY])

    a = multi.ask("TCS attrition, revenue and share price?", llm)

    assert a.text == (
        "TCS's attrition was 13.7% in FY26. [1] Its FY26 revenue was Rs 2,67,021 crore. [2]"
    )
    assert [s.passage or s.figure for s in a.sources] == [PASSAGE, REVENUE]
    assert a.sources[0].quote == "Attrition was 13.7%"
    assert a.not_found == ["TCS's share price next year"]
    assert a.calls == 2 and (a.prompt_tokens, a.output_tokens) == (200, 20)
    message = llm.requests[1].contents[-1].parts[0].text  # what the answerer read
    assert message.startswith("Question: TCS attrition")
    assert "[1] passage | TCS FY26" in message and "[2] figure | TCS FY26" in message
    assert "[3]" not in message and "Not reported in the filings: TCS x" in message


def test_a_plan_with_no_tasks_refuses_in_one_call(monkeypatch):
    stub_lookups(monkeypatch)
    llm = ScriptedLlm(model="fake", turns=[{"tasks": [], "not_found": ["Reliance FY25 profit"]}])

    a = multi.ask("What was Reliance's profit in FY25?", llm)

    assert a.calls == 1 and a.not_found == ["Reliance FY25 profit"] and not a.sources


def test_the_answerers_not_found_is_kept_beside_the_planners(monkeypatch):
    stub_lookups(monkeypatch)
    plan = {"tasks": [task("passages", query="attrition")], "not_found": ["TCS share price"]}
    nothing = {"claims": [], "citations": [], "figures": [], "not_found": ["TCS FY26 attrition"]}
    llm = ScriptedLlm(model="fake", turns=[plan, nothing])

    a = multi.ask("TCS's FY26 attrition, and its share price next year?", llm)

    assert a.not_found == ["TCS share price", "TCS FY26 attrition"]


PLAN = {"tasks": [task("passages", query="attrition"), task("figures", concepts=["Rev"])]}
BAD = REPLY | {"citations": [{"source_id": 1, "quote": "Attrition fell to 13.7%"}]}


def test_the_critic_sends_a_bad_draft_back_once(monkeypatch):
    stub_lookups(monkeypatch)
    llm = ScriptedLlm(model="fake", turns=[PLAN | {"not_found": []}, BAD, REPLY])

    a = multi.ask("TCS attrition and revenue?", llm)

    assert a.calls == 3 and a.sources[0].quote == "Attrition was 13.7%"
    retry = llm.requests[2].contents[-1].parts[0].text
    assert retry.startswith("Question: TCS attrition")  # the sources again
    assert '"Attrition fell to 13.7%"' in retry  # the previous draft
    assert 'The quote "Attrition fell to 13.7%" is not word for word in passage 1.' in retry


def test_the_critic_stops_after_max_drafts(monkeypatch):
    stub_lookups(monkeypatch)
    llm = ScriptedLlm(model="fake", turns=[PLAN | {"not_found": []}, BAD, BAD, REPLY])

    a = multi.ask("TCS attrition and revenue?", llm)

    assert a.calls == 1 + multi.MAX_DRAFTS and a.sources[0].quote == "Attrition fell to 13.7%"


def test_every_step_joins_one_trace_under_the_ask_span(monkeypatch, recorded):
    stub_lookups(monkeypatch)
    llm = ScriptedLlm(model="fake", turns=[PLAN | {"not_found": []}, REPLY])

    a = multi.ask("TCS attrition and revenue?", llm)

    spans = recorded.get_finished_spans()
    (root,) = [s for s in spans if s.parent is None]
    assert root.name == "ask" and format(root.context.trace_id, "032x") == a.trace_id
    assert {s.context.trace_id for s in spans} == {root.context.trace_id}
    names = [s.name for s in spans]
    assert "invoke_workflow parakh_multi" in names and names.count("generate_content fake") == 2
    assert {k: root.attributes[k] for k in ("parakh.engine", "parakh.calls")} == {
        "parakh.engine": "multi",
        "parakh.calls": 2,
    }
    assert (root.attributes["parakh.prompt_tokens"], root.attributes["parakh.output_tokens"]) == (
        200,
        20,
    )
