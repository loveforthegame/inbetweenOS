"""The audit log is written in ONE place, so nothing is unlogged.

Every service that changes state calls `record()`. Because the API and (in v1.1)
Alfred's tools both go through services/, neither can route around it.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record(
    db: Session,
    user_id: str,
    action: str,
    *,
    actor: str = "user",
    subject: str | None = None,
    model: str | None = None,
    detail: dict[str, Any] | None = None,
    undo: dict[str, Any] | None = None,
) -> AuditLog:
    row = AuditLog(
        user_id=user_id,
        action=action,
        actor=actor,
        subject=subject,
        model=model,
        detail=detail or {},
        undo=undo,
    )
    db.add(row)
    db.flush()
    return row
