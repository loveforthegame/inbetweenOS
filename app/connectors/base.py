"""Shared shape for every board connector.

Provenance note: none of these are copied from `reference/unemployed`, which carries
no LICENSE. Each is written against the vendor's own published API documentation
(BORROWED.md, Tier A).

Every connector is READ ONLY and UNAUTHENTICATED. Those two module flags are asserted
by the test suite, so hard rule 2 holds by structure rather than by intention.
"""
from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

log = logging.getLogger(__name__)

USER_AGENT = "jobseeker-os/1.0 (local-first job search; +https://github.com/jobseeker-os)"
TIMEOUT = httpx.Timeout(20.0, connect=10.0)


class SourceUnavailable(RuntimeError):
    """A board that did not answer. Surfaced to the user with the time it was tried,
    never as a silent gap (hard rule 3 applied to sources)."""


@dataclass
class RawJob:
    """What a connector returns. Nothing here is filtered or scored yet."""

    source: str
    external_id: str
    title: str
    company_name: str
    source_url: str  # hard rule 6: a connector that cannot produce one yields nothing
    apply_url: str | None = None
    location: str = ""
    remote: bool = False
    pay_text: str = ""
    pay_min: int | None = None
    pay_max: int | None = None
    description: str = ""
    posted_at: dt.datetime | None = None
    source_logo: str | None = None
    is_startup: bool = False
    raw: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not (self.source_url or "").strip():
            raise ValueError(
                f"{self.source}: '{self.title}' has no source link, so it is not a job we can show."
            )


def get_json(url: str, *, params: dict[str, Any] | None = None) -> Any:
    """One GET. No credentials, no cookies, no session."""
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as c:
            r = c.get(url, params=params)
            r.raise_for_status()
            return r.json()
    except httpx.HTTPStatusError as exc:
        raise SourceUnavailable(f"{url} answered {exc.response.status_code}")
    except httpx.HTTPError as exc:
        raise SourceUnavailable(f"{url} did not answer ({exc.__class__.__name__})")
    except ValueError:
        raise SourceUnavailable(f"{url} answered with something that is not JSON")


def get_text(url: str, *, params: dict[str, Any] | None = None) -> str:
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as c:
            r = c.get(url, params=params)
            r.raise_for_status()
            return r.text
    except httpx.HTTPStatusError as exc:
        raise SourceUnavailable(f"{url} answered {exc.response.status_code}")
    except httpx.HTTPError as exc:
        raise SourceUnavailable(f"{url} did not answer ({exc.__class__.__name__})")


def post_json(url: str, payload: dict[str, Any]) -> Any:
    """A search query that the vendor's public API happens to express as a POST body
    (Workday). It sends no credentials and changes nothing on their side: it is a read
    with a long query string. Kept in one function so it stays auditable.
    """
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as c:
            r = c.post(url, json=payload)
            r.raise_for_status()
            return r.json()
    except httpx.HTTPStatusError as exc:
        raise SourceUnavailable(f"{url} answered {exc.response.status_code}")
    except httpx.HTTPError as exc:
        raise SourceUnavailable(f"{url} did not answer ({exc.__class__.__name__})")
    except ValueError:
        raise SourceUnavailable(f"{url} answered with something that is not JSON")


def strip_html(html: str) -> str:
    """Board descriptions arrive as HTML. We want readable text for keyword matching
    and for the model, not markup."""
    import html as html_mod
    import re

    if not html:
        return ""
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|li|h[1-6]|tr)>", "\n", text)
    text = re.sub(r"(?i)<li[^>]*>", "\n· ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_mod.unescape(text)
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def parse_dt(value: Any) -> dt.datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)
    if isinstance(value, (int, float)):
        # Milliseconds if it is clearly too big to be seconds.
        seconds = value / 1000 if value > 1e11 else value
        try:
            return dt.datetime.fromtimestamp(seconds, dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    s = str(value).strip().replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            parsed = dt.datetime.fromisoformat(s) if fmt is None else dt.datetime.strptime(s, fmt)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
    return None
