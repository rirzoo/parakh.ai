"""The HTTP API: `uv run uvicorn parakh.api:app`. Every route but /health and /auth/token
needs a login token (`Authorization: Bearer <token>`)."""

from collections.abc import Iterator
from functools import cache
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from parakh import auth
from parakh.config import get_settings
from parakh.db import User, get_engine

app = FastAPI(title="parakh.ai")


@cache
def _engine() -> Engine:
    return get_engine()  # one connection pool per process


def get_session() -> Iterator[Session]:
    with Session(_engine()) as session:
        yield session


@cache
def secret() -> str:
    key = get_settings().jwt_secret
    if not key or len(key) < 32:  # HS256 wants a key at least as long as its 32-byte hash
        raise RuntimeError("set JWT_SECRET to 32+ random characters: it signs login tokens")
    return key


DB = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)


def current_user(
    session: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    email = credentials and auth.read_token(credentials.credentials, secret())
    user = email and session.scalar(select(User).where(User.email == email))
    if not user:
        raise HTTPException(401, "log in first", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(current_user)]


class Login(BaseModel):
    email: str
    password: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/auth/token")
def login(body: Login, session: DB) -> dict:
    user = session.scalar(select(User).where(User.email == body.email))
    # One answer for a wrong email and a wrong password: no telling which emails exist.
    if not user or not auth.check_password(body.password, user.password_hash):
        raise HTTPException(401, "wrong email or password")
    return {"access_token": auth.make_token(user.email, secret()), "token_type": "bearer"}


@app.get("/me")
def me(user: CurrentUser) -> dict:
    return {"email": user.email, "symbols": user.symbols, "dailyTokens": user.daily_tokens}
