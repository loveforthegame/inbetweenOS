"""The ways-in ladder. Five rungs, deterministic, and it ends in a dash.

Hard rule 7: the ladder ends in a dash, never in "nobody found". A rung with nothing
behind it renders as "-" and is not clickable. It is never padded with a guess dressed
as a lead.

Two kinds of email, always labelled:

    verified      the address appears in the posting itself
    pattern guess constructed from the company domain, and SAID to be a guess

You run the search. It drafts the words. Nothing here contacts anybody.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Company, Contact, Job

EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
GENERIC_HOSTS = {
    "greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com", "workable.com",
    "recruitee.com", "myworkdayjobs.com", "naukri.com", "indeed.com", "linkedin.com",
    "glassdoor.com", "gmail.com", "google.com", "example.com",
}
NOREPLY = re.compile(r"\b(no-?reply|donotreply|notifications?|mailer|bounce|support|privacy|legal)\b", re.I)

DASH = "-"


def _domain(url: str | None) -> str | None:
    if not url:
        return None
    host = (urlparse(url).hostname or "").lower()
    # removeprefix, not lstrip: lstrip takes a CHARACTER SET, so "www.wipro.com" and
    # even a bare "wipro.com" both became "ipro.com", and rung 2 offered
    # careers@ipro.com as a lead. A guess dressed as a lead is exactly what hard
    # rule 7 forbids.
    host = host.removeprefix("www.")
    if not host:
        return None
    parts = host.split(".")
    root = ".".join(parts[-2:]) if len(parts) >= 2 else host
    if root in GENERIC_HOSTS or any(root.endswith(g) for g in GENERIC_HOSTS):
        return None
    return root


def company_domain(job: Job, company: Company | None) -> str | None:
    for url in (company.careers_url if company else None, job.apply_url, job.source_url):
        d = _domain(url)
        if d:
            return d
    # Nothing in the posting carries the company's own domain, because the links all
    # point at the job board. Rather than showing a dead rung, try the obvious domain
    # and only use it if it actually answers.
    return resolve_domain(company.slug if company else None, job.company_name)


# Checked once per company per run of the app. A miss is remembered too, so a company
# with no obvious domain is not looked up again on every job.
_DOMAIN_CACHE: dict[str, str | None] = {}


def resolve_domain(slug: str | None, name: str | None) -> str | None:
    """The company's own domain, guessed from its name and then verified over the
    network. A guess that has not answered is never returned."""
    base = (slug or name or "").strip().lower()
    base = re.sub(r"[^a-z0-9]", "", base)
    if len(base) < 3:
        return None
    if base in _DOMAIN_CACHE:
        return _DOMAIN_CACHE[base]

    import httpx

    from app.connectors.base import USER_AGENT

    found = None
    for host in (f"{base}.com", f"{base}.in", f"{base}.ai"):
        try:
            # ANY answer proves the host exists, which is the only thing this guess
            # needs. Requiring a 2xx threw away swiggy.com, which answers 403 to
            # anything that is not a browser.
            httpx.head(
                f"https://{host}", timeout=4.0, follow_redirects=True,
                headers={"User-Agent": USER_AGENT},
            )
            found = host
            break
        except Exception:
            continue
    _DOMAIN_CACHE[base] = found
    return found


def verified_emails(job: Job) -> list[str]:
    found = []
    for m in EMAIL_RX.finditer(job.description or ""):
        addr = m.group(0)
        if NOREPLY.search(addr):
            continue
        host = addr.split("@")[-1].lower()
        if host in GENERIC_HOSTS or any(host.endswith(g) for g in GENERIC_HOSTS):
            continue
        if addr not in found:
            found.append(addr)
    return found[:3]


def linkedin_people(company: str, keywords: str = "") -> str:
    q = " ".join(p for p in (company, keywords) if p).strip()
    return f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(q)}"


def linkedin_alumni(college: str, company: str) -> str:
    return linkedin_people(company, college)


def build(db: Session, user_id: str, job: Job, *, college: str = "") -> list[dict[str, Any]]:
    """Five rungs, always. Order is fixed so the ladder reads the same on every job."""
    company = db.get(Company, job.company_id) if job.company_id else None
    domain = company_domain(job, company)
    found = verified_emails(job)
    co = job.company_name
    role_words = re.sub(r"[^A-Za-z ]", " ", job.title).strip()

    rungs: list[dict[str, Any]] = []

    # 1. A recruiter address the posting actually printed.
    if found:
        rungs.append(
            {
                "rung": 1,
                "who": "Recruiter for this role",
                "detail": found[0],
                "confidence": "verified",
                "action": "copy",
                "value": found[0],
            }
        )
    else:
        rungs.append(_dash(1, "Recruiter for this role", "no address in the posting"))

    # 2. A pattern guess at the hiring side, only when we know the real domain.
    if domain:
        rungs.append(
            {
                "rung": 2,
                "who": f"Hiring team at {co}",
                "detail": f"careers@{domain}, labelled a guess because we constructed it",
                "confidence": "pattern",
                "action": "copy",
                "value": f"careers@{domain}",
            }
        )
    else:
        rungs.append(_dash(2, f"Hiring team at {co}", "no company domain in this posting"))

    # 3. Alumni from your college, at this company.
    if college:
        rungs.append(
            {
                "rung": 3,
                "who": f"Alumni at {co}",
                "detail": f"{college} · LinkedIn search, opens in your browser",
                "confidence": "search",
                "action": "open",
                "value": linkedin_alumni(college, co),
            }
        )
    else:
        rungs.append(_dash(3, f"Alumni at {co}", "add your college in Profile and this becomes a search"))

    # 4. People already doing this job.
    rungs.append(
        {
            "rung": 4,
            "who": "People in this exact role",
            "detail": "LinkedIn search, opens in your browser",
            "confidence": "search",
            "action": "open",
            "value": linkedin_people(co, role_words),
        }
    )

    # 5. The founder or early team. Real for a startup, honestly empty otherwise.
    if job.is_startup:
        rungs.append(
            {
                "rung": 5,
                "who": "Founder or early team",
                "detail": "LinkedIn search, opens in your browser",
                "confidence": "search",
                "action": "open",
                "value": linkedin_people(co, "founder OR co-founder OR founding"),
            }
        )
    else:
        rungs.append(_dash(5, "Founder or early team", "no verified path found, shown as is, never faked"))

    return rungs


def _dash(rung: int, who: str, detail: str) -> dict[str, Any]:
    """The terminator. Hard rule 7 lives in this one function."""
    return {
        "rung": rung,
        "who": who,
        "detail": detail,
        "confidence": "none",
        "action": "none",
        "value": DASH,
        # Nothing is hidden, but a rung with nothing to click does not deserve the same
        # room as one that opens. The panel collapses these behind one line.
        "unresolved": True,
    }


def persist(db: Session, user_id: str, job: Job, rungs: list[dict[str, Any]]) -> None:
    """Store the rungs that are real contacts, so the tracker can point at one."""
    existing = {
        (c.rung, c.email or c.url) for c in db.scalars(select(Contact).where(Contact.job_id == job.id))
    }
    for r in rungs:
        if r["action"] == "none":
            continue
        email = r["value"] if r["action"] == "copy" else None
        url = r["value"] if r["action"] == "open" else None
        if (r["rung"], email or url) in existing:
            continue
        db.add(
            Contact(
                user_id=user_id,
                company_id=job.company_id,
                job_id=job.id,
                name=r["who"],
                role=r["detail"][:200],
                email=email,
                email_confidence=r["confidence"] if r["confidence"] in ("verified", "pattern") else "none",
                url=url,
                rung=r["rung"],
                note=r["detail"][:300],
            )
        )
    db.flush()
