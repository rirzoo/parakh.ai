import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from parakh.db import get_engine


@pytest.fixture
def session():
    """Session inside a transaction that is always rolled back: tests leave no rows behind."""
    try:
        conn = get_engine().connect()
    except ValidationError:
        pytest.skip("DATABASE_URL not set (copy .env.example to .env)")
    except OperationalError:
        pytest.skip("Postgres not running (docker compose up -d --wait)")
    trans = conn.begin()
    yield Session(bind=conn)
    trans.rollback()
    conn.close()
