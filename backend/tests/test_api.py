import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from fastapi.testclient import TestClient

from parakh import api, auth, tracing
from parakh.answer import Answer, Source
from parakh.db import Span, User
from parakh.figures import Figure
from parakh.retrieval import Passage

SECRET = "test-secret-" + "x" * 32


@pytest.fixture
def client(session, monkeypatch):
    """The API on the test's rolled-back session, with one user: tcs@x.test, TCS only."""
    monkeypatch.setattr(api, "secret", lambda: SECRET)
    api.app.dependency_overrides[api.get_session] = lambda: session
    session.add(User(email="tcs@x.test", password_hash=auth.hash_password("pw"), symbols=["TCS"]))
    session.flush()
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def login(client, email="tcs@x.test", password="pw"):
    return client.post("/auth/token", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_gives_a_token_that_opens_the_api(client):
    r = login(client)
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"

    me = client.get("/me", headers=bearer(r.json()["access_token"]))
    assert me.status_code == 200
    assert me.json() == {"email": "tcs@x.test", "symbols": ["TCS"], "dailyTokens": 50_000}


def test_a_wrong_password_and_an_unknown_email_get_the_same_answer(client):
    wrong, unknown = login(client, password="nope"), login(client, email="who@x.test")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize(
    "token",
    [
        None,
        "not-a-jwt",
        jwt.encode(
            {"sub": "tcs@x.test"}, "another-secret-" + "y" * 32, algorithm="HS256"
        ),  # forged
        jwt.encode(  # expired
            {"sub": "tcs@x.test", "exp": datetime.now(UTC) - timedelta(minutes=1)},
            SECRET,
            algorithm="HS256",
        ),
        auth.make_token("gone@x.test", SECRET),  # a valid token for a user who isn't there
    ],
)
def test_requests_without_a_good_token_are_refused(client, token):
    r = client.get("/me", headers=bearer(token) if token else {})
    assert r.status_code == 401


def test_health_needs_no_login(client):
    assert client.get("/health").json() == {"ok": True}


def answer_for(question, symbol="TCS"):
    passage = Passage(1, symbol, 2026, 12, "Workforce", "Attrition was 13.7%.", "https://x/ar.pdf")
    figure = Figure(
        7,
        symbol,
        2026,
        "consolidated",
        "Revenue",
        "year",
        Decimal("2.67e12"),
        "INR",
        "https://x/r.html",
        "Revenue from operations",
    )
    return Answer(
        question=question,
        text="Attrition was 13.7% [1]; revenue Rs 2,67,000 crore [2].",
        figures=[figure],
        not_found=[],
        sources=[
            Source(1, "passage", passage=passage, quote="Attrition was 13.7%"),
            Source(2, "figure", figure=figure),
        ],
        model_version="gemini-3.5-flash-lite",
        prompt_tokens=1000,
        output_tokens=100,
    )


@pytest.fixture
def engine(monkeypatch, recorded):
    """A stand-in for the answer engines: two traced steps, no Gemini. Cites `cites`."""
    cites = {"symbol": "TCS"}

    @tracing.traced("rag")
    def fake(engine, question):
        with tracing.tracer.start_as_current_span("retrieve"):
            pass
        with tracing.tracer.start_as_current_span("generate_content fake"):
            pass
        return answer_for(question, cites["symbol"])

    monkeypatch.setattr(api, "run_engine", fake)
    return cites


def events(response):
    """An SSE body as (event, data) pairs."""
    out = []
    for block in response.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((fields["event"], json.loads(fields["data"])))
    return out


def ask(client, question, engine="rag", user="tcs@x.test"):
    token = login(client, user).json()["access_token"]
    return client.post("/ask", json={"question": question, "engine": engine}, headers=bearer(token))


def test_ask_streams_each_step_then_the_answer(client, engine, recorded):
    r = ask(client, "What was TCS's attrition in FY26?")

    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    got = events(r)
    assert [e for e, _ in got] == ["step", "step", "step", "answer"]
    assert [d["name"] for _, d in got[:3]] == ["retrieve", "generate_content fake", "ask"]
    a = got[-1][1]
    assert a["sources"][0] | {"quote": "?"} == {
        "id": 1,
        "kind": "passage",
        "symbol": "TCS",
        "fiscalYear": 2026,
        "url": "https://x/ar.pdf#page=12",
        "documentId": None,  # chunk 1 isn't in the test database
        "page": 12,
        "section": "Workforce",
        "quote": "?",
    }
    assert a["figures"][0]["crore"] == 267000 and a["figures"][0]["sourceId"] == 2
    assert a["tokens"] == 1100 and len(a["traceId"]) == 32 and a["filingsRead"] == 2
    root = next(s for s in recorded.get_finished_spans() if s.name == "ask")
    assert root.attributes["parakh.user"] == "tcs@x.test"  # what the budget counts


@pytest.mark.parametrize(
    "question, engine_name, status",
    [
        ("What was Infosys's revenue in FY26?", "rag", 403),  # a company they can't see
        ("Which IT company grew fastest?", "rag", 403),  # names none: would search them all
        ("What was TCS's revenue in FY26?", "agent", 403),  # agents pick their own companies
    ],
)
def test_ask_refuses_what_the_user_cannot_see(client, engine, question, engine_name, status):
    r = ask(client, question, engine_name)
    assert r.status_code == status and "event:" not in r.text


def test_an_answer_citing_another_company_is_never_sent(client, engine):
    engine["symbol"] = "INFY"  # as if retrieval had leaked
    got = events(ask(client, "What was TCS's revenue in FY26?"))
    assert got[-1] == ("error", {"status": 403, "detail": "access denied"})
    assert "answer" not in [e for e, _ in got]


def test_ask_refuses_once_the_daily_budget_is_spent(client, engine, session):
    session.add(
        Span(
            span_id="0" * 16,
            trace_id="0" * 32,
            parent_id="1" * 16,  # under FastAPI's `POST /ask` span, as when served
            name="ask",
            start_time=datetime.now(UTC),
            end_time=datetime.now(UTC),
            duration_ms=1.0,
            status="UNSET",
            attributes={
                "parakh.user": "tcs@x.test",
                "parakh.prompt_tokens": 49_000,
                "parakh.output_tokens": 1_000,
            },
        )
    )
    session.flush()
    r = ask(client, "What was TCS's revenue in FY26?")
    assert r.status_code == 429 and "50000" in r.json()["detail"]
