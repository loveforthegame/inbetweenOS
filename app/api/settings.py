"""Settings: sources, when it runs, the brain. Plus retention and export (B9)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import current_user, db_session
from app.schemas import CompanyIn, DailyIn, ToggleIn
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
        "companies": retention.company_summary(db, user),
        "storage": retention.storage_summary(db, user),
    }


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
        headers={"Content-Disposition": 'attachment; filename="jobseeker-os-export.json"'},
    )


@router.post("/purge")
def purge(scope: str = "jobs", db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        return retention.purge(db, user, scope)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
