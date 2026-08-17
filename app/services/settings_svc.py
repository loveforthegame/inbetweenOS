"""Sources, rhythm, and the brain.

Onboarding step 3 and the Settings screen read and write THESE rows. Nothing exists
in one place and not the other (BUILD_PLAN B7).
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import IngestionRun, RunSchedule, SourceToggle
from app.services import audit

# The source groups, in the order the screens show them. Four came from the demo; the
# keyless remote boards were added because a fresh clone hunted almost nothing without them.
SOURCE_GROUPS: list[dict[str, Any]] = [
    {
        "key": "jobspy",
        # LinkedIn is named here because v1.2 actually searches it. A panel that lists
        # three boards while the hunt asks four is the same lie as a green dot on a board
        # that refused, pointed the other way.
        "name": "Naukri · Indeed · Glassdoor · LinkedIn",
        "sub": "via JobSpy, the India coverage",
        "logos": ["naukri", "indeed", "glassdoor", "linkedin"],
        "default": True,
    },
    {
        "key": "ats",
        "name": "Greenhouse · Lever · Ashby · SmartRecruiters",
        "sub": "public company boards · add any company by name",
        "logos": ["greenhouse", "lever", "ashbyhq", "smartrecruiters"],
        "default": True,
    },
    {
        # On by default, and the only source group that is on with nothing installed and
        # nothing connected. A fresh clone used to hunt the company boards alone, because
        # the aggregators need an optional package and Gmail needs a password.
        "key": "remote_boards",
        "name": "RemoteOK · Himalayas · WeWorkRemotely",
        "sub": "remote roles · no key, no account, nothing to install",
        "logos": [],
        "default": True,
    },
    {
        "key": "gmail",
        "name": "Gmail job alerts",
        "sub": "reads your own alert emails · read only, it can never send from your account",
        "logos": ["gmail", "linkedin"],
        "default": False,
    },
    {
        "key": "startup_feeds",
        # It used to say "Funded-company + YC feeds" while re-querying the seed companies
        # already covered by the ats source. It now reads YC's own hiring list, finds each
        # company's public board, and reads the monthly Who is hiring thread, which is the
        # half that works on the first hunt because it needs no board discovered.
        "name": "Y Combinator · Hacker News",
        "sub": "startups hiring now · the monthly Who is hiring thread, and their own boards",
        "logos": ["ycombinator"],
        "default": False,
    },
]

GROUP_BY_KEY = {g["key"]: g for g in SOURCE_GROUPS}


def get_toggles(db: Session, user_id: str) -> dict[str, bool]:
    rows = {t.source: t.enabled for t in db.scalars(select(SourceToggle).where(SourceToggle.user_id == user_id))}
    out = {}
    for g in SOURCE_GROUPS:
        out[g["key"]] = rows.get(g["key"], g["default"])
    return out


def set_toggle(db: Session, user_id: str, source: str, enabled: bool) -> bool:
    if source not in GROUP_BY_KEY:
        raise ValueError(f"Unknown source: {source}")
    row = db.scalar(
        select(SourceToggle).where(SourceToggle.user_id == user_id, SourceToggle.source == source)
    )
    if row is None:
        row = SourceToggle(user_id=user_id, source=source, enabled=enabled)
        db.add(row)
    else:
        row.enabled = enabled
    db.flush()
    audit.record(db, user_id, "sources.toggle", subject=source, detail={"enabled": enabled})
    return enabled


def get_schedule(db: Session, user_id: str) -> RunSchedule:
    row = db.scalar(select(RunSchedule).where(RunSchedule.user_id == user_id))
    if row is None:
        s = get_settings()
        row = RunSchedule(
            user_id=user_id, daily_enabled=False, hour=s.daily_hunt_hour, minute=s.daily_hunt_minute
        )
        db.add(row)
        db.flush()
    return row


def set_daily(db: Session, user_id: str, enabled: bool, hour: int | None = None, minute: int | None = None) -> RunSchedule:
    row = get_schedule(db, user_id)
    row.daily_enabled = enabled
    if hour is not None:
        row.hour = max(0, min(23, int(hour)))
    if minute is not None:
        row.minute = max(0, min(59, int(minute)))
    db.flush()
    audit.record(
        db, user_id, "schedule.daily", subject="schedule",
        detail={"enabled": enabled, "hour": row.hour, "minute": row.minute},
    )
    from app.services import scheduler

    scheduler.sync(user_id, row)
    return row


def source_status(db: Session, user_id: str) -> list[dict[str, Any]]:
    """One row per group, carrying its last run. A source that failed says so with the
    time it was tried. Hard rule 3 applied to sources, not just jobs."""
    toggles = get_toggles(db, user_id)
    out = []
    for g in SOURCE_GROUPS:
        last = db.scalar(
            select(IngestionRun)
            .where(IngestionRun.user_id == user_id, IngestionRun.source == g["key"])
            .order_by(IngestionRun.started_at.desc(), IngestionRun.id.desc())
        )
        out.append(
            {
                "key": g["key"],
                "name": g["name"],
                "sub": g["sub"],
                "logos": g["logos"],
                "enabled": toggles[g["key"]],
                "status": last.status if last else "never",
                "found": last.kept if last else 0,
                "fetched": last.fetched if last else 0,
                "error": last.error if last else None,
                "last_run": last.started_at.isoformat() if last and last.started_at else None,
            }
        )
    return out


def last_hunt_at(db: Session, user_id: str) -> dt.datetime | None:
    from app.db.models import PipelineRun

    row = db.scalar(
        select(PipelineRun)
        .where(PipelineRun.user_id == user_id)
        .order_by(PipelineRun.started_at.desc(), PipelineRun.id.desc())
    )
    return row.started_at if row else None


def gmail_status() -> dict[str, Any]:
    """Whether the inbox is connected, and what the last real sign in found.

    `connected` means a credential is saved, not that it works. `verified` carries the
    result of the last actual sign in, for the same reason the brain panel separates found
    from working: a green light that means "a password exists" is the bug this project
    already shipped once.
    """
    from app.connectors import gmail
    from app.services import secrets

    connected = gmail.configured()
    # A verdict belongs to the credential that produced it. Kept after a disconnect, the
    # last failed sign in would make an empty card read as a broken one.
    last = dict(gmail.LAST_CHECK) if connected else {}

    return {
        "connected": connected,
        "address": secrets.gmail_masked(),
        "verified": last.get("ok") if last else None,
        "last_check": last,
        "window_days": gmail.WINDOW_DAYS,
        "senders": list(gmail.ALERT_SENDERS),
        # Where an alert is worth setting up, and where it only repeats the hunt.
        "best_senders": list(gmail.UNREACHABLE_DIRECTLY),
        "password_url": "https://myaccount.google.com/apppasswords",
    }


def brain_status() -> dict[str, Any]:
    """Which Claude backend is present. Detected at runtime, never asked for up front.

    `active` means found, not proven. The word "connected" was on screen in green while
    every call was failing, so the label now says what was actually checked and
    `verified` carries the result of the last real call.
    """
    import shutil

    from app.ai import client
    from app.services import secrets

    backend = client.detect_backend()
    return {
        "backend": backend,
        "label": client.BACKEND_LABELS[backend],
        "active": backend != "none",
        "verified": client.LAST_CALL_OK,
        "checked": client.LAST_CALL_ERROR or "",
        "base_model": get_settings().model_base,
        "artifact_model": get_settings().model_artifact,
        "help": client.BACKEND_HELP[backend],
        # What the install card ticks off, so nobody is told to install something they
        # already have.
        "cli_found": shutil.which("claude") is not None,
        "node_found": shutil.which("node") is not None,
        "key_saved": bool(secrets.masked()),
        "key_masked": secrets.masked(),
        "last_check": dict(client.LAST_CHECK),
    }
