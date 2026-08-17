"""Tier 2 aggregators through python-jobspy (MIT, no account, no key).

Allowed to fail. Bot management on these sites is real, so a source that returns
nothing is reported as unavailable with the time it was tried, never as a silent gap.

Local-first is the advantage here rather than the limitation: Naukri serves
India-based residential IPs, which is exactly what the user's own laptop already is.
"""
from __future__ import annotations

import datetime as dt
import logging

from app.connectors.base import RawJob, SourceUnavailable
from app.ingestion import cities

READ_ONLY = True
AUTHENTICATED = False
KEY = "jobspy"

SITES = ["naukri", "indeed", "glassdoor", "linkedin", "zip_recruiter", "google"]
SITE_LOGOS = {
    "naukri": "naukri",
    "indeed": "indeed",
    "glassdoor": "glassdoor",
    "linkedin": "linkedin",
    "zip_recruiter": "indeed",
    "google": "indeed",
}
# LinkedIn was in SITES and missing from here, and no caller ever passed `sites`, so it
# was never once searched. It carried the jobs the user could see with their own eyes and
# the app could not. It rate limits hard and often answers with nothing, which is what
# SILENT_SITES is for: a refusal is reported as a refusal, never as an empty market.
DEFAULT_SITES = ["naukri", "indeed", "glassdoor", "linkedin"]

_scrape = None

# Which boards were asked, and which ever came back with a row. The hunt names the
# difference, so "2 kept" can never stand in for "one of these four refused".
#
# These accumulate across a whole hunt. A hunt calls fetch() once per search term per
# city, and the old single list was overwritten on every call, so only the last query's
# result was ever recorded. A board is only called silent if it answered NOTHING all run,
# because going quiet on one narrow query is not a refusal.
ASKED_SITES: set[str] = set()
ANSWERED_SITES: set[str] = set()

# A board that refuses does it on every query. Naukri answered "captcha required" on
# query one and was asked nine more times in the same hunt, which is nine round trips
# spent proving a thing already known. Two refusals and it is left alone until the next
# hunt, because one bad answer can be a blip and two in a row is a policy.
STRIKES_BEFORE_DROP = 2
DROPPED_SITES: set[str] = set()
REFUSALS: dict[str, str] = {}
_STRIKES: dict[str, int] = {}

# jobspy names its loggers "JobSpy:Naukri" with a colon, so they share no parent that
# could be quietened in one line. Each one is handled by name instead.
LOG_SITES = {
    "naukri": "naukri", "indeed": "indeed", "glassdoor": "glassdoor",
    "linkedin": "linkedin", "ziprecruiter": "zip_recruiter", "google": "google",
}


class _Capture(logging.Handler):
    """Take jobspy's own error lines instead of letting them reach the terminal.

    It logs a red ERROR for Naukri's captcha demand and Glassdoor's 403 on every single
    query. Both are expected on a home machine, both are already reported in amber, and
    a user watching the terminal reads red text as a broken app. The same records are
    the only machine readable answer to "which board refused", so they are kept.
    """

    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno < logging.ERROR:
            return
        site = LOG_SITES.get(record.name.split(":")[-1].strip().lower())
        if not site:
            return
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        REFUSALS.setdefault(site, message[:300])
        _STRIKES[site] = _STRIKES.get(site, 0) + 1
        if _STRIKES[site] >= STRIKES_BEFORE_DROP:
            DROPPED_SITES.add(site)


_capture = _Capture()


def hush() -> int:
    """Move every jobspy logger onto the capture handler. Returns how many were found.

    `create_logger` only adds its console handler when a logger has none, so leaving
    ours attached is what keeps it quiet on the next call.
    """
    found = 0
    for name in list(logging.root.manager.loggerDict):
        if not name.startswith("JobSpy:"):
            continue
        logger = logging.getLogger(name)
        logger.handlers = [h for h in logger.handlers if isinstance(h, _Capture)]
        if _capture not in logger.handlers:
            logger.addHandler(_capture)
        logger.propagate = False
        found += 1
    return found


def reset_run() -> None:
    """Called once at the start of a hunt."""
    ASKED_SITES.clear()
    ANSWERED_SITES.clear()
    DROPPED_SITES.clear()
    REFUSALS.clear()
    _STRIKES.clear()
    hush()


def silent_sites() -> list[str]:
    return sorted(ASKED_SITES - ANSWERED_SITES)


def why(site: str) -> str:
    """What a board said, in words a person reads. The raw line is a stack trace with a
    status code in it."""
    raw = (REFUSALS.get(site) or "").lower()
    if not raw:
        return "it did not answer"
    if "captcha" in raw or "recaptcha" in raw or "406" in raw:
        return "it asked for a captcha"
    if "403" in raw or "forbidden" in raw or "blocked" in raw:
        return "it refused this machine"
    if "429" in raw or "rate" in raw:
        return "it asked us to slow down"
    if "timeout" in raw or "timed out" in raw:
        return "it ran out of time"
    return "it did not answer"


