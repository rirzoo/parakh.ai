from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from parakh import api, auth
from parakh.db import User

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
