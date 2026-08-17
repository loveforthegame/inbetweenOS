"""One hunt: fetch everything, filter at the door, score what survives.

This is the single implementation. The API calls it, the daily schedule calls it, and
Alfred's `hunt_now` tool will call it. Not a parallel path.

Every source records an `ingestion_runs` row whether it worked or not, so "Naukri
unavailable, retried at 07:14" is a fact on disk rather than a missing row.
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import logging
import re
from typing import Any, Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors import gmail as gmail_conn
from app.connectors import hn, jobspy_src, remote_boards, yc
from app.connectors.base import RawJob, SourceUnavailable
from app.db.models import Company, IngestionRun, Job, JobRequirement, PipelineRun, utcnow
from app.ingestion import cities, dedupe, discover, enrich, flags, relevance, role_family, seniority
from app.services import audit, preferences, profile as profile_svc, scoring_svc, settings_svc

log = logging.getLogger(__name__)

BOARD_WORKERS = 8
LINK_CHECK_LIMIT = 25  # ponytail: HEAD-check the first N survivors only. Ceiling: a
# 500-job hunt would otherwise spend 500 requests proving links. Upgrade path is a
# background re-check queue, not a bigger number here.


def _tz(value: dt.datetime | None) -> dt.datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def ensure_seed_companies(db: Session, user_id: str) -> int:
    """The curated list, loaded once. Nothing overwrites a company the user edited."""
    existing = {c.slug for c in db.scalars(select(Company).where(Company.user_id == user_id))}
    added = 0
    for c in discover.seed_all():
        if c["slug"] in existing:
            continue
        db.add(
            Company(
                user_id=user_id,
                name=c["name"],
                slug=c["slug"],
                ats_kind=c.get("ats_kind"),
                ats_token=c.get("ats_token"),
                careers_url=c.get("careers_url"),
                is_startup=bool(c.get("is_startup")),
                logo_key=c.get("logo_key"),
                curated=True,
            )
        )
        added += 1
    if added:
        db.flush()
    return added


def add_company(db: Session, user_id: str, name: str) -> dict[str, Any]:
    """Add any company by name and have its board discovered."""
    slug = discover.slugify(name)
    if not slug:
        raise ValueError("A company needs a name.")
    existing = db.scalar(select(Company).where(Company.user_id == user_id, Company.slug == slug))
    found = discover.discover(name)
    if existing is None:
        existing = Company(user_id=user_id, name=name.strip(), slug=slug, curated=False)
        db.add(existing)
    if found:
        existing.ats_kind = found.ats_kind
        existing.ats_token = found.ats_token
        existing.careers_url = found.board_url
    db.flush()
    audit.record(
        db, user_id, "company.add", subject=f"company:{existing.id}",
        detail={"name": name, "found": bool(found), "ats": found.ats_kind if found else None},
    )
    return {
        "id": existing.id,
        "name": existing.name,
        "slug": existing.slug,
        "ats_kind": existing.ats_kind,
        "board_url": existing.careers_url,
        "open_roles": found.open_roles if found else 0,
        # A company with no public board is a fact, stated plainly.
        "note": (
            f"found a {found.ats_kind} board with {found.open_roles} open roles"
            if found
            else "no public job board answered for that name. It stays on your list, and "
                 "roles from it can still arrive through the aggregators or your Gmail alerts."
        ),
    }


# --------------------------------------------------------------------------- fetching


def _fetch_ats(db: Session, user_id: str) -> tuple[list[RawJob], int, list[str]]:
    # Your list: the seeds and anything you typed in. Companies the YC feed found are
    # fetched by `startup_feeds` instead, so the two toggles never query the same board.
    companies = [
        c
        for c in db.scalars(
            select(Company).where(Company.user_id == user_id, Company.via.is_distinct_from(yc.KEY))
        )
        if c.ats_kind and c.ats_token
    ]
    jobs: list[RawJob] = []
    errors: list[str] = []

    def one(c: Company) -> list[RawJob]:
        module = discover.fetcher_for(c.ats_kind)
        if module is None:
            return []
        return module.fetch(c.ats_token, company_name=c.name)

    with cf.ThreadPoolExecutor(max_workers=BOARD_WORKERS) as ex:
        futures = {ex.submit(one, c): c for c in companies}
        for fut in cf.as_completed(futures):
            c = futures[fut]
            try:
                got = fut.result()
            except (SourceUnavailable, ValueError) as exc:
                errors.append(f"{c.name}: {exc}")
                continue
            except Exception as exc:  # a single bad board must not end the hunt
                errors.append(f"{c.name}: {exc.__class__.__name__}")
                continue
            for j in got:
                j.is_startup = j.is_startup or c.is_startup
                j.raw["company_slug"] = c.slug
                j.raw["logo_key"] = c.logo_key
                j.raw["source_group"] = "ats"
                j.raw["ats_token"] = c.ats_token
            jobs.extend(got)
    return jobs, len(companies), errors


MAX_TERMS = 6
MAX_LOCATIONS = 3
JOBSPY_RESULTS = 50
# Every query is a round trip to four boards, so the pairs of phrase and city are capped
# rather than the two lists separately. Six phrases across three cities would be eighteen
# round trips and a hunt nobody waits for.
MAX_QUERIES = 10

FAMILY_WORDS = {
    "product": "product manager",
    "software": "software engineer",
    "ai-ml": "machine learning engineer",
    "data": "data engineer",
    "devops": "devops engineer",
    "design": "product designer",
    "content": "content strategist",
}

# The rank words a person actually types into a job site, on top of the plain family
# term. Six generic phrases found the generic postings and missed the ones worth having.
FAMILY_VARIANTS = {
    "product": ["senior product manager", "associate product manager", "growth product manager"],
    "software": ["backend engineer", "full stack engineer", "senior software engineer"],
    "ai-ml": ["ai engineer", "applied scientist"],
    "data": ["analytics engineer", "data scientist"],
    "devops": ["site reliability engineer", "platform engineer"],
    "design": ["ux designer", "senior product designer"],
    "content": ["content manager", "brand manager", "social media manager"],
}


def _own_titles(db: Session, user_id: str) -> list[str]:
    """The job titles in the user's own knowledge base, newest first. Their words are
    better search terms than our six generic ones."""
    from app.db.models import KbChunk

    rows = db.scalars(
        select(KbChunk)
        .where(KbChunk.user_id == user_id, KbChunk.kind == "work")
        .order_by(KbChunk.id.desc())
    )
    return [c.title for c in rows][:6]


def _search_terms(criteria: dict[str, Any], titles: list[str] | None = None) -> list[str]:
    """The phrases the aggregators are asked for. The family word first, because it is the
    broadest, then the user's own job titles, then the common variants of that family.

    Order matters: the list is cut to MAX_TERMS and every term costs a round trip.
    """
    fams = criteria.get("families") or ["software"]
    terms: list[str] = [FAMILY_WORDS.get(f, f) for f in fams]

    # Their own titles. "Associate Product Manager" finds postings that "product manager"
    # sorts to page nine.
    for t in titles or []:
        cleaned = re.sub(r"\s*[|,@].*$", "", (t or "")).strip().lower()
        if 3 < len(cleaned) <= 40:
            terms.append(cleaned)

    for f in fams:
        terms.extend(FAMILY_VARIANTS.get(f, []))

    seen: set[str] = set()
    out: list[str] = []
    for t in terms:
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out[:MAX_TERMS]


def _search_locations(criteria: dict[str, Any]) -> list[str]:
    """Every city chip, not just the first. "Pune or Bangalore" searched only Pune, so
    half of what the user asked for was never looked at."""
    cities_wanted = list(criteria.get("cities") or [])
    if criteria.get("remote"):
        # Remote roles are not filed under a city. Without a nationwide query they only
        # turn up when a listing happens to name one.
        cities_wanted.append("India")
    return (cities_wanted or ["India"])[:MAX_LOCATIONS]


def _fetch_hours(criteria: dict[str, Any]) -> int:
    """Match the freshness chip. Asking for two weeks and then binning nine days of it at
    the door spent the result budget on rows that could never be shown. One day of slack
    covers a posting date that lands a few hours out."""
    days = criteria.get("max_age_days")
    if not days:
        return 336
    return max(24, min(336, int(days) * 24 + 24))


def _query_plan(criteria: dict[str, Any], titles: list[str] | None = None) -> tuple[list[tuple[str, str]], int]:
    """Every (phrase, city) pair worth asking for, best first, cut to MAX_QUERIES.

    Returns the plan and how many pairs were cut, because a hunt that quietly stopped
    early reads exactly like a hunt that found everything.
    """
    terms = _search_terms(criteria, titles)
    locations = _search_locations(criteria)
    pairs = [(t, loc) for t in terms for loc in locations]
    # Broadest phrase in every city first, then the narrower phrases. Cutting the tail of
    # a term-major list would drop one phrase's cities entirely.
    pairs.sort(key=lambda p: (terms.index(p[0]) + locations.index(p[1]), terms.index(p[0])))
    return pairs[:MAX_QUERIES], max(0, len(pairs) - MAX_QUERIES)


def _fetch_jobspy(
    criteria: dict[str, Any], titles: list[str] | None = None
) -> tuple[list[RawJob], int]:
    jobspy_src.reset_run()
    hours = _fetch_hours(criteria)
    remote = bool(criteria.get("remote"))
    plan, skipped = _query_plan(criteria, titles)
    out: list[RawJob] = []
    for term, location in plan:
        out.extend(
            jobspy_src.fetch(
                term,
                location=location,
                results_wanted=JOBSPY_RESULTS,
                hours_old=hours,
                is_remote=remote,
            )
        )
    return out, skipped


SOURCE_FETCHERS: dict[str, Callable[..., Any]] = {}


# --------------------------------------------------------------------------- the run


def run(db: Session, user_id: str, *, kind: str = "hunt", actor: str = "user") -> dict[str, Any]:
    started = utcnow()
    pipeline = PipelineRun(user_id=user_id, kind=kind, started_at=started)
    db.add(pipeline)
    db.flush()

    ensure_seed_companies(db, user_id)
    criteria = preferences.as_criteria(db, user_id)
    prof = profile_svc.get_or_create(db, user_id)
    toggles = settings_svc.get_toggles(db, user_id)

    collected: list[RawJob] = []
    per_source: list[IngestionRun] = []

    def start_run(source: str) -> IngestionRun:
        r = IngestionRun(user_id=user_id, pipeline_run_id=pipeline.id, source=source, started_at=utcnow())
        db.add(r)
        db.flush()
        per_source.append(r)
        return r

    # --- tier 1, the free keyless backbone
    if toggles.get("ats"):
        r = start_run("ats")
        try:
            got, board_count, errors = _fetch_ats(db, user_id)
            collected.extend(got)
            r.fetched = len(got)
            r.status = "ok" if got else "empty"
            if errors:
                r.error = f"{len(errors)} of {board_count} boards did not answer: " + "; ".join(errors[:3])
        except Exception as exc:
            r.status = "failed"
            r.error = str(exc)[:400]
        r.finished_at = utcnow()

    if toggles.get("remote_boards"):
        r = start_run("remote_boards")
        try:
            got, errors = remote_boards.fetch()
            collected.extend(got)
            r.fetched = len(got)
            r.status = "ok" if got else "empty"
            if errors:
                # Two of three answering is not three answering, and the row names which.
                r.status = "partial" if got else "failed"
                r.error = "; ".join(errors[:3])
        except Exception as exc:
            r.status = "failed"
            r.error = f"{exc.__class__.__name__}: {exc}"[:400]
        r.finished_at = utcnow()

    # --- tier 2, allowed to fail visibly
    if toggles.get("jobspy"):
        r = start_run("jobspy")
        try:
            got, skipped = _fetch_jobspy(criteria, _own_titles(db, user_id))
            collected.extend(got)
            r.fetched = len(got)
            r.status = "ok" if got else "empty"
            notes = []
            silent = jobspy_src.silent_sites()
            if silent:
                # Partly working is not working. Naming the boards that refused is the
                # difference between a source panel and decoration.
                r.status = "partial" if got else "failed"
                notes.append(f"no answer from {', '.join(silent)}")
            if skipped:
                # A capped search is not a finished search, and it must not read like one.
                r.status = "partial" if r.status == "ok" else r.status
                notes.append(f"{skipped} more search{'es' if skipped > 1 else ''} not run, the cap is {MAX_QUERIES}")
            if notes:
                r.error = ". ".join(notes)
        except SourceUnavailable as exc:
            r.status = "failed"
            r.error = str(exc)[:400]
        except Exception as exc:
            r.status = "failed"
            r.error = f"{exc.__class__.__name__}: {exc}"[:400]
        r.finished_at = utcnow()

    if toggles.get("gmail"):
        r = start_run("gmail")
        try:
            got = gmail_conn.fetch()
            collected.extend(got)
            r.fetched = len(got)
            r.status = "ok" if got else "empty"
        except SourceUnavailable as exc:
            r.status = "failed"
            r.error = str(exc)[:400]
        except Exception as exc:
            r.status = "failed"
            r.error = f"{exc.__class__.__name__}: {exc}"[:400]
        r.finished_at = utcnow()

    if toggles.get("startup_feeds"):
        r = start_run("startup_feeds")
        try:
            got, boards, errors = _fetch_startup_feeds(db, user_id)
            collected.extend(got)
            r.fetched = len(got)
            r.status = "ok" if got else "empty"
            if errors:
                # Reading a stale list, or stopping at the probe cap, is not a finished
                # run. Same rule the aggregators follow.
                if got:
                    r.status = "partial"
                r.error = "; ".join(errors[:3])
            elif not boards and not got:
                # Only when nothing arrived at all. Hacker News can carry this source on its
                # own while the YC half is still finding its first board.
                r.status = "empty"
                r.error = "no YC company with a public board found yet, it grows each hunt"
        except SourceUnavailable as exc:
            r.status = "failed"
            r.error = str(exc)[:400]
        except Exception as exc:  # one source must never end the hunt
            r.status = "failed"
            r.error = f"{exc.__class__.__name__}: {exc}"[:400]
        r.finished_at = utcnow()

    # --- one collapse across every source, then the door
    survivors, dupes = dedupe.collapse(collected)
    _fill_missing_descriptions(survivors, criteria)
    runs_by_group = {r.source: r.id for r in per_source}
    kept, filtered, per_group = _store(
        db, user_id, survivors, criteria, prof.experience_band or "", runs_by_group
    )

    # The sources card prints "N kept". Those numbers are written here, from the door's
    # own verdicts, rather than left at zero and quietly implying every source found
    # nothing. Duplicates are collapsed across ALL sources at once, so the count is a
    # property of the run and stays on the pipeline row rather than being invented per
    # source.
    for r in per_source:
        counts = per_group.get(r.source, {})
        r.kept = counts.get("kept", 0)
        r.filtered = counts.get("filtered", 0)
        r.duplicates = 0
        if r.status == "ok" and r.fetched and not r.kept and not r.filtered:
            # Everything it found collapsed into another source's row.
            r.error = r.error or "everything it found was already covered by another source"

    scored = scoring_svc.score_all(db, user_id)

    pipeline.finished_at = utcnow()
    pipeline.ok = True
    pipeline.fetched = len(collected)
    pipeline.kept = kept
    pipeline.filtered = filtered
    pipeline.detail = f"{len(collected)} fetched · {dupes} duplicates · {kept} kept · {filtered} filtered"
    db.flush()

    sched = settings_svc.get_schedule(db, user_id)
    sched.last_run_at = started

    audit.record(
        db, user_id, "hunt.run", actor=actor, subject=f"pipeline:{pipeline.id}",
        detail={"fetched": len(collected), "kept": kept, "filtered": filtered, "duplicates": dupes},
    )

    return {
        "pipeline_run_id": pipeline.id,
        "fetched": len(collected),
        "duplicates": dupes,
        "kept": kept,
        "filtered": filtered,
        "scored": scored,
        "sources": settings_svc.source_status(db, user_id),
    }


# How many unknown YC companies one hunt is allowed to probe. Discovery tries up to six
# ATS providers per token, so this is the difference between a hunt and a coffee break.
# The list grows every hunt and the skipped count is reported, never hidden.
YC_PROBES_PER_HUNT = 10


def _grow_yc_list(db: Session, user_id: str) -> tuple[int, int, str, list[str]]:
    """Read YC's hiring list and find boards for a few companies we have not tried yet.

    Returns how many boards were added, how many candidates are still unprobed, where the
    directory came from, and anything that went wrong. A company with no public board is
    remembered as a miss so its eighteen requests are never spent twice.
    """
    errors: list[str] = []
    try:
        companies, origin = yc.hiring()
    except SourceUnavailable as exc:
        return 0, 0, "", [str(exc)]

    known = set(db.scalars(select(Company.slug).where(Company.user_id == user_id)))
    missed = yc.read_probed()
    todo = [
        c for c in yc.candidates(companies)
        if discover.slugify(c["name"]) not in known and c.get("slug", c["name"]) not in missed
    ]

    # Probed in parallel. A miss costs the full eighteen requests, and ten misses in a row
    # took two minutes when this ran one at a time. The session is not thread safe, so the
    # pool only probes and every row is written back here on this thread.
    batch = yc.batch(todo, YC_PROBES_PER_HUNT)
    results: list[tuple[dict, Any]] = []
    with cf.ThreadPoolExecutor(max_workers=BOARD_WORKERS) as ex:
        futures = {ex.submit(discover.discover, c["name"]): c for c in batch}
        for fut in cf.as_completed(futures):
            c = futures[fut]
            try:
                results.append((c, fut.result()))
            except Exception as exc:  # one bad probe must not end the hunt
                errors.append(f"{c['name']}: {exc.__class__.__name__}")

    added = 0
    for c, found in results:
        name, slug = c["name"], c.get("slug") or discover.slugify(c["name"])
        if found is None:
            yc.remember_miss(slug)
            continue
        db.add(
            Company(
                user_id=user_id,
                name=name,
                slug=discover.slugify(name),
                ats_kind=found.ats_kind,
                ats_token=found.ats_token,
                careers_url=found.board_url,
                is_startup=True,
                curated=False,
                via=yc.KEY,
                logo_key=yc.LOGO,
            )
        )
        added += 1
    if added:
        db.flush()
    return added, max(0, len(todo) - len(batch)), origin, errors


def _fetch_startup_feeds(db: Session, user_id: str) -> tuple[list[RawJob], int, list[str]]:
    """Y Combinator companies that are hiring, on their own job boards.

    The directory says who is hiring. Discovery finds each one's public board. The boards
    are the same free keyless JSON as everything else, and the link on a company's own
    board is the one that still works next week.
    """
    # Hacker News first, because it needs no board discovered and so this source returns
    # something on the day it is switched on. The YC half only starts paying off once it has
    # found boards, which takes a few hunts.
    jobs: list[RawJob] = []
    errors: list[str] = []
    try:
        got = hn.fetch()
        for j in got:
            j.raw["source_group"] = "startup_feeds"
        jobs.extend(got)
    except SourceUnavailable as exc:
        errors.append(f"Hacker News: {exc}")
    except Exception as exc:  # one feed must not end the hunt
        errors.append(f"Hacker News: {exc.__class__.__name__}")

    added, skipped, origin, yc_errors = _grow_yc_list(db, user_id)
    errors.extend(yc_errors)
    # A cache read is the normal healthy state and saying so every hunt is noise. Only the
    # fallback, where the feed refused and yesterday's list was used, is worth a word.
    if "did not answer" in origin:
        errors.append(f"the YC list is {origin}")
    if skipped:
        # A capped search is not a finished search, and it must not read like one.
        errors.append(f"{skipped} more YC companies not looked at yet, {YC_PROBES_PER_HUNT} per hunt")

    companies = [
        c
        for c in db.scalars(
            select(Company).where(Company.user_id == user_id, Company.via == yc.KEY)
        )
        if c.ats_kind and c.ats_token
    ]
    with cf.ThreadPoolExecutor(max_workers=BOARD_WORKERS) as ex:
        futures = {
            ex.submit(discover.fetcher_for(c.ats_kind).fetch, c.ats_token, c.name): c
            for c in companies
            if discover.fetcher_for(c.ats_kind)
        }
        for fut in cf.as_completed(futures):
            c = futures[fut]
            try:
                got = fut.result()
            except Exception as exc:
                errors.append(f"{c.name}: {exc.__class__.__name__}")
                continue
            for j in got:
                j.is_startup = True
                j.raw["logo_key"] = c.logo_key
                # Without the slug, _store cannot resolve the Company row, so the job
                # loses its logo and its company link when this is the only enabled
                # source.
                j.raw["company_slug"] = c.slug
                j.raw["source_group"] = "startup_feeds"
            jobs.extend(got)
    return jobs, len(companies), errors


# SmartRecruiters' list endpoint carries no job ad at all: the description arrives only
# from a second call per posting. Without this the score's keyword factor read an empty
# string, seniority could not be parsed, and a generated CV was written against nothing.
DETAIL_LIMIT = 120  # ponytail: one request each, for titles that could plausibly match.
# Raised from 60 when the hunt widened, because a cap that bites is a cap that hides jobs.
# Ceiling: a 500-survivor hunt still stops fetching detail, and logs how many it skipped.
# Upgrade path is a background backfill on first open of the job kit, not a bigger number.


def _fill_missing_descriptions(jobs: list[RawJob], criteria: dict[str, Any]) -> int:
    from app.connectors import smartrecruiters

    wanted = criteria.get("families") or []
    fetched = 0
    skipped = 0
    for job in jobs:
        if job.source != smartrecruiters.KEY or job.description.strip():
            continue
        # Only for titles that could survive the door. Fetching an ad we are about to
        # reject on its title is a request spent on nothing.
        #
        # A title that classifies to None is NOT skipped. That is precisely the job whose
        # description decides whether it lives, and skipping it here would make the ad
        # fallback in role_family unreachable for the source that needs it most.
        fam = role_family.classify(job.title)
        if wanted and fam is not None and fam not in wanted:
            continue
        token = (job.raw or {}).get("ats_token")
        if not token:
            continue
        if fetched >= DETAIL_LIMIT:
            skipped += 1
            continue
        try:
            job.description = smartrecruiters.fetch_detail(str(token), job.external_id)
        except Exception:
            continue
        fetched += 1
    if skipped:
        # No silent caps. A posting with no ad cannot be scored on its skills, and the run
        # has to say so rather than let the gap read as a thin job market.
        log.info("description backfill capped: %s postings left without an ad", skipped)
    return fetched


def _repost_counts(db: Session, user_id: str) -> dict[tuple[str, str], int]:
    since = utcnow() - dt.timedelta(days=flags.GHOST_WINDOW_DAYS)
    rows = db.execute(
        select(Job.company_name, Job.title, func.count(Job.id))
        .where(Job.user_id == user_id, Job.first_seen_at >= since)
        .group_by(Job.company_name, Job.title)
    ).all()
    return {(dedupe.norm_company(c), dedupe.norm_title(t)): n for c, t, n in rows}


# Which source group a connector's own name belongs to, so a stored job points at the
# ingestion run that actually fetched it.
SOURCE_GROUP = {
    "greenhouse": "ats", "lever": "ats", "ashby": "ats", "smartrecruiters": "ats",
    "workable": "ats", "recruitee": "ats", "workday": "ats",
    "naukri": "jobspy", "indeed": "jobspy", "glassdoor": "jobspy", "linkedin": "jobspy",
    "zip_recruiter": "jobspy", "google": "jobspy",
    "gmail": "gmail",
    "remoteok": "remote_boards", "himalayas": "remote_boards", "weworkremotely": "remote_boards",
    "hn": "startup_feeds",
}


def _store(
    db: Session,
    user_id: str,
    jobs: list[RawJob],
    criteria: dict[str, Any],
    experience_band: str,
    runs_by_group: dict[str, int] | None = None,
) -> tuple[int, int, dict[str, dict[str, int]]]:
    """The door. Every job is stored. Some are stored filtered, with a reason.

    Returns (kept, filtered, per_group) so the sources card can print real numbers.
    """
    runs_by_group = runs_by_group or {}
    reposts = _repost_counts(db, user_id)
    companies = {c.slug: c for c in db.scalars(select(Company).where(Company.user_id == user_id))}
    kept = filtered = 0
    link_checks = 0
    per_group: dict[str, dict[str, int]] = {}

    unreadable: list[str] = []

    for raw in jobs:
        try:
            enrich.enrich(raw)
        except Exception as exc:
            # One malformed posting out of several hundred must never end the hunt.
            # It is counted and named in the run detail rather than swallowed.
            unreadable.append(f"{raw.company_name}: {raw.title} ({exc.__class__.__name__})")
            log.warning("could not read %s at %s: %s", raw.title, raw.company_name, exc)
            continue
        key = dedupe.key_for(raw)
        existing = db.scalar(select(Job).where(Job.user_id == user_id, Job.dedupe_key == key))

        verdict = relevance.check(raw, criteria, experience_band=experience_band)
        reason = verdict.reason if not verdict.keep else None
        flag_keys: list[str] = []

        if verdict.keep:
            n = reposts.get((dedupe.norm_company(raw.company_name), dedupe.norm_title(raw.title)), 0)
            check_link = link_checks < LINK_CHECK_LIMIT
            found = flags.all_flags(raw, repost_count=n, check_link=check_link)
            if check_link:
                link_checks += 1
            for f in found:
                flag_keys.append(f.key)
                if f.hide and reason is None:
                    reason = f.reason

        is_filtered = reason is not None
        group = raw.raw.get("source_group") or SOURCE_GROUP.get(raw.source, raw.source)
        bucket = per_group.setdefault(group, {"kept": 0, "filtered": 0})
        if is_filtered:
            filtered += 1
            bucket["filtered"] += 1
        else:
            kept += 1
            bucket["kept"] += 1

        company = companies.get(raw.raw.get("company_slug", ""))
        lo, hi = seniority.parse_years(raw.description)

        if existing is not None:
            existing.last_seen_at = utcnow()
            existing.source_url = raw.source_url or existing.source_url
            existing.apply_url = raw.apply_url or existing.apply_url
            if raw.description and len(raw.description) > len(existing.description or ""):
                existing.description = raw.description
            # A job the user unhid stays visible. Their click outranks our filter.
            if not existing.unhidden:
                existing.filtered_out = is_filtered
                existing.filtered_reason = reason
            existing.flags = flag_keys
            _sync_requirements(db, existing, raw)
            continue

        job = Job(
            user_id=user_id,
            company_id=company.id if company else None,
            title=raw.title or "untitled role",
            company_name=raw.company_name or "unknown",
            location=cities.describe(raw.location),
            remote=raw.remote,
            pay_min=raw.pay_min,
            pay_max=raw.pay_max,
            pay_text=raw.pay_text,
            description=raw.description,
            source=raw.source,
            source_logo=raw.source_logo or raw.raw.get("logo_key"),
            source_url=raw.source_url,
            apply_url=raw.apply_url,
            posted_at=_tz(raw.posted_at),
            dedupe_key=key,
            seniority=seniority.classify(raw.title, raw.description),
            years_min=lo,
            years_max=hi,
            role_family=role_family.classify(raw.title, raw.description),
            is_startup=raw.is_startup or (company.is_startup if company else False),
            filtered_out=is_filtered,
            filtered_reason=reason,
            flags=flag_keys,
            ingestion_run_id=runs_by_group.get(group),
            raw=raw.raw,
        )
        db.add(job)
        db.flush()
        _sync_requirements(db, job, raw)

    db.flush()
    if unreadable:
        log.warning("%d postings could not be read: %s", len(unreadable), unreadable[:3])
    return kept, filtered, per_group


def _sync_requirements(db: Session, job: Job, raw: RawJob) -> None:
    required, preferred = enrich.requirements(raw.description)
    have = {(r.kind, r.skill) for r in job.requirements}
    for kind, skills in (("required", required), ("preferred", preferred)):
        for s in skills:
            if (kind, s) not in have:
                db.add(JobRequirement(job_id=job.id, kind=kind, skill=s))
    db.flush()
