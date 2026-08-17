"""Company discovery: add any company by name and have its board found.

Probes the public, keyless endpoints of each ATS in turn and keeps the first that
answers with postings. No scraping, no key, no browser. If nothing answers, it SAYS
nothing answered rather than pretending the company has no openings.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.connectors import ashby, greenhouse, lever, recruitee, smartrecruiters, workable
from app.connectors.base import SourceUnavailable

DATA = Path(__file__).resolve().parents[1] / "data" / "companies.json"

# Probed in this order. Ashby and Greenhouse cover most startups; SmartRecruiters and
# Workable cover the larger Indian employers.
PROBES = [
    ("greenhouse", greenhouse),
    ("lever", lever),
    ("ashby", ashby),
    ("smartrecruiters", smartrecruiters),
    ("workable", workable),
    ("recruitee", recruitee),
]


@dataclass
class Found:
    ats_kind: str
    ats_token: str
    board_url: str
    open_roles: int


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower())


def token_candidates(name: str) -> list[str]:
    base = slugify(name)
    out = [base]
    hyphen = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    if hyphen and hyphen != base:
        out.append(hyphen)
    words = [w for w in re.split(r"[^a-z0-9]+", (name or "").lower()) if w]
    if len(words) > 1:
        out.append(words[0])
    return [t for t in dict.fromkeys(out) if t]


def discover(name: str) -> Found | None:
    """Returns the first live board, or None. Never raises on a miss: a company with
    no public board is a fact, not an error."""
    for token in token_candidates(name):
        for kind, module in PROBES:
            try:
                jobs = module.fetch(token, company_name=name)
            except (SourceUnavailable, ValueError):
                continue
            except Exception:
                continue
            if jobs:
                return Found(kind, token, module.board_url(token), len(jobs))
    return None


def seed_companies() -> list[dict]:
    """The curated list. A data file versioned with the app, not baked into code."""
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    return [c for c in payload.get("companies", []) if c.get("ats_kind") and c.get("ats_token")]


def seed_all() -> list[dict]:
    """Including the ones with no public board, so they still exist as companies the
    Gmail alert path and the tracker can attach to."""
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    return list(payload.get("companies", []))


FETCHERS = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
    "workable": workable,
    "recruitee": recruitee,
}


def fetcher_for(ats_kind: str):
    from app.connectors import workday

    if ats_kind == "workday":
        return workday
    return FETCHERS.get(ats_kind)
