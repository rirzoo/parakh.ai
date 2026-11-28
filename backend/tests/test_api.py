import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from parakh import api, auth, tracing
from parakh.answer import Answer, Source
from parakh.config import get_settings
from parakh.db import Chunk, Company, Document, Span, User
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
    assert me.json() == {
        "email": "tcs@x.test",
        "symbols": ["TCS"],
        "dailyTokens": 50_000,
        "tokensToday": 0,
    }


def test_a_wrong_password_and_an_unknown_email_get_the_same_answer(client):
    wrong, unknown = login(client, password="nope"), login(client, email="who@x.test")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_an_unknown_email_still_checks_a_password_so_it_takes_as_long(client, monkeypatch):
    checked = []
    monkeypatch.setattr(auth, "check_password", lambda pw, stored: checked.append(stored))
    assert login(client, email="who@x.test").status_code == 401
    assert checked == [api.NO_USER]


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


def test_the_api_will_not_start_without_a_jwt_secret(monkeypatch):
    monkeypatch.setattr(api, "secret", api.secret.__wrapped__)  # uncached, unpatched
    monkeypatch.setattr(api, "get_settings", lambda: type("S", (), {"jwt_secret": None})())
    with pytest.raises(RuntimeError, match="JWT_SECRET"), TestClient(api.app):
        pass  # entering the client runs the lifespan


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


def ask(client, question, engine="rag", user="tcs@x.test", headers=None):
    token = login(client, user).json()["access_token"]
    headers = bearer(token) | (headers or {})
    return client.post("/ask", json={"question": question, "engine": engine}, headers=headers)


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


def test_a_question_must_be_1_to_500_characters(client, engine):
    assert ask(client, "").status_code == 422
    assert ask(client, "TCS revenue? " + "x" * 500).status_code == 422
    assert ask(client, "What was TCS's revenue in FY26?").status_code == 200


def test_an_unsampled_request_still_streams_steps_and_records_spans(client, engine, recorded):
    # Cloud Run's front end adds a traceparent header, usually with the "sampled" flag off (00).
    unsampled = {"traceparent": "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00"}
    got = events(ask(client, "What was TCS's attrition in FY26?", headers=unsampled))
    assert [e for e, _ in got] == ["step", "step", "step", "answer"]
    assert got[-1][1]["traceId"] != "0af7651916cd43dd8448eb211c80319c"  # a trace of its own


def test_an_answer_citing_another_company_is_never_sent(client, engine):
    engine["symbol"] = "INFY"  # as if retrieval had leaked
    got = events(ask(client, "What was TCS's revenue in FY26?"))
    assert got[-1] == ("error", {"status": 403, "detail": "access denied"})
    assert "answer" not in [e for e, _ in got]


def test_ask_refuses_once_the_daily_budget_is_spent(client, engine, session):
    now = datetime.now(UTC)
    common = {"trace_id": "0" * 32, "start_time": now, "end_time": now, "duration_ms": 1.0}
    session.add_all(
        [  # an answer that failed after its model call: the `ask` span has no token counts
            Span(span_id="0" * 16, parent_id="1" * 16, name="ask", status="ERROR",
                 attributes={"parakh.user": "tcs@x.test"}, **common),
            Span(span_id="2" * 16, parent_id="0" * 16, name="generate_content m", status="UNSET",
                 attributes={"gen_ai.usage.input_tokens": 49_000,
                             "gen_ai.usage.output_tokens": 1_000}, **common),
        ]
    )  # fmt: skip
    session.flush()
    r = ask(client, "What was TCS's revenue in FY26?")
    assert r.status_code == 429 and "50000" in r.json()["detail"]
    me = client.get("/me", headers=bearer(login(client).json()["access_token"])).json()
    assert me["tokensToday"] == 50_000  # the same count, shown to the user


def test_a_user_gets_one_answer_at_a_time(client, engine):
    api.answering.add("tcs@x.test")  # as if an answer for this user were still streaming
    try:
        got = events(ask(client, "What was TCS's revenue in FY26?"))
    finally:
        api.answering.discard("tcs@x.test")
    assert got == [
        ("error", {"status": 429, "detail": "one question at a time: wait for your last answer"})
    ]
    assert [e for e, _ in events(ask(client, "What was TCS's revenue in FY26?"))][-1] == "answer"
    assert "tcs@x.test" not in api.answering  # let go once that answer was sent


