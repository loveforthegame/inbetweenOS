"""The tracker: four columns, one bump ever, and reply rates from your own timestamps.

Nothing here moves a card on its own. `classify_reply` returns a PROPOSAL; the move
happens when the user clicks, through `move()`. That separation is hard rule 1 at the
level of a single card.

Status normalisation is ported from career-ops `normalize-statuses.mjs` (MIT,
Copyright 2026 Santiago Fernandez de Valderrama) and rewritten in Python; the dedupe
idea is from its `dedup-tracker.mjs`. Logged in BORROWED.md.
"""
from __future__ import annotations

import datetime as dt
import statistics
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Application, Contact, Job, utcnow
from app.services import audit

COLUMNS = [
    ("applied", "Applied"),
    ("talks", "In talks"),
    ("interview", "Interview"),
    ("offer", "Offer"),
]
STATUSES = [c[0] for c in COLUMNS]

CHANNELS = {
    "referral": "Referral intros",
    "email": "Direct email",
    "portal": "Portal applies",
}

# One bump ever, after 4 to 5 quiet days, 200 characters.
BUMP_MIN_DAYS = 4
BUMP_MAX_CHARS = 200

# career-ops normalize-statuses.mjs, ported: the words people actually type, mapped to
# the four columns this product has.
_STATUS_ALIASES = {
    "applied": "applied", "submitted": "applied", "sent": "applied", "in review": "applied",
    "screening": "talks", "recruiter screen": "talks", "in talks": "talks", "phone screen": "talks",
    "hr round": "talks", "in progress": "talks",
    "interview": "interview", "onsite": "interview", "technical": "interview", "loop": "interview",
    "panel": "interview", "final round": "interview",
    "offer": "offer", "offered": "offer", "accepted": "offer", "negotiating": "offer",
}


def normalize_status(value: str) -> str:
    v = (value or "").strip().lower()
    return _STATUS_ALIASES.get(v, v if v in STATUSES else "applied")


def _age_days(when: dt.datetime | None) -> int | None:
    if when is None:
        return None
    w = when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc)
    return max(0, (utcnow() - w).days)


def _idem(user_id: str, job_id: int | None, company: str, title: str) -> str:
    """Applying twice to one role is impossible by construction (ALFRED_spec section 9)."""
    base = f"{user_id}|{job_id}" if job_id else f"{user_id}|{company.lower()}|{title.lower()}"
    return "apply:" + base


def log_application(
    db: Session,
    user_id: str,
    *,
    job_id: int | None = None,
    title: str = "",
    company_name: str = "",
    channel: str = "portal",
    channel_note: str = "",
    contact_id: int | None = None,
    actor: str = "user",
) -> tuple[Application, bool]:
    """Returns (row, created). A repeat call returns the existing row rather than a
    second card, so the tracker can never claim you applied twice."""
    job = db.scalar(select(Job).where(Job.user_id == user_id, Job.id == job_id)) if job_id else None
    if job is not None:
        title = title or job.title
        company_name = company_name or job.company_name
    if not title or not company_name:
        raise ValueError("An application needs a role and a company.")
    if channel not in CHANNELS:
        channel = "portal"

    key = _idem(user_id, job_id, company_name, title)
    existing = db.scalar(
        select(Application).where(Application.user_id == user_id, Application.idempotency_key == key)
    )
    if existing is not None:
        return existing, False

    logo = None
    if job is not None:
        from app.db.models import Company

        company = db.get(Company, job.company_id) if job.company_id else None
        logo = (company.logo_key if company else None) or job.source_logo

    row = Application(
        user_id=user_id,
        job_id=job_id,
        contact_id=contact_id,
        title=title,
        company_name=company_name,
        logo_key=logo,
        channel=channel,
        channel_note=channel_note or f"via {channel}",
        status="applied",
        applied_at=utcnow(),
        idempotency_key=key,
    )
    db.add(row)
    db.flush()
    audit.record(
        db, user_id, "application.log", actor=actor, subject=f"application:{row.id}",
        detail={"company": company_name, "title": title, "channel": channel},
        undo={"action": "application.delete", "application_id": row.id},
    )
    return row, True


