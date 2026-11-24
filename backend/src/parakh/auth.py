"""Who may use the API: password hashes and the company-access rule."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from parakh.db import User

TOKEN_HOURS = 12

# scrypt's cost settings (n=2**14, r=8: about 16 MB and 50 ms a check), as in Python's docs.
SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)  # a fresh salt per user: equal passwords hash differently
    digest = hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    _, salt, digest = stored.split("$")
    attempt = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(attempt.hex(), digest)  # constant time: leaks no prefix length


def allowed(user: User, symbols: list[str]) -> bool:
    """May this user see these companies? `symbols = None` on a user means every company."""
    return user.symbols is None or set(symbols) <= set(user.symbols)


def make_token(email: str, secret: str) -> str:
    """A signed login token for this user, valid for TOKEN_HOURS."""
    expires = datetime.now(UTC) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": email, "exp": expires}, secret, algorithm="HS256")


def read_token(token: str, secret: str) -> str | None:
    """The email a token was issued to; None if it is forged, altered or expired."""
    try:
        # Name the one algorithm accepted, so a token can't pick its own (e.g. "none").
        return jwt.decode(token, secret, algorithms=["HS256"])["sub"]
    except jwt.InvalidTokenError:
        return None
