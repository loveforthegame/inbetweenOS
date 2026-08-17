"""Onboarding. Five steps, wired to the same services every screen uses. Nothing here
has its own copy of anything."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import current_user, db_session
from app.services import hunt, profile as profile_svc, settings_svc

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


@router.get("/state")
def state(db: Session = Depends(db_session), user: str = Depends(current_user)):
    """Where the user is, so a reload during setup resumes rather than restarting."""
    p = profile_svc.get_or_create(db, user)
    from app.db.models import PipelineRun
    from sqlalchemy import select

    hunted = db.scalar(select(PipelineRun).where(PipelineRun.user_id == user)) is not None
    from app.services import preferences

    return {
        "onboarded": p.onboarded_at is not None,
        "has_profile": bool(p.name and p.email),
        "has_chunks": profile_svc.count_chunks(db, user) > 0,
        "has_chips": len(preferences.list_chips(db, user)) > 0,
        "has_hunted": hunted,
        "brain": settings_svc.brain_status(),
        "gmail": settings_svc.gmail_status(),
        "sources": settings_svc.source_status(db, user),
    }


@router.post("/complete")
def complete(db: Session = Depends(db_session), user: str = Depends(current_user)):
    p = profile_svc.mark_onboarded(db, user)
    return {"onboarded": p.onboarded_at is not None}


@router.post("/seed-companies")
def seed(db: Session = Depends(db_session), user: str = Depends(current_user)):
    """Load the curated list so the first hunt has boards to read."""
    added = hunt.ensure_seed_companies(db, user)
    return {"added": added}
