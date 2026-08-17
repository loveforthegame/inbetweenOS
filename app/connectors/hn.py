"""The monthly "Ask HN: Who is hiring?" thread.

Startups post their own openings there as top-level comments. Free to read, no key, no
account, and no board to discover, which is exactly where the Y Combinator source is weak:
that one has to guess a company's applicant tracking system before it can read anything,
and on a first hunt it often guesses wrong ten times.

Approach read from `career-ops` `providers/hackernews.mjs` (MIT). Reimplemented here in
Python, and logged in `BORROWED.md`.

Two things measured on the real thread that the approach has to handle:

- **The search is noisy.** Asking Algolia for "Ask HN Who is hiring" returns, newest first,
  "Have you worked or collaborated with anyone from...", "Do you know how much head hunters
  cost?" and "Why is the Who is hiring post being re-aged?" before the actual thread. Taking
  the first hit reads 2 comments off the wrong post. The thread is identified by its author,
  `whoishiring`, and its title, not by its position in the results.
- **A comment is free text.** Most follow "Company | Role | Location | URL" and plenty do
  not. Everything is read defensively: a link is pulled from wherever it appears, the first
  line becomes the title, and a comment with no link is skipped rather than guessed at.
"""
from __future__ import annotations

import html as html_mod
import re

from app.connectors.base import RawJob, SourceUnavailable, get_json, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = False  # a public thread, read over a public search API
KEY = "hn"
POSTER = "whoishiring"

SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"
ITEM_URL = "https://hn.algolia.com/api/v1/items/{}"

# One thread is a month of hiring. More than this and a hunt waits on parsing rather than
# on the boards.
MAX_POSTS = 300

_URL_RX = re.compile(r'https?://[^\s"\'<>)\]]+', re.I)
# The convention most posters follow. Anything else still becomes a job, with less known.
_PIPES = re.compile(r"\s*\|\s*")
# Their own tracking and social links are not the job.
_NOT_A_JOB_LINK = re.compile(
    r"(news\.ycombinator\.com|twitter\.com|x\.com/|linkedin\.com/in/|github\.com/[^/]+/?$"
    r"|youtube\.com|calendly\.com|mailto:)",
    re.I,
)


def _clean(text: str) -> str:
    """HN escapes its own markup twice over: &#x2F; for a slash inside an href."""
    return html_mod.unescape(html_mod.unescape(text or ""))


def find_thread() -> tuple[str, str]:
    """The newest real hiring thread, as (id, title).

    Filtered by author and title rather than taken off the top of the results, because the
    search is full of posts *about* the thread.
    """
    data = get_json(
        SEARCH_URL,
        params={"tags": "story", "query": "Ask HN Who is hiring", "hitsPerPage": 20},
    )
    hits = data.get("hits") if isinstance(data, dict) else None
    if not hits:
        raise SourceUnavailable("Hacker News search returned no posts.")
    for hit in hits:  # newest first, which the endpoint guarantees
        title = str(hit.get("title") or "")
        if (hit.get("author") or "").lower() == POSTER and "who is hiring" in title.lower():
            return str(hit.get("objectID")), title
    raise SourceUnavailable(
        "Could not find this month's Who is hiring thread. The search answered, but nothing "
        f"in it was posted by {POSTER}."
    )


def _job_link(text: str) -> str:
    for m in _URL_RX.finditer(text):
        url = _clean(m.group(0)).rstrip(".,;:!)]}\"'")
        if not _NOT_A_JOB_LINK.search(url):
            return url
    return ""


# The pipe order is not fixed. Measured on the August 2026 thread: "Snout | Multiple
# Engineering + Product Roles | Remote US | Full Time" puts the role second, while "PostHog |
# Full-Time | Technical CSMs, ..." and "Flywheel Motion | REMOTE (worldwide) | Contract" put
# the employment type or the location there. Taking the second field as the role labelled a
# third of the queue "Full-Time".
# The trailing parenthetical matters: "REMOTE (worldwide)" and "ONSITE (SF)" are how people
# actually write it, and without it those two became the job title.
_EMPLOYMENT = re.compile(
    r"^\W*(full[\s-]?time|part[\s-]?time|contract|permanent|freelance|intern(ship)?|"
    r"temporary|c2h|contract to hire|fte|onsite|on[\s-]?site|hybrid|remote|visa|"
    r"salary|equity|\$[\d,.]+|[\d,.]+k)\s*(\([^)]*\))?\s*(only)?\W*$",
    re.I,
)
_PLACE_HINT = re.compile(r"(remote|onsite|on[\s-]?site|hybrid|anywhere|worldwide|,\s*[A-Z]{2}\b|only)", re.I)


