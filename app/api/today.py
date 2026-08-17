"""Today: the command bar, the chips, the one ranked queue, the filtered drawer."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user, db_session
from app.schemas import ChipIn, ChipsIn, CompileIn, UnblockIn
from app.services import hunt, hunt_run, jobs as svc, preferences, scoring_svc, unblock

router = APIRouter(prefix="/api", tags=["today"])


@router.get("/today")
def today(db: Session = Depends(db_session), user: str = Depends(current_user)):
    return svc.today(db, user)


@router.post("/chips/compile")
def compile_sentence(body: CompileIn):
    """Sentence to chips. Nothing runs: the user sees them before anything is saved."""
    return {"chips": preferences.compile_sentence(body.sentence), "sentence": body.sentence}


@router.get("/chips")
def chips(db: Session = Depends(db_session), user: str = Depends(current_user)):
    return {"chips": [preferences.chip_dict(c) for c in preferences.list_chips(db, user)]}


@router.put("/chips")
def save_chips(body: ChipsIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    rows = preferences.replace_all(
        db, user, [c.model_dump() for c in body.chips], sentence=body.sentence
    )
    # Criteria changed, so every stored score is stale. Rescored in one place.
    scoring_svc.rescore_needed(db, user)
    return {"chips": [preferences.chip_dict(r) for r in rows]}


@router.post("/chips", status_code=201)
def add_chip(body: ChipIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    """Add ONE filter without destroying the others. Saving the compiled set replaces
    everything, which is right for a whole sentence and wrong for "also, no consulting"."""
    try:
        row = preferences.add_chip(db, user, body.kind, body.label, body.value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    scoring_svc.rescore_needed(db, user)
    return preferences.chip_dict(row)


@router.delete("/chips/{chip_id}")
def remove_chip(chip_id: int, db: Session = Depends(db_session), user: str = Depends(current_user)):
    if not preferences.remove_chip(db, user, chip_id):
        raise HTTPException(status_code=404, detail="That chip is already gone.")
    scoring_svc.rescore_needed(db, user)
    return {"removed": chip_id}


@router.post("/unblock")
def apply_unblock(body: UnblockIn, db: Session = Depends(db_session), user: str = Depends(current_user)):
    """Make the one chip change the empty queue offered.

    No hunt is needed. Changing a chip re-runs the door over every job already stored, so
    the ones this admits are back in the queue by the time this returns.
    """
    try:
        changed = unblock.apply(db, user, body.key)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"changed": changed, **svc.today(db, user)}


@router.post("/hunt")
def run_hunt(db: Session = Depends(db_session), user: str = Depends(current_user)):
    return hunt.run(db, user)


@router.get("/hunt/progress")
def hunt_progress():
    """What the hunt is doing right now, read while it runs.

    The hunt itself holds this open on another thread. Everything here was written by
    the code that finished the thing it describes, so a row saying a board answered
    means that board answered.
    """
    live = hunt_run.current()
    if live is None:
        return {"running": False, "elapsed": 0, "sources": [], "phase": "idle"}
    return live.snapshot()


@router.post("/hunt/cancel")
def cancel_hunt():
    """Stop at the next checkpoint and keep everything already found."""
    return {"stopping": hunt_run.cancel_current()}