def report_id(session, symbol):
    """The id of an ingested annual report of this company whose PDF is on disk, else skip."""
    row = session.execute(
        select(Document.id, Document.path)
        .join(Company)
        .where(Company.symbol == symbol, Document.doc_type == "annual_report")
    ).first()
    if not row or not (get_settings().data_dir / row.path).exists():
        pytest.skip(f"no {symbol} annual report ingested with its PDF")
    return row.id


def test_a_cited_page_comes_back_as_an_image(client, session):
    token = login(client).json()["access_token"]
    tcs = report_id(session, "TCS")

    r = client.get(f"/documents/{tcs}/page/1", headers=bearer(token))
    assert r.status_code == 200 and r.content.startswith(b"\x89PNG")
    assert client.get(f"/documents/{tcs}/page/99999", headers=bearer(token)).status_code == 404
    infy = client.get(f"/documents/{report_id(session, 'INFY')}/page/1", headers=bearer(token))
    assert infy.status_code == 403  # a company this user can't see


def test_a_cited_page_can_highlight_its_quote(client, session):
    headers = bearer(login(client).json()["access_token"])
    tcs = report_id(session, "TCS")
    chunk = session.scalars(select(Chunk).where(Chunk.document_id == tcs).limit(1)).one()
    words = chunk.text.split()
    quote = " ".join(words[:6]) + " … " + " ".join(words[-6:])  # as quotes skip words
    url = f"/documents/{tcs}/page/{chunk.page}"

    def get(highlight=None):
        return client.get(url, params=highlight and {"highlight": highlight}, headers=headers)

    plain = get().content
    assert get(quote).content != plain
    assert get("zzqx no such words").content == plain  # nothing found: nothing drawn
    assert get("x" * 1001).status_code == 422


def span(span_id, trace_id, name, user=None, parent=None):
    attributes = {"parakh.engine": "rag", "parakh.question": f"q {trace_id[0]}"}
    if user:
        attributes["parakh.user"] = user
    return Span(
        span_id=span_id,
        trace_id=trace_id,
        parent_id=parent,
        name=name,
        start_time=datetime.now(UTC),
        end_time=datetime.now(UTC),
        duration_ms=1500.0,
        status="UNSET",
        attributes=attributes,
    )


def test_users_see_only_their_own_traces(client, session):
    mine, theirs = "a" * 32, "b" * 32
    session.add_all(
        [
            span("1" * 16, mine, "ask", user="tcs@x.test"),
            span("2" * 16, mine, "retrieve", parent="1" * 16),
            span("3" * 16, theirs, "ask", user="other@x.test"),
        ]
    )
    session.flush()
    headers = bearer(login(client).json()["access_token"])

    assert client.get("/traces?n=0", headers=headers).status_code == 422  # not a LIMIT of 0 or -1
    listed = client.get("/traces", headers=headers).json()
    assert [t["traceId"] for t in listed] == [mine] and listed[0]["seconds"] == 1.5
    steps = client.get(f"/traces/{mine}", headers=headers).json()
    assert [(s["depth"], s["name"]) for s in steps] == [(0, "ask"), (1, "retrieve")]
    assert client.get(f"/traces/{theirs}", headers=headers).status_code == 404
    assert client.get(f"/traces/{mine[:12]}", headers=headers).status_code == 422  # full ids only


def test_evals_lists_every_recorded_run(client):
    runs = client.get("/evals", headers=bearer(login(client).json()["access_token"])).json()

    assert runs[0]["commit"] == "de5e27d" and runs[0]["numeric"] == "100% (5/5)"
    assert {"date", "subset", "engine", "p50 s", "tokens/q", "model"} <= set(runs[-1])


def test_eval_runs_reads_only_the_runs_table():
    before = "# x\n| a | b |\n|---|---|\n| 0 | 0 |\n"
    after = "\nnote\n| c |\n"
    markdown = before + "## Runs\n\n| a | b |\n|---|---|\n| `1` | 2 |\n" + after
    assert api.eval_runs(markdown) == [{"a": "1", "b": "2"}]
