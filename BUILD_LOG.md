# BUILD LOG, inbetween_

**Read this first.** It is the current state of the build. Where it disagrees with any
other document, this one wins.

Last updated: 2026-08-17, after v1.2.0 and round 3 QA.

---

## 1. Where things stand

The product is built and works end to end on a real machine with real data. All nine
build phases (B1 to B9) are implemented. Round 1 QA found 2 blockers, 8 high and 8 medium
defects, all fixed. v1.2.0 then rebuilt the score, widened the hunt, capped CV chunks and
gave a first run a real way to connect Claude. Round 3 QA walked the whole flow again from
an empty database, found 7 more defects, and all 7 are fixed and tested.

| | |
|---|---|
| Repo | `github.com/loveforthegame/inbetweenOS`, branch `main`, public |
| Latest tag | `v1.2.0` |
| Tests | 343 pass, 1 skipped, about 50 seconds |
| Checks | `build_guards`, `js_modules`, `logo_integrity` all pass, every guard proven by breaking it |
| Runs at | `http://127.0.0.1:8765` |
| Data lives in | `~/.inbetween` (delete the folder for a true first run) |

On the real CV and the real criteria, one hunt now returns 4,087 seen and 44 worth reading,
with a median fit score of 72. Round 1 produced a queue of 3 at about 55.

## 1a. Version history

Every release is tagged on `main`. `git tag -n9` reads the whole story, and
`git show <tag>` opens the release it points at.

| Version | Commit | What changed |
|---|---|---|
| `v1.0.0` | `8d1477f` | The whole v1 build. B1 to B9: schema, profile and knowledge base, nine board connectors, ingestion with a reason for every rejection, the five factor score, CV generation with code-enforced traceability, PDF with read-back, tracker, rhythm, onboarding, hardening. 251 tests. |
| `v1.0.1` | `3641638` | Renamed the product to `inbetween_`. Display name everywhere, identifiers without the underscore: CLI `inbetween`, `INBETWEEN_*` env vars, `~/.inbetween`, `inbetween.db`. |
| `v1.0.2` | `662bd3e` | The logo and favicon applied. Round 1 QA recorded: 2 blockers, 8 high, 8 medium, nothing fixed yet. |
| `v1.1.0` | `95832de` | Every round 1 defect fixed. Two blockers (CV parse returned nothing, the hunt killed the server), the scoring inversion that ranked vague ads first, four data accuracy bugs (pay read from marketing copy, false startup badges, every PM filed as a lead, missing posted dates), a compiler that dropped four of six criteria, a verifier that rejected true facts, and a source panel that could not go amber. 281 tests. |
| `v1.2.0` | `HEAD` | Four asks plus round 3 QA. CV uploads capped at 10 chunks. LinkedIn actually searched, every city chip queried, phrases built from the user's own titles, the fetch window matched to the freshness chip, unreadable titles read from the ad, non-rupee pay left unclaimed. The fit score rebuilt: role and level 25, skills 25 with alias and meaning matching, similarity 20 against the best three chunks, kind of company 15, preferences 15, keywords deleted, with a six case calibration fixture asserting good at 70+ and a 25 point gap. A first run is asked to connect Claude, with a real hello call, two install paths and a key it tests before keeping. 343 tests. |

Versioning: the third number is docs and cosmetics, the second is behaviour a user would
notice, the first is reserved for Alfred and anything that changes the data contract.
Put the version in the tag, and say what changed in the tag message, not just the commit.

## 2. How to run it

```
python -m app                 # or ./run.sh, run.cmd, run.ps1
```

Then verify:

```
uv run pytest
python checks/build_guards.py
python checks/js_modules.py
python checks/logo_integrity.py
```

All four pass or the change is not done. This is a project rule, see `CLAUDE.md`.

Optional extras are already installed in `.venv` on this machine:
`uv pip install -e ".[embeddings,aggregators]"`. Without them, semantic search and the
Naukri/Indeed/Glassdoor sources are off and the app says so.

## 3. What the product does

Local-first job hunt tool. It hunts when asked, filters at the door with a stated reason
for every rejection, scores what survives with a transparent formula, writes a CV whose
every line traces to a fact the user verified, finds a way in, drafts the words, and
tracks the pipeline. It never sends anything.

Four screens: Today, Tracker, Profile (holds the knowledge base), Settings. Plus a five
step first run: Profile, Knowledge base, Connections, Goal and rhythm, First hunt.

