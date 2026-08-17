"""Remote job boards that need no key, no package and no account.

Three public feeds, read straight over HTTP. This is what makes a fresh clone useful: the
aggregators need an optional package, Gmail needs a password, and the company boards only
cover the companies on your list. These need nothing at all.

Approach read from `career-ops` (MIT), which carries providers for the same boards.
Reimplemented here in Python against each board's own public feed, and logged in
`BORROWED.md`.

Three honesty rules these feeds make you think about:

- **A salary of zero is not a salary.** RemoteOK sends `salary_min: 0` for every job that
  does not state pay. Read as zero it would fail a pay floor and be hidden as low paid,
  when the truth is the pay is unstated.
- **"Remote" is not the same as "remote from here".** Himalayas sends
  `locationRestrictions: ["United States"]` and WeWorkRemotely sends
  `region: "Anywhere in the World"`. Those go into the job's location so the door decides
  on them, exactly like any other job. A connector that dropped them and called everything
  remote would be lying to the filter.
- **Arbeitnow is deliberately not here.** Its feed is the German market, in German. Adding
  it would be a source whose every row gets rejected at the door, which reads on the screen
  like a source that works.
"""
from __future__ import annotations

import datetime as dt
import re
import xml.etree.ElementTree as ET

from app.connectors.base import RawJob, SourceUnavailable, get_json, get_text, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False  # public feeds, no key, no cookie, no account
KEY = "remote_boards"

REMOTEOK_URL = "https://remoteok.com/api"
HIMALAYAS_URL = "https://himalayas.app/jobs/api"
WWR_URL = "https://weworkremotely.com/remote-jobs.rss"

# Per board, so one slow feed cannot make a hunt look broken.
PER_BOARD = 200

_WWR_TITLE = re.compile(r"^\s*(?P<company>[^:]{2,60}):\s*(?P<title>.+)$")


def _pay(value) -> int | None:
    """A stated salary, or nothing. Zero and blank both mean unstated."""
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _epoch(value) -> dt.datetime | None:
    try:
        return dt.datetime.fromtimestamp(int(value), dt.timezone.utc)
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def _rfc822(value: str) -> dt.datetime | None:
    """RSS dates look like "Mon, 17 Aug 2026 13:08:42 +0000", which `parse_dt` does not
    read. Without this every WeWorkRemotely job arrived with no date, so the freshness chip
    could not judge it and the score had nothing to weigh."""
    if not value:
        return None
    import email.utils

    try:
        return parse_dt(email.utils.parsedate_to_datetime(value))
    except (TypeError, ValueError):
        return None


def remoteok() -> list[RawJob]:
    """RemoteOK's public feed. The first element is their legal notice, not a job."""
    data = get_json(REMOTEOK_URL)
    if not isinstance(data, list):
        raise SourceUnavailable("RemoteOK answered something that is not a list of jobs.")
    out: list[RawJob] = []
    for row in data[:PER_BOARD]:
        if not isinstance(row, dict) or "legal" in row or not row.get("position"):
            continue
        url = row.get("url") or row.get("apply_url") or ""
        if not url:
            continue  # hard rule 6: no link, no job
        out.append(
            RawJob(
                source="remoteok",
                external_id=str(row.get("id") or row.get("slug") or url),
                title=str(row.get("position") or "")[:200],
                company_name=str(row.get("company") or "unknown")[:120],
                source_url=url,
                apply_url=row.get("apply_url") or url,
                # Their "location" is who may hold the job, so it belongs in location and
                # gets judged by the door rather than assumed to be open to everyone.
                location=str(row.get("location") or "").strip(),
                remote=True,
                pay_min=_pay(row.get("salary_min")),
                pay_max=_pay(row.get("salary_max")),
                description=strip_html(str(row.get("description") or ""))[:6000],
                posted_at=_epoch(row.get("epoch")) or parse_dt(row.get("date")),
                raw={"tags": row.get("tags") or [], "board": "remoteok"},
            )
        )
    return out


