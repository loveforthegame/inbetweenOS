"""Gmail job alerts, READ ONLY, over IMAP with an app password.

Hard rule 2 is structural here rather than promised: this module imports `imaplib`
and never `smtplib`, and the only IMAP commands it issues are SELECT, SEARCH and
FETCH. There is no code path that can write to, label, delete, or send from the
user's account. `tests/test_hard_rules.py` asserts both of those by reading this file.

The credential is read here and nowhere else, and never enters model context
(ALFRED_spec section 9). It is stored by `app.services.secrets`, in a file that no export
path reads, so taking your data with you never hands someone your inbox.
"""
from __future__ import annotations

import email
import imaplib
import re
from email.header import decode_header, make_header

from app.connectors.base import RawJob, SourceUnavailable, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = True  # the user's own inbox, with their own app password
KEY = "gmail"
LOGO = "gmail"
IMAP_HOST = "imap.gmail.com"
WINDOW_DAYS = 7

# Alert senders worth reading. Anything else in the inbox is none of our business.
ALERT_SENDERS = ("linkedin.com", "naukri.com", "indeed.com", "glassdoor.com", "instahyre.com")

# Which of those five are worth telling someone to set up. LinkedIn and Indeed are
# searched directly, so their alerts mostly repeat what the hunt already has. Naukri
# answers a captcha and Glassdoor a 403 from a home machine, so for those two the alert
# email is the only way in.
UNREACHABLE_DIRECTLY = ("naukri.com", "glassdoor.com")

_LINK_RX = re.compile(r'https?://[^\s"\'<>]+', re.I)
_HREF_RX = re.compile(r"""<a\b[^>]*?href\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s>]+))""", re.I)
_TRACKING = re.compile(r"(utm_|trk=|trackingId=|refId=)", re.I)

# A link that leads to one advertised job. `/rc/clk` and `/pagead/clk` are what Indeed
# puts in an alert email, and `jobListing.htm` is Glassdoor's, so leaving them out meant
# two of the five senders arrived and produced nothing.
_IS_JOB = re.compile(r"/jobs?/|/job-|viewjob|jobDetail|/careers/|/rc/clk|/pagead/clk|joblisting\.htm", re.I)

# A page that lists jobs is not a job. "See all jobs" matched `/jobs/` and became a row
# in the queue with the email's subject for a title.
_IS_LISTING = re.compile(r"/jobs?/search|/jobs?/collections|/jobs?/browse|unsubscribe|/psettings/", re.I)

# What the last check found, so the screen can print it without spending another login.
# Same contract as `client.LAST_CHECK`: empty until something real has happened.
LAST_CHECK: dict = {}


def _credential() -> tuple[str, str]:
    from app.services import secrets

    return secrets.get_gmail()


def configured() -> bool:
    user, password = _credential()
    return bool(user and password)


def _decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _body_text(msg) -> tuple[str, list[str]]:
    """Readable text, and every href the HTML parts carry.

    The hrefs are collected separately because `strip_html` keeps what a person can see
    and throws attributes away. An alert whose links live only in `href` attributes, which
    is most of them, used to arrive as a wall of job titles and no way to open any of them.
    """
    parts: list[str] = []
    hrefs: list[str] = []

    def add(ctype: str, text: str) -> None:
        if ctype == "text/html":
            hrefs.extend(h for m in _HREF_RX.finditer(text) for h in m.groups() if h)
            parts.append(strip_html(text))
        else:
            parts.append(text)

    pieces = msg.walk() if msg.is_multipart() else [msg]
    for part in pieces:
        ctype = part.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        try:
            payload = part.get_payload(decode=True) or b""
            add(ctype, payload.decode(part.get_content_charset() or "utf-8", "replace"))
        except Exception:
            continue
    return "\n".join(parts), hrefs


def _job_links(text: str, hrefs: tuple[str, ...] | list[str] = ()) -> list[str]:
    """Links that lead to one job. Hrefs are considered first, because an attribute is a
    real link and a URL sitting in prose is often a footer."""
    import html as html_mod

    seen: list[str] = []
    candidates = [*hrefs, *(m.group(0) for m in _LINK_RX.finditer(text))]
    for raw in candidates:
        url = html_mod.unescape(raw).strip().rstrip(').,";')
        if not _IS_JOB.search(url) or _IS_LISTING.search(url):
            continue
        if url in seen:
            continue
        seen.append(url)
    return seen[:12]


NOT_CONNECTED = "Gmail is not connected yet. Connect it in Settings, then hunt again."

# Google answers a wrong app password, an account with 2-Step Verification switched off,
# and a work account whose admin blocks app passwords with the same three words. We cannot
# tell those apart, so the message names all three instead of picking one and being wrong.
REFUSED = (
    "Google would not accept that sign in. Check the address is right, that "
    "2-Step Verification is on, and that this is not a work account."
)


