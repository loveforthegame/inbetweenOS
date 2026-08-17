# Contributing to inbetween_

Thanks for looking. This is a small project with strong opinions, and most of them are
written down so you do not have to guess.

## Read these two first

1. `BUILD_LOG.md`, the current state of the build. Section 5 lists every trap this
   codebase has already fallen into. Rediscovering one is wasted time.
2. `CLAUDE.md`, the rules. They are short and they are enforced.

## Get it running

```
uv run python -m app          # or ./run.sh, run.cmd, run.ps1
```

Then open the address it prints. Everything lives in `~/.inbetween`. Delete that folder
for a true first run.

## Before you open a pull request

All four of these pass, or the change is not done:

```
uv run pytest
python checks/build_guards.py
python checks/js_modules.py
python checks/logo_integrity.py
```

## The rules that get pull requests turned down

These are not style preferences. They are what the product is.

**Nothing is ever sent.** The app drafts and prepares. The person clicks send, in their
own mail client. There is no send path, not a disabled one and not a guarded one, and
`tests/test_hard_rules.py` reads the source to prove it. A change that adds one will not
be merged.

**Deterministic code decides, the model only writes prose.** Ranking, filtering,
seniority, role family, years, pay and dedup are all plain code you can read and test.
The model writes sentences. Moving a decision into a prompt is the thing this codebase is
built to avoid.

**A number that cannot be computed is not zero, and it is not full marks.** Mark the
factor unavailable and move its weight. An empty requirements list once scored 30 of 30
and put the vaguest job ads at the top of the queue.

**A green light means something was actually checked.** Not that a binary exists, not
that a setting is switched on. If a real call has not succeeded, the label says so.

**Every string a person reads is plain and short.** If a nine year old would not follow
it, rewrite it. No jargon, no filler, no em dashes. A build guard fails on an em dash
anywhere in the source. Length limits live in code, not in prompts, because a prompt
asking for 400 characters came back with 893.

**Non-trivial logic leaves one runnable check behind.** The smallest thing that fails if
the logic breaks. Prove it by breaking it once before you trust it.

**Shortcuts get a `ponytail:` comment that names the ceiling.** A global lock, an O(n squared)
scan, a naive heuristic. Say what the limit is and what the upgrade path would be.

## Small diffs

Touch what you must. Do not improve adjacent code, reformat what you did not change, or
refactor things that are not broken. If you spot unrelated dead code, say so in the pull
request rather than deleting it.

## Reporting a security problem

Do not open a public issue. See `SECURITY.md`.

## Licence

By contributing you agree your work is released under the MIT License in `LICENSE`. If
you port code from somewhere else, it goes in `BORROWED.md` and `NOTICE` with its
licence, and the file keeps the original copyright header.
