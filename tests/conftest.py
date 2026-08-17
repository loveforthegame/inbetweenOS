"""Test fixtures. Every test gets its own INBETWEEN_HOME, so nothing touches a real
install and nothing leaks between tests."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# Import the aggregator package before anything can import torch. At conftest module
# level, not in a fixture, because pytest collects every test module before it runs a
# single fixture and that is early enough to lose the race.
#
# `app.main._warm_imports` does the same at startup for the running app, on the main
# thread, because the import chain does not survive being run later (build log, section
# 5). The suite had been getting that order by luck, from whichever early test built a
# TestClient. The moment a test module touched the embedding model while collecting, torch
# went first and the process aborted with 0x80000003 inside tls_client: no traceback, no
# failing test name, and a different victim each run because the tests are shuffled.
try:
    from app.connectors import jobspy_src as _jobspy_src

    _jobspy_src.preload()
except Exception:  # the optional package is simply not installed
    pass


@pytest.fixture(scope="session")
def needs_embeddings():
    """Skip unless the local model is installed.

    A fixture rather than `skipif(not embeddings.available())`, because a decorator is
    evaluated while collecting, which is exactly when torch must not be loaded.
    """
    from app.services import embeddings

    if not embeddings.available():
        pytest.skip("the local embedding model is not installed")


@pytest.fixture
def home(tmp_path, monkeypatch):
    d = tmp_path / "home"
    d.mkdir()
    monkeypatch.setenv("INBETWEEN_HOME", str(d))
    # No backend by default: a test must never depend on a machine having a key.
    monkeypatch.setenv("INBETWEEN_FORCE_BACKEND", "none")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # Same rule for the inbox. With these set, a test would sign in to a real Gmail
    # account over the network, and pass or fail on whose machine it ran.
    monkeypatch.delenv("INBETWEEN_GMAIL_USER", raising=False)
    monkeypatch.delenv("INBETWEEN_GMAIL_APP_PASSWORD", raising=False)

    from app import config
    from app.connectors import gmail
    from app.db import session as db_session

    config.reset_settings()
    db_session.reset_engine()
    # Module state, so one test's sign in result would otherwise be the next test's
    # starting condition.
    gmail.LAST_CHECK.clear()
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
