"""Quality flags: agency repost, ghost job, dead link, expired.

Hard rule 3 in its strictest form. A quality signal NEVER drops a job. It attaches a
flag and a sentence, and the job appears in the filtered drawer where the user can
unhide it. The demo's own drawer is the specification:

    TalentBridge  agency repost, 96% match of the Razorpay JD, employer stripped
    GrowthKart    ghost job, posted 3x in 90 days
    Zylo Labs     dead link, removed 41 days ago

Deterministic, never asks a model.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

import httpx

from app.connectors.base import USER_AGENT, RawJob

# Recruitment agencies and staffing firms rebadge a client's job ad and strip the
# employer. The name pattern is the cheap, reliable signal.
AGENCY_WORDS = re.compile(
    r"\b(staffing|recruit(?:ment|ers?|ing)|consultanc(?:y|ies)|consultants?|manpower|"
    r"talent\s*(?:bridge|solutions?|acquisition\s*partners?)|hr\s*services|placements?|"
    r"outsourcing|resourcing|headhunt\w*|search\s*partners?)\b",
    re.I,
)
CLIENT_TELL = re.compile(
    r"\b(our client|a leading|one of our clients|client of ours|mnc client|confidential client)\b", re.I
)

EXPIRY_WORDS = re.compile(r"\b(position (?:has been )?(?:filled|closed)|no longer accepting|applications closed)\b", re.I)

GHOST_REPOST_THRESHOLD = 3  # same title at same company seen this many times in the window
GHOST_WINDOW_DAYS = 90
STALE_DAYS = 45


@dataclass
class Flag:
    key: str
    reason: str
    hide: bool = True  # goes to the filtered drawer, still stored and unhideable


def agency_repost(job: RawJob) -> Flag | None:
    name = job.company_name or ""
    if AGENCY_WORDS.search(name):
        return Flag("agency", f"agency repost, {name} is a staffing firm and the employer is stripped")
    if CLIENT_TELL.search(job.description[:1500]) and not AGENCY_WORDS.search(name):
        return Flag("agency", "agency repost, the ad says 'our client' and never names the employer")
    return None


def ghost_job(job: RawJob, repost_count: int) -> Flag | None:
    if repost_count >= GHOST_REPOST_THRESHOLD:
        return Flag(
            "ghost",
            f"ghost job, posted {repost_count}x in {GHOST_WINDOW_DAYS} days",
        )
    return None


def expired(job: RawJob, *, now: dt.datetime | None = None) -> Flag | None:
    now = now or dt.datetime.now(dt.timezone.utc)
    if EXPIRY_WORDS.search(job.description[:2000]):
        return Flag("expired", "the posting says it is closed")
    if job.posted_at is not None:
        posted = job.posted_at if job.posted_at.tzinfo else job.posted_at.replace(tzinfo=dt.timezone.utc)
        age = (now - posted).days
        if age > STALE_DAYS:
            return Flag("stale", f"posted {age} days ago, older than the {STALE_DAYS} day window")
    return None


def dead_link(url: str, *, timeout: float = 8.0) -> Flag | None:
    """One HEAD request. Called only for jobs that already survived relevance, so a
    hunt never spends a hundred requests proving links we were going to hide anyway.
    A network error is NOT a dead link: we cannot tell, so we do not claim."""
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as c:
            r = c.head(url)
            if r.status_code == 405:  # some boards refuse HEAD
                r = c.get(url)
    except httpx.HTTPError:
        return None
    if r.status_code in (404, 410):
        return Flag("dead", f"dead link, the board answers {r.status_code}")
    return None


def all_flags(job: RawJob, *, repost_count: int = 0, check_link: bool = False) -> list[Flag]:
    found: list[Flag] = []
    for f in (agency_repost(job), ghost_job(job, repost_count), expired(job)):
        if f:
            found.append(f)
    if check_link:
        f = dead_link(job.source_url)
        if f:
            found.append(f)
    return found
