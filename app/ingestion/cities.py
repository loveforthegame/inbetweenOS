"""Places. Written from scratch for this app.

"Remote means remote" is a decided rule (OPEN_DECISIONS C). A remote chip matches
remote-from-India roles. Onsite-abroad roles arrive only when the separate
"open to relocation" chip is present.
"""
from __future__ import annotations

import re

# Aliases the boards actually print, mapped to one canonical name each.
CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "delhi": "Delhi NCR", "new delhi": "Delhi NCR", "gurgaon": "Delhi NCR",
    "gurugram": "Delhi NCR", "noida": "Delhi NCR", "ncr": "Delhi NCR", "faridabad": "Delhi NCR",
    "hyderabad": "Hyderabad", "secunderabad": "Hyderabad",
    "pune": "Pune", "chennai": "Chennai", "madras": "Chennai",
    "kolkata": "Kolkata", "calcutta": "Kolkata",
    "ahmedabad": "Ahmedabad", "jaipur": "Jaipur", "kochi": "Kochi", "cochin": "Kochi",
    "coimbatore": "Coimbatore", "indore": "Indore", "chandigarh": "Chandigarh",
    "trivandrum": "Thiruvananthapuram", "thiruvananthapuram": "Thiruvananthapuram",
    "bhubaneswar": "Bhubaneswar", "nagpur": "Nagpur", "surat": "Surat", "lucknow": "Lucknow",
}

INDIA_TOKENS = {"india", "in", "bharat"}

REMOTE_RX = re.compile(r"\b(remote|work from home|wfh|anywhere|distributed)\b", re.I)
HYBRID_RX = re.compile(r"\bhybrid\b", re.I)
ONSITE_RX = re.compile(r"\b(on[- ]?site|in[- ]?office)\b", re.I)


def canonical_city(text: str) -> str | None:
    found = canonical_cities(text)
    return found[0] if found else None


def canonical_cities(text: str) -> list[str]:
    """Every city named, in the order they appear. "Pune or Bangalore" is two cities,
    and returning only the first quietly halved what the user asked for."""
    t = (text or "").lower()
    hits: list[tuple[int, str]] = []
    for alias, name in CITY_ALIASES.items():
        m = re.search(r"\b" + re.escape(alias) + r"\b", t)
        if m:
            hits.append((m.start(), name))
    out: list[str] = []
    for _, name in sorted(hits):
        if name not in out:
            out.append(name)
    return out


def is_remote(text: str) -> bool:
    return bool(REMOTE_RX.search(text or ""))


def in_india(text: str) -> bool:
    t = (text or "").lower()
    if canonical_city(t):
        return True
    return any(re.search(r"\b" + tok + r"\b", t) for tok in INDIA_TOKENS)


def work_mode(text: str) -> str:
    t = text or ""
    if HYBRID_RX.search(t):
        return "hybrid"
    if is_remote(t):
        return "remote"
    if ONSITE_RX.search(t):
        return "onsite"
    return "unstated"


def describe(location: str) -> str:
    """The one string the UI prints for a location, so it never differs by screen."""
    city = canonical_city(location)
    mode = work_mode(location)
    if city and mode in ("hybrid", "onsite", "remote"):
        return f"{city}, {mode}"
    if city:
        return city
    if mode == "remote":
        return "Remote, India" if in_india(location) else "Remote"
    return (location or "").strip() or "location not stated"
