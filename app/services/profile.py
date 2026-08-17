"""Profile and the knowledge base. One implementation per action, called by the API
today and by Alfred's tools in v1.1.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CandidateProfile, KbChunk, Resume, ResumeTemplate, utcnow
from app.services import audit

DEFAULT_AVATAR = {"skin": 1, "hair": 1, "glasses": 1, "shirt": 0, "mouth": 0}

CHUNK_KINDS = ("work", "project", "edu", "link", "repo")


def get_or_create(db: Session, user_id: str) -> CandidateProfile:
    row = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if row is None:
        row = CandidateProfile(user_id=user_id, role_families=[], avatar=dict(DEFAULT_AVATAR))
        db.add(row)
        db.flush()
    return row


def as_dict(p: CandidateProfile) -> dict[str, Any]:
    from app.ingestion import domains as domains_mod

    return {
        "name": p.name or "",
        "email": p.email or "",
        "college": p.college or "",
        "experience_band": p.experience_band or "",
        "role_families": list(p.role_families or []),
        "domains": list(p.domains or []),
        "domains_avoid": list(p.domains_avoid or []),
        # The same lists in words a person would use. Typed back in, they parse to the
        # same keys, so the screen never has to know what a key looks like.
        "domains_text": domains_mod.labels(list(p.domains or [])),
        "domains_avoid_text": domains_mod.labels(list(p.domains_avoid or [])),
        "avatar": dict(p.avatar or DEFAULT_AVATAR),
        "onboarded": p.onboarded_at is not None,
    }


def domains_read(db: Session, user_id: str) -> list[str]:
    """The kinds of company read out of the user's own CV. A suggestion, never saved:
    what they type wins over what we read.

    The whole CV, not the chunks. A chunk is an outcome, "lifted trial to paid conversion
    from 29% to 36%", and outcomes do not say what the company sold. The line that does is
    the header, "AI content generation SaaS for SMBs and e-commerce brands", and it is in
    the document but never in a chunk. Reading chunks returned nothing at all for a real
    CV, so the whole domain factor sat unavailable for the person it was built for.

    It is also the more symmetric read: the job side gets the whole ad, so the person side
    gets the whole CV.
    """
    from app.ingestion import domains as domains_mod

    tpl = current_template(db, user_id)
    text = (tpl.raw_text if tpl else "") or ""
    if not text.strip():
        # No upload yet. Their typed chunks are all there is.
        text = " ".join(f"{c.title} {c.body}" for c in list_chunks(db, user_id) if c.kind == "work")
    return domains_mod.read(text)


EDITABLE = (
    "name", "email", "college", "experience_band", "role_families",
    "domains", "domains_avoid", "avatar",
)

# Editing one of these changes what every stored score means. Editing a name does not.
# Without this, typing "fintech" into Rather not saved the answer and changed nothing on
# screen, which reads as a control that does not work.
SCORING_FIELDS = frozenset({"experience_band", "role_families", "domains", "domains_avoid"})


def update(db: Session, user_id: str, patch: dict[str, Any]) -> CandidateProfile:
    from app.ingestion import domains as domains_mod

    p = get_or_create(db, user_id)
    changed = {}
    for field in EDITABLE:
        if field in patch and patch[field] is not None:
            value = patch[field]
            if field in ("domains", "domains_avoid"):
                # Whatever they typed, stored as the same keys the job side reads. Both
                # sides of the comparison have to speak one vocabulary.
                value = domains_mod.parse_list(" · ".join(str(v) for v in value))
            setattr(p, field, value)
            changed[field] = value
    if changed:
        db.flush()
        audit.record(db, user_id, "profile.update", subject="profile", detail=changed)
        if SCORING_FIELDS & set(changed):
            # Same rule the chips already follow: nothing on a screen may be a decision
            # computed against criteria the user has since edited. Imported here because
            # scoring_svc reads this module.
            from app.services import scoring_svc

            scoring_svc.score_all(db, user_id)
    return p


def mark_onboarded(db: Session, user_id: str) -> CandidateProfile:
    p = get_or_create(db, user_id)
    if p.onboarded_at is None:
        p.onboarded_at = utcnow()
        db.flush()
        audit.record(db, user_id, "onboarding.complete", subject="profile")
    return p


# --------------------------------------------------------------------------- chunks


def chunk_dict(c: KbChunk, sim: float | None = None) -> dict[str, Any]:
    d = {
        "id": c.id,
        "kind": c.kind,
        "title": c.title,
        "body": c.body,
        "tech": c.tech,
        "origin": c.origin,
        "origin_ref": c.origin_ref,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }
    if sim is not None:
        d["similarity"] = round(sim, 2)
    return d


def list_chunks(db: Session, user_id: str) -> list[KbChunk]:
    return list(
        db.scalars(
            select(KbChunk).where(KbChunk.user_id == user_id).order_by(KbChunk.created_at.desc(), KbChunk.id.desc())
        )
    )


def count_chunks(db: Session, user_id: str) -> int:
    return len(list_chunks(db, user_id))


def add_chunk(
    db: Session,
    user_id: str,
    *,
    title: str,
    body: str = "",
    tech: str = "",
    kind: str = "work",
    origin: str = "manual",
    origin_ref: str | None = None,
    resume_id: int | None = None,
    embed: bool = True,
) -> KbChunk:
    title = (title or "").strip()
    if not title:
        raise ValueError("A chunk needs something in it. Paste text, a link, or a repo.")
    if kind not in CHUNK_KINDS:
        kind = "work"
    c = KbChunk(
        user_id=user_id,
        kind=kind,
        title=title[:300],
        body=(body or "").strip(),
        tech=(tech or "").strip()[:300],
        origin=origin,
        origin_ref=origin_ref,
        resume_id=resume_id,
    )
    db.add(c)
    db.flush()
    if embed:
        from app.services import embeddings

        embeddings.embed_chunk(db, c)
    audit.record(
        db,
        user_id,
        "chunk.add",
        subject=f"chunk:{c.id}",
        detail={"title": c.title, "origin": origin},
        undo={"action": "chunk.delete", "chunk_id": c.id},
    )
    return c


def delete_chunk(db: Session, user_id: str, chunk_id: int) -> bool:
    c = db.scalar(select(KbChunk).where(KbChunk.user_id == user_id, KbChunk.id == chunk_id))
    if c is None:
        return False
    audit.record(
        db,
        user_id,
        "chunk.delete",
        subject=f"chunk:{chunk_id}",
        detail={"title": c.title, "body": c.body, "tech": c.tech, "kind": c.kind},
    )
    db.delete(c)
    db.flush()
    return True


# --------------------------------------------------------------------------- resume file


def current_template(db: Session, user_id: str) -> ResumeTemplate | None:
    return db.scalar(
        select(ResumeTemplate)
        .where(ResumeTemplate.user_id == user_id)
        .order_by(ResumeTemplate.created_at.desc(), ResumeTemplate.id.desc())
    )


def template_dict(db: Session, user_id: str, t: ResumeTemplate | None) -> dict[str, Any] | None:
    if t is None:
        return None
    from_file = len(
        [c for c in list_chunks(db, user_id) if c.origin == "upload" and c.origin_ref == t.filename]
    )
    return {
        "id": t.id,
        "filename": t.filename,
        "chunks_from_file": from_file,
        "columns": t.columns,
        "font_kind": t.font_kind,
        "section_order": list(t.section_order or []),
        "date_format": t.date_format,
        "bullet_style": t.bullet_style,
        "ats_problem": t.ats_problem,
        "uploaded_at": t.created_at.isoformat() if t.created_at else None,
    }


def latest_resume(db: Session, user_id: str, job_id: int) -> Resume | None:
    return db.scalar(
        select(Resume)
        .where(Resume.user_id == user_id, Resume.job_id == job_id)
        .order_by(Resume.created_at.desc(), Resume.id.desc())
    )


def days_since(when: dt.datetime | None) -> int | None:
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return (utcnow() - when).days
