"""Lever postings API.

Public, keyless, documented: https://github.com/lever/postings-api
    GET https://api.lever.co/v0/postings/{token}?mode=json
"""
from __future__ import annotations

from app.connectors.base import RawJob, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "lever"
LOGO = "lever"
BASE = "https://api.lever.co/v0/postings"


def board_url(token: str) -> str:
    return f"{BASE}/{token}"


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    data = get_json(board_url(token), params={"mode": "json"})
    if not isinstance(data, list):
        return []
    out: list[RawJob] = []
    for j in data:
        url = j.get("hostedUrl") or j.get("applyUrl")
        if not url:
            continue
        cats = j.get("categories") or {}
        body = j.get("descriptionPlain") or strip_html(j.get("description") or "")
        for section in j.get("lists") or []:
            body += "\n\n" + (section.get("text") or "") + "\n" + strip_html(section.get("content") or "")
        out.append(
            RawJob(
                source=KEY,
                source_logo=LOGO,
                external_id=str(j.get("id")),
                title=(j.get("text") or "").strip(),
                company_name=(company_name or token).strip(),
                location=(cats.get("location") or "").strip(),
                pay_text=(cats.get("commitment") or "") if "₹" in (cats.get("commitment") or "") else "",
                source_url=url,
                apply_url=j.get("applyUrl") or url,
                description=body.strip(),
                posted_at=parse_dt(j.get("createdAt")),
                raw={"team": cats.get("team"), "commitment": cats.get("commitment")},
            )
        )
    return out
