"""SmartRecruiters posting API.

Public, keyless, documented: https://developers.smartrecruiters.com/reference/postings-1
    GET https://api.smartrecruiters.com/v1/companies/{token}/postings?limit=100&offset=N
"""
from __future__ import annotations

from app.connectors.base import RawJob, SourceUnavailable, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "smartrecruiters"
LOGO = "smartrecruiters"
BASE = "https://api.smartrecruiters.com/v1/companies"
PAGE = 100
MAX_PAGES = 5  # ponytail: 500 open roles per company is far past any real board.


def board_url(token: str) -> str:
    return f"{BASE}/{token}/postings"


def _location(loc: dict | None) -> tuple[str, bool]:
    if not loc:
        return "", False
    parts = [loc.get("city"), loc.get("region"), loc.get("country")]
    text = ", ".join(p for p in parts if p)
    return text, bool(loc.get("remote"))


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    out: list[RawJob] = []
    for page in range(MAX_PAGES):
        data = get_json(board_url(token), params={"limit": PAGE, "offset": page * PAGE})
        items = data.get("content") or []
        if not items:
            break
        for j in items:
            jid = str(j.get("id") or j.get("uuid") or "")
            if not jid:
                continue
            url = f"https://jobs.smartrecruiters.com/{token}/{jid}"
            loc, remote = _location(j.get("location"))
            out.append(
                RawJob(
                    source=KEY,
                    source_logo=LOGO,
                    external_id=jid,
                    title=(j.get("name") or "").strip(),
                    company_name=(company_name or (j.get("company") or {}).get("name") or token).strip(),
                    location=loc,
                    remote=remote,
                    source_url=url,
                    apply_url=j.get("applyUrl") or url,
                    description=strip_html(j.get("jobAd") and str(j.get("jobAd")) or ""),
                    posted_at=parse_dt(j.get("releasedDate") or j.get("createdOn")),
                    raw={"department": j.get("department"), "function": j.get("function")},
                )
            )
        if len(items) < PAGE:
            break
    return out


def fetch_detail(token: str, posting_id: str) -> str:
    """The list endpoint carries no description. Called only for jobs that survive the
    ingestion filter, so we never download 500 job ads to throw 490 away."""
    try:
        data = get_json(f"{board_url(token)}/{posting_id}")
    except SourceUnavailable:
        return ""
    ad = data.get("jobAd") or {}
    sections = (ad.get("sections") or {}) if isinstance(ad, dict) else {}
    parts = []
    for key in ("companyDescription", "jobDescription", "qualifications", "additionalInformation"):
        block = sections.get(key) or {}
        if isinstance(block, dict) and block.get("text"):
            parts.append(strip_html(block["text"]))
    return "\n\n".join(parts).strip()
