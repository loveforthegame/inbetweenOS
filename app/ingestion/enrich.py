"""Enrichment: pull the structured facts out of a raw posting.

Deterministic. Required and preferred skills, pay in rupees, remote-ness, startup-ness.
These feed the score, so an invented value here would become an invented number on a
CV. Nothing is guessed: a field the posting does not state stays None.
"""
from __future__ import annotations

import re

from app.connectors.base import RawJob
from app.ingestion import cities

# The skills the boards actually name, kept as one flat vocabulary. A skill we do not
# know is still matched by the keyword factor, so this list biases nothing away.
SKILL_VOCAB = [
    "python", "java", "javascript", "typescript", "go", "golang", "rust", "kotlin", "swift",
    "c++", "c#", "ruby", "php", "scala", "sql", "nosql",
    "react", "next.js", "vue", "angular", "svelte", "node.js", "django", "flask", "fastapi",
    "spring", "rails", "graphql", "grpc", "rest api", "microservices",
    "postgres", "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "kafka", "rabbitmq",
    "aws", "gcp", "azure", "kubernetes", "docker", "terraform", "ansible", "jenkins", "ci/cd",
    "spark", "airflow", "dbt", "snowflake", "databricks", "hadoop", "tableau", "looker", "power bi",
    "pytorch", "tensorflow", "scikit-learn", "llm", "rag", "nlp", "computer vision",
    "figma", "amplitude", "mixpanel", "sql analytics", "a/b testing", "experimentation",
    "roadmap", "product strategy", "user research", "stakeholder management", "go-to-market",
    "payments", "upi", "fintech", "checkout", "risk", "fraud", "kyc", "ledger",
    "android", "ios", "react native", "flutter",
]

_REQUIRED_HEAD = re.compile(
    r"(?im)^\s*(?:what you(?:'| wi)ll need|requirements?|qualifications?|must[- ]haves?|"
    r"you (?:should )?have|we(?:'| a)re looking for|basic qualifications)\b.*$"
)
_PREFERRED_HEAD = re.compile(
    r"(?im)^\s*(?:nice to have|preferred(?: qualifications?)?|bonus(?: points)?|"
    r"good to have|plus(?:es)?|desirable)\b.*$"
)
_SECTION_END = re.compile(r"(?im)^\s*(?:about (?:us|the)|benefits|perks|why join|equal opportunit|compensation)\b")

# The number must START with a digit. `[\d.]+` also matched a bare "." out of "Rs."
# and float(".") raised mid-hunt, which took the whole run down over one posting.
_NUM = r"(\d+(?:\.\d+)?)"
_LPA = re.compile(rf"(?:₹|rs\.?|inr)\s*{_NUM}\s*(?:-|to|–)\s*{_NUM}\s*(l|lpa|lakhs?|cr)", re.I)
_LPA_ONE = re.compile(rf"(?:₹|rs\.?|inr)\s*{_NUM}\s*(l|lpa|lakhs?|cr)", re.I)
_STARTUP_WORDS = re.compile(
    r"\b(series [a-e]\b|seed[- ]stage|early[- ]stage|yc[- ]?(?:backed|w\d\d|s\d\d)|"
    r"y combinator|startup|founding (?:team|engineer)|zero to one|0 to 1)\b",
    re.I,
)


def _rupees(amount: float, unit: str) -> int:
    u = unit.lower()
    return int(amount * (10_000_000 if u.startswith("cr") else 100_000))


def parse_pay(text: str) -> tuple[int | None, int | None, str]:
    """Never raises. A posting we cannot read the pay from has unstated pay, which is a
    fact we print, not an error that ends the hunt."""
    try:
        return _parse_pay(text)
    except (ValueError, OverflowError):
        return (None, None, "")


def _parse_pay(text: str) -> tuple[int | None, int | None, str]:
    m = _LPA.search(text or "")
    if m:
        lo = _rupees(float(m.group(1)), m.group(3))
        hi = _rupees(float(m.group(2)), m.group(3))
        return (min(lo, hi), max(lo, hi), m.group(0).strip())
    m = _LPA_ONE.search(text or "")
    if m:
        v = _rupees(float(m.group(1)), m.group(2))
        return (v, v, m.group(0).strip())
    return (None, None, "")


def _section(text: str, head: re.Pattern) -> str:
    m = head.search(text or "")
    if not m:
        return ""
    rest = text[m.end() :]
    end = _SECTION_END.search(rest)
    other = _PREFERRED_HEAD.search(rest) if head is _REQUIRED_HEAD else _REQUIRED_HEAD.search(rest)
    stop = min(x.start() for x in (end, other) if x) if (end or other) else len(rest)
    return rest[:stop]


def skills_in(text: str) -> list[str]:
    t = (text or "").lower()
    found = []
    for s in SKILL_VOCAB:
        pattern = re.escape(s).replace(r"\ ", r"\s+")
        if re.search(r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])", t):
            found.append(s)
    return found


def requirements(description: str) -> tuple[list[str], list[str]]:
    """(required, preferred). Falls back to the whole ad as 'required' when the posting
    has no headings, which many Indian boards do not."""
    req_text = _section(description, _REQUIRED_HEAD)
    pref_text = _section(description, _PREFERRED_HEAD)
    required = skills_in(req_text) if req_text else skills_in(description)
    preferred = [s for s in skills_in(pref_text) if s not in required]
    return required, preferred


def enrich(job: RawJob) -> RawJob:
    """Fills the derived fields on a RawJob in place and returns it."""
    blob = f"{job.title}\n{job.pay_text}\n{job.description}"
    if job.pay_min is None and job.pay_max is None:
        lo, hi, text = parse_pay(blob)
        job.pay_min, job.pay_max = lo, hi
        if text and not job.pay_text:
            job.pay_text = text
    if not job.pay_text and job.pay_min:
        job.pay_text = _pay_label(job.pay_min, job.pay_max)
    if not job.remote:
        job.remote = cities.is_remote(job.location) or cities.is_remote(job.description[:600])
    if not job.is_startup:
        job.is_startup = bool(_STARTUP_WORDS.search(job.description[:3000]))
    return job


def _pay_label(lo: int | None, hi: int | None) -> str:
    def L(v: int) -> str:
        return f"{v / 100_000:.0f}" if v % 100_000 == 0 else f"{v / 100_000:.1f}"

    if lo and hi and lo != hi:
        return f"₹{L(lo)}-{L(hi)}L"
    if lo:
        return f"₹{L(lo)}L"
    return ""
