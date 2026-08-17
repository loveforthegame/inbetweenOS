"""Recruitee careers API.

Public, keyless, documented: https://docs.recruitee.com/reference/offers-1
    GET https://{token}.recruitee.com/api/offers/
"""
from __future__ import annotations

from app.connectors.base import RawJob, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False
KEY = "recruitee"
LOGO = "greenhouse"  # no Recruitee favicon in the embedded set; the ATS group icon stands in
BASE = "https://{token}.recruitee.com/api/offers/"


def board_url(token: str) -> str:
    return BASE.format(token=token)


def fetch(token: str, company_name: str | None = None) -> list[RawJob]:
    data = get_json(board_url(token))
    out: list[RawJob] = []
    for j in data.get("offers", []) or []:
        url = j.get("careers_url") or j.get("careers_apply_url")
        if not url:
            continue
        loc = ", ".join(p for p in (j.get("city"), j.get("country")) if p) or (j.get("location") or "")
        out.append(
            RawJob(
                source=KEY,
                source_logo=LOGO,
                external_id=str(j.get("id")),
                title=(j.get("title") or "").strip(),
                company_name=(company_name or j.get("company_name") or token).strip(),
                location=loc.strip(),
                remote=str(j.get("remote") or "").lower() in ("true", "1", "yes"),
                source_url=url,
                apply_url=j.get("careers_apply_url") or url,
                description=strip_html(j.get("description") or "") + "\n\n" + strip_html(j.get("requirements") or ""),
                posted_at=parse_dt(j.get("published_at") or j.get("created_at")),
                raw={"department": j.get("department"), "employment_type": j.get("employment_type")},
            )
        )
    return out
