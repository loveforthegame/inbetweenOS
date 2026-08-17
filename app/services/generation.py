"""Generation: CV bullets, the ATS choice, the PDF, the opener, the coaching card.

The traceability rule is enforced HERE, in code, not only in the prompt. Anything the
model writes goes through `verify.verify_all` before it is stored, and a rejected
bullet keeps its reason so the page can show it.
"""
from __future__ import annotations

import concurrent.futures as cf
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
from app.services import audit, cv_doc, pdf as pdf_svc, profile as profile_svc, verify, ways_in

LAYOUTS = ("mirror", "safe")

# How much of their CV gets rewritten for this role. The recent jobs are the ones a
# reader spends time on, and every entry is one call.
# ponytail: four entries, three lines each. Ceiling: a ten job CV keeps its older jobs
# in the person's own words, which is what a human writing this CV would do anyway.
MAX_TAILORED_ENTRIES = 4
BULLETS_PER_ENTRY = 3
# Enforced here, not asked for in the prompt. About 25 words, which is two printed lines
# on A4 at ten point. The bullets that started this were three and four lines long.
MAX_BULLET_CHARS = 180
ENTRY_WORKERS = 3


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


# Words a line must not end on once it has been cut. "client.shorten" cuts at the last
# space and adds a full stop, which put "and B2B companies, including a." on a real CV.
_HANGING = frozenset(
    """and or with for to in on at by from of a an the including plus as into across
    while when that which their its our""".split()
)


def _trim_bullet(text: str) -> str:
    """One line, inside the limit, ending on a whole clause.

    The limit is here rather than in the prompt: a prompt asking for 180 characters is a
    request, and this one came back at 300 more than once.
    """
    line = client.plain(text).strip()
    if len(line) <= MAX_BULLET_CHARS:
        return line
    cut = line[:MAX_BULLET_CHARS]
    for sep in (". ", "; ", ", "):
        i = cut.rfind(sep)
        if i > MAX_BULLET_CHARS * 0.5:
            cut = cut[:i]
            break
    else:
        cut = cut.rsplit(" ", 1)[0]
    words = cut.rstrip(" ,;:.").split()
    while words and words[-1].lower() in _HANGING:
        words.pop()
    return " ".join(words)


# A line of a CV, not a label off one. A real CV carries tags next to a job, "Luxury",
# "Brand Narrative", and printing those as bullets under the company reads like a broken
# import. Six words is the shortest thing anybody writes as a bullet.
MIN_OWN_WORDS = 6


def _own_lines(entry: dict[str, Any]) -> list[str]:
    """The person's own lines for a job, worth printing as bullets."""
    lines = [str(l).strip() for l in (entry.get("lines") or []) if str(l).strip()]
    sentences = [l for l in lines if len(l.split()) >= MIN_OWN_WORDS]
    if sentences:
        return sentences[: BULLETS_PER_ENTRY + 1]
    # Nothing sentence shaped. The two longest are better than nothing and better than
    # every tag on the row.
    return sorted(lines, key=len, reverse=True)[:2]


