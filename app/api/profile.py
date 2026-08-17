"""Profile screen, which absorbs the knowledge base (round 2A: nav is four items)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import db_session, current_user
from app.schemas import ChunkIn, ProfilePatch
from app.services import embeddings, profile as svc, scoring_svc

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("")
def read(db: Session = Depends(db_session), user: str = Depends(current_user)):
    p = svc.get_or_create(db, user)
    template = svc.current_template(db, user)
    return {
        **svc.as_dict(p),
        "chunk_count": svc.count_chunks(db, user),
        # Read from their CV, offered as a suggestion. Never saved behind their back.
        "domains_read": svc.domains_read(db, user),
        "resume": svc.template_dict(db, user, template),
        "search_available": embeddings.available(),
        "search_note": embeddings.unavailable_reason(),
    }


@router.patch("")
def update(patch: ProfilePatch, db: Session = Depends(db_session), user: str = Depends(current_user)):
    p = svc.update(db, user, patch.model_dump(exclude_none=True))
    return {**svc.as_dict(p), "saved": True}


@router.get("/chunks")
def chunks(q: str = "", db: Session = Depends(db_session), user: str = Depends(current_user)):
    total = svc.count_chunks(db, user)
    if not q.strip():
        rows = svc.list_chunks(db, user)
        return {
            "chunks": [svc.chunk_dict(c) for c in rows],
            "total": total,
            "matched": len(rows),
            "searching": False,
            "available": True,
        }
    try:
        scored = embeddings.search_chunks(db, user, q.strip())
    except embeddings.EmbeddingsUnavailable as exc:
        # Honest gap. Not a keyword fallback dressed up as search by meaning.
        return {
            "chunks": [],
            "total": total,
            "matched": 0,
            "searching": True,
            "available": False,
            "note": str(exc),
        }
    return {
        "chunks": [svc.chunk_dict(c, sim) for c, sim in scored],
        "total": total,
        "matched": len(scored),
        "searching": True,
        "available": True,
    }


@router.post("/chunks", status_code=201)
def add_chunk(body: ChunkIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    title = body.title.strip()
    text = body.text.strip()
    if not title and text:
        # One paste box. First line is the title, the rest is the body.
        first, _, rest = text.partition("\n")
        title, body_text = first.strip()[:300], rest.strip()
    else:
        body_text = body.body.strip()
    kind = body.kind
    if text.startswith("http"):
        kind = "repo" if "github.com" in text else "link"
        title = title or text[:200]
    try:
        c = svc.add_chunk(db, user, title=title, body=body_text, tech=body.tech, kind=kind,
                          origin="link" if kind in ("link", "repo") else "manual",
                          origin_ref=text if kind in ("link", "repo") else None)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    scoring_svc.rescore_needed(db, user)
    return svc.chunk_dict(c)


@router.delete("/chunks/{chunk_id}")
def delete_chunk(chunk_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    if not svc.delete_chunk(db, user, chunk_id):
        raise HTTPException(status_code=404, detail="That chunk is already gone.")
    scoring_svc.rescore_needed(db, user)
    return {"deleted": chunk_id, "total": svc.count_chunks(db, user)}


@router.post("/resume", status_code=201)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    from app.services import resume_intake

    data = await file.read()
    try:
        return resume_intake.ingest(db, user, file.filename or "resume", data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/resume/{template_id}/confirm")
def confirm_resume(
    template_id: int,
    body: dict,
    db: Session = Depends(db_session),
    user: str = Depends(current_user),
):
    """Save only the chunks the user kept. Nothing enters the knowledge base before this."""
    from app.services import resume_intake

    try:
        return resume_intake.confirm(db, user, template_id, body.get("chunks") or [])
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
