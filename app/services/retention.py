"""Retention, export, and delete (B9).

Everything lives in one directory. Delete it and the product is gone, including every
trace of your job search. This module is the in-app version of that.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import (
    Application,
    AuditLog,
    CandidateProfile,
    Company,
    Contact,
    IngestionRun,
    Job,
    JobEmbedding,
    JobRequirement,
    KbChunk,
    Match,
    PipelineRun,
    Preference,
    Resume,
    ResumeTemplate,
    RunSchedule,
    SourceToggle,
    utcnow,
)
from app.services import audit

# Filtered jobs are kept this long so the drawer still explains last week's decisions,
# then removed. Nothing about the user is deleted on a timer, only board noise.
FILTERED_KEEP_DAYS = 45


def list_companies(db: Session, user_id: str) -> list[dict[str, Any]]:
    rows = db.scalars(select(Company).where(Company.user_id == user_id).order_by(Company.name))
    out = []
    for c in rows:
        n = db.scalar(
            select(func.count(Job.id)).where(Job.user_id == user_id, Job.company_id == c.id)
        )
        out.append(
            {
                "id": c.id,
                "name": c.name,
                "ats_kind": c.ats_kind,
                "board_url": c.careers_url,
                "is_startup": c.is_startup,
                "curated": c.curated,
                "jobs": n or 0,
                "has_board": bool(c.ats_kind and c.ats_token),
            }
        )
    return out


def company_summary(db: Session, user_id: str) -> dict[str, Any]:
    rows = list(db.scalars(select(Company).where(Company.user_id == user_id)))
    with_board = [c for c in rows if c.ats_kind and c.ats_token]
    return {
        "total": len(rows),
        "with_board": len(with_board),
        "note": f"{len(with_board)} of {len(rows)} companies on your list publish a board we can read",
    }


def delete_company(db: Session, user_id: str, company_id: int) -> bool:
    c = db.scalar(select(Company).where(Company.user_id == user_id, Company.id == company_id))
    if c is None:
        return False
    audit.record(db, user_id, "company.delete", subject=f"company:{company_id}", detail={"name": c.name})
    db.delete(c)
    db.flush()
    return True


def storage_summary(db: Session, user_id: str) -> dict[str, Any]:
    s = get_settings()

    def n(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    db_bytes = s.db_path.stat().st_size if s.db_path.exists() else 0
    files = list(s.files_dir.glob("*")) if s.files_dir.exists() else []
    return {
        "home": str(s.home),
        "db_bytes": db_bytes,
        "file_count": len(files),
        "file_bytes": sum(f.stat().st_size for f in files if f.is_file()),
        "jobs": n(Job, Job.user_id == user_id),
        "filtered": n(Job, Job.user_id == user_id, Job.filtered_out.is_(True)),
        "chunks": n(KbChunk, KbChunk.user_id == user_id),
        "applications": n(Application, Application.user_id == user_id),
        "audit_rows": n(AuditLog, AuditLog.user_id == user_id),
        "note": "Back it up by copying that folder. Delete it and the product is gone.",
    }


def _rows(db: Session, model, user_id: str) -> list[dict[str, Any]]:
    out = []
    for row in db.scalars(select(model).where(model.user_id == user_id)):
        d = {}
        for col in model.__table__.columns:
            v = getattr(row, col.name)
            if isinstance(v, dt.datetime):
                v = v.isoformat()
            elif isinstance(v, bytes):
                v = f"<{len(v)} bytes>"
            d[col.name] = v
        out.append(d)
    return out


def export_all(db: Session, user_id: str) -> dict[str, Any]:
    models = {
        "profile": CandidateProfile,
        "chunks": KbChunk,
        "preferences": Preference,
        "companies": Company,
        "jobs": Job,
        "matches": Match,
        "resumes": Resume,
        "resume_templates": ResumeTemplate,
        "applications": Application,
        "contacts": Contact,
        "pipeline_runs": PipelineRun,
        "ingestion_runs": IngestionRun,
        "schedule": RunSchedule,
        "source_toggles": SourceToggle,
        "audit_log": AuditLog,
    }
    payload: dict[str, Any] = {
        "exported_at": utcnow().isoformat(),
        "app": "jobseeker-os",
        "version": "1.0.0",
        "user_id": user_id,
    }
    for name, model in models.items():
        payload[name] = _rows(db, model, user_id)
    audit.record(db, user_id, "data.export", subject="all", detail={"tables": len(models)})
    return payload


PURGE_SCOPES = ("filtered", "jobs", "tracker", "knowledge", "everything")


def purge(db: Session, user_id: str, scope: str) -> dict[str, Any]:
    """Deletes and says exactly what it deleted. Never a silent cascade."""
    if scope not in PURGE_SCOPES:
        raise ValueError(f"Choose one of: {', '.join(PURGE_SCOPES)}.")
    removed: dict[str, int] = {}

    def kill(model, *where) -> int:
        n = db.scalar(select(func.count()).select_from(model).where(*where)) or 0
        db.execute(sa_delete(model).where(*where))
        return n

    if scope in ("filtered", "jobs", "everything"):
        job_where = [Job.user_id == user_id]
        if scope == "filtered":
            job_where.append(Job.filtered_out.is_(True))
        job_ids = [j.id for j in db.scalars(select(Job).where(*job_where))]
        if job_ids:
            removed["job_embeddings"] = kill(JobEmbedding, JobEmbedding.job_id.in_(job_ids))
            removed["job_requirements"] = kill(JobRequirement, JobRequirement.job_id.in_(job_ids))
            removed["matches"] = kill(Match, Match.job_id.in_(job_ids))
        removed["jobs"] = kill(Job, *job_where)
        if scope != "filtered":
            removed["ingestion_runs"] = kill(IngestionRun, IngestionRun.user_id == user_id)
            removed["pipeline_runs"] = kill(PipelineRun, PipelineRun.user_id == user_id)

    if scope in ("tracker", "everything"):
        removed["applications"] = kill(Application, Application.user_id == user_id)
        removed["contacts"] = kill(Contact, Contact.user_id == user_id)

    if scope in ("knowledge", "everything"):
        removed["chunks"] = kill(KbChunk, KbChunk.user_id == user_id)
        removed["resumes"] = kill(Resume, Resume.user_id == user_id)
        removed["resume_templates"] = kill(ResumeTemplate, ResumeTemplate.user_id == user_id)

    if scope == "everything":
        removed["preferences"] = kill(Preference, Preference.user_id == user_id)
        removed["companies"] = kill(Company, Company.user_id == user_id)
        removed["source_toggles"] = kill(SourceToggle, SourceToggle.user_id == user_id)
        removed["schedule"] = kill(RunSchedule, RunSchedule.user_id == user_id)
        removed["profile"] = kill(CandidateProfile, CandidateProfile.user_id == user_id)
        # The audit log carries the name, the email and every chunk title and body that
        # was ever added. "Delete everything" that leaves it behind is not everything.
        removed["audit_log"] = kill(AuditLog, AuditLog.user_id == user_id)
        s = get_settings()
        files = 0
        if s.files_dir.exists():
            for f in s.files_dir.glob("*"):
                if f.is_file():
                    f.unlink()
                    files += 1
        removed["files"] = files

    db.flush()
    audit.record(db, user_id, "data.purge", subject=scope, detail=removed)
    return {
        "scope": scope,
        "removed": {k: v for k, v in removed.items() if v},
        "note": "Gone from your machine. There is nowhere else it was kept.",
        # After 'everything' the app is a fresh install again.
        "first_run": scope == "everything",
    }


def sweep_old_filtered(db: Session, user_id: str) -> int:
    cutoff = utcnow() - dt.timedelta(days=FILTERED_KEEP_DAYS)
    old = list(
        db.scalars(
            select(Job).where(
                Job.user_id == user_id,
                Job.filtered_out.is_(True),
                Job.unhidden.is_(False),
                Job.last_seen_at < cutoff,
            )
        )
    )
    for j in old:
        db.delete(j)
    db.flush()
    return len(old)