def _scraper():
    """Import once, and prefer to do it on the main thread.

    Importing this package inside a request killed the server with an access violation
    and no traceback: the hunt runs on a worker thread, and this import chain does not
    survive being run there. `preload()` at startup moves the import to the main thread,
    and this stays as the fallback for anything that reaches it first.
    """
    global _scrape
    if _scrape is not None:
        return _scrape
    try:
        from jobspy import scrape_jobs  # type: ignore
    except Exception as exc:
        raise SourceUnavailable(
            "The aggregator scraper is not installed. Install it once with: "
            f"pip install 'inbetween[aggregators]' ({exc})"
        )
    _scrape = scrape_jobs
    return _scrape


def preload() -> bool:
    """Called at startup, on the main thread. False simply means the optional package
    is not installed, which is a normal install."""
    try:
        _scraper()
        return True
    except SourceUnavailable:
        return False


def available() -> bool:
    try:
        import jobspy  # noqa: F401

        return True
    except Exception:
        return False


def _val(row, key, default=""):
    try:
        v = row.get(key, default)
    except AttributeError:
        v = getattr(row, key, default)
    if v is None:
        return default
    # pandas NaN
    if isinstance(v, float) and v != v:
        return default
    return v


def fetch(
    search_term: str,
    location: str = "India",
    *,
    sites: list[str] | None = None,
    results_wanted: int = 40,
    hours_old: int = 336,
    is_remote: bool = False,
) -> list[RawJob]:
    scrape_jobs = _scraper()

    use = [s for s in (sites or DEFAULT_SITES) if s in SITES] or DEFAULT_SITES
    ASKED_SITES.update(use)
    # A board that already refused twice this hunt stays asked, so the status still names
    # it, and stays unqueried, so the rest of the hunt is not spent on it.
    use = [s for s in use if s not in DROPPED_SITES]
    if not use:
        return []
    try:
        df = scrape_jobs(
            site_name=use,
            search_term=search_term,
            location=location,
            results_wanted=results_wanted,
            hours_old=hours_old,
            country_indeed="India",
            is_remote=is_remote,
            verbose=0,
        )
    except Exception as exc:
        raise SourceUnavailable(f"The aggregators did not answer ({exc.__class__.__name__}: {exc})")

    if df is None or len(df) == 0:
        return []

    # Which of the boards we asked actually came back with rows. The scraper logs a
    # board's 403 or captcha demand and returns the rest, so without this the app
    # reported "ok" and a green dot for Naukri on a run where Naukri refused outright.
    ANSWERED_SITES.update(str(s).lower() for s in df.get("site", []))

    out: list[RawJob] = []
    for _, row in df.iterrows():
        url = str(_val(row, "job_url") or "")
        if not url:
            # Hard rule 6. A scraped row with no link is not a job we can show.
            continue
        site = str(_val(row, "site") or "jobspy").lower()
        # Pay is stored in rupees per year, so a figure in another currency may not go in
        # those columns. A USD remote role's 120000 sailed past a 25 lakh floor as though
        # it were rupees. Unknown currency is unknown, not zero and not a pass: the text
        # is still shown, the number is simply not claimed.
        where = str(_val(row, "location")).strip()
        currency = str(_val(row, "currency") or "").strip().upper()
        # Blank currency on an Indian posting is rupees. Blank on a job in San Francisco
        # is not, so it stays unknown rather than being read as a very small salary.
        in_rupees = currency in ("INR", "RS") or (not currency and cities.in_india(where))
        pay_min = _val(row, "min_amount", None) if in_rupees else None
        pay_max = _val(row, "max_amount", None) if in_rupees else None
        posted = _val(row, "date_posted", None)
        if isinstance(posted, dt.date) and not isinstance(posted, dt.datetime):
            posted = dt.datetime.combine(posted, dt.time(), dt.timezone.utc)
        out.append(
            RawJob(
                source=site,
                source_logo=SITE_LOGOS.get(site, "naukri"),
                external_id=str(_val(row, "id") or url),
                title=str(_val(row, "title")).strip(),
                company_name=str(_val(row, "company") or "unknown").strip(),
                location=where,
                remote=bool(_val(row, "is_remote", False)),
                pay_min=int(pay_min) if pay_min else None,
                pay_max=int(pay_max) if pay_max else None,
                pay_text=str(_val(row, "salary_source") or ""),
                source_url=url,
                apply_url=str(_val(row, "job_url_direct") or "") or url,
                description=str(_val(row, "description")),
                posted_at=posted if isinstance(posted, dt.datetime) else None,
                raw={"job_type": str(_val(row, "job_type")), "site": site},
            )
        )
    return out
