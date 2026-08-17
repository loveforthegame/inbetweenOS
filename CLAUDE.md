# CLAUDE.md, inbetween_

Project rules. These stack on top of the global ones and win where they disagree.

## The product

`inbetween_` (with the underscore, everywhere it is written). A local-first job hunt
tool. It hunts when asked, explains every score, prepares every application, and never
sends anything.

**`BUILD_LOG.md` is the current state of the build. Read it first.** Then this file.
Section 5 of the build log lists the traps this codebase has already fallen into, and
rediscovering any of them is wasted time.

Read before changing behaviour: `BUILD_PLAN_v1.md`, `OPEN_DECISIONS.md`,
`ALFRED_spec.md`. `demo_scrapbook.html` is the visual spec and is never served.
`demo_v0.html` is frozen history and is never edited.

## Every string a user reads

This is a hard rule, and it covers UI copy, error messages, notes, and anything the
model writes: bullets, openers, coaching cards, classifications.

- **Plain words.** If a nine-year-old would not follow it, rewrite it.
- **Short.** Say the thing, then stop. One sentence beats three.
- **No em dashes.** A build guard fails on one in the source; `client.plain()` strips
  them from generated text.
- **No jargon, no filler.** Never "leverage", "utilise", "seamlessly", "I am excited
  to". Never pad to sound thorough.
- **Length limits live in code, not in prompts.** A prompt asking for 400 characters
  came back with 893. `client.shorten()` is why the opener now fits.

Every model call gets `client.VOICE` appended through `client.house_system()`. Do not
write a system prompt that bypasses it.

## Honesty rules, enforced by tests

The eight hard rules in `README.md` are each an automated check in
`tests/test_hard_rules.py`. Beyond those, three habits that QA caught us breaking:

1. **A green light means it was checked.** Not that a binary exists, not that a source
   is switched on. If a real call has not succeeded, the label says so.
2. **A number that cannot be computed is not zero, and it is not full marks.** Mark the
   factor unavailable and move its weight. An empty requirements list used to score
   30 of 30 and put the vaguest ads on top.
3. **Filters the user typed are instructions.** A chip gets no slack. Silently keeping
   half a sentence is worse than saying you did not understand it.

## Working here

- Plan, show it, then build. Small diffs.
- Deterministic code decides ranking, dedup, seniority, role family, years, pay.
  The model only writes prose. Never move a decision into the model.
- Non-trivial logic leaves one runnable check behind. Prove a guard by breaking it once.
- Mark shortcuts with a `ponytail:` comment, and name the ceiling.
- After any change: `uv run pytest`, `python checks/build_guards.py`,
  `python checks/js_modules.py`, `python checks/logo_integrity.py`. All four pass or it
  is not done.
