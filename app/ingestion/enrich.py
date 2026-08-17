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
# Longest unit first. With `l` leading the alternation, "150 lakh" matched as "150 l",
# which is where the row reading "INR 150 l" came from.
_UNIT = r"(lpa|lakhs?|lacs?|crores?|cr\b|l\b)"
_LPA = re.compile(rf"(?:₹|rs\.?|inr)\s*{_NUM}\s*(?:-|to|–)\s*{_NUM}\s*{_UNIT}", re.I)
_LPA_ONE = re.compile(rf"(?:₹|rs\.?|inr)\s*{_NUM}\s*{_UNIT}", re.I)

# A salary is stated near a salary word. Without this, any rupee figure in the ad is
# fair game, and one ad's "Total Payment Value of over INR 150 lakh crore" was read as
# the candidate's pay and then satisfied a 25L floor.
_PAY_CUE = re.compile(
    r"\b(salary|salaries|ctc|compensation|package|remuneration|pay|paid|stipend|"
    r"per annum|p\.?a\.?|annually|annual|lpa|in[- ]hand|take[- ]home|budget)\b",
    re.I,
)
# "lakh crore" and "crore" following a lakh figure mean scale, never a wage.
_SCALE_TAIL = re.compile(r"^\s*(crores?|cr\b|billion|trillion|\+?\s*(?:gmv|tpv|arr|revenue))", re.I)

_PAY_FLOOR = 100_000        # a yearly salary below ₹1L is not a yearly salary
_PAY_CEILING = 200_000_000  # ₹20Cr, above which it is company scale, not a wage

_STARTUP_WORDS = re.compile(
    # Funding stage and YC are facts about the company. The bare word "startup" is not:
    # it appears in the culture paragraph of every large company's ads, which is how
    # PhonePe and Meesho ended up wearing a STARTUP badge.
    r"\b(series [a-e]\b|seed[- ]stage|pre[- ]seed|early[- ]stage startup|"
    r"yc[- ]?(?:backed|w\d\d|s\d\d)|y combinator|founding (?:team|engineer))\b",
    re.I,
)


def _rupees(amount: float, unit: str) -> int:
    u = unit.lower()
    return int(amount * (10_000_000 if u.startswith("cr") else 100_000))


def parse_pay(text: str, *, require_cue: bool = False) -> tuple[int | None, int | None, str]:
    """Never raises. A posting we cannot read the pay from has unstated pay, which is a
    fact we print, not an error that ends the hunt.

    `require_cue` is for free prose, where a rupee figure is usually the company talking
    about its own scale. The board's own pay field needs no cue.
    """
    try:
        return _parse_pay(text or "", require_cue)
    except (ValueError, OverflowError):
        return (None, None, "")


def _plausible(lo: int, hi: int) -> bool:
    return _PAY_FLOOR <= lo <= _PAY_CEILING and _PAY_FLOOR <= hi <= _PAY_CEILING


def _is_wage(text: str, m: re.Match) -> bool:
    """A match is a wage when nothing turns it into a scale figure and a salary word is
    nearby."""
    if _SCALE_TAIL.match(text[m.end() : m.end() + 24]):
        return False
    window = text[max(0, m.start() - 90) : m.end() + 90]
    return bool(_PAY_CUE.search(window))


def _parse_pay(text: str, require_cue: bool) -> tuple[int | None, int | None, str]:
    for m in _LPA.finditer(text):
        if require_cue and not _is_wage(text, m):
            continue
        lo = _rupees(float(m.group(1)), m.group(3))
        hi = _rupees(float(m.group(2)), m.group(3))
        if _plausible(lo, hi):
            return (min(lo, hi), max(lo, hi), m.group(0).strip())
    for m in _LPA_ONE.finditer(text):
        if require_cue and not _is_wage(text, m):
            continue
        v = _rupees(float(m.group(1)), m.group(2))
        if _plausible(v, v):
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
    if job.pay_min is None and job.pay_max is None:
        # The board's own pay field is a stated salary. The description is prose, so it
        # only counts when a salary word sits beside the number.
        lo, hi, text = parse_pay(f"{job.title}\n{job.pay_text}")
        if lo is None:
            lo, hi, text = parse_pay(job.description, require_cue=True)
        job.pay_min, job.pay_max = lo, hi
    # One rendering for every row. The raw match read "INR 150 l", which is not how
    # anyone writes a salary.
    if job.pay_min:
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
