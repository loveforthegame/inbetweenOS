"""Deduplication. The same role reached from Naukri, the company's own board, and a
Gmail alert is ONE job with the best link, not three rows.

Deterministic. The key is (normalised company, normalised title, normalised city), so
"Sr. Software Engineer II" at "Razorpay Software Pvt Ltd" in "Bangalore" collapses onto
"Senior Software Engineer 2" at "Razorpay" in "Bengaluru".
"""
from __future__ import annotations

import hashlib
import re

from app.connectors.base import RawJob
from app.ingestion import cities

_SUFFIXES = re.compile(
    r"\b(pvt|private|ltd|limited|llp|inc|incorporated|corp|corporation|technologies|"
    r"technology|labs|software|solutions|services|india|global|holdings|group|co)\b\.?",
    re.I,
)
_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}
_TITLE_NOISE = re.compile(
    r"\b(remote|hybrid|onsite|on-site|full[- ]time|part[- ]time|contract|urgent|hiring|"
    r"immediate joiner|w/?m/?d|m/?f/?d|all genders)\b",
    re.I,
)
_BRACKETS = re.compile(r"[\(\[\{][^\)\]\}]*[\)\]\}]")


def norm_company(name: str) -> str:
    s = (name or "").lower()
    s = _BRACKETS.sub(" ", s)
    s = _SUFFIXES.sub(" ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def norm_title(title: str) -> str:
    s = (title or "").lower()
    s = _BRACKETS.sub(" ", s)
    s = _TITLE_NOISE.sub(" ", s)
    s = re.sub(r"\bsr\.?\b", "senior", s)
    s = re.sub(r"\bjr\.?\b", "junior", s)
    s = re.sub(r"\bsde\b", "software engineer", s)
    s = re.sub(r"\bpm\b", "product manager", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    parts = [_ROMAN.get(w, w) for w in s.split()]
    return " ".join(parts)


def norm_place(location: str) -> str:
    city = cities.canonical_city(location)
    if city:
        return city.lower()
    if cities.is_remote(location):
        return "remote"
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (location or "").lower()).split())[:40]


# A source that cannot name the employer, such as a Gmail alert carrying five links
# under one subject line, would otherwise collapse all five onto one key and silently
# lose four real jobs to a "duplicate" count. When the company is unknown, the link IS
# the identity.
UNNAMED_COMPANIES = {"from your alerts", "unknown", "confidential", ""}


def key_for(job: RawJob) -> str:
    company = norm_company(job.company_name)
    if company in {norm_company(c) for c in UNNAMED_COMPANIES}:
        raw = f"url|{(job.source_url or '').strip().lower()}"
    else:
        raw = f"{company}|{norm_title(job.title)}|{norm_place(job.location)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:32]


# Which source wins when the same role arrives from several. The company's own board
# beats an aggregator, because its link is the one that still works next week.
SOURCE_RANK = {
    "greenhouse": 10, "lever": 10, "ashby": 10, "smartrecruiters": 10,
    "workable": 9, "recruitee": 9, "workday": 9,
    "naukri": 5, "linkedin": 4, "indeed": 4, "glassdoor": 3,
    # A public remote board is not the company's own board, so it loses to one, and it
    # beats a scraped aggregator because its link is a real posting page.
    "remoteok": 6, "himalayas": 6, "weworkremotely": 6,
    # A forum post is a person typing, so it loses every tie. Its link still works.
    "hn": 2,
    "zip_recruiter": 3, "google": 2, "gmail": 1,
}


def rank(source: str) -> int:
    return SOURCE_RANK.get((source or "").lower(), 1)


def better(candidate: RawJob, incumbent: RawJob) -> bool:
    """Is the candidate the row we should keep? Higher source rank wins; on a tie the
    one that actually has an apply link wins, because everything an applier does
    depends on it."""
    if rank(candidate.source) != rank(incumbent.source):
        return rank(candidate.source) > rank(incumbent.source)
    if bool(candidate.apply_url) != bool(incumbent.apply_url):
        return bool(candidate.apply_url)
    return len(candidate.description or "") > len(incumbent.description or "")


def collapse(jobs: list[RawJob]) -> tuple[list[RawJob], int]:
    """Returns (kept, duplicates_removed). Order of first appearance is preserved."""
    best: dict[str, RawJob] = {}
    order: list[str] = []
    dupes = 0
    for j in jobs:
        k = key_for(j)
        if k not in best:
            best[k] = j
            order.append(k)
            continue
        dupes += 1
        if better(j, best[k]):
            # Keep the better row, but never lose an apply link we already had.
            if not j.apply_url and best[k].apply_url:
                j.apply_url = best[k].apply_url
            best[k] = j
        elif not best[k].apply_url and j.apply_url:
            best[k].apply_url = j.apply_url
    return [best[k] for k in order], dupes
