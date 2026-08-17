"""Hard rule 4, made executable.

Every generated bullet must trace to a chunk the user verified, and every NUMBER in it
must appear in that knowledge base. A bullet that cannot be traced is rejected with its
reason, in code, before the page is made. The prompt also says so, but the prompt is
not what enforces it.

Ported from career-ops `verify-cv-facts.mjs` and rewritten in Python.

    MIT License, Copyright (c) 2026 Santiago Fernandez de Valderrama
    https://github.com/santifer/career-ops

Kept from the original: the claim vocabulary (metric nouns, percentages, currency,
multipliers), the digit folding so Devanagari and Arabic-Indic numerals are compared as
ASCII, and the thousands-separator normalisation that used to fail truthful CVs over a
comma. Logged in BORROWED.md.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# career-ops: the nouns a count claim attaches to.
METRIC_NOUNS = [
    "users", "customers", "clients", "employees", "engineers", "teams", "companies",
    "partners", "organizations", "organisations", "brands", "countries", "merchants",
    "hours", "days", "weeks", "months", "years", "minutes", "seconds",
    "requests", "tokens", "documents", "workflows", "pipelines", "agents",
    "interviews", "applications", "offers", "reports", "cvs", "resumes",
    "sessions", "responses", "surveys", "cohorts", "transactions", "orders",
    "commits", "contributions", "repositories", "repos", "modules", "tools",
    "servers", "guides", "articles", "datasets", "examples", "deployments",
    "services", "downloads", "stars", "lines", "projects", "integrations", "tests",
    "pods", "squads", "reports", "accounts", "stores", "sellers", "drivers",
]

NOUN_SYNONYMS = {
    "repos": "repositories",
    "organisations": "organizations",
    "cvs": "resumes",
}

# The magnitude suffix belongs to the NUMBER, not to the words between it and the noun.
# Without this, "40k merchants" parsed as the number 40 followed by the filler word "k",
# so the claim became "40 merchants" and no longer matched a knowledge base that says
# "40k merchants". A true bullet was rejected because of a letter.
COUNT_CLAIM = re.compile(
    r"\b(\d[\d,.]*\s?(?:k|m|mn|bn|cr|lakhs?|crores?)?)(?![a-z])\s*\+?\s*"
    r"(?:[A-Za-z][A-Za-z-]*\s+){0,2}(" + "|".join(METRIC_NOUNS) + r")\b",
    re.I,
)

SIMPLE_CLAIMS = [
    re.compile(r"\b\d+(?:\.\d+)?\s?%"),
    re.compile(r"(?<![\w$€£₹])[$€£₹]\s?\d[\d,.]*(?:\s?[kKmMbBlL])?"),
    re.compile(r"\b\d+(?:\.\d+)?\s?x\b", re.I),
    re.compile(r"\b\d[\d,.]*\s?(?:lakh|crore|lpa|cr|L)\b", re.I),
]

# career-ops: Unicode decimal-digit blocks, by the code point of their zero. Without
# this a CV that spells its numbers in Devanagari produces zero claims and the gate
# passes without having checked anything.
_DIGIT_ZEROS = [
    0x0660, 0x06F0, 0x0966, 0x09E6, 0x0A66, 0x0AE6, 0x0B66, 0x0BE6,
    0x0C66, 0x0CE6, 0x0D66, 0x0E50, 0x0ED0, 0x0F20, 0x1040, 0x17E0, 0x1810,
]


def fold_digits(text: str) -> str:
    out = unicodedata.normalize("NFKC", text or "")
    chars = []
    for ch in out:
        cp = ord(ch)
        if 0x30 <= cp <= 0x39:
            chars.append(ch)
            continue
        if unicodedata.category(ch) == "Nd":
            for zero in _DIGIT_ZEROS:
                v = cp - zero
                if 0 <= v <= 9:
                    ch = str(v)
                    break
        chars.append(ch)
    out = "".join(chars)
    out = out.replace("٪", "%").replace("٫", ".").replace("٬", ",")
    # A space-grouped thousand ("16 181") would otherwise be read as "181 users".
    return re.sub(r"(?<!\d)(\d{1,3})[\s  ](?=\d{3}(?!\d))", r"\1", out)


# A magnitude suffix is shorthand for a number, not a different number. Without this,
# a bullet saying "40,000 merchants" was rejected against a chunk saying "40k
# merchants", which is the same fact written two ways. Expanding both sides makes them
# compare equal, while a unit that changes MEANING (%, x, currency) still has to match.
_MAGNITUDES = {"k": 1_000, "m": 1_000_000, "mn": 1_000_000, "bn": 1_000_000_000,
               "lakh": 100_000, "lakhs": 100_000, "cr": 10_000_000,
               "crore": 10_000_000, "crores": 10_000_000}
_MAG_RX = re.compile(r"\b(\d+(?:\.\d+)?)\s?(k|mn|m|bn|lakhs?|crores?|cr)\b", re.I)


def _expand_magnitudes(text: str) -> str:
    def sub(m: re.Match) -> str:
        value = float(m.group(1)) * _MAGNITUDES[m.group(2).lower()]
        return str(int(value)) if value == int(value) else str(value)

    return _MAG_RX.sub(sub, text)


def normalize_claim(claim: str) -> str:
    """Thousands separators first, so 16,181 and 16181 compare equal."""
    s = fold_digits(str(claim)).lower()
    s = re.sub(r"(\d)[,\s  ](?=\d{3}(?!\d))", r"\1", s)
    s = _expand_magnitudes(s)
    s = re.sub(r"\s+", " ", s).strip()
    for a, b in NOUN_SYNONYMS.items():
        s = re.sub(r"\b" + a + r"\b", b, s)
    return s


def extract_claims(text: str) -> list[str]:
    folded = fold_digits(text or "")
    claims: list[str] = []
    for m in COUNT_CLAIM.finditer(folded):
        claims.append(f"{m.group(1)} {NOUN_SYNONYMS.get(m.group(2).lower(), m.group(2).lower())}")
    for rx in SIMPLE_CLAIMS:
        claims.extend(m.group(0) for m in rx.finditer(folded))
    seen, out = set(), []
    for c in claims:
        n = normalize_claim(c)
        if n and n not in seen:
            seen.add(n)
            out.append(c.strip())
    return out


def _source_index(sources: list[str]) -> str:
    return normalize_claim(" \n ".join(sources))


def _source_claims(sources: list[str]) -> set[str]:
    """The claims the knowledge base itself makes, extracted the same way the bullet's
    are.

    The index alone is the raw source text, so a claim only matched when the bullet
    happened to word it identically. A chunk saying "Converted 30+ paying clients"
    rejected a bullet saying "30 clients", because "paying" sits between the number and
    the noun and extraction skips it on one side only. Comparing extraction to
    extraction makes both sides read the fact the same way.
    """
    return {normalize_claim(c) for c in extract_claims(" \n ".join(sources))}


@dataclass
class Check:
    ok: bool
    reason: str | None = None
    unsupported: list[str] | None = None
    traced_to: str | None = None


def verify_bullet(bullet: str, chunks: list[dict]) -> Check:
    """One bullet against the whole knowledge base.

    Two gates, both required:
      1. every numeric claim in the bullet appears somewhere in the chunks
      2. the bullet traces to at least one chunk by shared content words
    """
    text = (bullet or "").strip()
    if not text:
        return Check(False, "empty line")

    sources = [f"{c.get('title', '')} {c.get('body', '')} {c.get('tech', '')}" for c in chunks]
    index = _source_index(sources)
    known = _source_claims(sources)

    unsupported = []
    for claim in extract_claims(text):
        # The whole claim, number AND unit, must appear in the knowledge base.
        #
        # An earlier version fell back to the digits alone when the full claim was
        # missing. That let "Drove 4x growth in UPI approvals" through, because a
        # different chunk happened to say "4 pods". The number matched, the unit did
        # not, and an invented multiplier reached the PDF labelled "verified". A
        # fallback that drops the unit is not a looser check, it is a different check.
        n = normalize_claim(claim)
        if n not in known and n not in index:
            unsupported.append(claim)

    if unsupported:
        return Check(
            False,
            f"no verified number for {', '.join(unsupported[:2])} in your knowledge base. "
            "Add it with proof or it never appears.",
            unsupported=unsupported,
        )

    traced = best_trace(text, chunks)
    if traced is None:
        return Check(False, "nothing in your knowledge base backs this line")
    return Check(True, traced_to=traced)


_WORD = re.compile(r"[a-z][a-z0-9+.#-]{2,}")
_STOP = frozenset(
    """the and for with you your our are was were will that this have from they them their
    into across using used team work role built build ship shipped led ran run own owned
    drove drive across within while when over under more most also both each such than then
    but not any all its his her out about""".split()
)


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall((text or "").lower()) if w not in _STOP}


TRACE_MIN_OVERLAP = 2


def best_trace(bullet: str, chunks: list[dict]) -> str | None:
    """Which chunk this line came from, by shared content words. Returns a label the UI
    prints next to the bullet, or None when nothing backs it."""
    bw = _words(bullet)
    if not bw:
        return None
    best, best_n = None, 0
    for c in chunks:
        cw = _words(f"{c.get('title', '')} {c.get('body', '')} {c.get('tech', '')}")
        n = len(bw & cw)
        if n > best_n:
            best, best_n = c, n
    if best is None or best_n < TRACE_MIN_OVERLAP:
        return None
    return f"KB #{best.get('id')} \"{best.get('title')}\""


def overlaps(text: str, sources: list[str], minimum: int = TRACE_MIN_OVERLAP) -> bool:
    """Does this line share real words with the text it claims to come from?

    Used to keep a bullet written for one employer from carrying another employer's
    work. The model is told which job it is writing about, and this is the code that
    checks it stayed there.
    """
    bw = _words(text)
    if not bw:
        return False
    sw: set[str] = set()
    for s in sources:
        sw |= _words(s)
    return len(bw & sw) >= minimum


def verify_all(bullets: list[str], chunks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Returns (accepted, rejected). Every rejected item carries its own reason."""
    accepted, rejected = [], []
    for b in bullets:
        check = verify_bullet(b, chunks)
        if check.ok:
            accepted.append({"text": b.strip(), "traces_to": check.traced_to, "verified": True})
        else:
            rejected.append({"text": b.strip(), "reason": check.reason, "verified": False})
    return accepted, rejected
