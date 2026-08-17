"""Paste a reply, get a classification that PROPOSES a move without making it.

Nothing here calls `applications.move()`. The proposal goes back to the screen, the
user clicks, and the click calls move(). That is hard rule 1 at card level.
"""
from __future__ import annotations

import difflib
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import classify as ai_classify
from app.db.models import Application
from app.services import applications as app_svc
from app.services import audit


def _match_application(db: Session, user_id: str, text: str, company_hint: str | None) -> Application | None:
    rows = list(db.scalars(select(Application).where(Application.user_id == user_id)))
    if not rows:
        return None
    low = (text or "").lower()
    if company_hint:
        for r in rows:
            if r.company_name.lower() in company_hint.lower() or company_hint.lower() in r.company_name.lower():
                return r
    named = [r for r in rows if r.company_name.lower() in low]
    if len(named) == 1:
        return named[0]
    if len(named) > 1:
        # Two cards at the same company: the role title breaks the tie.
        best = max(named, key=lambda r: difflib.SequenceMatcher(None, r.title.lower(), low).ratio())
        return best
    return None


def classify(db: Session, user_id: str, text: str, application_id: int | None = None) -> dict[str, Any]:
    result = ai_classify.classify(text)

    row = None
    if application_id is not None:
        row = db.scalar(
            select(Application).where(Application.user_id == user_id, Application.id == application_id)
        )
    if row is None:
        row = _match_application(db, user_id, text, result.get("company"))

    # Nothing is written here. The card was matched by a substring of the pasted text,
    # which is a guess, and writing a reply timestamp on a guess would silently close
    # the bump window on the wrong role and skew the reply-rate stats. The timestamp is
    # recorded when the user confirms, in `accept()` below.
    proposed = ai_classify.LABEL_TO_STATUS.get(result["label"])
    proposal: dict[str, Any] | None = None
    if row is not None and proposed and proposed != row.status:
        proposal = {
            "application_id": row.id,
            "company": row.company_name,
            "title": row.title,
            "from_status": row.status,
            "to_status": proposed,
            "version": row.version,
            "reply": result["label"] in ("interview", "offer", "more_info", "rejection"),
        }

    audit.record(
        db, user_id, "reply.classify", subject=f"application:{row.id}" if row else None,
        model=result.get("model"),
        detail={"label": result["label"], "confidence": result.get("confidence")},
    )

    return {
        **result,
        "unmatched_reply": row is None,
        "matched": (
            {"id": row.id, "company": row.company_name, "title": row.title, "status": row.status}
            if row
            else None
        ),
        "proposal": proposal,
        "note": (
            "Nothing has moved. Confirm the move and the card goes across."
            if proposal
            else "Nothing to move: "
            + (
                "no card on your board matches this email."
                if row is None
                else "the card is already where this reply suggests."
            )
        ),
    }


def accept(db: Session, user_id: str, application_id: int, status: str, version: int | None,
           record_reply: bool = True) -> dict[str, Any]:
    """The user clicked. THIS is where the card moves and the reply clock starts.

    Both writes happen together, on the click, so a wrong substring match never
    silently closes the bump window on a role the email was not about.
    """
    if record_reply:
        app_svc.record_reply(db, user_id, application_id)
        # record_reply bumps the row version, so the version the screen was holding is
        # now one behind through no fault of the user. Re-read it rather than rejecting
        # their own click as a stale write.
        row = db.scalar(
            select(Application).where(Application.user_id == user_id, Application.id == application_id)
        )
        version = row.version if row is not None else version
    moved = app_svc.move(db, user_id, application_id, status, expected_version=version)
    return {"card": app_svc.card_dict(moved)}