def _since(days: int) -> str:
    import datetime as dt

    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%d-%b-%Y")


def _readable(exc: Exception) -> str:
    """imaplib raises with a bytes repr inside, so `b'[AUTHENTICATIONFAILED] ...'` was
    reaching the screen, prefix and quotes and all."""
    text = str(exc)
    if text.startswith("b'") or text.startswith('b"'):
        text = text[2:-1]
    return text.strip() or "it did not say why"


def _login(user: str, password: str) -> imaplib.IMAP4_SSL:
    try:
        conn = imaplib.IMAP4_SSL(IMAP_HOST)
    except Exception as exc:
        raise SourceUnavailable(f"Could not reach Gmail ({_readable(exc)}).")
    try:
        conn.login(user, password)
    except Exception:
        raise SourceUnavailable(REFUSED)
    return conn


def count_alerts(days: int = WINDOW_DAYS) -> dict[str, int]:
    """How many alert emails are sitting there, per sender. One login, no bodies read."""
    user, password = _credential()
    if not user or not password:
        raise SourceUnavailable(NOT_CONNECTED)
    conn = _login(user, password)
    counts: dict[str, int] = {}
    try:
        conn.select("INBOX", readonly=True)  # readonly: the mailbox is never modified
        since = _since(days)
        for sender in ALERT_SENDERS:
            status, data = conn.search(None, f'(SINCE {since} FROM "{sender}")')
            counts[sender] = len(data[0].split()) if status == "OK" and data and data[0] else 0
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return counts


def check() -> dict:
    """One real sign in, then a count of what there is to read.

    Two questions, and a person needs both answered. The sign in says the password works.
    The count says whether the connection is worth anything, because a perfect sign in to
    an inbox with no alerts finds nothing, and that is not a failure to report as one.
    """
    global LAST_CHECK
    if not configured():
        LAST_CHECK = {"ok": False, "kind": "not_connected", "error": NOT_CONNECTED}
        return LAST_CHECK

    try:
        counts = count_alerts()
    except SourceUnavailable as exc:
        message = str(exc)
        kind = "refused" if message == REFUSED else "unreachable"
        LAST_CHECK = {"ok": False, "kind": kind, "error": message}
        return LAST_CHECK

    total = sum(counts.values())
    found = {s: n for s, n in counts.items() if n}
    LAST_CHECK = {
        "ok": True,
        # Signed in and found nothing are different facts, and the screen says which.
        "kind": "signed_in" if total else "no_alerts",
        "error": "",
        "days": WINDOW_DAYS,
        "total": total,
        "counts": counts,
        "senders": sorted(found, key=lambda s: -found[s]),
        "missing_best": [s for s in UNREACHABLE_DIRECTLY if not counts.get(s)],
    }
    return LAST_CHECK


def fetch(days: int = WINDOW_DAYS, limit: int = 40) -> list[RawJob]:
    """Reads recent alert emails and turns their links into jobs to enrich later."""
    user, password = _credential()
    if not user or not password:
        raise SourceUnavailable(NOT_CONNECTED)
    conn = _login(user, password)

    out: list[RawJob] = []
    try:
        conn.select("INBOX", readonly=True)  # readonly: the mailbox is never modified
        since = _since(days)
        ids: list[bytes] = []
        for sender in ALERT_SENDERS:
            status, data = conn.search(None, f'(SINCE {since} FROM "{sender}")')
            if status == "OK" and data and data[0]:
                ids.extend(data[0].split())
        for msg_id in ids[-limit:]:
            status, data = conn.fetch(msg_id, "(RFC822)")
            if status != "OK" or not data or not data[0]:
                continue
            msg = email.message_from_bytes(data[0][1])
            subject = _decode(msg.get("Subject"))
            sender = _decode(msg.get("From"))
            body, hrefs = _body_text(msg)
            when = parse_dt(email.utils.parsedate_to_datetime(msg["Date"])) if msg.get("Date") else None
            for i, link in enumerate(_job_links(body, hrefs)):
                title = subject.replace("job alert", "").strip(" :-") or "Role from your alerts"
                out.append(
                    RawJob(
                        source=KEY,
                        source_logo=LOGO,
                        external_id=f"{msg_id.decode()}#{i}",
                        title=title[:200],
                        company_name="from your alerts",
                        source_url=link,
                        apply_url=link,
                        description=body[:4000],
                        posted_at=when,
                        raw={"from": sender, "subject": subject, "tracked": bool(_TRACKING.search(link))},
                    )
                )
    except Exception as exc:
        raise SourceUnavailable(f"Reading your alerts failed ({_readable(exc)}).")
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return out
