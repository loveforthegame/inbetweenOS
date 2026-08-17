"""Turning stored factors into the two sentences the UI shows.

Both read `matches.factors`. Nothing is recomputed, so the "here because" line on Today
and the "Why 87" line on the job kit can never disagree with the ring.
"""
from __future__ import annotations

from typing import Any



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

    sk = by_key.get("skills")
    if sk and sk.get("evidence"):
        parts.append(", ".join(sk["evidence"][:3]) + " match your chunks")

    role = by_key.get("role")
    if role and role.get("available") and len(parts) < 2:
        # The role line only earns its place when the role actually fits. "product role,
        # and yours is design" is a reason the job is here for nobody.
        if role.get("weight") and role["points"] >= role["weight"] * 0.6:
            parts.append(role["note"].split(".")[0].strip().lower())

    dom = by_key.get("domain")
    if dom and dom.get("evidence") and len(parts) < 3:
        parts.append(", ".join(dom["evidence"][:2]) + ", like the places you have worked")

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