`demo_scrapbook.html` is the visual spec and is never served. `demo_v0.html` is frozen
history and is never edited.

## 4. Read these, in this order

1. `BUILD_LOG.md` (this file), the current state
2. `CLAUDE.md`, the project rules, including the house style for every string
3. `QA_ROUND1_findings.md`, what a real first run got wrong
4. `QA_ROUND2_findings.md`, what was fixed and how it was verified
5. `QA_ROUND3_findings.md`, v1.2.0 walked on real data, and the seven defects it found
6. `BUILD_PLAN_v1.md`, the architecture, data model and phases
7. `OPEN_DECISIONS.md`, what is still unanswered
8. `ALFRED_spec.md`, the agent, specified and not started

`learning_while_building_inbetween.md` and `PM_translations_inbetween.md` are kept up to
date as work happens, in plain language. Keep adding to them.

## 5. Traps this machine has already fallen into

A fresh session should not have to rediscover these. Every one cost real time.

- **Heavy imports die on worker threads.** FastAPI runs sync endpoints on a threadpool.
  `import jobspy` there killed the process with an access violation and no traceback,
  mid hunt. It is imported at startup on the main thread in `_warm_imports`. If another
  heavy optional package is added, import it there too.
- **The model answers in its own vocabulary.** Ask for `title` and it sends `fact`. Three
  features returned nothing because of this. Read whichever key arrived, and never let a
  zero result be silent.
- **A length limit in a prompt is a request.** Asked for 400 characters, got 893. Limits
  are enforced by `client.shorten()`. Em dashes are stripped by `client.plain()`.
- **Chrome caches the module graph in its disk cache.** After an edit the page can still
  run the old code. Static files are served `no-store` and the entry module carries a
  build stamp. If the UI does not change after an edit, hard reload before debugging.
- **A number that cannot be computed is not zero and not full marks.** An empty
  requirements list scoring 30 of 30 put the vaguest ads at the top of the queue.
- **Measure overlap against the smaller side.** Asking how many of an ad's forty words
  appear in a short knowledge base scores everyone at zero.
- **A word can be a job family or a rank.** Matching "manager" made every Product
  Manager a 7 to 15 year lead and switched the seniority filter off silently.
- **Read pay only next to a salary word.** A rupee figure in prose was the company's
  annual payment volume, and it satisfied a 25 lakh floor.
- **Extraction must be symmetric.** Claims are pulled out of the knowledge base the same
  way they are pulled out of a bullet, or true facts get rejected.
- **A green light must mean something was checked.** "Connected" meant the `claude`
  binary exists, while every call was failing.
- **`demo_v0.html` is frozen and holds a corrupt asset.** The YC logo was a truncated
  PNG in the reference, so the integrity check was preserving a broken image. Deliberate
  divergences go in `REPAIRED` in `checks/logo_integrity.py` with a reason.
- **A viewport unit inside a max-width container will overflow it.** `.welcome-grid` sized
  a column at `54vw` inside a box capped at 1040px. On a wide screen that column was wider
  than the whole box, so the other one collapsed to one word per line. Size grid tracks in
  fractions of the container.
- **Torch and jobspy fight over import order, and the loser aborts the process.** Loading
  the embedding model while pytest was still collecting put torch ahead of jobspy, and the
  run died inside `tls_client` with `0x80000003`, no traceback, and a different victim on
  every shuffle. `conftest.py` imports jobspy at module level for the same reason
  `_warm_imports` does it at startup. Never call `embeddings.available()` in a
  collection-time decorator.
- **A chunk is an outcome, and an outcome does not say what the company sold.** Reading a
  person's domains from their chunks returned nothing at all for a real CV. The line that
  says it is the header. Read the whole document.
- **Saving a field is not the same as applying it.** Typing "fintech" into Rather not
  stored the answer and left every score untouched, because only the chips called
  `rescore_needed`. Anything that feeds a stored decision has to trigger the recompute.

## 6. Open items

Scope as Abhinav set it on 2026-08-17, after round 3. **Three things are left: Alfred, a
new demo video, and testing the two sources that are off by default.** Everything else
below is either a one-file chore or a note.

### The remaining work, in his order
1. **Alfred.** Specified in full in `ALFRED_spec.md`, not started. Seven phases, A1 to A7.
2. **A new demo video.** The current one is off brand, see below. Not a priority yet.
3. **Gmail alerts and the YC feed, tested.** Both are off by default and neither has been
   exercised end to end. Deliberately not now.

