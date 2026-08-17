"""Today and the job kit, read side.

No filtering happens here. Hard rule 5 means the door already decided; this module
reads `filtered_out` and prints what it finds. If you ever see a `WHERE` clause in here
that re-judges relevance, that rule has been broken.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Application, Company, Job, Match, PipelineRun, Resume, utcnow
from app.scoring import explain
from app.services import applications as app_svc
from app.services import preferences, profile as profile_svc, settings_svc, unblock, ways_in


def _age_days(when: dt.datetime | None) -> int | None:
    if when is None:
        return None
    w = when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc)
    return max(0, (utcnow() - w).days)


def _posted_label(job: Job) -> str:
    d = _age_days(job.posted_at)
    if d is None:
        return "posted date not stated"
    if d == 0:
        return "posted today"
    if d == 1:
        return "posted yesterday"
    return f"posted {d}d ago"


def queue_row(db: Session, job: Job, match: Match | None) -> dict[str, Any]:
    company = db.get(Company, job.company_id) if job.company_id else None
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company_name,
        "logo": (company.logo_key if company else None) or job.source_logo,
        "source_logo": job.source_logo,
        "location": job.location,
        "pay": job.pay_text or "pay not stated",
        "source": job.source,
        "source_url": job.source_url,
        "apply_url": job.apply_url,
        "is_startup": job.is_startup,
        "posted": _posted_label(job),
        # Old postings are often filled postings, so age is shown on every row and
        # marked once it is past a fortnight.
        "age_days": _age_days(job.posted_at),
        "stale": (_age_days(job.posted_at) or 0) > 14,
        "score": match.score if match else None,
        "why": match.why if match else "",
        "factors_summary": explain.why_summary(match.factors) if match else "",
        "flags": list(job.flags or []),
    }


def today(db: Session, user_id: str) -> dict[str, Any]:
    prof = profile_svc.get_or_create(db, user_id)
    rows = db.execute(
        select(Job, Match)
        .join(Match, (Match.job_id == Job.id) & (Match.user_id == Job.user_id), isouter=True)
        .where(Job.user_id == user_id, Job.filtered_out.is_(False))
    ).all()
    queue = [queue_row(db, j, m) for j, m in rows]
    queue.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0), r["title"]))

    filtered_rows = list(
        db.scalars(
            select(Job)
            .where(Job.user_id == user_id, Job.filtered_out.is_(True))
            .order_by(Job.first_seen_at.desc())
        )
    )
    filtered = [
        {
            "id": j.id,
            "company": j.company_name,
            "title": j.title,
            # Hard rule 3: there is no path that stores a filtered job without one.
            "reason": j.filtered_reason or "filtered, and the reason was not recorded",
            "source_url": j.source_url,
        }
        for j in filtered_rows
    ]

    runs = list(
        db.scalars(
            select(PipelineRun)
            .where(PipelineRun.user_id == user_id)
            .order_by(PipelineRun.started_at.desc())
        )
    )
    last_run = runs[0] if runs else None
    total_seen = (last_run.fetched if last_run else 0)

    due = app_svc.bumps_due(db, user_id)
    return {
        "profile": profile_svc.as_dict(prof),
        "chips": [preferences.chip_dict(c) for c in preferences.list_chips(db, user_id)],
        "queue": queue,
        "filtered": filtered,
        "counts": {
            "queue": len(queue),
            "filtered": len(filtered),
            "fetched": total_seen,
            "bumps_due": len(due),
        },
        "digest": _digest(prof, len(queue), len(filtered), total_seen, len(due), last_run, len(runs)),
        "due": [
            {
                "application_id": a.id,
                "company": a.company_name,
                "title": a.title,
                "quiet_days": _age_days(a.last_contact_at or a.applied_at),
            }
            for a in due
        ],
        "sources": settings_svc.source_status(db, user_id),
        "last_hunt": last_run.started_at.isoformat() if last_run else None,
        "hunted_ever": last_run is not None,
        # Only when the queue is empty and something was actually rejected. A hunt that
        # worked does not need advice, and computing this costs a pass over the rejects.
        "unblock": (
            unblock.suggestions(db, user_id, prof.experience_band or "")
            if not queue and filtered
            else []
        ),
    }


def _digest(prof, queue_n: int, filtered_n: int, fetched: int, bumps: int, last_run,
            run_count: int = 0) -> dict[str, Any]:
    """Real counts, from the rows that exist. Never a remembered sentence."""
    name = (prof.name or "").split(" ")[0]
    if last_run is None:
        return {
            "headline": "Nothing hunted yet.",
            "body": "Press Hunt now and the first queue fills from your own sources.",
            "first_run": True,
        }
    # "First queue done." belongs on the user's FIRST completed hunt, which is what the
    # demo shows. An earlier version keyed it on the queue being empty, so the one
    # sentence celebrating a first result only ever appeared when there was no result.
    first = run_count <= 1
    lead = "First queue done." if first else (f"Morning, {name}." if name else "Morning.")
    bits = [f"{fetched} seen", f"{queue_n} worth your time", f"{filtered_n} filtered with reasons"]
    if bumps:
        bits.append(f"{bumps} bump{'s' if bumps != 1 else ''} due")
    return {"headline": lead, "body": " · ".join(bits), "first_run": False}


# --------------------------------------------------------------------------- job kit


def kit(db: Session, user_id: str, job_id: int) -> dict[str, Any] | None:
    job = db.scalar(select(Job).where(Job.user_id == user_id, Job.id == job_id))
    if job is None:
        return None
    match = db.scalar(select(Match).where(Match.user_id == user_id, Match.job_id == job.id))
    prof = profile_svc.get_or_create(db, user_id)
    rungs = ways_in.build(db, user_id, job, college=prof.college or "")
    ways_in.persist(db, user_id, job, rungs)

    resume = db.scalar(
        select(Resume)
        .where(Resume.user_id == user_id, Resume.job_id == job.id)
        .order_by(Resume.created_at.desc(), Resume.id.desc())
    )
    template = profile_svc.current_template(db, user_id)
    applied = db.scalar(select(Application).where(Application.user_id == user_id, Application.job_id == job.id))

    return {
        "job": {
            **queue_row(db, job, match),
            "description": job.description,
            "seniority": job.seniority,
            "role_family": job.role_family,
            "years": [job.years_min, job.years_max],
            "filtered_out": job.filtered_out,
            "filtered_reason": job.filtered_reason,
            "tags": _tags(job),
        },
        "score": match.score if match else None,
        "factors": match.factors if match else {"factors": [], "total": 0},
        "why_summary": explain.why_summary(match.factors) if match else "",
        "ways_in": rungs,
        # Coaching is gated to startup roles. The gate lives here, not in the prompt.
        "coaching_available": bool(job.is_startup),
        "resume": _resume_dict(resume, template),
        "template": profile_svc.template_dict(db, user_id, template),
        "chunk_count": profile_svc.count_chunks(db, user_id),
        "application": {"id": applied.id, "status": applied.status} if applied else None,
    }


def _tags(job: Job) -> list[dict[str, str]]:
    tags = []
    if job.is_startup:
        tags.append({"kind": "info", "text": "startup"})
    d = _age_days(job.posted_at)
    if d is not None and d <= 14:
        tags.append({"kind": "good", "text": f"live · {_posted_label(job)}"})
    elif d is not None:
        tags.append({"kind": "plain", "text": _posted_label(job)})
    if job.apply_url and job.apply_url != job.source_url:
        tags.append({"kind": "plain", "text": "direct apply link"})
    for f in job.flags or []:
        tags.append({"kind": "warn", "text": f})
    return tags


def _resume_dict(r: Resume | None, template: Any = None) -> dict[str, Any] | None:
    if r is None:
        return None
    from app.services import cv_doc, pdf as pdf_svc

    # The page as it will be printed: their sections, their jobs, the new lines under the
    # job they belong to. Composed from what is already stored, so opening the kit never
    # calls the model.
    structure = (template.structure if template is not None else None) or {"sections": []}
    return {
        "id": r.id,
        "layout": r.layout,
        "bullets": list(r.bullets or []),
        "rejected": list(r.rejected or []),
        "document": cv_doc.compose(structure, list(r.bullets or []), layout=r.layout),
        "ats_rules": pdf_svc.ATS_RULES,
        "pdf_ready": bool(r.pdf_path),
        "readback_ok": r.readback_ok,
        "readback_note": r.readback_note,
        "model_used": r.model_used,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def unhide(db: Session, user_id: str, job_id: int) -> bool:
    """Put a filtered job back in the queue. The user's click outranks our filter, and
    a later hunt must not re-hide it."""
    from app.services import audit, scoring_svc

    job = db.scalar(select(Job).where(Job.user_id == user_id, Job.id == job_id))
    if job is None:
        return False
    reason = job.filtered_reason
    job.filtered_out = False
    job.filtered_reason = None
    job.unhidden = True
    db.flush()
    scoring_svc.score_job(db, user_id, job)
    audit.record(
        db, user_id, "job.unhide", subject=f"job:{job_id}", detail={"was": reason},
        undo={"action": "job.rehide", "job_id": job_id, "reason": reason},
    )
    return True
