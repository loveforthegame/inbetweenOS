"""Workable job widget API.

Public, keyless, documented: https://workable.readme.io/docs/job-board-api
    GET https://apply.workable.com/api/v1/widget/accounts/{token}?details=true
"""
from __future__ import annotations

from app.connectors.base import RawJob, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "workable"
LOGO = "greenhouse"  # no Workable favicon in the embedded set; the ATS group icon stands in
BASE = "https://apply.workable.com/api/v1/widget/accounts"


def board_url(token: str) -> str:
    return f"{BASE}/{token}"


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    data = get_json(board_url(token), params={"details": "true"})
    out: list[RawJob] = []
    for j in data.get("jobs", []) or []:
        url = j.get("url") or j.get("application_url")
        if not url:
            continue
        loc = ", ".join(p for p in (j.get("city"), j.get("state"), j.get("country")) if p) or (j.get("location") or "")
        out.append(
            RawJob(
                source=KEY,
                source_logo=LOGO,
                external_id=str(j.get("shortcode") or j.get("id")),
                title=(j.get("title") or "").strip(),
                company_name=(company_name or j.get("company") or token).strip(),
                location=str(loc).strip(),
                remote=bool(j.get("telecommuting")),
                source_url=url,
                apply_url=j.get("application_url") or url,
                description=strip_html(j.get("description") or "") + "\n\n" + strip_html(j.get("requirements") or ""),
                posted_at=parse_dt(j.get("published_on") or j.get("created_at")),
                raw={"department": j.get("department"), "employment_type": j.get("employment_type")},
            )
        )
    return out
