"""Shared API dependencies. Thin by design: validation and shape only.

One transaction per request, opened lazily and committed by the middleware in
`app/main.py` BEFORE the response leaves the process. That ordering is load-bearing:
a hunt writes several thousand rows, and if the response went out first, the browser's
very next read would see the snapshot from before the hunt and Today would render
empty. That is exactly the bug this arrangement fixes.
"""
from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import get_sessionmaker


def db_session(request: Request) -> Session:
    db = getattr(request.state, "db", None)
    if db is None:
        db = get_sessionmaker()()
        request.state.db = db
    return db


def current_user() -> str:
    """One install, one user. The seam exists so v1.1 and any future multi-tenancy
    change this function and nothing else."""
    return get_settings().user_id


DB = Depends(db_session)
USER = Depends(current_user)
