"""Scoring, stored once.

`matches.factors` holds the five factor scores. Everything the UI prints about a score
is read from that row. Nothing is recomputed on a page, which is what makes the ring on
Today and the table on the job kit provably equal.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Job, JobRequirement, KbChunk, Match, utcnow
from app.ingestion import cities, role_family, seniority
from app.scoring import explain, formula
from app.services import embeddings, preferences, profile as profile_svc


def kb_text(db: Session, user_id: str) -> str:
    rows = db.scalars(select(KbChunk).where(KbChunk.user_id == user_id))
    return "\n".join(f"{c.title} {c.body} {c.tech}" for c in rows)


def job_payload(job: Job) -> dict[str, Any]:
    posted_days = None
    if job.posted_at:
        posted = job.posted_at if job.posted_at.tzinfo else job.posted_at.replace(tzinfo=dt.timezone.utc)
        posted_days = max(0, (utcnow() - posted).days)
    return {
        "title": job.title,
        "company_name": job.company_name,
        "description": job.description,
        "city": cities.canonical_city(job.location),
        "remote": job.remote,
        "pay_min": job.pay_min,
        "pay_max": job.pay_max,
        "is_startup": job.is_startup,
        "posted_days": posted_days,
        "age_days": posted_days,
        "role_family": job.role_family,
        "seniority": job.seniority,
        "years_min": job.years_min,
        "years_max": job.years_max,
    }


def who_they_are(db: Session, user_id: str) -> dict[str, Any]:
    """The user's own side of the comparison, read once per scoring pass.

    Their families come from the profile AND from the titles in their own chunks, read by
    the same classifier the job side uses. Their domains come from their work chunks, read
    by the same reader the job side uses. Symmetry is the point: a job is never judged
    against a standard the user's own history could not meet.
    """
    from app.db.models import KbChunk

    prof = profile_svc.get_or_create(db, user_id)
    chunks = list(db.scalars(select(KbChunk).where(KbChunk.user_id == user_id)))

    families = list(prof.role_families or [])
    evidence: list[str] = []
    for c in chunks:
        if c.kind not in ("work", "project"):
            continue
        fam = role_family.classify(c.title)
        if fam and fam not in families:
            families.append(fam)
        if fam:
            evidence.append(c.title)

    stored = list(getattr(prof, "domains", None) or [])
    return {
        "families": families,
        "role_evidence": evidence[:3],
        "band": seniority.parse_band(prof.experience_band or ""),
        # What they typed wins over what we read. Their CV is evidence, their answer is
        # the answer. One implementation of the read, shared with the Profile screen, so
        # the score can never be computed against domains the screen does not show.
        "domains": stored or profile_svc.domains_read(db, user_id),
        "avoid": list(getattr(prof, "domains_avoid", None) or []),
    }


def score_job(
    db: Session,
    user_id: str,
    job: Job,
    *,
    criteria: dict[str, Any] | None = None,
    kb: str | None = None,
    chunk_vecs: list[tuple[str, list[float]]] | None = None,
    person: dict[str, Any] | None = None,
    embeddings_on: bool | None = None,
) -> Match:
    criteria = criteria if criteria is not None else preferences.as_criteria(db, user_id)
    kb = kb if kb is not None else kb_text(db, user_id)
    person = person if person is not None else who_they_are(db, user_id)
    if embeddings_on is None:
        embeddings_on = embeddings.available()
    if chunk_vecs is None and embeddings_on:
        chunk_vecs = embeddings.chunk_vectors(db, user_id)

    reqs = list(db.scalars(select(JobRequirement).where(JobRequirement.job_id == job.id)))
    required = [r.skill for r in reqs if r.kind == "required"]
    preferred = [r.skill for r in reqs if r.kind == "preferred"]

    similarity: float | None = None
    sim_evidence: list[str] = []
    if embeddings_on and chunk_vecs:
        from app.db.models import JobEmbedding

        row = db.get(JobEmbedding, job.id)
        if row is None:
            embeddings.embed_job(db, job)
            row = db.get(JobEmbedding, job.id)
        if row is not None:
            similarity, sim_evidence = embeddings.top_similarity(
                chunk_vecs, embeddings.unpack(row.vector)
            )

    payload = job_payload(job)
    total, factors = formula.score(
        job=payload,
        required=required,
        preferred=preferred,
        kb_text=kb,
        criteria=criteria,
        similarity=similarity,
        similarity_evidence=sim_evidence,
        user_families=person["families"],
        user_band=person["band"],
        role_evidence=person["role_evidence"],
        user_domains=person["domains"],
        avoid_domains=person["avoid"],
        chunk_vectors=chunk_vecs,
    )

    match = db.scalar(select(Match).where(Match.user_id == user_id, Match.job_id == job.id))
    why = explain.here_because(factors, {**payload, "max_age_days": criteria.get("max_age_days")})
    if match is None:
        match = Match(user_id=user_id, job_id=job.id, score=total, factors=factors, why=why)
        db.add(match)
    else:
        match.score = total
        match.factors = factors
        match.why = why
        match.computed_at = utcnow()
    db.flush()
    return match


def score_all(db: Session, user_id: str) -> int:
    """Scores every job that survived the door. Filtered jobs are not scored: they were
    never relevant, so a number on them would be noise."""
    criteria = preferences.as_criteria(db, user_id)
    kb = kb_text(db, user_id)
    on = embeddings.available()
    vecs = embeddings.chunk_vectors(db, user_id) if on else []
    person = who_they_are(db, user_id)
    jobs = list(
        db.scalars(select(Job).where(Job.user_id == user_id, Job.filtered_out.is_(False)))
    )
    for job in jobs:
        score_job(
            db, user_id, job, criteria=criteria, kb=kb,
            chunk_vecs=vecs, person=person, embeddings_on=on,
        )
    return len(jobs)


def redoor(db: Session, user_id: str) -> dict[str, int]:
    """Re-run the DOOR over jobs already on disk, after the chips change.

    Hard rule 5 says relevance is decided at ingestion. That is where it is decided,
    and this is what happens when the criteria that decision was made against are
    edited: the same deterministic check runs again over the stored rows, and the
    verdicts are rewritten. Without it, adding "no consulting" left every consulting
    job already in the queue sitting there, which reads as the chip being ignored.

    A job the user unhid stays visible. Their click outranks our filter, then and now.
    """
    from app.connectors.base import RawJob
    from app.ingestion import relevance
    from app.services import preferences, profile as profile_svc

    criteria = preferences.as_criteria(db, user_id)
    band = (profile_svc.get_or_create(db, user_id).experience_band) or ""
    changed = {"hidden": 0, "restored": 0}

    for job in db.scalars(select(Job).where(Job.user_id == user_id, Job.unhidden.is_(False))):
        probe = RawJob(
            source=job.source,
            external_id=str(job.id),
            title=job.title,
            company_name=job.company_name,
            source_url=job.source_url,
            location=job.location,
            remote=job.remote,
            pay_min=job.pay_min,
            pay_max=job.pay_max,
            description=job.description,
        )
        verdict = relevance.check(probe, criteria, experience_band=band)
        # A quality flag hid it, and quality does not change with the chips.
        flag_reason = job.filtered_out and job.flags
        if not verdict.keep:
            if not job.filtered_out:
                changed["hidden"] += 1
            job.filtered_out = True
            job.filtered_reason = verdict.reason
        elif job.filtered_out and not flag_reason:
            changed["restored"] += 1
            job.filtered_out = False
            job.filtered_reason = None
    db.flush()
    return changed


def rescore_needed(db: Session, user_id: str) -> int:
    """Chips changed or a chunk was added, so every stored verdict AND score is stale.
    Called by the services that change those things, in one place, so no screen can
    show a decision computed against criteria the user has since edited."""
    redoor(db, user_id)
    return score_all(db, user_id)
