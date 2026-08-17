"""The schema from BUILD_PLAN_v1.md section 6.

Two rules encoded here rather than in prose:

* every table carries `user_id`, so the multi-tenant seam exists from day one even
  though there is exactly one user per install (BUILD_PLAN section 9).
* every number the UI displays is READ from a column. Nothing is computed twice in
  two places, which is why `matches.factors` is stored rather than recomputed.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


class Owned:
    """Mixin. `user_id` is a required argument on every storage call, not a filter
    applied afterwards (ALFRED_spec section 9)."""

    user_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)


# --------------------------------------------------------------------------- profile


class CandidateProfile(Base, Owned):
    __tablename__ = "candidate_profile"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None] = mapped_column(String(160))
    email: Mapped[str | None] = mapped_column(String(200))
    college: Mapped[str | None] = mapped_column(String(200))
    experience_band: Mapped[str | None] = mapped_column(String(80))
    role_families: Mapped[list[Any]] = mapped_column(JSON, default=list)
    # The kinds of company they have worked in, and the kinds they would rather not.
    # Both feed the score and neither filters: this is a preference, not a door.
    domains: Mapped[list[Any]] = mapped_column(JSON, default=list)
    domains_avoid: Mapped[list[Any]] = mapped_column(JSON, default=list)
    avatar: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    onboarded_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    __table_args__ = (UniqueConstraint("user_id", name="uq_profile_user"),)


class KbChunk(Base, Owned):
    """A fact the user verified. The only thing a resume may claim."""

    __tablename__ = "kb_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(24), default="work")  # work project edu link repo
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    tech: Mapped[str] = mapped_column(String(300), default="")
    origin: Mapped[str] = mapped_column(String(40), default="manual")  # manual upload link repo
    origin_ref: Mapped[str | None] = mapped_column(Text)  # filename or url it came from
    resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"))
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary)
    embedding_model: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Preference(Base, Owned):
    """The goal sentence, compiled into chips. One row per chip so the UI edits rows."""

    __tablename__ = "preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(24))  # role where pay exclude prefer relocation
    label: Mapped[str] = mapped_column(String(200))
    value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RunSchedule(Base, Owned):
    """On demand plus the optional daily toggle. Off by default."""

    __tablename__ = "run_schedule"

    id: Mapped[int] = mapped_column(primary_key=True)
    daily_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    hour: Mapped[int] = mapped_column(Integer, default=7)
    minute: Mapped[int] = mapped_column(Integer, default=0)
    last_run_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("user_id", name="uq_schedule_user"),)


class SourceToggle(Base, Owned):
    """Which of the four source groups are on. Settings and onboarding read the same rows,
    so nothing exists in one place and not the other (BUILD_PLAN B7)."""

    __tablename__ = "source_toggles"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))  # ats jobspy gmail startup_feeds
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (UniqueConstraint("user_id", "source", name="uq_toggle"),)


# --------------------------------------------------------------------------- jobs


class Company(Base, Owned):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(200), index=True)
    ats_kind: Mapped[str | None] = mapped_column(String(40))  # greenhouse lever ashby ...
    ats_token: Mapped[str | None] = mapped_column(String(200))
    careers_url: Mapped[str | None] = mapped_column(Text)
    is_startup: Mapped[bool] = mapped_column(Boolean, default=False)
    curated: Mapped[bool] = mapped_column(Boolean, default=False)
    # Which source put this company here. NULL is the seed list or a company the user
    # typed in, and both belong to the `ats` toggle. "yc" came from the Y Combinator feed
    # and belongs to `startup_feeds`. Without this the two toggles fetch the same boards
    # twice and the second one honestly reports finding nothing new.
    via: Mapped[str | None] = mapped_column(String(20))
    logo_key: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("user_id", "slug", name="uq_company_slug"),)


class Job(Base, Owned):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(400))
    company_name: Mapped[str] = mapped_column(String(200))
    location: Mapped[str] = mapped_column(String(200), default="")
    remote: Mapped[bool] = mapped_column(Boolean, default=False)
    pay_min: Mapped[int | None] = mapped_column(Integer)  # rupees per year
    pay_max: Mapped[int | None] = mapped_column(Integer)
    pay_text: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(Text, default="")

    source: Mapped[str] = mapped_column(String(60))  # naukri greenhouse gmail ...
    source_logo: Mapped[str | None] = mapped_column(String(60))
    # Hard rule 6: a job's source link is never empty. Enforced at storage level, not
    # only in the code that writes it.
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    apply_url: Mapped[str | None] = mapped_column(Text)

    posted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dedupe_key: Mapped[str] = mapped_column(String(120), index=True)
    seniority: Mapped[str | None] = mapped_column(String(40))
    years_min: Mapped[int | None] = mapped_column(Integer)
    years_max: Mapped[int | None] = mapped_column(Integer)
    role_family: Mapped[str | None] = mapped_column(String(40))
    is_startup: Mapped[bool] = mapped_column(Boolean, default=False)

    # Hard rule 3: never drop a job on a quality signal. Flag it with a readable reason.
    # `filtered_out` may only be true when `filtered_reason` is a non-empty string.
    filtered_out: Mapped[bool] = mapped_column(Boolean, default=False)
    filtered_reason: Mapped[str | None] = mapped_column(Text)
    unhidden: Mapped[bool] = mapped_column(Boolean, default=False)
    flags: Mapped[list[Any]] = mapped_column(JSON, default=list)

    ingestion_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("ingestion_runs.id", ondelete="SET NULL")
    )
    raw: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    requirements: Mapped[list["JobRequirement"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_job_dedupe"),
        CheckConstraint("length(source_url) > 0", name="ck_job_source_url_present"),
        CheckConstraint(
            "filtered_out = 0 OR (filtered_reason IS NOT NULL AND length(filtered_reason) > 0)",
            name="ck_job_filtered_has_reason",
        ),
        Index("ix_jobs_user_filtered", "user_id", "filtered_out"),
    )


class JobRequirement(Base):
    __tablename__ = "job_requirements"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # required | preferred
    skill: Mapped[str] = mapped_column(String(120))

    job: Mapped[Job] = relationship(back_populates="requirements")


class JobEmbedding(Base):
    __tablename__ = "job_embeddings"

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    vector: Mapped[bytes] = mapped_column(LargeBinary)
    dim: Mapped[int] = mapped_column(Integer)
    model: Mapped[str] = mapped_column(String(120))


class Match(Base, Owned):
    """The five factor scores are STORED, not recomputed, so the ring on Today and the
    detail page on the job kit can never disagree (BUILD_PLAN section 6)."""

    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    score: Mapped[int] = mapped_column(Integer)
    factors: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    why: Mapped[str] = mapped_column(Text, default="")
    computed_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_match_job"),)


# --------------------------------------------------------------------------- generation


class ResumeTemplate(Base, Owned):
    """What we mirror from the uploaded CV. Scoped honestly (BUILD_PLAN section 7d):
    section order, column count, serif or sans, heading ratio, date format, bullet style."""

    __tablename__ = "resume_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(300))
    path: Mapped[str] = mapped_column(Text)
    section_order: Mapped[list[Any]] = mapped_column(JSON, default=list)
    columns: Mapped[int] = mapped_column(Integer, default=1)
    font_kind: Mapped[str] = mapped_column(String(16), default="sans")  # serif | sans
    heading_ratio: Mapped[float] = mapped_column(Float, default=1.3)
    date_format: Mapped[str] = mapped_column(String(40), default="MMM YYYY")
    bullet_style: Mapped[str] = mapped_column(String(16), default="dot")
    ats_problem: Mapped[str | None] = mapped_column(Text)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    # The document itself: their sections in their order, and inside experience each
    # company, job title and date range. Read once, checked line by line against
    # raw_text, and kept here so a CV is read once per upload and not once per job.
    structure: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Resume(Base, Owned):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    template_source: Mapped[int | None] = mapped_column(
        ForeignKey("resume_templates.id", ondelete="SET NULL")
    )
    layout: Mapped[str] = mapped_column(String(16), default="mirror")  # mirror | safe
    bullets: Mapped[list[Any]] = mapped_column(JSON, default=list)
    rejected: Mapped[list[Any]] = mapped_column(JSON, default=list)
    pdf_path: Mapped[str | None] = mapped_column(Text)
    readback_ok: Mapped[bool | None] = mapped_column(Boolean)
    readback_note: Mapped[str | None] = mapped_column(Text)
    model_used: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Contact(Base, Owned):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str | None] = mapped_column(String(240))
    # verified | pattern | none. Labelled in the UI, never presented as fact when guessed.
    email_confidence: Mapped[str] = mapped_column(String(16), default="none")
    url: Mapped[str | None] = mapped_column(Text)
    rung: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(String(300), default="")


# --------------------------------------------------------------------------- tracker


class Application(Base, Owned):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(400))
    company_name: Mapped[str] = mapped_column(String(200))
    logo_key: Mapped[str | None] = mapped_column(String(60))
    channel: Mapped[str] = mapped_column(String(24), default="portal")  # portal email referral
    channel_note: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(24), default="applied")  # applied talks interview offer
    applied_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_contact_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    first_reply_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # One bump ever. A second is impossible by construction, not by reminder.
    bump_sent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    bump_text: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str] = mapped_column(String(400), default="")
    # Alfred writes carry the version they read. A stale write is rejected (ALFRED_spec section 9).
    version: Mapped[int] = mapped_column(Integer, default=1)
    # Idempotency key derived from (user, job, action): applying twice is impossible.
    idempotency_key: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_application_idem"),
        CheckConstraint(
            "status IN ('applied','talks','interview','offer')", name="ck_application_status"
        ),
    )


# --------------------------------------------------------------------------- runs


class IngestionRun(Base, Owned):
    """A source that returns nothing shows as unavailable with a time, never as a silent
    gap. Hard rule 3 applied to sources, not just jobs (BUILD_PLAN section 3a)."""

    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    pipeline_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[str] = mapped_column(String(60))
    started_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="ok")  # ok | empty | failed
    fetched: Mapped[int] = mapped_column(Integer, default=0)
    kept: Mapped[int] = mapped_column(Integer, default=0)
    filtered: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)


class PipelineRun(Base, Owned):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), default="hunt")  # hunt | daily
    started_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched: Mapped[int] = mapped_column(Integer, default=0)
    kept: Mapped[int] = mapped_column(Integer, default=0)
    filtered: Mapped[int] = mapped_column(Integer, default=0)
    detail: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base, Owned):
    """One row per action: who, what, which model, what changed, and undo where
    reversible (ALFRED_spec section 9). Written in services/, in one place, so nothing
    is unlogged and Alfred cannot route around it."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    action: Mapped[str] = mapped_column(String(80))
    actor: Mapped[str] = mapped_column(String(24), default="user")  # user | alfred | schedule
    subject: Mapped[str | None] = mapped_column(String(120))
    model: Mapped[str | None] = mapped_column(String(60))
    detail: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    undo: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
