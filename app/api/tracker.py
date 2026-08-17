"""The tracker. Nothing on this board moves without a click."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai import client
from app.api.deps import current_user, db_session
from app.schemas import ApplicationIn, BumpSentIn, ClassifyIn, MoveIn
from app.services import applications as svc

router = APIRouter(prefix="/api", tags=["tracker"])


@router.get("/tracker")
def board(db: Session = Depends(db_session), user: str = Depends(current_user)):
    return svc.board(db, user)


@router.post("/applications", status_code=201)
def log(body: ApplicationIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        row, created = svc.log_application(
            db,
            user,
            job_id=body.job_id,
            title=body.title,
            company_name=body.company_name,
            channel=body.channel,
            channel_note=body.channel_note,
            contact_id=body.contact_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"card": svc.card_dict(row), "created": created}


@router.patch("/applications/{application_id}")
def move(
    application_id: int,
    body: MoveIn,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    try:
        row = svc.move(db, user, application_id, body.status, expected_version=body.version)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"card": svc.card_dict(row)}


@router.delete("/applications/{application_id}")
def remove(application_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    if not svc.delete(db, user, application_id):
        raise HTTPException(status_code=404, detail="That card is already gone.")
    return {"deleted": application_id}


@router.get("/applications/{application_id}/bump")
def bump_draft(application_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        return svc.draft_bump(db, user, application_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/applications/{application_id}/bump")
def bump_sent(
    application_id: int,
    body: BumpSentIn,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    """You send it. This records that you did, so the one-bump rule can hold."""
    try:
        row = svc.mark_bump_sent(db, user, application_id, body.text)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"card": svc.card_dict(row)}


@router.post("/tracker/classify")
def classify(body: ClassifyIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    from app.services import replies

    try:
        return replies.classify(db, user, body.text, application_id=body.application_id)
    except client.LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/tracker/accept")
def accept(body: dict, db: Session = Depends(db_session), user: str = Depends(current_user)):
    """Confirming a proposed move. The classification suggested it; this is the click."""
    from app.services import replies

    try:
        return replies.accept(
            db, user,
            int(body["application_id"]),
            str(body["status"]),
            body.get("version"),
            record_reply=bool(body.get("reply", True)),
        )
    except (KeyError, TypeError):
        raise HTTPException(status_code=422, detail="That proposal is missing a card or a status.")
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
