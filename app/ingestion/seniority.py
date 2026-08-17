"""Seniority and years-of-experience parsing. Deterministic, never asks a model.

Written from scratch from the demo's stated behaviour: the profile carries an
experience band ("2-5 years · mid") whose stated purpose is "drives the seniority
filter", and the filtered drawer shows the rejection "asks 9+ yrs, your band is 2-5".
Both of those need a band on the job and a band on the user, compared numerically.
"""
from __future__ import annotations

import re

# Ordered least to most senior. The label is what the UI prints.
LEVELS: list[tuple[str, tuple[int, int]]] = [
    ("intern", (0, 0)),
    ("junior", (0, 2)),
    ("mid", (2, 5)),
    ("senior", (5, 9)),
    ("staff", (8, 14)),
    ("lead", (7, 15)),
    ("director", (10, 25)),
]
LEVEL_RANGE = dict(LEVELS)

_TITLE_PATTERNS: list[tuple[str, str]] = [
    ("intern", r"\b(intern|internship|trainee|apprentice)\b"),
    ("director", r"\b(director|head of|vp\b|vice president|chief|cxo|cto|cpo)\b"),
    ("staff", r"\b(staff|principal|architect|distinguished|fellow)\b"),
    ("senior", r"\b(senior|sr\.?|sde\s*(?:ii|iii|3|2)\b|ii{1,2}\b)\b"),
    ("junior", r"\b(junior|jr\.?|graduate|entry[- ]level|associate|fresher|sde\s*(?:i|1)\b)\b"),
    # "manager" on its own is a job family, not a rank. Matching it made every Product
    # Manager a lead asking 7 to 15 years, so a 3-year band filtered nothing at all.
    # Only the titles that really do mean people-leadership count.
    ("lead", r"\b(lead|engineering manager|em\b|group (?:pm|product manager)|"
              r"senior manager|general manager|gm\b)\b"),
]

_YEARS_RANGE = re.compile(r"(\d{1,2})\s*(?:-|to|–|\u2014)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I)
_YEARS_MIN = re.compile(r"(\d{1,2})\s*\+\s*(?:years?|yrs?)", re.I)
_YEARS_AT_LEAST = re.compile(r"(?:at least|minimum(?: of)?|min\.?)\s*(\d{1,2})\s*(?:years?|yrs?)", re.I)
_YEARS_PLAIN = re.compile(r"(\d{1,2})\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+|professional\s+|work\s+)?experience", re.I)


def parse_years(text: str) -> tuple[int | None, int | None]:
    """(min, max) years asked for. None where the posting does not say."""
    t = text or ""
    m = _YEARS_RANGE.search(t)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return (min(lo, hi), max(lo, hi))
    for rx in (_YEARS_AT_LEAST, _YEARS_MIN):
        m = rx.search(t)
        if m:
            return (int(m.group(1)), None)
    m = _YEARS_PLAIN.search(t)
    if m:
        return (int(m.group(1)), None)
    return (None, None)


def classify(title: str, description: str = "") -> str | None:
    t = title or ""
    for level, pattern in _TITLE_PATTERNS:
        if re.search(pattern, t, re.I):
            return level
    lo, hi = parse_years(description)
    if lo is None:
        return None
    for level, (a, b) in LEVELS:
        if level == "intern":
            continue
        if a <= lo <= b:
            return level
    return "director" if lo >= 10 else None


def parse_band(band: str) -> tuple[int, int]:
    """The user's own band string from the profile, for example '2-5 years · mid'."""
    b = band or ""
    m = re.search(r"(\d{1,2})\s*(?:-|to|–|\u2014)\s*(\d{1,2})", b)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return (min(lo, hi), max(lo, hi))
    m = re.search(r"(\d{1,2})\s*\+", b)
    if m:
        return (int(m.group(1)), int(m.group(1)) + 6)
    for level, rng in LEVELS:
        if re.search(r"\b" + level + r"\b", b, re.I):
            return rng
    # "3 years" is what a person types. Reading it as nothing switched the seniority
    # filter off completely, which is how Director roles reached a 3-year queue.
    m = re.search(r"(\d{1,2})", b)
    if m:
        n = int(m.group(1))
        return (max(0, n - 1), n + 2)
    return (0, 30)  # nothing stated: never filter on a band we do not have


# How far outside the user's band a posting may sit before it is flagged. Two years
# either way, because postings round their asks and a hard equality would filter most
# of the market.
SLACK = 2


def band_mismatch(
    user_band: str,
    job_min: int | None,
    job_max: int | None,
    level: str | None = None,
) -> str | None:
    """The readable reason, or None when it fits. Never returns True/False, because
    hard rule 3 needs a sentence, not a boolean."""
    lo, hi = parse_band(user_band)
    if lo == 0 and hi == 30:
        return None
    if job_min is not None and job_min > hi + SLACK:
        return f"asks {job_min}+ yrs, your band is {lo}-{hi}"
    if job_max is not None and job_max < lo - SLACK:
        return f"tops out at {job_max} yrs, your band is {lo}-{hi}"
    # Most ads never state years. The rank in the title does, and ignoring it is why a
    # Staff and a Director role sat in a 3-year queue.
    if job_min is None and job_max is None and level:
        rng = LEVEL_RANGE.get(level)
        if rng and rng[0] > hi + SLACK:
            return f"{level} role, usually {rng[0]}+ yrs, your band is {lo}-{hi}"
        if rng and rng[1] < lo - SLACK:
            return f"{level} role, your band is {lo}-{hi}"
    return None