### Waiting on Abhinav
- **The domains read from his CV.** `fintech` and `healthtech` are honest reads, from real
  lines about payments work and pharma clients, but they are one-off projects rather than
  domains he works in. The "Worked in" field on Profile is the control. His edit, not ours.

### Known, not fixed
- **The welcome video is off brand.** It still shows the old product name, an em dash,
  and "every board, every morning", which contradicts on-demand hunting. It is rendered
  pixels, so no code change reaches it. Re-rendering needs the 463MB Remotion toolchain
  in `promo/node_modules`, which is deliberately not in the repo:
  `cd promo && npm install && npx remotion render src/index.ts <CompId> out/inbetween-promo.mp4`,
  then copy the mp4 to `web/promo/inbetween-promo.mp4`.
- **No LICENSE file.** `README.md` says MIT and GitHub reports none, so nobody currently
  has permission to use it. One file fixes it.
- **Two files carry an outside MIT copyright notice.** `app/services/verify.py` and
  `app/services/applications.py`. MIT allows the use and requires the notice stays.
  Abhinav asked for no mention of other repos anywhere, so the honest options are to
  keep those two notices or rewrite both functions from scratch. His call, not made yet.
- **Indeed locations print raw**, for example `MH, IN`. Correct, just not how a person
  writes it.

### Not tested end to end
- **Gmail job alerts.** Off by default. Needs `INBETWEEN_GMAIL_USER` and
  `INBETWEEN_GMAIL_APP_PASSWORD`, and has never been run against a real inbox.
- **The funded-company and YC feed.** Off by default. It re-queries the seed companies
  marked `is_startup` rather than reading a feed, so switching it on adds no new boards
  today. Worth either wiring a real feed or renaming the toggle to what it does.

Both are deferred by Abhinav, 2026-08-17. Neither is on a path any other feature depends on.

### Environment, not defects
- Naukri answers a captcha demand and Glassdoor a 403 from this machine, so aggregator
  coverage is two boards of four. The app reports this in amber instead of green.
- The query plan is capped at 10 pairs of phrase and city. A wider hunt says how many
  searches it skipped rather than looking finished.

### Decisions still open, from `OPEN_DECISIONS.md`
- `fpdf2` is LGPL 3.0. Fine as a library, only matters if a single bundled binary ships.
- That is the only one left. Thumbs up and down on AI written content was **cut from scope**
  on 2026-08-17, not deferred again.

## 7. Kickoff prompt for a fresh chat

Paste this:

> Continuing work on `inbetween_`, a local-first job hunt tool at
> `C:\Users\ue\Desktop\JOB seeker OS`. Read `BUILD_LOG.md` first, then `CLAUDE.md`. Do
> not re-plan or re-QA anything already recorded there.
>
> State: v1 is complete at tag `v1.2.0` on `main`. Three QA rounds are recorded in
> `QA_ROUND1_findings.md`, `QA_ROUND2_findings.md` and `QA_ROUND3_findings.md`, and every
> defect any of them found is fixed and covered by a test. 343 tests pass and all four
> checks are green. On the real CV and the real criteria one hunt returns 4,087 seen and
> 44 worth reading, at a median fit score of 72. Section 5 of `BUILD_LOG.md` lists the
> traps this codebase has already hit, do not rediscover them.
>
> Rules that matter: every string a user reads is plain and short, no em dashes, and
> length limits are enforced in code rather than asked for in a prompt. Deterministic
> code decides ranking, filtering, seniority, role family, pay and dedup; the model only
> writes prose. Anything that cannot be computed is marked unavailable, never guessed and
> never scored as full marks. A green light means something was actually checked. After
> any change, `uv run pytest` plus the three scripts in `checks/` all have to pass, and
> non-trivial logic leaves one runnable check behind.
>
> What is left, in order: Alfred, which is fully specified in `ALFRED_spec.md` and not
> started; a new demo video, because the current one is off brand; and end to end testing
> of Gmail alerts and the YC feed, both off by default. Thumbs up and down on AI written
> content is cut, not deferred, so do not raise it. Tell me which one you want before
> starting, plan it, show me the plan, and wait for approval.
>
> To run it: `python -m app`, then open `http://127.0.0.1:8765`. Data lives in
> `~/.inbetween`, delete that folder for a true first run. My CV is in `CV/` and is
> gitignored, keep it that way.
