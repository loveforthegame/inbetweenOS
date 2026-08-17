"""The job kit."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.ai import client
from app.api.deps import current_user, db_session
from app.schemas import GenerateIn, OpenerIn, SteerIn
from app.services import generation, jobs as svc

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}")
def kit(job_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    data = svc.kit(db, user, job_id)
    if data is None:
        raise HTTPException(status_code=404, detail="That role is not in your queue.")
    return data


@router.post("/{job_id}/unhide")
def unhide(job_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    if not svc.unhide(db, user, job_id):
        raise HTTPException(status_code=404, detail="That role is not in your queue.")
    return {"unhidden": job_id}


@router.get("/{job_id}/ats")
def ats(job_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    """The named problem plus the two layout choices. Measured from the uploaded file;
    the model only words it, and the check still runs when there is no model."""
    return generation.ats_check(db, user)


@router.post("/{job_id}/resume")
def generate(
    job_id: int,
    body: GenerateIn,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    try:
        return generation.generate_cv(db, user, job_id, layout=body.layout)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except client.LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{job_id}/resume/{resume_id}/steer")
def steer(
    job_id: int,
    resume_id: int,
    body: SteerIn,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    try:
        return generation.steer_bullet(db, user, resume_id, body.index, body.instruction)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except client.LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{job_id}/resume/{resume_id}/pdf")
def make_pdf(
    job_id: int,
    resume_id: int,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    try:
        return generation.build_pdf(db, user, resume_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/{job_id}/resume/{resume_id}/file")
def download(
    job_id: int,
    resume_id: int,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    path = generation.pdf_path(db, user, resume_id)
    if path is None:
        raise HTTPException(status_code=404, detail="No PDF has been generated for this role yet.")
    return FileResponse(path, media_type="application/pdf", filename=path.name)


@router.post("/{job_id}/opener")
def opener(
    job_id: int,
    body: OpenerIn,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    try:
        return generation.draft_opener(db, user, job_id, rung=body.rung)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except client.LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        # "that rung is a dash" and "your knowledge base is empty" are both sentences
        # the user can act on, not 500s.
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{job_id}/coach")
def coach(job_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    try:
        return generation.coaching(db, user, job_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except client.LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
