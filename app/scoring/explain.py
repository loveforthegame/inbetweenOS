"""Turning stored factors into the two sentences the UI shows.

Both read `matches.factors`. Nothing is recomputed, so the "here because" line on Today
and the "Why 87" line on the job kit can never disagree with the ring.
"""
from __future__ import annotations

from typing import Any

# Words that overlap between any CV and any job ad. Naming them as the reason a role
# suits you tells the reader nothing and makes the match look accidental.
_THIN_WORDS = frozenset(
    """first time user users app apps thing things people place places month months
    stage stages level levels scale focus based across driving drive owning owns
    partner partners global local senior junior teams company companies""".split()
)


def available(factors: dict[str, Any]) -> list[dict[str, Any]]:
    return [f for f in (factors or {}).get("factors", []) if f.get("available")]


def why_summary(factors: dict[str, Any]) -> str:
    """'Strongest on keywords, 14 of 15. Weakest on profile similarity, 21 of 25.'"""
    live = available(factors)
    if not live:
        return "Not enough of this posting could be read to explain a score."
    ranked = sorted(live, key=lambda f: (f["points"] / f["weight"]) if f["weight"] else 0)
    weak, strong = ranked[0], ranked[-1]
    if strong["key"] == weak["key"]:
        return f"Only one factor could be scored: {strong['label'].lower()}, {strong['points']} of {strong['weight']}."
    return (
        f"Strongest on {strong['label'].lower()}, {strong['points']} of {strong['weight']}. "
        f"Weakest on {weak['label'].lower()}, {weak['points']} of {weak['weight']}."
    )


def here_because(factors: dict[str, Any], job: dict[str, Any]) -> str:
    """The one line under a queue row. Built only from evidence that was actually
    recorded, so it never claims a reason the score did not use."""
    parts: list[str] = []
    by_key = {f["key"]: f for f in (factors or {}).get("factors", [])}

    req = by_key.get("required")
    if req and req.get("evidence"):
        parts.append(", ".join(req["evidence"][:3]) + " match your chunks")

    kw = by_key.get("keywords")
    if kw and len(parts) < 2:
        # Only words worth naming. Citing "time" and "user" as the reason a job suits
        # you reads as the app grasping, and those two were the actual evidence shown.
        words = [w for w in (kw.get("evidence") or []) if len(w) > 4 and w not in _THIN_WORDS]
        if words:
            parts.append(", ".join(words[:3]) + " in the ad and in your knowledge base")

    prefs = by_key.get("preferences")
    if prefs and prefs.get("evidence") and prefs["evidence"] != ["no preference chips set"]:
        parts.append("matches your chips: " + ", ".join(prefs["evidence"][:2]))

    # Age is on every card now, so it only belongs here when it is genuinely a reason:
    # this week, and within whatever the freshness chip asked for. Citing "posted 6d
    # ago" as a plus on a search for the last 5 days was the opposite of a reason.
    days = job.get("posted_days")
    limit = min(7, job.get("max_age_days") or 7)
    if days is not None and days <= limit:
        when = "today" if days == 0 else f"{days}d ago"
        parts.append(f"posted {when}")

    if not parts:
        return "here because: it survived every filter you set, and nothing in it stood out either way"
    return "here because: " + " · ".join(parts[:3])
