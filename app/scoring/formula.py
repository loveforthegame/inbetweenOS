"""The fit score. Deterministic, never asks a model.

    25% role and seniority fit
    25% skills covered
    20% profile similarity
    15% domain and type fit
    15% your preferences

These are the five things a person checks before they apply: is this my kind of role, at
my level, can I do what it asks, does it look like the work I have done, is it my kind of
company, and does it match what I said I wanted.

v1 scored keyword overlap for 15 of the 100 and matched skills by literal substring for
another 30, so most of the number measured whether two documents shared words. A genuinely
good match landed around 55 and a vague ad was not far behind. The keyword factor is gone
and the skill match reads meaning, not spelling.

The five factor scores are STORED on `matches.factors`, not recomputed, so the ring on
Today and the table on the job kit read the same numbers by construction. A test asserts
the five points sum to the score.

A factor that cannot be computed is not faked and it is not scored zero: its weight is
redistributed across the factors we CAN compute, the factor is marked unavailable, and the
UI says why. A number we cannot trace is thrown away rather than invented (hard rule 4).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.ingestion import domains as domains_mod
from app.ingestion import seniority
from app.scoring import skills as skills_mod

# Bumped when the meaning of a factor changes, so stored scores written by an older
# formula can be found and recomputed instead of being read as current.
VERSION = 2

WEIGHTS: dict[str, int] = {
    "role": 25,
    "skills": 25,
    "similarity": 20,
    "domain": 15,
    "preferences": 15,
}

LABELS: dict[str, str] = {
    "role": "Role and level",
    "skills": "Skills covered",
    "similarity": "Profile similarity",
    "domain": "Kind of company",
    "preferences": "Your preferences",
}

# Inside the role factor. A right-family wrong-level job and a wrong-family right-level
# job are different mistakes and must not score the same.
FAMILY_SHARE = 0.6
YEARS_SHARE = 0.4

# Families that are near neighbours. Half credit, because a data engineer applying to an
# ai-ml role is a real candidate and a data engineer applying to sales is not.
ADJACENT: dict[str, set[str]] = {
    "software": {"devops", "data", "ai-ml"},
    "devops": {"software"},
    "data": {"software", "ai-ml"},
    "ai-ml": {"software", "data"},
    "product": {"design", "program", "data"},
    "design": {"product"},
    "program": {"product"},
}


@dataclass
class Factor:
    key: str
    label: str
    weight: int
    points: float
    available: bool = True
    note: str = ""
    evidence: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "weight": self.weight,
            "points": round(self.points, 1),
            "available": self.available,
            "note": self.note,
            "evidence": self.evidence[:8],
        }


def _similarity_points(cos: float) -> float:
    """bge-small cosine sits roughly in 0.2 to 0.9 for related text. Map that band onto
    0 to 1 so a score means something rather than clustering at the top."""
    return max(0.0, min(1.0, (cos - 0.20) / 0.65))


# --------------------------------------------------------------------------- role fit


def family_fit(job_family: str | None, user_families: list[str]) -> tuple[float | None, str]:
    """Same family is full marks, a near neighbour is half, anything else is a miss.

    `None` means the question could not be asked, which is different from failing it.
    """
    if not user_families:
        return (None, "no role on your profile and none readable in your chunks")
    if not job_family:
        return (None, "the posting does not say what kind of role it is")
    if job_family in user_families:
        return (1.0, f"{job_family} role, and that is your family")
    if any(job_family in ADJACENT.get(f, set()) for f in user_families):
        return (0.5, f"{job_family} role, next door to your {' and '.join(user_families[:2])}")
    return (0.0, f"{job_family} role, and yours is {' and '.join(user_families[:2])}")


def _band(lo: int | None, hi: int | None) -> tuple[int, int] | None:
    if lo is None and hi is None:
        return None
    return (lo if lo is not None else 0, hi if hi is not None else (lo or 0) + 30)


def years_fit(
    job_years: tuple[int | None, int | None],
    job_level: str | None,
    user_band: tuple[int, int] | None,
) -> tuple[float | None, str]:
    """How far the years the posting asks for sit from the years the user has."""
    if user_band is None or user_band == (0, 30):
        return (None, "your experience band is not set, so the level cannot be compared")
    job = _band(*job_years)
    if job is None and job_level:
        # LEVEL_RANGE, not LEVELS. LEVELS is the ordered list the UI prints from.
        job = seniority.LEVEL_RANGE.get(job_level)
    if job is None:
        return (None, "the posting does not say how many years it wants")

    lo_j, hi_j = job
    lo_u, hi_u = user_band
    overlap = min(hi_j, hi_u) - max(lo_j, lo_u)
    if overlap >= 0:
        span = max(1, min(hi_j - lo_j, hi_u - lo_u))
        return (min(1.0, (overlap + 1) / (span + 1)), f"asks {lo_j} to {hi_j} yrs, you are {lo_u} to {hi_u}")
    gap = -overlap
    # The same slack the door already allows, so the two never disagree about what near
    # enough means.
    return (
        max(0.0, 1 - gap / max(1, seniority.SLACK)),
        f"asks {lo_j} to {hi_j} yrs, you are {lo_u} to {hi_u}, {gap} yr gap",
    )


def role_points(
    job_family: str | None,
    user_families: list[str],
    job_years: tuple[int | None, int | None],
    job_level: str | None,
    user_band: tuple[int, int] | None,
    evidence: list[str] | None = None,
) -> dict[str, Any]:
    fam, fam_note = family_fit(job_family, user_families)
    yrs, yrs_note = years_fit(job_years, job_level, user_band)

    if fam is None and yrs is None:
        return {"fraction": 0.0, "available": False, "note": f"{fam_note}, and {yrs_note}", "evidence": []}
    if fam is None:
        # The half we could not ask hands its share to the half we could, rather than
        # scoring the job zero for a question nobody answered.
        return {"fraction": yrs, "available": True, "note": f"{yrs_note}. {fam_note}", "evidence": []}
    if yrs is None:
        return {"fraction": fam, "available": True, "note": f"{fam_note}. {yrs_note}", "evidence": evidence or []}
    return {
        "fraction": FAMILY_SHARE * fam + YEARS_SHARE * yrs,
        "available": True,
        "note": f"{fam_note}. {yrs_note}",
        "evidence": evidence or [],
    }


# --------------------------------------------------------------------------- domain fit


def domain_points(
    job_domains: list[str], user_domains: list[str], avoid: list[str]
) -> dict[str, Any]:
    """How much of what this company does is work the user has already done.

    Measured against the JOB, because the job is the thing being asked about. A person who
    has done four things and the job does one of them has done all of what it needs.
    """
    if not job_domains:
        return {
            "fraction": 0.0,
            "available": False,
            "note": "the posting does not say what kind of company this is",
            "evidence": [],
        }
    if not user_domains and not avoid:
        return {
            "fraction": 0.0,
            "available": False,
            "note": "no work history in your knowledge base yet, so there is nothing to compare",
            "evidence": [],
        }

    shared = [d for d in job_domains if d in user_domains]
    unwanted = [d for d in job_domains if d in avoid]
    fraction = len(shared) / len(job_domains)
    fraction = max(0.0, fraction - len(unwanted) / len(job_domains))

    if unwanted:
        note = f"{domains_mod.labels(unwanted)}, which you said you would rather not"
    elif shared:
        note = f"{domains_mod.labels(shared)}, and you have worked in that"
    else:
        note = f"{domains_mod.labels(job_domains)}, and you have not worked in that"
    return {"fraction": fraction, "available": True, "note": note, "evidence": [domains_mod.label(d) for d in shared]}


# --------------------------------------------------------------------------- preferences


def preference_fit(job: dict[str, Any], criteria: dict[str, Any]) -> tuple[float | None, list[str]]:
    """How well the job matches the chips, beyond the pass/fail the door already did.
    Each check contributes equally, and a check the user did not ask for is skipped.

    ponytail: this never reads the exclude chips. Correct while the door does the
    excluding, but an unhidden job is not docked for a term the user asked to avoid. The
    ceiling is that one class of job can sit in the queue with an undented score. Upgrade
    path is a soft-exclude list, not a second hard filter here.
    """
    checks: list[tuple[bool, str]] = []
    # Where is ONE question. Asking for "Bengaluru or remote" and then docking a
    # Bengaluru job for not being remote scored the user's own answer as a miss.
    wants_city = list(criteria.get("cities") or [])
    wants_remote = bool(criteria.get("remote"))
    if wants_city or wants_remote:
        in_city = job.get("city") in wants_city if wants_city else False
        is_remote = bool(job.get("remote"))
        where = "remote" if (is_remote and not in_city) else f"city {job.get('city') or 'unstated'}"
        checks.append((in_city or (wants_remote and is_remote), where))
    if criteria.get("pay_min"):
        pay = job.get("pay_max") or job.get("pay_min")
        # A posting with no salary has not failed the floor, it just cannot be checked.
        # Counting it as a failure punished the majority of Indian ads for being quiet.
        if pay:
            checks.append((pay >= criteria["pay_min"], "pay floor"))
    if criteria.get("max_age_days") and job.get("age_days") is not None:
        checks.append((job["age_days"] <= criteria["max_age_days"], "posted recently"))
    for term in criteria.get("prefer") or []:
        blob = f"{job.get('title', '')} {job.get('company_name', '')} {job.get('description', '')[:2500]}"
        hit = bool(re.search(re.escape(term).replace(r"\ ", r"\s+"), blob, re.I)) or (
            term in ("startup", "startups") and bool(job.get("is_startup"))
        )
        checks.append((hit, f"prefers {term}"))
    if not checks:
        # Nothing asked for cannot be scored. It was full marks until v1.2, and that is
        # the same mistake an empty requirements list made: 15 free points handed to every
        # job, which floored the score of jobs that fit nothing. Unavailable, and the
        # weight moves to the factors that could be computed.
        return (None, ["no preference chips set, so there is nothing to check"])
    met = [why for ok, why in checks if ok]
    return (len(met) / len(checks), met)


# --------------------------------------------------------------------------- the score


def score(
    *,
    job: dict[str, Any],
    required: list[str],
    preferred: list[str],
    kb_text: str,
    criteria: dict[str, Any],
    similarity: float | None,
    similarity_evidence: list[str] | None = None,
    user_families: list[str] | None = None,
    user_band: tuple[int, int] | None = None,
    role_evidence: list[str] | None = None,
    user_domains: list[str] | None = None,
    avoid_domains: list[str] | None = None,
    chunk_vectors: list[tuple[str, list[float]]] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Returns (score 0-100, factors payload). `similarity` is None when the local
    embedding model is not installed."""
    factors: list[Factor] = []

    role = role_points(
        job.get("role_family"),
        user_families or [],
        (job.get("years_min"), job.get("years_max")),
        job.get("seniority"),
        user_band,
        role_evidence,
    )
    factors.append(
        Factor(
            "role", LABELS["role"], WEIGHTS["role"], (role["fraction"] or 0.0) * WEIGHTS["role"],
            available=role["available"], note=role["note"], evidence=role["evidence"],
        )
    )

    sk = skills_mod.points(required, preferred, kb_text, chunk_vectors)
    factors.append(
        Factor(
            "skills", LABELS["skills"], WEIGHTS["skills"], sk["fraction"] * WEIGHTS["skills"],
            available=sk["available"], note=sk["note"], evidence=sk["evidence"],
        )
    )

    if similarity is None:
        factors.append(
            Factor(
                "similarity", LABELS["similarity"], WEIGHTS["similarity"], 0.0, available=False,
                note="needs the local embedding model, which is not installed. Its weight is "
                     "spread across the other factors rather than guessed.",
            )
        )
    else:
        p = _similarity_points(similarity)
        factors.append(
            Factor(
                "similarity", LABELS["similarity"], WEIGHTS["similarity"], p * WEIGHTS["similarity"],
                note=f"closest to {len(similarity_evidence or [])} of your own chunks, cosine {similarity:.2f}",
                evidence=similarity_evidence or [],
            )
        )

    dom = domain_points(
        domains_mod.read(
            f"{job.get('title', '')} {job.get('company_name', '')} {job.get('description', '')[:4000]}"
        ),
        user_domains or [],
        avoid_domains or [],
    )
    factors.append(
        Factor(
            "domain", LABELS["domain"], WEIGHTS["domain"], dom["fraction"] * WEIGHTS["domain"],
            available=dom["available"], note=dom["note"], evidence=dom["evidence"],
        )
    )

    pref_frac, met = preference_fit(job, criteria)
    factors.append(
        Factor(
            "preferences", LABELS["preferences"], WEIGHTS["preferences"],
            (pref_frac or 0.0) * WEIGHTS["preferences"],
            available=pref_frac is not None,
            note=", ".join(met) if met else "none of your chips matched",
            evidence=met if pref_frac is not None else [],
        )
    )

    live = [f for f in factors if f.available]
    live_weight = sum(f.weight for f in live)
    if live_weight == 0:
        return 0, {
            "factors": [f.as_dict() for f in factors],
            "total": 0,
            "renormalised": False,
            "version": VERSION,
        }

    # Redistribute the weight of any unavailable factor across the ones we computed,
    # keeping their relative importance. Points are then rounded so the rows the UI
    # prints sum to exactly the score it prints.
    scale = 100 / live_weight
    renormalised = live_weight != 100
    for f in live:
        f.weight = round(f.weight * scale)
        f.points = f.points * scale

    total = round(sum(f.points for f in live))
    total = max(0, min(100, total))

    # Make the printed rows add up, on BOTH columns. Rounding each row independently let
    # the weights print as 62 and 37, which is a table that says the score is out of 99.
    def _settle(values: list[int], target: int) -> list[int]:
        drift = target - sum(values)
        if drift and values:
            biggest = max(range(len(values)), key=lambda i: values[i])
            values[biggest] += drift
        return values

    for f, pts in zip(live, _settle([round(f.points) for f in live], total)):
        f.points = pts
    for f, w in zip(live, _settle([f.weight for f in live], 100)):
        f.weight = w

    return total, {
        "factors": [f.as_dict() for f in factors],
        "total": total,
        "renormalised": renormalised,
        "version": VERSION,
    }
