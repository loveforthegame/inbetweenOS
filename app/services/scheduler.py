"""APScheduler in-process. One job per user, added when the daily toggle goes on and
removed when it goes off. No daemon, no cron dependency.
"""
from __future__ import annotations

import logging

from app.db.models import RunSchedule

log = logging.getLogger(__name__)

_scheduler = None


def _get():
    global _scheduler
    if _scheduler is None:
        from apscheduler.schedulers.background import BackgroundScheduler

        _scheduler = BackgroundScheduler(daemon=True)
        _scheduler.start()
    return _scheduler


def _job_id(user_id: str) -> str:
    return f"daily-hunt:{user_id}"


def _run_daily(user_id: str) -> None:  # pragma: no cover - fires on a timer
    from app.db.session import session_scope
    from app.services import hunt

    try:
        with session_scope() as db:
            hunt.run(db, user_id, kind="daily", actor="schedule")
    except Exception:
        log.exception("daily hunt failed")


def sync(user_id: str, schedule: RunSchedule) -> bool:
    """Make the running scheduler match the row. Returns whether a job is now armed."""
    from apscheduler.triggers.cron import CronTrigger

    sched = _get()
    jid = _job_id(user_id)
    existing = sched.get_job(jid)
    if not schedule.daily_enabled:
        if existing:
            sched.remove_job(jid)
        return False
    trigger = CronTrigger(hour=schedule.hour, minute=schedule.minute)
    if existing:
        sched.reschedule_job(jid, trigger=trigger)
    else:
        sched.add_job(_run_daily, trigger, args=[user_id], id=jid, replace_existing=True)
    return True


def is_armed(user_id: str) -> bool:
    global _scheduler
    if _scheduler is None:
        return False
    return _scheduler.get_job(_job_id(user_id)) is not None


def next_run(user_id: str) -> str | None:
    global _scheduler
    if _scheduler is None:
        return None
    job = _scheduler.get_job(_job_id(user_id))
    return job.next_run_time.isoformat() if job and job.next_run_time else None


def shutdown() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
