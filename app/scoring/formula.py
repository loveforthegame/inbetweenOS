"""The fit score. Deterministic, never asks a model.

    30% required skills
    25% profile similarity
    15% preferred skills
    15% keywords
    15% your preferences

The five factor scores are STORED on `matches.factors`, not recomputed, so the ring on
Today and the table on the job kit read the same numbers by construction. A test
asserts the five points sum to the score.

When the local embedding model is not installed, profile similarity cannot be computed.
It is not faked and it is not scored zero: its weight is redistributed across the four
factors we CAN compute, the factor is marked unavailable, and the UI says so. A number
we cannot trace is thrown away rather than invented (hard rule 4).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

WEIGHTS: dict[str, int] = {
    "required": 30,
    "similarity": 25,
    "preferred": 15,
    "keywords": 15,
    "preferences": 15,
}

LABELS: dict[str, str] = {
    "required": "Required skills",
    "similarity": "Profile similarity",
    "preferred": "Preferred skills",
    "keywords": "Keywords",
    "preferences": "Your preferences",
}

_WORD = re.compile(r"[a-z0-9+#.]{3,}")
_STOP = frozenset(
    """the and for with you your our are will that this have from they team work role job
    who what when able across into their them able strong good great plus etc more most our
    ability experience years year working within using well help build built building new
    across also which while about would should could been being have has had can may""".split()
)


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


def _keywords(text: str, limit: int = 40) -> list[str]:
    counts: dict[str, int] = {}
    for w in _WORD.findall((text or "").lower()):
        if w in _STOP:
            continue
        counts[w] = counts.get(w, 0) + 1
    return [w for w, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:limit]]


def _coverage(needed: list[str], have_text: str) -> tuple[float, list[str], list[str]]:
    if not needed:
        return (1.0, [], [])
    hay = (have_text or "").lower()
    hit, miss = [], []
    for s in needed:
        pattern = re.escape(s.lower()).replace(r"\ ", r"\s+")
        if re.search(r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])", hay):
            hit.append(s)
        else:
            miss.append(s)
    return (len(hit) / len(needed), hit, miss)


def _similarity_points(cos: float) -> float:
    """bge-small cosine sits roughly in 0.2 to 0.9 for related text. Map that band onto
    0 to 1 so a score means something rather than clustering at the top."""
    return max(0.0, min(1.0, (cos - 0.20) / 0.65))


def preference_fit(job: dict[str, Any], criteria: dict[str, Any]) -> tuple[float, list[str]]:
    """How well the job matches the chips, beyond the pass/fail the door already did.
    Each check contributes equally, and a check the user did not ask for is skipped."""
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
        # Nothing asked for is not a reason to dock the score. It is full marks on a
        # question with no requirements.
        return (1.0, ["no preference chips set"])
    met = [why for ok, why in checks if ok]
    return (len(met) / len(checks), met)


def score(
    *,
    job: dict[str, Any],
    required: list[str],
    preferred: list[str],
    kb_text: str,
    criteria: dict[str, Any],
    similarity: float | None,
) -> tuple[int, dict[str, Any]]:
    """Returns (score 0-100, factors payload). `similarity` is None when the local
    embedding model is not installed."""
    factors: list[Factor] = []

    if required:
        frac, hit, _ = _coverage(required, kb_text)
        factors.append(
            Factor(
                "required", LABELS["required"], WEIGHTS["required"], frac * WEIGHTS["required"],
                note=f"{len(hit)} of {len(required)} covered by your chunks",
                evidence=hit,
            )
        )
    else:
        # An ad that lists no skills has not been matched, it has been skipped. Scoring
        # it 30 out of 30 handed 45 free points to the vaguest postings and put a
        # Program Manager ad above every real Product Manager one. Nothing to check
        # means nothing to score, so the weight moves to the factors that did compute.
        factors.append(
            Factor(
                "required", LABELS["required"], WEIGHTS["required"], 0.0, available=False,
                note="the posting names no required skills, so this cannot be scored",
            )
        )

    if similarity is None:
        factors.append(
            Factor(
                "similarity", LABELS["similarity"], WEIGHTS["similarity"], 0.0, available=False,
                note="needs the local embedding model, which is not installed. Its weight is "
                     "spread across the other four rather than guessed.",
            )
        )
    else:
        p = _similarity_points(similarity)
        factors.append(
            Factor(
                "similarity", LABELS["similarity"], WEIGHTS["similarity"], p * WEIGHTS["similarity"],
                note=f"cosine {similarity:.2f} against the average of your own chunks",
            )
        )

    if preferred:
        frac_p, hit_p, _ = _coverage(preferred, kb_text)
        factors.append(
            Factor(
                "preferred", LABELS["preferred"], WEIGHTS["preferred"], frac_p * WEIGHTS["preferred"],
                note=f"{len(hit_p)} of {len(preferred)} covered",
                evidence=hit_p,
            )
        )
    else:
        factors.append(
            Factor(
                "preferred", LABELS["preferred"], WEIGHTS["preferred"], 0.0, available=False,
                note="the posting names no preferred skills, so this cannot be scored",
            )
        )

    # Overlap, measured against the smaller side. The old version asked how many of the
    # ad's 40 words appear in the knowledge base, so a person with a short knowledge
    # base scored near zero on every job no matter how well they fit. It was asking
    # whether your CV contains the job ad.
    job_kw = _keywords(f"{job.get('title', '')} {job.get('description', '')}")
    kb_kw = _keywords(kb_text, limit=200)
    shared = [w for w in job_kw if w in set(kb_kw)]
    denom = min(len(job_kw), max(len(kb_kw), 1)) or 1
    kw_frac = min(1.0, len(shared) / denom)
    factors.append(
        Factor(
            "keywords", LABELS["keywords"], WEIGHTS["keywords"], kw_frac * WEIGHTS["keywords"],
            note=f"{len(shared)} words in common with the ad",
            evidence=shared,
        )
    )

    pref_frac, met = preference_fit(job, criteria)
    factors.append(
        Factor(
            "preferences", LABELS["preferences"], WEIGHTS["preferences"], pref_frac * WEIGHTS["preferences"],
            note=", ".join(met) if met else "none of your chips matched",
            evidence=met,
        )
    )

    live = [f for f in factors if f.available]
    live_weight = sum(f.weight for f in live)
    if live_weight == 0:
        return 0, {"factors": [f.as_dict() for f in factors], "total": 0, "renormalised": False}

    # Redistribute the weight of any unavailable factor across the ones we computed,
    # keeping their relative importance. Points are then rounded so the five rows the
    # UI prints sum to exactly the score it prints.
    scale = 100 / live_weight
    renormalised = live_weight != 100
    for f in live:
        f.weight = round(f.weight * scale)
        f.points = f.points * scale

    total = round(sum(f.points for f in live))
    total = max(0, min(100, total))

    # Make the printed rows add up: nudge the largest factor by the rounding residue.
    rounded = [round(f.points) for f in live]
    drift = total - sum(rounded)
    if drift and rounded:
        biggest = max(range(len(rounded)), key=lambda i: rounded[i])
        rounded[biggest] += drift
    for f, pts in zip(live, rounded):
        f.points = pts

    return total, {
        "factors": [f.as_dict() for f in factors],
        "total": total,
        "renormalised": renormalised,
    }
