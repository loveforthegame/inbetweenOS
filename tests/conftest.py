"""Test fixtures. Every test gets its own INBETWEEN_HOME, so nothing touches a real
install and nothing leaks between tests."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def home(tmp_path, monkeypatch):
    d = tmp_path / "home"
    d.mkdir()
    monkeypatch.setenv("INBETWEEN_HOME", str(d))
    # No backend by default: a test must never depend on a machine having a key.
    monkeypatch.setenv("INBETWEEN_FORCE_BACKEND", "none")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    from app import config
    from app.db import session as db_session

    config.reset_settings()
    db_session.reset_engine()
    yield d
    config.reset_settings()
    db_session.reset_engine()


@pytest.fixture
def migrated(home):
    """Tests run the real migration, not create_all. That way a model change with no
    migration fails here rather than on a user's first launch."""
    from app.main import run_migrations

    run_migrations()
    return home


@pytest.fixture
def db(migrated):
    from app.db.session import session_scope

    with session_scope() as s:
        yield s


@pytest.fixture
def user():
    return "test-user"


@pytest.fixture
def client(home):
    """A real HTTP client against the real app, migrations and all."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def raw_job():
    from app.connectors.base import RawJob

    def make(**kw):
        base = dict(
            source="greenhouse",
            external_id="1",
            title="Senior Backend Engineer",
            company_name="Razorpay",
            source_url="https://boards.greenhouse.io/razorpay/jobs/1",
            location="Bengaluru, India",
            description="We need Python and Postgres. 3-5 years of experience.",
        )
        base.update(kw)
        return RawJob(**base)

    return make
