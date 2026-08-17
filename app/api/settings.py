"""Settings: sources, when it runs, the brain. Plus retention and export (B9)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import current_user, db_session
from app.schemas import ApiKeyIn, CompanyIn, DailyIn, GmailKeyIn, ToggleIn
from app.services import hunt, retention, scheduler, settings_svc as svc

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def read(db: Session = Depends(db_session), user: str = Depends(current_user)):
    schedule = svc.get_schedule(db, user)
    return {
        "sources": svc.source_status(db, user),
        "schedule": {
            "daily_enabled": schedule.daily_enabled,
            "hour": schedule.hour,
            "minute": schedule.minute,
            "armed": scheduler.is_armed(user),
            "next_run": scheduler.next_run(user),
            "last_run": schedule.last_run_at.isoformat() if schedule.last_run_at else None,
        },
        "brain": svc.brain_status(),
        "gmail": svc.gmail_status(),
        "companies": retention.company_summary(db, user),
        "storage": retention.storage_summary(db, user),
    }


@router.post("/brain/check")
def brain_check():
    """One real call to Claude. The only thing that may turn the badge green."""
    from app.ai import client

    result = client.check()
    return {"brain": svc.brain_status(), "check": result}


@router.put("/brain/key")
def save_key(body: ApiKeyIn):
    """Save a pasted key, but only if it works.

    Testing before keeping it is the point. A key that is saved and then silently refused
    on the first real call is worse than no key, because the screen says connected.
    """
    from app.ai import client
    from app.services import secrets

    key = (body.key or "").strip()
    if not key:
        raise HTTPException(status_code=422, detail="Paste the key first.")

    previous = secrets.get_api_key()
    secrets.set_api_key(key)
    result = client.check()
    if not result["ok"]:
        # Put back whatever was there. A failed paste must not cost someone the key that
        # was already working.
        if previous:
            secrets.set_api_key(previous)
        else:
            secrets.clear_api_key()
        raise HTTPException(status_code=422, detail=result["error"])
    return {"brain": svc.brain_status(), "check": result}


@router.delete("/brain/key")
def remove_key():
    from app.services import secrets

    removed = secrets.clear_api_key()
    return {"brain": svc.brain_status(), "removed": removed}


@router.post("/gmail/check")
def gmail_check():
    """One real sign in to Gmail. The only thing that may turn this badge green."""
    from app.connectors import gmail

    result = gmail.check()
    return {"gmail": svc.gmail_status(), "check": result}


@router.put("/gmail/key")
def save_gmail(body: GmailKeyIn):
    """Save an address and app password, but only if they actually sign in.

    Same shape as the Claude key above, for the same reason. A saved password that is
    refused on the first hunt is worse than none, because the screen says connected and the
    hunt quietly loses two boards.
    """
    from app.connectors import gmail
    from app.services import secrets

    user = (body.user or "").strip()
    password = secrets.normalise_app_password(body.password)
    if not user or not password:
        raise HTTPException(status_code=422, detail="Type your Gmail address and the 16 letter password.")

    previous_user, previous_password = secrets.get_gmail()
    secrets.set_gmail(user, password)
    result = gmail.check()
    if not result["ok"]:
        # Put back whatever worked before. A failed paste must not cost someone the
        # connection they already had.
        if previous_user and previous_password:
            secrets.set_gmail(previous_user, previous_password)
        else:
            secrets.clear_gmail()
        raise HTTPException(status_code=422, detail=result["error"])
    return {"gmail": svc.gmail_status(), "check": result}


@router.delete("/gmail/key")
def remove_gmail():
    from app.connectors import gmail
    from app.services import secrets

    removed = secrets.clear_gmail()
    gmail.LAST_CHECK.clear()
    return {"gmail": svc.gmail_status(), "removed": removed}


@router.patch("/sources")
def toggle(body: ToggleIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        svc.set_toggle(db, user, body.source, body.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"sources": svc.source_status(db, user)}


@router.patch("/daily")
def daily(body: DailyIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    row = svc.set_daily(db, user, body.enabled, body.hour, body.minute)
    return {
        "daily_enabled": row.daily_enabled,
        "hour": row.hour,
        "minute": row.minute,
        "armed": scheduler.is_armed(user),
        "next_run": scheduler.next_run(user),
    }


@router.post("/companies", status_code=201)
def add_company(body: CompanyIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        return hunt.add_company(db, user, body.name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/companies")
def companies(db: Session = Depends(db_session), user: str = Depends(current_user)):
    return {"companies": retention.list_companies(db, user)}


@router.delete("/companies/{company_id}")
def remove_company(company_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    if not retention.delete_company(db, user, company_id):
        raise HTTPException(status_code=404, detail="That company is already off your list.")
    return {"deleted": company_id}


@router.get("/export")
def export(db: Session = Depends(db_session), user: str = Depends(current_user)):
    """Everything, as JSON. It is your data and it lives on your machine."""
    return JSONResponse(
        retention.export_all(db, user),
        headers={"Content-Disposition": 'attachment; filename="inbetween-export.json"'},
    )


@router.post("/purge")
def purge(scope: str = "jobs", db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        return retention.purge(db, user, scope)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
