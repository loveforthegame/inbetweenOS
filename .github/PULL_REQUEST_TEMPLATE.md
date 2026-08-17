## What this changes

## Why

## How you know it works

The one check you left behind, and what breaks if the logic breaks.

## The four checks

- [ ] `uv run pytest`
- [ ] `python checks/build_guards.py`
- [ ] `python checks/js_modules.py`
- [ ] `python checks/logo_integrity.py`

All four pass, or the change is not done.

## The rules

- [ ] Nothing new can send. No `smtplib`, no `send_*` that reaches the network, no OAuth write scope.
- [ ] No decision moved into the model. Ranking, filtering, seniority, role family, years, pay and dedup stay in plain code.
- [ ] Anything that cannot be computed is marked unavailable, not scored as zero and not as full marks.
- [ ] Every new string a person reads is plain and short, with no em dashes and no jargon.
- [ ] Any shortcut has a `ponytail:` comment naming its ceiling.
- [ ] Ported code is logged in `BORROWED.md` and `NOTICE`, and the file keeps its original copyright header.

## Anything you left out

Scope you deliberately did not do, and why.
