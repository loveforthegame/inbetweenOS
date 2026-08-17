"""The two secrets this app can hold: an Anthropic API key, and a Gmail app password.

A file, not a table, and the reason is `GET /api/settings/export`. That endpoint dumps the
database so a person can take their data with them or hand it to someone. A key living in
a row would ride along in every export ever made. This file is never in an export because
there is no code path that reads it into one.

Nothing else is stored here. If a third secret ever appears, it goes in this file and
this docstring says so.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from app.config import get_settings

KEY_NAME = "anthropic_api_key"
GMAIL_USER = "gmail_user"
GMAIL_PASSWORD = "gmail_app_password"


def _path() -> Path:
    return get_settings().home / "secrets.json"


def _read() -> dict[str, Any]:
    p = _path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        # A corrupt secrets file is not a reason to refuse to start. There is no backend,
        # the panel says so, and the user can paste the key again.
        return {}
    return data if isinstance(data, dict) else {}


def _write(data: dict[str, Any]) -> None:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        # ponytail: owner-only on POSIX. On Windows this sets the read-only bit and does
        # nothing to the ACL, so the file is exactly as private as the user's profile
        # folder. The ceiling is that another account with admin rights can read it. The
        # upgrade path is the OS credential store, which is a dependency per platform.
        os.chmod(p, 0o600)
    except OSError:
        pass


def get_api_key() -> str:
    """The stored key, or the empty string. The environment always wins over this: if
    someone set ANTHROPIC_API_KEY they meant it, and a file written weeks ago should not
    quietly override what they typed in this shell."""
    return str(_read().get(KEY_NAME) or "").strip()


def set_api_key(key: str) -> None:
    data = _read()
    data[KEY_NAME] = (key or "").strip()
    _write(data)


def clear_api_key() -> bool:
    data = _read()
    if KEY_NAME not in data:
        return False
    data.pop(KEY_NAME)
    _write(data)
    return True


def masked() -> str:
    """What the screen shows. Enough to recognise which key it is, never enough to use."""
    key = get_api_key()
    if not key:
        return ""
    return f"{key[:7]}...{key[-4:]}" if len(key) > 14 else "a key is saved"


def normalise_app_password(value: str) -> str:
    """Google shows an app password as four groups of four. People paste what they see,
    and imaplib hands the spaces straight to the server, which then refuses the login.
    Losing ten minutes to four spaces is not a puzzle worth setting."""
    return re.sub(r"\s+", "", value or "")


def get_gmail() -> tuple[str, str]:
    """Address and app password, or two empty strings. The environment wins, for the same
    reason it wins for the API key: someone who exported it in this shell meant it."""
    data = _read()
    user = os.environ.get("INBETWEEN_GMAIL_USER") or str(data.get(GMAIL_USER) or "")
    pw = os.environ.get("INBETWEEN_GMAIL_APP_PASSWORD") or str(data.get(GMAIL_PASSWORD) or "")
    return user.strip(), normalise_app_password(pw)


def set_gmail(user: str, password: str) -> None:
    data = _read()
    data[GMAIL_USER] = (user or "").strip()
    data[GMAIL_PASSWORD] = normalise_app_password(password)
    _write(data)


def clear_gmail() -> bool:
    data = _read()
    if GMAIL_USER not in data and GMAIL_PASSWORD not in data:
        return False
    data.pop(GMAIL_USER, None)
    data.pop(GMAIL_PASSWORD, None)
    _write(data)
    return True


def gmail_masked() -> str:
    """The address is shown in full, because a person needs to see which inbox this is.
    The password is never shown, not even partly: sixteen letters with four revealed is
    a shorter guess, and the address alone identifies the connection."""
    user, pw = get_gmail()
    if not user or not pw:
        return ""
    return user