def move(
    db: Session,
    user_id: str,
    application_id: int,
    status: str,
    *,
    expected_version: int | None = None,
    actor: str = "user",
) -> Application:
    """The ONE implementation. The user's drag calls it, and Alfred's `move_card` tool
    will call the same function (ALFRED_spec section 4)."""
    status = normalize_status(status)
    if status not in STATUSES:
        raise ValueError(f"A card lives in one of: {', '.join(STATUSES)}.")
    row = db.scalar(select(Application).where(Application.user_id == user_id, Application.id == application_id))
    if row is None:
        raise LookupError("That card is not on your board any more.")
    if expected_version is not None and expected_version != row.version:
        # A stale write is rejected rather than silently overwriting (ALFRED_spec 9).
        raise ValueError("That card changed while you were looking at it. Reload and try again.")
    was = row.status
    if was == status:
        return row
    row.status = status
    row.version += 1
    row.last_contact_at = utcnow()
    db.flush()
    audit.record(
        db, user_id, "application.move", actor=actor, subject=f"application:{application_id}",
        detail={"from": was, "to": status},
        undo={"action": "application.move", "application_id": application_id, "status": was},
    )
    return row


def delete(db: Session, user_id: str, application_id: int) -> bool:
    row = db.scalar(select(Application).where(Application.user_id == user_id, Application.id == application_id))
    if row is None:
        return False
    audit.record(
        db, user_id, "application.delete", subject=f"application:{application_id}",
        detail={"company": row.company_name, "title": row.title, "status": row.status},
    )
    db.delete(row)
    db.flush()
    return True


# --------------------------------------------------------------------------- the bump


def bump_state(row: Application) -> dict[str, Any]:
    """Everything the card needs to say about its one follow-up."""
    quiet = _age_days(row.last_contact_at or row.applied_at) or 0
    if row.bump_sent_at is not None:
        return {
            "due": False,
            "sent": True,
            "quiet_days": quiet,
            "note": f"bumped once on {row.bump_sent_at.date().isoformat()}. That is the only one.",
        }
    if row.first_reply_at is not None:
        return {"due": False, "sent": False, "quiet_days": quiet, "note": "they replied, so no bump is needed"}
    if row.status in ("interview", "offer"):
        return {"due": False, "sent": False, "quiet_days": quiet, "note": "already past the bump stage"}
    if quiet < BUMP_MIN_DAYS:
        return {
            "due": False,
            "sent": False,
            "quiet_days": quiet,
            "note": f"day {quiet} · bump unlocks day {BUMP_MIN_DAYS}",
        }
    return {"due": True, "sent": False, "quiet_days": quiet, "note": f"quiet {quiet}d · bump due"}


def bumps_due(db: Session, user_id: str) -> list[Application]:
    rows = db.scalars(select(Application).where(Application.user_id == user_id))
    return [r for r in rows if bump_state(r)["due"]]


def draft_bump(db: Session, user_id: str, application_id: int) -> dict[str, Any]:
    """Deterministic draft. Under 200 characters by construction, not by asking nicely.
    The user sends it. This app never can."""
    row = db.scalar(select(Application).where(Application.user_id == user_id, Application.id == application_id))
    if row is None:
        raise LookupError("That card is not on your board any more.")
    state = bump_state(row)
    if state["sent"]:
        raise ValueError("You have already bumped this one. One bump ever is the rule.")
    if not state["due"]:
        raise ValueError(state["note"])

    contact = db.get(Contact, row.contact_id) if row.contact_id else None
    who = (contact.name.split(" ")[0] if contact and contact.name else "there")
    text = (
        f"Hi {who}, following up on my application for {row.title} at {row.company_name}. "
        f"Still very interested and happy to share more. Any update?"
    )
    if len(text) > BUMP_MAX_CHARS:
        text = (
            f"Hi {who}, following up on the {row.title} role. Still very interested. Any update?"
        )[:BUMP_MAX_CHARS]
    return {
        "application_id": row.id,
        "text": text,
        "chars": len(text),
        "limit": BUMP_MAX_CHARS,
        "to": contact.email if contact and contact.email else None,
        "note": "your one and only follow-up · you send it, never us",
    }


