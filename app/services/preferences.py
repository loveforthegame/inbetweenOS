"""The goal sentence, compiled into chips you can see and edit.

Deterministic. It is not on the Claude list in BUILD_PLAN section 4, so it never asks
a model. "Nothing runs unseen" means the compile step must be inspectable, and a
regex is inspectable in a way a prompt is not.
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Preference
from app.ingestion import cities, role_family
from app.services import audit

KINDS = ("role", "where", "pay", "exclude", "prefer", "relocation", "freshness", "experience")

# "posted in the last 5 days", "past week", "fresh this month".
_FRESH_RX = re.compile(
    r"\b(?:posted|listed|added|put up|from)?\s*(?:in |within |over )?the (?:last|past)\s+"
    r"(?:(\d{1,3})\s*)?(day|days|week|weeks|month|months)\b",
    re.I,
)
# "up to 4 years", "under 5 yrs", "max 3 years of experience".
_EXP_RX = re.compile(
    r"\b(?:up ?to|under|below|less than|max(?:imum)?(?: of)?|no more than|at most)\s+"
    r"(\d{1,2})\s*(?:\+)?\s*(?:years?|yrs?)\b",
    re.I,
)
# Company shape is a real filter people say out loud, and neither "prefer" nor "only"
# appears in "startups or MNCs".
_COMPANY_KIND_RX = re.compile(r"\b(startups?|mncs?|multinationals?|big tech|product compan\w+)\b", re.I)
_UNITS_IN_DAYS = {"day": 1, "week": 7, "month": 30}

_PAY_RX = re.compile(r"(\d+(?:\.\d+)?)\s*(l\b|lpa\b|lakhs?\b|cr\b|crore\b|k\b)", re.I)
_EXCLUDE_RX = re.compile(r"\b(?:no|not|avoid|except|excluding|without)\s+([a-z0-9 &+-]{3,40})", re.I)
_PREFER_RX = re.compile(r"\b([a-z0-9 &+-]{3,30}?)\s+(?:preferred|only|please)\b", re.I)
_PREFER_RX2 = re.compile(r"\b(?:prefer|prefers|preferring|ideally)\s+([a-z0-9 &+-]{3,30})", re.I)
_RELOCATE_RX = re.compile(r"\b(open to relocat\w+|willing to relocat\w+|happy to relocat\w+|will relocate)\b", re.I)

# Only a bare trailing "roles" / "jobs" is noise. "companies" is NOT: dropping it turns
# "no service companies" into "no service", which would then filter a DevServices
# Platform role the user never asked to lose.
_STOP_TAIL = re.compile(r"\b(roles?|jobs?|positions?|openings?)\b\s*$", re.I)


def _clean(s: str) -> str:
    s = s.strip().strip(",.;:").strip()
    return re.sub(r"\s+", " ", s)


def _pay_label(rupees: int) -> str:
    if rupees >= 10_000_000:
        return f"₹{rupees / 10_000_000:g}Cr+"
    if rupees >= 100_000:
        return f"₹{rupees / 100_000:g}L+"
    return f"₹{rupees / 1_000:g}k+"


def _rupees(amount: float, unit: str) -> int:
    u = unit.lower().rstrip(".")
    if u.startswith("cr"):
        return int(amount * 10_000_000)
    if u.startswith("k"):
        return int(amount * 1_000)
    return int(amount * 100_000)  # L / LPA / lakh


def compile_sentence(sentence: str) -> list[dict[str, Any]]:
    """Sentence in, chips out. Every chip carries the fragment it came from, so the
    user can see WHY it read them that way rather than trusting it."""
    s = sentence or ""
    chips: list[dict[str, Any]] = []

    fams = role_family.families_in_sentence(s)
    if fams:
        chips.append(
            {
                "kind": "role",
                "label": " + ".join(fams),
                "value": {"families": fams},
            }
        )

    found_cities = cities.canonical_cities(s)
    where = list(found_cities)
    remote = cities.is_remote(s)
    if remote:
        where.append("remote-IN")
    if where:
        chips.append(
            {
                "kind": "where",
                "label": " · ".join(where),
                "value": {"cities": found_cities, "remote": remote},
            }
        )

    pay = _PAY_RX.search(s)
    if pay:
        floor = _rupees(float(pay.group(1)), pay.group(2))
        plus = "+" in s[pay.end(): pay.end() + 2]
        # The label is DERIVED from the same number the filter uses. Trimming the
        # matched string with rstrip('.0') took a character set, so "20L" became "2L"
        # and the chip disagreed with the floor it was actually filtering on.
        chips.append(
            {
                "kind": "pay",
                "label": _pay_label(floor),
                "value": {"min": floor, "open_ended": plus},
            }
        )

    seen_exclude = set()
    for m in _EXCLUDE_RX.finditer(s):
        term = _clean(m.group(1))
        term = _STOP_TAIL.sub("", term).strip()
        if not term or term.lower() in seen_exclude:
            continue
        seen_exclude.add(term.lower())
        chips.append({"kind": "exclude", "label": term, "value": {"term": term.lower()}})

    seen_prefer = set()
    for rx in (_PREFER_RX, _PREFER_RX2):
        for m in rx.finditer(s):
            term = _clean(m.group(1))
            term = _STOP_TAIL.sub("", term).strip()
            if not term or term.lower() in seen_prefer or term.lower() in seen_exclude:
                continue
            # "no service companies preferred" would otherwise read as both
            if re.search(r"\b(no|not|avoid)\b", term, re.I):
                continue
            seen_prefer.add(term.lower())
            chips.append({"kind": "prefer", "label": term, "value": {"term": term.lower()}})

    m = _FRESH_RX.search(s)
    if m:
        n = int(m.group(1) or 1)
        days = n * _UNITS_IN_DAYS[m.group(2).rstrip("s")]
        chips.append(
            {
                "kind": "freshness",
                "label": f"posted in {days} days" if days > 1 else "posted today",
                "value": {"max_age_days": days},
            }
        )

    m = _EXP_RX.search(s)
    if m:
        years = int(m.group(1))
        chips.append(
            {
                "kind": "experience",
                "label": f"up to {years} yrs",
                "value": {"years_max": years},
            }
        )

    for m in _COMPANY_KIND_RX.finditer(s):
        term = _clean(m.group(1)).lower()
        if any(t.rstrip("s") == term.rstrip("s") for t in seen_prefer | seen_exclude):
            continue
        seen_prefer.add(term)
        chips.append({"kind": "prefer", "label": term, "value": {"term": term}})

    if _RELOCATE_RX.search(s):
        chips.append(
            {
                "kind": "relocation",
                "label": "open to relocation",
                "value": {"enabled": True},
            }
        )

    return chips


# --------------------------------------------------------------------------- storage


def list_chips(db: Session, user_id: str) -> list[Preference]:
    return list(
        db.scalars(
            select(Preference).where(Preference.user_id == user_id).order_by(Preference.position, Preference.id)
        )
    )


def chip_dict(p: Preference) -> dict[str, Any]:
    return {"id": p.id, "kind": p.kind, "label": p.label, "value": dict(p.value or {})}


def replace_all(db: Session, user_id: str, chips: list[dict[str, Any]], *, sentence: str = "") -> list[Preference]:
    for old in list_chips(db, user_id):
        db.delete(old)
    db.flush()
    rows = []
    for i, c in enumerate(chips):
        kind = c.get("kind")
        if kind not in KINDS:
            continue
        row = Preference(
            user_id=user_id,
            kind=kind,
            label=str(c.get("label", ""))[:200],
            value=c.get("value") or {},
            position=i,
        )
        db.add(row)
        rows.append(row)
    db.flush()
    audit.record(
        db, user_id, "preferences.set", subject="preferences",
        detail={"sentence": sentence, "chips": [r.label for r in rows]},
    )
    return rows


def add_chip(db: Session, user_id: str, kind: str, label: str, value: dict[str, Any] | None = None) -> Preference:
    if kind not in KINDS:
        raise ValueError(f"A chip is one of {', '.join(KINDS)}.")
    existing = list_chips(db, user_id)
    row = Preference(
        user_id=user_id, kind=kind, label=label[:200], value=value or {}, position=len(existing)
    )
    db.add(row)
    db.flush()
    audit.record(db, user_id, "preferences.add", subject=f"chip:{row.id}", detail={"label": label})
    return row


def remove_chip(db: Session, user_id: str, chip_id: int) -> bool:
    row = db.scalar(select(Preference).where(Preference.user_id == user_id, Preference.id == chip_id))
    if row is None:
        return False
    audit.record(
        db, user_id, "preferences.remove", subject=f"chip:{chip_id}",
        detail={"kind": row.kind, "label": row.label, "value": dict(row.value or {})},
    )
    db.delete(row)
    db.flush()
    return True


def as_criteria(db: Session, user_id: str) -> dict[str, Any]:
    """The chips as one object the ingestion filter reads. Filtering happens at the
    door using this, never at query time (hard rule 5)."""
    out: dict[str, Any] = {
        "families": [],
        "cities": [],
        "remote": False,
        "relocation": False,
        "pay_min": None,
        "exclude": [],
        "prefer": [],
        "max_age_days": None,
        "years_max": None,
    }
    for p in list_chips(db, user_id):
        v = dict(p.value or {})
        if p.kind == "role":
            out["families"] = list(v.get("families") or [])
        elif p.kind == "where":
            out["cities"] = [c for c in (v.get("cities") or []) if c]
            out["remote"] = bool(v.get("remote"))
        elif p.kind == "pay":
            out["pay_min"] = v.get("min")
        elif p.kind == "exclude":
            out["exclude"].append(v.get("term") or p.label.lower())
        elif p.kind == "prefer":
            out["prefer"].append(v.get("term") or p.label.lower())
        elif p.kind == "relocation":
            out["relocation"] = bool(v.get("enabled", True))
        elif p.kind == "freshness":
            out["max_age_days"] = v.get("max_age_days")
        elif p.kind == "experience":
            out["years_max"] = v.get("years_max")
    return out