def _pick_role(parts: list[str]) -> str:
    """The part that is actually a job title.

    Uses the same classifier the door uses, so "Senior Sales Engineer" is a role and
    "Full-Time" is not, and the answer cannot drift away from how the rest of the app reads
    a title.
    """
    from app.ingestion import role_family

    for part in parts:
        if _EMPLOYMENT.match(part):
            continue
        if role_family.classify(part, "") is not None:
            return part
    # Nothing classified. Take the first part that is not plainly a location or a job type,
    # because a wordy role is still better than "Contract".
    for part in parts:
        if not _EMPLOYMENT.match(part) and not _PLACE_HINT.search(part):
            return part
    # ponytail: about six posts in two hundred name no role anywhere in their header, so
    # this returns something like "ONSITE" and the row reads oddly. Kept rather than dropped,
    # because the whole post goes into the description and the door classifies on both, so
    # the job still reaches the right person. The ceiling is six ugly titles per thread. The
    # upgrade path is reading the role out of the body's first sentence.
    return parts[0] if parts else ""


# Where the header stops and the pitch starts. HN posts carry no newline between them: the
# raw comment reads "Snout <a ...>..</a> | Roles | Remote US | Full Time<p>Join us at Snout
# on our mission..." and `strip_html` turns that `<p>` into a space. Splitting on lines gave
# a "role" of "Full Time Join us at Snout on our mission".
_BODY_STARTS = re.compile(r"<p\b", re.I)


def _header(text: str) -> str:
    return strip_html(_clean(_BODY_STARTS.split(text, maxsplit=1)[0])).strip()


def _parse(comment: dict) -> tuple[str, str, str]:
    """(company, title, location) read off the header line, as far as it goes."""
    header = _header(comment.get("text") or "").splitlines()
    first = header[0].strip() if header else ""
    # Strip a bare URL out of the header before splitting, or it becomes the "role".
    first = _URL_RX.sub(" ", first).strip(" |")
    parts = [p.strip() for p in _PIPES.split(first) if p.strip()]

    if len(parts) >= 2:
        company = parts[0]
        title = _pick_role(parts[1:])
        # Whichever of the rest reads like a place, and never the part already used as the
        # role. An empty location is honest: the door reads the description too.
        location = next(
            (p for p in parts[1:] if p != title and _PLACE_HINT.search(p)),
            "",
        )
    elif parts:
        # No pipes. The whole line is the best description of the role there is, and
        # claiming to know the company from it would be inventing one.
        company, title, location = "from Hacker News", parts[0], ""
    else:
        company, title, location = "", "", ""
    return company[:120], title[:200], location[:120]


def fetch(limit: int = MAX_POSTS) -> list[RawJob]:
    thread_id, thread_title = find_thread()
    data = get_json(ITEM_URL.format(thread_id))
    children = data.get("children") if isinstance(data, dict) else None
    if not isinstance(children, list):
        raise SourceUnavailable("The Hacker News thread came back with no comments.")

    out: list[RawJob] = []
    for comment in children[:limit]:
        if not isinstance(comment, dict):
            continue
        text = comment.get("text") or ""
        if not text or comment.get("author") in (None, POSTER):
            continue
        link = _job_link(_clean(text))
        if not link:
            continue  # hard rule 6: no link, no job
        company, title, location = _parse(comment)
        if not title:
            continue
        body = strip_html(_clean(text))
        out.append(
            RawJob(
                source=KEY,
                source_logo=None,
                external_id=str(comment.get("id")),
                title=title,
                company_name=company or "from Hacker News",
                source_url=link,
                apply_url=link,
                location=location,
                # Said in the header when it is said at all, and the door reads the location
                # string either way. Never assumed.
                remote="remote" in f"{location} {title}".lower(),
                description=body[:6000],
                posted_at=parse_dt(comment.get("created_at")),
                is_startup=True,
                raw={"thread": thread_title, "hn_author": comment.get("author"), "board": "hn"},
            )
        )
    return out
