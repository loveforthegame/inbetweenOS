"""Y Combinator companies that are hiring right now.

There is no public jobs feed from Y Combinator. `api.ycombinator.com/v0.1/companies` is
first party but pages 25 at a time across 248 pages, and Work at a Startup answers 406
without a browser session. So this reads YC's public company directory, filters it to the
ones marked as hiring, and then finds each one's own public job board using the same
discovery the "add a company by name" box uses. The jobs are real, from the company's own
board, which is also the link that still works next week.

The directory comes from `yc-oss/api`, an open mirror of YC's public data, in one request
instead of 248. None of it is redistributed: it is read on this machine and cached in the
user's own folder. Recorded in NOTICE.

Two costs are managed here rather than hidden:

- The directory is 2.5MB, so it is cached on disk and re-read at most once a day.
- Discovery probes up to six ATS providers per company, so a hunt probes a small number of
  new companies and SAYS how many it has not reached yet. A capped search that reads as a
  finished one is the thing this project keeps refusing to ship.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from app.connectors.base import SourceUnavailable, get_json

READ_ONLY = True
AUTHENTICATED = False  # a public JSON file, no key, no cookie, no account
KEY = "yc"
LOGO = "ycombinator"
FEED_URL = "https://yc-oss.github.io/api/companies/hiring.json"

# How long the directory is trusted before it is fetched again. A batch is announced twice
# a year, so a day is generous.
CACHE_HOURS = 24

# A five person company three months out of a batch has no applicant tracking system, and
# probing it spends eighteen requests to learn nothing. Team size is the cheapest signal
# that a company runs a real board.
MIN_TEAM = 20

# India, because that is where the door is. This narrows DISCOVERY only. Once a board is
# known, every job on it goes through the same door as everything else and is rejected
# there with a reason, not here.
INDIA_WORDS = ("india", "bengaluru", "bangalore", "mumbai", "pune", "delhi", "gurgaon",
               "noida", "hyderabad", "chennai", "kolkata", "ahmedabad")

# Remote is its own tier, not a synonym for home. Nearly every YC company lists "Remote"
# in its regions, so counting it as home ranked Stripe and Deel above Razorpay and spent
# the first six hunts on companies whose jobs the door then rejected on location.
REMOTE_WORDS = ("remote",)


def _home() -> Path:
    from app.config import get_settings

    return get_settings().home


def _cache_path() -> Path:
    return _home() / "yc_hiring.json"


def _probed_path() -> Path:
    return _home() / "yc_probed.json"


def _age_hours(p: Path) -> float:
    if not p.exists():
        return float("inf")
    age = dt.datetime.now(dt.timezone.utc).timestamp() - p.stat().st_mtime
    return age / 3600.0


def hiring(force: bool = False) -> tuple[list[dict[str, Any]], str]:
    """The directory, and a plain word about where it came from.

    A network failure with a cache on disk uses the cache and says so. Yesterday's list of
    companies is worth far more than an empty hunt, and pretending it is today's would be
    the dishonest half.
    """
    path = _cache_path()
    fresh = _age_hours(path) < CACHE_HOURS

    if fresh and not force:
        try:
            return json.loads(path.read_text(encoding="utf-8")), "cached"
        except (json.JSONDecodeError, OSError):
            pass  # a corrupt cache is a reason to fetch, not to fail

    try:
        data = get_json(FEED_URL)
    except SourceUnavailable:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8")), "yesterday's list, the feed did not answer"
            except (json.JSONDecodeError, OSError):
                pass
        raise

    companies = data if isinstance(data, list) else (data.get("companies") or [])
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(companies), encoding="utf-8")
    except OSError:
        pass  # no cache is slower, not broken
    return companies, "fetched"


def tier(c: dict[str, Any]) -> int:
    """0 India, 1 remote, 2 somewhere else. Which gets probed first."""
    where = f"{c.get('all_locations') or ''} {' '.join(c.get('regions') or [])}".lower()
    if any(w in where for w in INDIA_WORDS):
        return 0
    if any(w in where for w in REMOTE_WORDS):
        return 1
    return 2


def candidates(companies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Worth probing, best first.

    India, then remote, then everywhere else, and the biggest team inside each group.
    Nothing is excluded on location: a company here is one whose board might be worth
    reading, and every job on it still faces the same door.
    """
    out = [
        c
        for c in companies
        if c.get("isHiring")
        and (c.get("status") or "Active") == "Active"
        and (c.get("team_size") or 0) >= MIN_TEAM
        and c.get("name")
    ]
    out.sort(key=lambda c: (tier(c), -(c.get("team_size") or 0)))
    return out


def batch(pool: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    """One hunt's worth, mixed so the source is useful on the day it is switched on.

    Taking the top `size` in tier order sounds right and shipped a source that found
    nothing. Measured on the real feed: the ten highest ranked are Indian, and Razorpay,
    Cashfree, Drip Capital and the rest run their own careers pages rather than any of the
    six systems discovery can read. So the first hunt returned zero boards, and it only
    started working around the sixth, once it reached the American companies that do.

    Nobody hunts six times before deciding a feature is broken. Half the batch comes from
    India first, and the rest from wherever the biggest teams are, so a first hunt finds
    something and the Indian companies still get tried first.
    """
    if size <= 0 or not pool:
        return []
    home = [c for c in pool if tier(c) == 0]
    rest = [c for c in pool if tier(c) != 0]
    half = size // 2
    picked = home[:half] + rest[: size - half]
    # A short side does not waste its slots. With no Indian companies left, the whole
    # batch comes from the rest, and the other way round.
    if len(picked) < size:
        seen = {id(c) for c in picked}
        picked += [c for c in pool if id(c) not in seen][: size - len(picked)]
    return picked[:size]


def read_probed() -> dict[str, str]:
    """Companies already probed and found to have no readable board.

    A file rather than a table. It is derived data that can be thrown away and rebuilt, it
    would otherwise put a thousand boardless companies into "Your companies", and it must
    not travel inside an export of somebody's job hunt.

    ponytail: a miss is remembered forever, so a startup that buys a Greenhouse next year
    is never looked at again. The ceiling is one stale slug per company. The upgrade path
    is storing the date next to it and re-probing anything older than a few months.
    """
    path = _probed_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def remember_miss(slug: str) -> None:
    data = read_probed()
    data[slug] = "no public board"
    try:
        path = _probed_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=0), encoding="utf-8")
    except OSError:
        pass