def himalayas() -> list[RawJob]:
    data = get_json(HIMALAYAS_URL, params={"limit": PER_BOARD})
    rows = data.get("jobs") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise SourceUnavailable("Himalayas answered something that is not a list of jobs.")
    out: list[RawJob] = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("title"):
            continue
        url = row.get("applicationLink") or row.get("guid") or ""
        if not url:
            continue
        where = row.get("locationRestrictions") or []
        if isinstance(where, str):
            where = [where]
        company = str(row.get("companyName") or "").strip()
        # One real row arrived with companyName literally "name". The slug is the honest
        # fallback, and "unknown" is better than a placeholder that reads like a company.
        if not company or company.lower() == "name":
            company = str(row.get("companySlug") or "unknown").replace("-", " ")
        out.append(
            RawJob(
                source="himalayas",
                external_id=str(row.get("guid") or url),
                title=str(row["title"])[:200],
                company_name=company[:120],
                source_url=url,
                apply_url=url,
                # Empty restrictions means open to anywhere, which is the one case where
                # calling it plainly remote is true.
                location=", ".join(str(w) for w in where) or "Anywhere in the World",
                remote=True,
                pay_min=_pay(row.get("minSalary")),
                pay_max=_pay(row.get("maxSalary")),
                description=strip_html(str(row.get("description") or row.get("excerpt") or ""))[:6000],
                posted_at=_epoch(row.get("pubDate")) or parse_dt(row.get("pubDate")),
                raw={"seniority": row.get("seniority") or [], "board": "himalayas"},
            )
        )
    return out


def weworkremotely() -> list[RawJob]:
    """An RSS feed, so this is the one that parses XML. `region` is the field that says
    whether somebody in India may hold the job."""
    text = get_text(WWR_URL)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise SourceUnavailable(f"WeWorkRemotely's feed did not parse ({exc.__class__.__name__}).")

    out: list[RawJob] = []
    for item in root.findall(".//item")[:PER_BOARD]:

        def txt(tag: str) -> str:
            el = item.find(tag)
            return (el.text or "").strip() if el is not None and el.text else ""

        link, raw_title = txt("link"), txt("title")
        if not link or not raw_title:
            continue
        # Their titles read "Company: Role". Splitting gives a real company name instead of
        # one row per job all called the same thing.
        m = _WWR_TITLE.match(raw_title)
        company = m.group("company").strip() if m else "unknown"
        title = m.group("title").strip() if m else raw_title
        out.append(
            RawJob(
                source="weworkremotely",
                external_id=txt("guid") or link,
                title=title[:200],
                company_name=company[:120],
                source_url=link,
                apply_url=link,
                location=txt("region") or txt("country") or "",
                remote=True,
                description=strip_html(txt("description"))[:6000],
                posted_at=_rfc822(txt("pubDate")) or parse_dt(txt("pubDate")),
                raw={"category": txt("category"), "type": txt("type"), "board": "weworkremotely"},
            )
        )
    return out


# Names, not function objects. Holding the functions here binds them at import, so a test
# could not stand one board down and the only way to check "one feed refused, the other two
# still delivered" would be to break the network.
BOARDS = (
    ("RemoteOK", "remoteok"),
    ("Himalayas", "himalayas"),
    ("WeWorkRemotely", "weworkremotely"),
)


def fetch() -> tuple[list[RawJob], list[str]]:
    """All three, and the names of any that refused. One board failing is not the source
    failing, and the row says which one went quiet."""
    jobs: list[RawJob] = []
    errors: list[str] = []
    for name, attr in BOARDS:
        fn = globals()[attr]
        try:
            jobs.extend(fn())
        except SourceUnavailable as exc:
            errors.append(f"{name}: {exc}")
        except Exception as exc:  # one bad feed must not end the hunt
            errors.append(f"{name}: {exc.__class__.__name__}")
    return jobs, errors
