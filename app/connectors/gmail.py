"""Gmail job alerts, READ ONLY, over IMAP with an app password.

Hard rule 2 is structural here rather than promised: this module imports `imaplib`
and never `smtplib`, and the only IMAP commands it issues are SELECT, SEARCH and
FETCH. There is no code path that can write to, label, delete, or send from the
user's account. `tests/test_hard_rules.py` asserts both of those by reading this file.

The credential lives in this function and never enters model context
(ALFRED_spec section 9).
"""
from __future__ import annotations

import email
import imaplib
import os
import re
from email.header import decode_header, make_header

from app.connectors.base import RawJob, SourceUnavailable, parse_dt, strip_html

READ_ONLY = True
AUTHENTICATED = True  # the user's own inbox, with their own app password
KEY = "gmail"
LOGO = "gmail"
IMAP_HOST = "imap.gmail.com"

# Alert senders worth reading. Anything else in the inbox is none of our business.
ALERT_SENDERS = ("linkedin.com", "naukri.com", "indeed.com", "glassdoor.com", "instahyre.com")

_LINK_RX = re.compile(r'https?://[^\s"\'<>]+', re.I)
_TRACKING = re.compile(r"(utm_|trk=|trackingId=|refId=)", re.I)


def configured() -> bool:
    return bool(os.environ.get("JOBSEEKER_GMAIL_USER") and os.environ.get("JOBSEEKER_GMAIL_APP_PASSWORD"))


def _decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _body_text(msg) -> str:
    parts = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            if ctype not in ("text/plain", "text/html"):
                continue
            try:
                payload = part.get_payload(decode=True) or b""
                text = payload.decode(part.get_content_charset() or "utf-8", "replace")
            except Exception:
                continue
            parts.append(text if ctype == "text/plain" else strip_html(text))
    else:
        try:
            payload = msg.get_payload(decode=True) or b""
            text = payload.decode(msg.get_content_charset() or "utf-8", "replace")
            parts.append(strip_html(text) if msg.get_content_type() == "text/html" else text)
        except Exception:
            pass
    return "\n".join(parts)


def _job_links(text: str) -> list[str]:
    seen: list[str] = []
    for m in _LINK_RX.finditer(text):
        url = m.group(0).rstrip(').,";')
        if not re.search(r"/jobs?/|/job-|viewjob|jobDetail|/careers/", url, re.I):
            continue
        if url in seen:
            continue
        seen.append(url)
    return seen[:12]


def fetch(days: int = 7, limit: int = 40) -> list[RawJob]:
    """Reads recent alert emails and turns their links into jobs to enrich later."""
    user = os.environ.get("JOBSEEKER_GMAIL_USER")
    password = os.environ.get("JOBSEEKER_GMAIL_APP_PASSWORD")
    if not user or not password:
        raise SourceUnavailable(
            "Gmail alerts need your address and a Google app password. "
            "Set JOBSEEKER_GMAIL_USER and JOBSEEKER_GMAIL_APP_PASSWORD, then hunt again."
        )
    try:
        conn = imaplib.IMAP4_SSL(IMAP_HOST)
        conn.login(user, password)
    except Exception as exc:
        raise SourceUnavailable(f"Gmail did not accept the connection ({exc}).")

    out: list[RawJob] = []
    try:
        conn.select("INBOX", readonly=True)  # readonly: the mailbox is never modified
        import datetime as dt

        since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%d-%b-%Y")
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
            body = _body_text(msg)
            when = parse_dt(email.utils.parsedate_to_datetime(msg["Date"])) if msg.get("Date") else None
            for i, link in enumerate(_job_links(body)):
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
        raise SourceUnavailable(f"Reading your alerts failed ({exc}).")
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return out
