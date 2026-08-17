---
name: Something is broken
about: A behaviour that is wrong, not a feature that is missing
labels: bug
---

**Never paste a secret here.** Not an app password, not an API key, not a line from
`~/.inbetween/secrets.json`. If a secret is involved, see `SECURITY.md` instead.

## What happened

## What you expected instead

## How to get back to it

1.
2.
3.

## Which screen

Today · Tracker · Profile · Settings · first run

## What it said on screen

Copy the message, if there was one. If a source row said something, copy that too.

## Your setup

- Operating system:
- How you started it: `run.ps1` · `run.cmd` · `run.sh` · `python -m app`
- Brain: Claude Code · API key · none
- Optional extras installed: embeddings · aggregators · neither

## The four checks

Please run these and say which fail, if any. It usually points straight at the cause.

```
uv run pytest
python checks/build_guards.py
python checks/js_modules.py
python checks/logo_integrity.py
```
