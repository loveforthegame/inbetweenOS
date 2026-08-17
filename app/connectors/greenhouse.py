"""Greenhouse job board API.

Public, keyless, documented: https://developers.greenhouse.io/job-board.html
    GET https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true
"""
from __future__ import annotations

from app.connectors.base import RawJob, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "greenhouse"
LOGO = "greenhouse"
BASE = "https://boards-api.greenhouse.io/v1/boards"


def board_url(token: str) -> str:
    return f"{BASE}/{token}/jobs"


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    data = get_json(board_url(token), params={"content": "true"})
    out: list[RawJob] = []
    for j in data.get("jobs", []) or []:
        url = j.get("absolute_url")
        if not url:
            # Hard rule 6: no link, no row. Never a job with a dead source.
            continue
        out.append(
            RawJob(
                source=KEY,
                source_logo=LOGO,
                external_id=str(j.get("id")),
                title=(j.get("title") or "").strip(),
                company_name=(company_name or (j.get("company_name") or token)).strip(),
                location=((j.get("location") or {}).get("name") or "").strip(),
                source_url=url,
                apply_url=url,
                description=strip_html(j.get("content") or ""),
                posted_at=parse_dt(j.get("first_published") or j.get("updated_at")),
                raw={"departments": j.get("departments"), "offices": j.get("offices")},
            )
        )
    return out
