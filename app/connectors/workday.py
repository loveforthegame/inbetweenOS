"""Workday CXS job search.

Public and keyless. Workday's own careers sites call this endpoint from the browser:

    POST https://{tenant}.{host}/wday/cxs/{tenant}/{site}/jobs
    body: {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}

It is a POST because the query is a JSON body, not because anything is written.
No credentials are sent and nothing on their side changes. `post_json` in base.py is
the only place in the app that issues a POST to a third party, so it stays auditable.
"""
from __future__ import annotations

from app.connectors.base import RawJob, parse_dt, post_json, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "workday"
LOGO = "greenhouse"  # no Workday favicon in the embedded set; the ATS group icon stands in
PAGE = 20
MAX_PAGES = 10


def board_url(token: str) -> str:
    """token is 'tenant|host|site', for example 'flipkart|wd3.myworkdayjobs.com|External'."""
    tenant, host, site = _parse_token(token)
    return f"https://{tenant}.{host}/wday/cxs/{tenant}/{site}/jobs"


def _parse_token(token: str) -> tuple[str, str, str]:
    parts = (token or "").split("|")
    if len(parts) != 3 or not all(parts):
        raise ValueError(
            "A Workday board is identified by 'tenant|host|site', "
            "for example 'acme|wd3.myworkdayjobs.com|External'."
        )
    return parts[0], parts[1], parts[2]


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    tenant, host, site = _parse_token(token)
    url = board_url(token)
    site_base = f"https://{tenant}.{host}/en-US/{site}"
    out: list[RawJob] = []
    for page in range(MAX_PAGES):
        data = post_json(url, {"appliedFacets": {}, "limit": PAGE, "offset": page * PAGE, "searchText": ""})
        postings = data.get("jobPostings") or []
        if not postings:
            break
        for j in postings:
            path = j.get("externalPath")
            if not path:
                continue
            out.append(
                RawJob(
                    source=KEY,
                    source_logo=LOGO,
                    external_id=str(j.get("bulletFields", [""])[0] or path),
                    title=(j.get("title") or "").strip(),
                    company_name=(company_name or tenant).strip(),
                    location=(j.get("locationsText") or "").strip(),
                    source_url=site_base + path,
                    apply_url=site_base + path,
                    description=strip_html(j.get("jobDescription") or ""),
                    posted_at=parse_dt(j.get("startDate")),
                    raw={"postedOn": j.get("postedOn")},
                )
            )
        if len(postings) < PAGE:
            break
    return out
