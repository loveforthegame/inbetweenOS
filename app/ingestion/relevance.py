"""Relevance, at the door.

Hard rule 5: filtering happens at ingestion, not at query time. The wrong jobs are
never even scored. Hard rule 3: nothing is dropped. A job that fails a check is STORED
with `filtered_out=True` and a `filtered_reason` the user can read and undo.

Written from scratch from the demo's own filtered drawer, which states the five
rejection shapes it shows:

    agency repost · your chip: no service companies · ghost job · dead link · asks 9+ yrs

Deterministic, never asks a model (BUILD_PLAN section 4).
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from typing import Any

from app.connectors.base import RawJob
from app.ingestion import cities, role_family, seniority


@dataclass
class Verdict:
    keep: bool
    reason: str | None = None  # readable, present whenever keep is False
    flags: list[str] | None = None


def _text(job: RawJob) -> str:
    return f"{job.title}\n{job.company_name}\n{job.location}\n{job.description}"


def _stem(word: str) -> str:
    """Enough stemming to match 'company' from 'companies' and nothing more. A real
    stemmer would be a dependency for one rule."""
    for suffix, keep in (("ies", 3), ("es", 2), ("s", 1)):
        if len(word) > 4 and word.endswith(suffix):
            return word[: -keep]
    return word


def _matches_term(term: str, haystack: str) -> bool:
    """A chip term matches on whole words, so 'no service companies' matches "Acme
    Service Company" but never 'DevServices Platform'. Only the LAST word is stemmed,
    which is where plurals actually differ."""
    words = [w for w in re.split(r"\s+", term.strip().lower()) if w]
    if not words:
        return False
    parts = [re.escape(w) for w in words[:-1]] + [re.escape(_stem(words[-1])) + r"\w{0,4}"]
    pattern = r"\b" + r"\W+".join(parts) + r"\b"
    return bool(re.search(pattern, haystack, re.I))


def check(job: RawJob, criteria: dict[str, Any], *, experience_band: str = "") -> Verdict:
    """One job against the user's chips. Returns keep plus, when not, the sentence."""
    hay = _text(job)
    title_and_co = f"{job.title} {job.company_name}"

    # 1. The user's own exclude chips come first, because they are the user's words.
    for term in criteria.get("exclude") or []:
        if _matches_term(term, title_and_co) or _matches_term(term, job.description[:2500]):
            return Verdict(False, f"your chip: no {term}")

    # 2. Role family. A queue that mixes product and dev is still a queue of the
    #    families you asked for.
    wanted = criteria.get("families") or []
    if wanted:
        fam = role_family.classify(job.title, job.description)
        if fam is None:
            return Verdict(
                False,
                f"the title and the ad both fail to say what kind of role this is, and "
                f"your chip asks for {' + '.join(wanted)}",
            )
        if fam not in wanted:
            return Verdict(False, f"{fam} role, and your chip asks for {' + '.join(wanted)}")

    # 3. Where. Remote means remote; relocation is its own chip (OPEN_DECISIONS C).
    verdict = _check_where(job, criteria)
    if verdict is not None:
        return verdict

    # 4. Seniority band. The chip wins over the profile band, because a chip is what
    #    the user typed for this hunt.
    lo, hi = seniority.parse_years(job.description)
    level = seniority.classify(job.title, job.description)
    years_max = criteria.get("years_max")
    if years_max is not None:
        # A chip is an instruction, not a hint, so it gets no slack. The profile band
        # below still does, because a band is a rough self-description.
        if lo is not None and lo > years_max:
            return Verdict(False, f"asks {lo}+ yrs, your chip says up to {years_max}")
        rng = seniority.LEVEL_RANGE.get(level or "")
        if lo is None and rng and rng[0] > years_max:
            return Verdict(
                False, f"{level} role, usually {rng[0]}+ yrs, your chip says up to {years_max}"
            )
    mismatch = seniority.band_mismatch(experience_band, lo, hi, level)
    if mismatch:
        return Verdict(False, mismatch)

    # 4b. Freshness. An old posting is usually a filled one.
    max_age = criteria.get("max_age_days")
    if max_age and job.posted_at:
        age = _age_days(job.posted_at)
        if age is not None and age > max_age:
            return Verdict(False, f"posted {age}d ago, your chip asks for {max_age} days")

    # 5. Pay floor. Only when the posting states pay: an unstated salary is not a
    #    reason to hide a job, it is a reason to say the pay is unstated.
    pay_min = criteria.get("pay_min")
    if pay_min and job.pay_max is not None and job.pay_max < pay_min:
        return Verdict(False, f"pay tops out at {_lakh(job.pay_max)}, your floor is {_lakh(pay_min)}")

    return Verdict(True)


def _check_where(job: RawJob, criteria: dict[str, Any]) -> Verdict | None:
    wanted_cities = [c for c in (criteria.get("cities") or []) if c]
    wants_remote = bool(criteria.get("remote"))
    relocation = bool(criteria.get("relocation"))
    if not wanted_cities and not wants_remote:
        return None

    loc = job.location or ""
    job_city = cities.canonical_city(loc)
    job_remote = job.remote or cities.is_remote(loc) or cities.is_remote(job.description[:600])

    if job_city and job_city in wanted_cities:
        return None
    if wants_remote and job_remote and (cities.in_india(loc) or not loc.strip() or relocation):
        return None
    if relocation and not job_remote:
        return None  # the relocation chip is what admits onsite-abroad roles

    if job_remote and wants_remote:
        return Verdict(False, "remote, but not remote from India, and relocation is off")
    where = job_city or (loc.strip() or "somewhere unstated")
    asked = " or ".join(wanted_cities + (["remote"] if wants_remote else []))
    return Verdict(False, f"in {where}, your chip asks for {asked}")


def age_days(posted: dt.datetime | None) -> int | None:
    """Days since the posting went up. Naive and aware datetimes both arrive from the
    boards, so both are handled rather than raising mid-hunt."""
    if posted is None:
        return None
    now = dt.datetime.now(dt.timezone.utc)
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=dt.timezone.utc)
    return max(0, (now - posted).days)


_age_days = age_days


def _lakh(rupees: int) -> str:
    if rupees >= 10_000_000:
        return f"₹{rupees / 10_000_000:.1f}Cr".replace(".0Cr", "Cr")
    return f"₹{rupees / 100_000:.0f}L"
