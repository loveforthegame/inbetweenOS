"""When nothing gets through, say which one chip is in the way.

A hunt that stores 3364 reasons and shows none of them was right 3364 times and useful
zero times. On a real first run 184 product jobs were found and every one was dropped,
38 of them only because they were in Bengaluru and the chip said Pune. The app knew that
and said "widen a chip or hunt again".

Nothing here guesses. Each suggestion is measured by re-running the same door, `relevance.
check`, over the jobs it already rejected, with exactly one chip changed. If it says 38
jobs would get through, then 38 jobs get through.

Deliberately not parsing `filtered_reason`. That text is written for a person and it
changes whenever the copy changes, so counting it would be a scoring decision resting on
prose. The door is the only thing allowed to decide whether a job passes.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import RawJob
from app.db.models import Job
from app.ingestion import cities, relevance

# How many rejected jobs one pass may reconsider. The door is string work, so a few
# thousand is milliseconds.
#
# ponytail: the newest N rather than all of them. The ceiling is that a very old rejection
# stops being counted once the table grows past this. The upgrade path is a stored reason
# code, which needs a migration and a decision per reason.
RECONSIDER = 4000

# Below this, a suggestion is noise. One job is not worth asking somebody to change a chip.
MIN_WORTH_SAYING = 2


def _as_raw(job: Job) -> RawJob:
    """The stored row, back in the shape the door reads. Same object the door saw the
    first time, so a recount cannot disagree with the original verdict for another reason."""
    return RawJob(
        source=job.source or "stored",
        external_id=str(job.id),
        title=job.title or "",
        company_name=job.company_name or "",
        # The door never reads this, and a stored row may predate the link check.
        source_url=job.source_url or "https://example.invalid/stored",
        location=job.location or "",
        remote=bool(job.remote),
        pay_min=job.pay_min,
        pay_max=job.pay_max,
        description=job.description or "",
        posted_at=job.posted_at,
    )


def _passes(raw: RawJob, criteria: dict[str, Any], band: str) -> bool:
    try:
        return relevance.check(raw, criteria, experience_band=band).keep
    except Exception:
        # A single unreadable row must not cost the whole suggestion.
        return False


def _relaxations(rejected: list[RawJob], criteria: dict[str, Any]) -> list[tuple[str, str, dict]]:
    """Every one-chip change worth measuring, as (key, sentence, criteria).

    The cities offered are the ones actually blocking jobs, read off the rejected rows.
    Offering a city with nothing in it would be a guess dressed up as help.
    """
    out: list[tuple[str, str, dict]] = []

    if criteria.get("cities"):
        counts: dict[str, int] = {}
        for raw in rejected:
            city = cities.canonical_city(raw.location or "")
            if city and city not in criteria["cities"]:
                counts[city] = counts.get(city, 0) + 1
        for city in sorted(counts, key=lambda c: -counts[c])[:4]:
            merged = dict(criteria)
            merged["cities"] = [*criteria["cities"], city]
            out.append((f"add_city:{city}", f"Add {city}", merged))

    if criteria.get("cities") and not criteria.get("remote"):
        merged = dict(criteria)
        merged["remote"] = True
        out.append(("remote", "Accept remote roles", merged))

    if not criteria.get("relocation"):
        merged = dict(criteria)
        merged["relocation"] = True
        out.append(("relocation", "Allow roles you would move for", merged))

    if criteria.get("years_max") is not None:
        merged = dict(criteria)
        merged["years_max"] = None
        out.append(("years", f"Drop the up to {criteria['years_max']} years chip", merged))

    if criteria.get("max_age_days"):
        merged = dict(criteria)
        merged["max_age_days"] = None
        out.append(("freshness", f"Look further back than {criteria['max_age_days']} days", merged))

    if criteria.get("pay_min"):
        merged = dict(criteria)
        merged["pay_min"] = None
        out.append(("pay", "Drop the pay floor", merged))

    if criteria.get("exclude"):
        for term in criteria["exclude"][:3]:
            merged = dict(criteria)
            merged["exclude"] = [t for t in criteria["exclude"] if t != term]
            out.append((f"exclude:{term}", f"Stop excluding {term}", merged))

    return out


def suggestions(db: Session, user_id: str, band: str = "", limit: int = 3) -> list[dict[str, Any]]:
    """The chip changes that would let the most jobs through, most first.

    Only jobs whose role family the user actually asked for are counted. Telling someone
    that dropping their role chip would admit 700 sales jobs is true and useless: the role
    chip is what they came here to say.
    """
    from app.services import preferences

    criteria = preferences.as_criteria(db, user_id)
    wanted = criteria.get("families") or []

    stmt = (
        select(Job)
        .where(Job.user_id == user_id, Job.filtered_out.is_(True))
        .order_by(Job.id.desc())
        .limit(RECONSIDER)
    )
    rejected = [
        _as_raw(j)
        for j in db.scalars(stmt)
        # An unreadable role family is not the same as the wrong one. It is still a
        # candidate, because the reason it was dropped may have been the ad, not the chip.
        if not wanted or j.role_family in wanted or j.role_family is None
    ]
    if not rejected:
        return []

    out = []
    for key, sentence, relaxed in _relaxations(rejected, criteria):
        n = sum(1 for raw in rejected if _passes(raw, relaxed, band))
        if n >= MIN_WORTH_SAYING:
            out.append({"key": key, "action": sentence, "jobs": n})
    out.sort(key=lambda s: -s["jobs"])
    return out[:limit]


def line(items: list[dict[str, Any]]) -> str:
    """One sentence for the empty queue. Plain, and it names the number."""
    if not items:
        return ""
    best = items[0]
    jobs = best["jobs"]
    return f"{best['action']} and {jobs} more job{'' if jobs == 1 else 's'} get through."


# The label a `where` chip carries, built the same way `preferences.compile_sentence`
# builds it. A label that disagrees with the value it describes is the bug this project
# already fixed once, in the pay chip.
def _where_label(city_list: list[str], remote: bool) -> str:
    parts = [*city_list, *(["remote-IN"] if remote else [])]
    return " · ".join(parts)


def apply(db: Session, user_id: str, key: str) -> str:
    """Make the one change, and return what changed in plain words.

    The chip services already call `scoring_svc.rescore_needed`, which re-runs the door
    over every stored job, so the queue refills the moment this returns. No second hunt.
    """
    from app.db.models import Preference
    from app.services import preferences

    chips = preferences.list_chips(db, user_id)
    by_kind = {c.kind: c for c in chips}

    def drop(kind: str) -> bool:
        chip = by_kind.get(kind)
        if chip is None:
            return False
        db.delete(chip)
        return True

    changed = ""
    if key.startswith("add_city:"):
        city = key.split(":", 1)[1]
        chip = by_kind.get("where")
        if chip is None:
            preferences.add_chip(db, user_id, "where", _where_label([city], False), {"cities": [city], "remote": False})
        else:
            value = dict(chip.value or {})
            city_list = [c for c in (value.get("cities") or [])]
            if city not in city_list:
                city_list.append(city)
            value["cities"] = city_list
            chip.value = value
            chip.label = _where_label(city_list, bool(value.get("remote")))
        changed = f"added {city}"

    elif key == "remote":
        chip = by_kind.get("where")
        if chip is None:
            preferences.add_chip(db, user_id, "where", _where_label([], True), {"cities": [], "remote": True})
        else:
            value = dict(chip.value or {})
            value["remote"] = True
            chip.value = value
            chip.label = _where_label([c for c in (value.get("cities") or [])], True)
        changed = "remote roles are in"

    elif key == "relocation":
        if "relocation" not in by_kind:
            preferences.add_chip(db, user_id, "relocation", "would relocate", {"enabled": True})
        changed = "roles you would move for are in"

    elif key == "years":
        drop("experience")
        changed = "the years chip is off"

    elif key == "freshness":
        drop("freshness")
        changed = "the freshness chip is off"

    elif key == "pay":
        drop("pay")
        changed = "the pay floor is off"

    elif key.startswith("exclude:"):
        term = key.split(":", 1)[1]
        for chip in chips:
            if chip.kind == "exclude" and (dict(chip.value or {}).get("term") or chip.label.lower()) == term:
                db.delete(chip)
                changed = f"no longer excluding {term}"
                break
        if not changed:
            raise ValueError(f"There is no chip excluding {term}.")

    else:
        raise ValueError("That is not a change this can make.")

    db.flush()
    # One call, one place. Chips changed, so every stored verdict and score is stale.
    from app.services import scoring_svc

    scoring_svc.rescore_needed(db, user_id)
    return changed