def _tailor_entries(
    job: Job, entries: list[dict[str, Any]], chunks: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None, list[str]]:
    """Rewrite the bullets under each recent job, one focused call per job.

    Returns (accepted, rejected, model, errors). Every accepted line carries the index of
    the entry it belongs to, so it can never be printed under a different employer.
    """
    todo = list(enumerate(entries))[:MAX_TAILORED_ENTRIES]
    results: dict[int, list[str]] = {}
    errors: list[str] = []
    model: str | None = None

    def one(pair: tuple[int, dict[str, Any]]) -> tuple[int, dict[str, Any]]:
        idx, entry = pair
        return idx, ai_cv.write_entry_bullets(
            job_title=job.title,
            company=job.company_name,
            description=job.description,
            entry=entry,
            chunks=chunks,
            count=BULLETS_PER_ENTRY,
        )

    # ponytail: three calls in flight. Four jobs one after another is a minute of
    # waiting. Ceiling: the API's own rate limit, which is why it is three.
    with cf.ThreadPoolExecutor(max_workers=ENTRY_WORKERS) as ex:
        for fut in cf.as_completed([ex.submit(one, p) for p in todo]):
            try:
                idx, out = fut.result()
            except client.LLMUnavailable as exc:
                errors.append(str(exc))
                continue
            except Exception as exc:  # one job must not lose the whole CV
                errors.append(f"{exc.__class__.__name__}: {exc}")
                continue
            results[idx] = out["bullets"]
            model = out["model"] or model

    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for idx, entry in todo:
        own = list(entry.get("lines") or [])
        for text in results.get(idx, []):
            # The limit is code. The prompt asks for 180 characters and a prompt is a
            # request, so the line is cut to the last sentence that fits.
            line = _trim_bullet(text)
            if own and not verify.overlaps(line, own):
                # Written under the wrong employer. The model was told which job this
                # is, and this is the check that it stayed there.
                rejected.append({
                    "text": line, "entry": idx, "verified": False,
                    "reason": f"this line is not about your work at {cv_doc.label(entry)}",
                })
                continue
            check = verify.verify_bullet(line, chunks)
            if check.ok:
                accepted.append({
                    "text": line, "entry": idx, "verified": True,
                    "traces_to": check.traced_to, "kind": "tailored",
                })
            else:
                rejected.append({"text": line, "entry": idx, "verified": False, "reason": check.reason})

    # Their own words fill every job the rewrite did not cover. Their file already says
    # this, so keeping it is not a claim we invented, and a CV that comes back shorter
    # than the one they uploaded would be worse than useless.
    covered = {b["entry"] for b in accepted}
    for idx, entry in enumerate(entries):
        if idx in covered:
            continue
        for line in _own_lines(entry):
            accepted.append({
                "text": line, "entry": idx, "verified": None, "kind": "yours",
                "traces_to": "your own CV, unchanged",
            })
    accepted.sort(key=lambda b: b["entry"])
    return accepted, rejected, model, errors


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

    tpl = profile_svc.current_template(db, user_id)
    structure = cv_doc.ensure(db, tpl)
    entries = cv_doc.experience(structure)
    left_out: list[str] = []
    notes: list[str] = []

    if entries:
        accepted, rejected, model, errors = _tailor_entries(job, entries, chunks)
        notes.extend(errors[:2])
        if len(entries) > MAX_TAILORED_ENTRIES:
            notes.append(
                f"The {MAX_TAILORED_ENTRIES} most recent jobs were rewritten for this role. "
                "The older ones are in your own words."
            )
    else:
        # Nobody has uploaded a CV, so there is no document to follow. One section of
        # bullets, which is what this did for every CV before.
        drafted = ai_cv.write_bullets(
            job_title=job.title, company=job.company_name, description=job.description, chunks=chunks
        )
        bullets = [_trim_bullet(b) for b in drafted["bullets"]]
        accepted, rejected = verify.verify_all(bullets, chunks)
        for b in accepted:
            b["kind"] = "tailored"
        model = drafted["model"]
        left_out = drafted["left_out"]

    row = Resume(
        user_id=user_id,
        job_id=job.id,
        template_source=tpl.id if tpl else None,
        layout=layout,
        bullets=accepted,
        rejected=rejected,
        model_used=model,
    )
    db.add(row)
    db.flush()
    audit.record(
        db, user_id, "resume.generate", subject=f"resume:{row.id}", model=model,
        detail={
            "job": job.title, "company": job.company_name, "layout": layout,
            "accepted": len(accepted), "rejected": len(rejected), "entries": len(entries),
        },
    )
    return {
        "resume_id": row.id,
        "layout": layout,
        "bullets": accepted,
        "rejected": rejected,
        "document": cv_doc.compose(structure, accepted, layout=layout),
        "left_out": left_out,
        "notes": notes,
        "model": model,
        "ats": ats_check(db, user_id),
        "template": profile_svc.template_dict(db, user_id, tpl),
        "rule": (
            "Your CV, with the bullets under each job rewritten for this role. Everything "
            "else is your own file, unchanged. Any line the model cannot trace to your "
            "knowledge base, and any number it invents, is thrown away before the page is made."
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
    structure: dict[str, Any] = {"sections": []}
    if row.template_source:
        from app.db.models import ResumeTemplate

        t = db.get(ResumeTemplate, row.template_source)
        template = profile_svc.template_dict(db, user_id, t)
        structure = cv_doc.ensure(db, t)

    s = get_settings()
    s.ensure_dirs()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", f"{prof.name or 'cv'}-{job.company_name if job else 'role'}").strip("-").lower()
    path = s.files_dir / f"cv-{slug}-{row.id}.pdf"

    pdf_svc.build(
        path,
        name=prof.name or "",
        email=prof.email or "",
        college=prof.college or "",
        # The role they are going for, the way a CV is written. It used to print
        # "For Product Manager at Razorpay", which is a note to yourself.
        role_line=job.title if job else "",
        document=cv_doc.compose(structure, list(row.bullets), layout=row.layout),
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