def mark_bump_sent(db: Session, user_id: str, application_id: int, text: str) -> Application:
    row = db.scalar(select(Application).where(Application.user_id == user_id, Application.id == application_id))
    if row is None:
        raise LookupError("That card is not on your board any more.")
    if row.bump_sent_at is not None:
        raise ValueError("You have already bumped this one. One bump ever is the rule.")
    if len(text) > BUMP_MAX_CHARS:
        raise ValueError(f"A bump is at most {BUMP_MAX_CHARS} characters. That one is {len(text)}.")
    row.bump_sent_at = utcnow()
    row.bump_text = text
    row.last_contact_at = utcnow()
    row.version += 1
    db.flush()
    audit.record(
        db, user_id, "application.bump_sent", subject=f"application:{application_id}",
        detail={"chars": len(text)},
    )
    return row


def record_reply(db: Session, user_id: str, application_id: int, when: dt.datetime | None = None) -> Application:
    row = db.scalar(select(Application).where(Application.user_id == user_id, Application.id == application_id))
    if row is None:
        raise LookupError("That card is not on your board any more.")
    if row.first_reply_at is None:
        row.first_reply_at = when or utcnow()
    row.last_contact_at = when or utcnow()
    row.version += 1
    db.flush()
    audit.record(db, user_id, "application.reply", subject=f"application:{application_id}", detail={})
    return row


# --------------------------------------------------------------------------- stats


def reply_rates(db: Session, user_id: str) -> list[dict[str, Any]]:
    """From the user's own timestamps. An empty channel says so rather than showing 0%,
    because 0 of 0 is not a rate."""
    rows = list(db.scalars(select(Application).where(Application.user_id == user_id)))
    out = []
    for channel, label in CHANNELS.items():
        in_channel = [r for r in rows if r.channel == channel]
        replied = [r for r in in_channel if r.first_reply_at is not None]
        gaps = []
        for r in replied:
            start = r.applied_at if r.applied_at.tzinfo else r.applied_at.replace(tzinfo=dt.timezone.utc)
            end = r.first_reply_at if r.first_reply_at.tzinfo else r.first_reply_at.replace(tzinfo=dt.timezone.utc)
            gaps.append((end - start).total_seconds() / 86400)
        out.append(
            {
                "channel": channel,
                "label": label,
                "sent": len(in_channel),
                "replied": len(replied),
                "rate": round(100 * len(replied) / len(in_channel)) if in_channel else None,
                "median_days": round(statistics.median(gaps), 1) if gaps else None,
                "note": "nothing sent this way yet" if not in_channel else f"{len(replied)} of {len(in_channel)}",
            }
        )
    return out


def board(db: Session, user_id: str) -> dict[str, Any]:
    rows = list(
        db.scalars(select(Application).where(Application.user_id == user_id).order_by(Application.applied_at.desc()))
    )
    columns = []
    for key, label in COLUMNS:
        cards = [card_dict(r) for r in rows if r.status == key]
        columns.append({"key": key, "label": label, "count": len(cards), "cards": cards})
    return {
        "columns": columns,
        "rates": reply_rates(db, user_id),
        "total": len(rows),
    }


def card_dict(row: Application) -> dict[str, Any]:
    state = bump_state(row)
    return {
        "id": row.id,
        "job_id": row.job_id,
        "title": row.title,
        "company": row.company_name,
        "logo": row.logo_key,
        "channel": row.channel,
        "channel_note": row.channel_note,
        "status": row.status,
        "version": row.version,
        "applied_days": _age_days(row.applied_at),
        "bump": state,
        "replied": row.first_reply_at is not None,
        "note": row.note,
    }
