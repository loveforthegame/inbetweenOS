"""Ashby job board posting API.

Public, keyless, documented: https://developers.ashbyhq.com/docs/public-job-posting-api
    GET https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true
"""
from __future__ import annotations

from app.connectors.base import RawJob, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "ashby"
LOGO = "ashbyhq"
BASE = "https://api.ashbyhq.com/posting-api/job-board"


def board_url(token: str) -> str:
    return f"{BASE}/{token}"


def _pay_text(comp: dict | None) -> str:
    if not comp:
        return ""
    summary = comp.get("compensationTierSummary") or comp.get("summaryComponents")
    if isinstance(summary, str):
        return summary
    tiers = comp.get("compensationTiers") or []
    if tiers and isinstance(tiers, list):
        return str(tiers[0].get("tierSummary") or "")
    return ""


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    data = get_json(board_url(token), params={"includeCompensation": "true"})
    out: list[RawJob] = []
    for j in data.get("jobs", []) or []:
        url = j.get("jobUrl") or j.get("applyUrl")
        if not url:
            continue
        out.append(
            RawJob(
                source=KEY,
                source_logo=LOGO,
                external_id=str(j.get("id")),
                title=(j.get("title") or "").strip(),
                company_name=(company_name or j.get("organizationName") or token).strip(),
                location=(j.get("location") or "").strip(),
                remote=bool(j.get("isRemote")),
                pay_text=_pay_text(j.get("compensation")),
                source_url=url,
                apply_url=j.get("applyUrl") or url,
                description=j.get("descriptionPlain") or strip_html(j.get("descriptionHtml") or ""),
                posted_at=parse_dt(j.get("publishedAt") or j.get("updatedAt")),
                raw={"team": j.get("team"), "employmentType": j.get("employmentType")},
            )
        )
    return out
