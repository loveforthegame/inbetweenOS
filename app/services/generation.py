"""Generation: CV bullets, the ATS choice, the PDF, the opener, the coaching card.

The traceability rule is enforced HERE, in code, not only in the prompt. Anything the
model writes goes through `verify.verify_all` before it is stored, and a rejected
bullet keeps its reason so the page can show it.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import ats as ai_ats
from app.ai import client
from app.ai import generate_cv as ai_cv
from app.ai import opener as ai_opener
from app.config import get_settings
from app.db.models import Job, Resume, utcnow
from app.services import audit, pdf as pdf_svc, profile as profile_svc, verify, ways_in

LAYOUTS = ("mirror", "safe")


def _job(db: Session, user_id: str, job_id: int) -> Job:
    job = db.scalar(select(Job).where(Job.user_id == user_id, Job.id == job_id))
    if job is None:
        raise LookupError("That role is not in your queue.")
    return job


def _chunks(db: Session, user_id: str) -> list[dict[str, Any]]:
    return [profile_svc.chunk_dict(c) for c in profile_svc.list_chunks(db, user_id)]


def ats_check(db: Session, user_id: str) -> dict[str, Any]:
    """The named problem plus the two layout choices. Mirroring your own CV stays
    selected until you change it."""
    tpl = profile_svc.current_template(db, user_id)
    if tpl is None:
        return {
            "problem": None,
            "safe": "Upload your CV and generated ones will mirror its layout instead of a house style.",
            "recommend": "mirror",
            "has_template": False,
        }
    assessed = ai_ats.assess(profile_svc.template_dict(db, user_id, tpl) or {})
    return {**assessed, "has_template": True}


def generate_cv(db: Session, user_id: str, job_id: int, *, layout: str = "mirror") -> dict[str, Any]:
    if layout not in LAYOUTS:
        raise ValueError(f"Layout is one of: {', '.join(LAYOUTS)}.")
    job = _job(db, user_id, job_id)
    chunks = _chunks(db, user_id)
    if not chunks:
        raise ValueError(
            "There is nothing in your knowledge base yet, so there is nothing a CV may claim. "
            "Add a chunk or upload your CV first."
        )

    drafted = ai_cv.write_bullets(
        job_title=job.title, company=job.company_name, description=job.description, chunks=chunks
    )
    accepted, rejected = verify.verify_all(drafted["bullets"], chunks)

    tpl = profile_svc.current_template(db, user_id)
    row = Resume(
        user_id=user_id,
        job_id=job.id,
        template_source=tpl.id if tpl else None,
        layout=layout,
        bullets=accepted,
        rejected=rejected,
        model_used=drafted["model"],
    )
    db.add(row)
    db.flush()
    audit.record(
        db, user_id, "resume.generate", subject=f"resume:{row.id}", model=drafted["model"],
        detail={
            "job": job.title, "company": job.company_name, "layout": layout,
            "accepted": len(accepted), "rejected": len(rejected),
        },
    )
    return {
        "resume_id": row.id,
        "layout": layout,
        "bullets": accepted,
        "rejected": rejected,
        "left_out": drafted["left_out"],
        "model": drafted["model"],
        "ats": ats_check(db, user_id),
        "template": profile_svc.template_dict(db, user_id, tpl),
        "rule": (
            "Every bullet is built from something already in your knowledge base and traced "
            "back to it. Anything the model cannot trace, and any number it invents, is "
            "thrown away before the page is made."
        ),
    }


def steer_bullet(db: Session, user_id: str, resume_id: int, index: int, instruction: str) -> dict[str, Any]:
    """Re-steer one line without regenerating the page."""
    row = db.scalar(select(Resume).where(Resume.user_id == user_id, Resume.id == resume_id))
    if row is None:
        raise LookupError("That CV is no longer here. Generate it again.")
    bullets = list(row.bullets or [])
    if not 0 <= index < len(bullets):
        raise ValueError("That line is not on this CV.")
    if not (instruction or "").strip():
        raise ValueError("Say what to change.")

    chunks = _chunks(db, user_id)
    result = ai_cv.steer(bullet=bullets[index]["text"], instruction=instruction, chunks=chunks)
    if result["refused"] or not result["bullet"]:
        return {
            "changed": False,
            "reason": result["refused"] or "The rewrite came back empty, so nothing was changed.",
            "bullets": bullets,
        }

    check = verify.verify_bullet(result["bullet"], chunks)
    if not check.ok:
        # The rewrite left the knowledge base. It is refused, and the old line stands.
        return {"changed": False, "reason": check.reason, "bullets": bullets}

    bullets[index] = {"text": result["bullet"].strip(), "traces_to": check.traced_to, "verified": True}
    row.bullets = bullets
    row.pdf_path = None  # the file on disk no longer matches the text
    row.readback_ok = None
    row.readback_note = None
    db.flush()
    audit.record(
        db, user_id, "resume.steer", subject=f"resume:{resume_id}", model=result["model"],
        detail={"index": index, "instruction": instruction[:200]},
    )
    return {"changed": True, "bullets": bullets, "model": result["model"]}


def build_pdf(db: Session, user_id: str, resume_id: int) -> dict[str, Any]:
    row = db.scalar(select(Resume).where(Resume.user_id == user_id, Resume.id == resume_id))
    if row is None:
        raise LookupError("That CV is no longer here. Generate it again.")
    if not row.bullets:
        raise ValueError("Nothing on this CV traced back to your knowledge base, so there is no page to make.")

    job = db.get(Job, row.job_id) if row.job_id else None
    prof = profile_svc.get_or_create(db, user_id)
    template = None
    if row.template_source:
        from app.db.models import ResumeTemplate

        t = db.get(ResumeTemplate, row.template_source)
        template = profile_svc.template_dict(db, user_id, t)

    s = get_settings()
    s.ensure_dirs()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", f"{prof.name or 'cv'}-{job.company_name if job else 'role'}").strip("-").lower()
    path = s.files_dir / f"cv-{slug}-{row.id}.pdf"

    pdf_svc.build(
        path,
        name=prof.name or "",
        email=prof.email or "",
        college=prof.college or "",
        role_line=f"For {job.title} at {job.company_name}" if job else "",
        bullets=list(row.bullets),
        template=template,
        layout=row.layout,
    )

    # Read it back. Deterministic first, model second.
    text = pdf_svc.read_back(path)
    missing = pdf_svc.bullets_present(text, list(row.bullets))
    note_parts = []
    ok = not missing
    if missing:
        note_parts.append(f"{len(missing)} line(s) did not survive the render.")

    model_used = None
    if text:
        try:
            checked = ai_cv.readback(
                pdf_text=text,
                job_title=job.title if job else "",
                company=job.company_name if job else "",
            )
            model_used = checked.get("model")
            if checked.get("note"):
                note_parts.append(checked["note"])
            for problem in checked.get("problems") or []:
                note_parts.append(problem)
            # A verdict of "not ok" with nothing to point at is not a finding, it is a
            # model being cautious. Showing a red flag next to "everything is intact"
            # is worse than showing neither: the user cannot act on a contradiction.
            if checked.get("ok") is False and (checked.get("note") or checked.get("problems")):
                ok = False
        except client.LLMUnavailable as exc:
            note_parts.append(
                f"Read back and checked line by line on this machine. The model read could not run: {exc}"
            )
    else:
        note_parts.append("The file could not be re-opened to check, so nothing is claimed about it.")
        ok = None

    row.pdf_path = str(path)
    row.readback_ok = ok
    row.readback_note = " ".join(note_parts)[:600] or "Every line came back out of the file intact."
    db.flush()
    audit.record(
        db, user_id, "resume.pdf", subject=f"resume:{resume_id}", model=model_used,
        detail={"path": str(path), "readback_ok": ok, "missing": missing[:3]},
    )
    return {
        "resume_id": row.id,
        "download_url": f"/api/jobs/{row.job_id}/resume/{row.id}/file",
        "readback_ok": ok,
        "readback_note": row.readback_note,
        "missing": missing,
        "pages": 1,
        "model": model_used,
    }


def pdf_path(db: Session, user_id: str, resume_id: int) -> Path | None:
    row = db.scalar(select(Resume).where(Resume.user_id == user_id, Resume.id == resume_id))
    if row is None or not row.pdf_path:
        return None
    p = Path(row.pdf_path)
    return p if p.exists() else None


def draft_opener(db: Session, user_id: str, job_id: int, *, rung: int = 1) -> dict[str, Any]:
    job = _job(db, user_id, job_id)
    prof = profile_svc.get_or_create(db, user_id)
    chunks = _chunks(db, user_id)
    rungs = ways_in.build(db, user_id, job, college=prof.college or "")
    target = next((r for r in rungs if r["rung"] == rung), rungs[0])
    if target["action"] == "none":
        raise ValueError(
            f"There is no verified path at rung {rung}, so there is nobody to write to. "
            "Pick a rung that is not a dash."
        )
    who = target["who"]
    result = ai_opener.draft(
        job_title=job.title,
        company=job.company_name,
        description=job.description,
        chunks=chunks,
        to_who=who,
        candidate_name=prof.name or "",
    )
    audit.record(
        db, user_id, "opener.draft", subject=f"job:{job_id}", model=result["model"],
        detail={"rung": rung, "to": who, "chars": result["chars"]},
    )
    return {
        **result,
        "to": who,
        "to_value": target["value"],
        "confidence": target["confidence"],
        "note": "drafted from your verified knowledge base only · you send it, never us",
    }


def coaching(db: Session, user_id: str, job_id: int) -> dict[str, Any]:
    job = _job(db, user_id, job_id)
    if not job.is_startup:
        # The gate is code, not a prompt instruction.
        raise ValueError("Coaching shows only on startup-type roles, and this one is not flagged as one.")
    chunks = _chunks(db, user_id)
    result = ai_opener.coach(
        job_title=job.title, company=job.company_name, description=job.description, chunks=chunks
    )
    audit.record(db, user_id, "coach.card", subject=f"job:{job_id}", model=result["model"], detail={})
    return result
