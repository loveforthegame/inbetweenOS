"""The one secret this app can hold: an Anthropic API key the user pasted in.

A file, not a table, and the reason is `GET /api/settings/export`. That endpoint dumps the
database so a person can take their data with them or hand it to someone. A key living in
a row would ride along in every export ever made. This file is never in an export because
there is no code path that reads it into one.

Nothing else is stored here. If a second secret ever appears, it goes in this file and
this docstring says so.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.config import get_settings

KEY_NAME = "anthropic_api_key"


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
