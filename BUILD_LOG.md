# BUILD LOG, inbetween_

**Read this first.** It is the current state of the build. Where it disagrees with any
other document, this one wins.

Last updated: 2026-08-17, after v1.4.0: an empty queue now names the chip blocking it,
and three keyless boards plus Hacker News mean a fresh clone finds jobs with no setup.

---

## 1. Where things stand

The product is built and works end to end on a real machine with real data. All nine
build phases (B1 to B9) are implemented. Round 1 QA found 2 blockers, 8 high and 8 medium
defects, all fixed. v1.2.0 then rebuilt the score, widened the hunt, capped CV chunks and
gave a first run a real way to connect Claude. Round 3 QA walked the whole flow again from
an empty database, found 7 more defects, and all 7 are fixed and tested. v1.3.0 then made
Gmail connectable from the screen, turned the YC toggle into a real feed, and opened the
repo up: licence, contributing, security, and CI on two platforms. v1.4.0 then fixed the
first run that returned zero results, and gave a fresh clone sources that need no setup.

| | |
|---|---|
| Repo | `github.com/loveforthegame/inbetweenOS`, branch `main`, public |
| Latest tag | `v1.4.0`, with v1.5.0 ready to tag |
| Tests | 538 pass, 1 skipped, about 60 seconds |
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
| `v1.2.0` | `db5af06` | Four asks plus round 3 QA. CV uploads capped at 10 chunks. LinkedIn actually searched, every city chip queried, phrases built from the user's own titles, the fetch window matched to the freshness chip, unreadable titles read from the ad, non-rupee pay left unclaimed. The fit score rebuilt: role and level 25, skills 25 with alias and meaning matching, similarity 20 against the best three chunks, kind of company 15, preferences 15, keywords deleted, with a six case calibration fixture asserting good at 70+ and a 25 point gap. A first run is asked to connect Claude, with a real hello call, two install paths and a key it tests before keeping. 343 tests. |
| `v1.3.0` | `4c5a1eb` | Gmail connectable from the screen: address and app password in Settings and first run, signed in for real before saving, rolled back if refused, spaces stripped, and a count of readable alerts instead of a green light. Its parser fixed in the same pass: `href` attributes read so HTML only alerts keep their links, Indeed's `/rc/clk` and `/pagead/clk` and Glassdoor's `jobListing.htm` accepted, listing pages rejected. The YC toggle became a real feed: YC's public hiring list, cached a day, then board discovery per company, 1674 real jobs measured and zero overlap with `ats`, on a new `Company.via` boundary. Open sourced properly: LICENSE, NOTICE, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, issue and PR templates, and CI on two platforms and two Pythons. README says India only, above the fold. 410 tests. |
| `v1.4.0` | `0c58f0c` | The fix for a real first run that returned zero. It found 184 product jobs and the door dropped every one, 38 purely for being in Bengaluru while the chip said Pune. An empty queue now names the chip in the way and how many jobs it hides, measured by re-running the same door with one chip changed rather than by counting reason text, with a button that applies it and refills the queue without a second hunt. The start scripts install the aggregator extra, so a clone no longer ships with four boards dark. The YC probe batch is mixed five India and five largest, because ten Indian companies in a row have no readable board and the source found nothing until the sixth hunt. Three keyless boards added, RemoteOK, Himalayas and WeWorkRemotely, on by default: 220 real jobs on a fresh clone with nothing installed. Hacker News "Who is hiring" added to the startup source, 200 more, and it needs no board discovered so that toggle now works on hunt one. 492 tests. |
| `v1.5.0` | `HEAD` | Content and brand work became a family somebody can hunt for. The app already classified fourteen professions and let you ask for six, so a content strategist typing "content strategist roles in Bengaluru" got no role chip, and a missing role chip switches the role filter off completely: they saw every job from every board rather than none. `content` covers content and brand strategist, content and brand manager, social media manager, copywriter, editor and their siblings, ordered before marketing and design, with the patterns moved out of marketing rather than copied so the description path cannot see two families and answer "could not tell". Content marketing manager stays marketing. Measured end to end as a content strategist: 4473 seen, 225 content roles found, 65 in the queue. The profile picker's hardcoded list is now asserted equal to `TARGET_FAMILIES`. 538 tests. |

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

The run scripts install `aggregators` themselves, so Naukri, Indeed, Glassdoor and
LinkedIn work out of the box. `embeddings` stays opt in because it pulls torch:
`uv pip install -e ".[embeddings]"`. Without it semantic search is off and the app says so.
The suite and CI both pass with neither extra installed.

## 3. What the product does

Local-first job hunt tool. It hunts when asked, filters at the door with a stated reason
for every rejection, scores what survives with a transparent formula, writes a CV whose
every line traces to a fact the user verified, finds a way in, drafts the words, and
tracks the pipeline. It never sends anything.

Four screens: Today, Tracker, Profile (holds the knowledge base), Settings. Plus a five
step first run: Profile, **Connections, then Knowledge base**, Goal and rhythm, First hunt.
That order matters and this file used to have it backwards. Reading a CV is a Claude call,
so the step that connects Claude has to come before the step that uploads the CV. See the
comment on `obKB` in `web/js/screens/onboarding.js`.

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
- **A feature you cannot switch on is a feature with untested code behind it.** Gmail
  alerts needed two environment variables set before the server started. Nobody ever got
  past that, so four parser bugs lived in code that had never executed once, through three
  QA rounds. If the only way to reach something is a terminal, it is not built yet.
- **`strip_html` keeps text and throws attributes away.** Alert emails put job links in
  `href`, so reading the visible words returned a tidy list of titles and no links at all.
  Collect the hrefs before stripping.
- **Google answers three different problems with the same three words.** A wrong app
  password, 2-Step Verification switched off, and a work account whose admin blocks app
  passwords all come back as "Invalid credentials". Name all three, do not guess one.
- **Module state outlives what produced it.** A stored sign in result made an empty Gmail
  card read as a broken one after the credential was removed. A verdict belongs to the
  thing it tested and dies with it.
- **"Remote" is in almost every company's region list.** Ranking YC companies with remote
  counted as home matched nearly all of them, so the ranking did nothing and put Stripe at
  7000 people above Razorpay. India, remote and elsewhere are three tiers, not two.
- **A miss costs the full probe.** `discover()` tries three tokens across six providers, so
  learning that a company has no board costs eighteen requests. Ten in a row took two
  minutes sequentially and under twenty seconds in a thread pool. Probe in parallel, write
  rows on the calling thread, because the session is not thread safe.
- **Saying the cache was used is noise.** Cached is the normal healthy state. Only the
  fallback, where the feed refused and yesterday's copy was used, is worth telling anyone.
- **A feature can be right and useless at the same time.** The door stored 3364 correct
  reasons and the screen said "widen a chip". It knew 38 product jobs were blocked by one
  city. If a screen can show zero results, it has to name the cheapest way out.
- **Do not count reason text, re-run the door.** Counting rows whose reason mentions a city
  said 38; re-running the filter with that city allowed said 21, because some also fail on
  years once the city passes. Prose is written for people and changes with the copy.
- **India first is not always first.** Ten Indian YC companies in a row run their own careers
  pages, so a tier-ordered batch found no boards until the sixth hunt. Batches are mixed.
- **A salary of zero is a blank.** RemoteOK sends `salary_min: 0` for every job with no pay
  stated. Believed, it hides the job for paying too little.
- **A board's "remote" is not "remote from here".** Himalayas sends
  `locationRestrictions: ["United States"]`. That belongs in the job's location so the door
  judges it, not thrown away and called remote.
- **An RSS date is RFC822.** `parse_dt` does not read "Mon, 17 Aug 2026 13:08:42 +0000", so
  every WeWorkRemotely job arrived with no date and the freshness chip could not judge it.
  Use `email.utils.parsedate_to_datetime`.
- **A test you have never seen fail is a guess.** Breaking the Hacker News header split left
  its test passing, because the role happened to sit in a field the fallback still found.
  Break the guard before trusting it, and if it survives, the test is watching the wrong thing.
- **A family you cannot ask for is a profession the app cannot serve.** Fourteen families
  were classified and six were askable. The missing role chip did not filter harder, it
  switched the role filter off, so a content strategist got every job on every board. Sales,
  finance, people, legal, support, operations and program still have this today.
- **Two lists of the same thing will drift.** The askable families lived in
  `role_family.TARGET_FAMILIES` and again hardcoded in `onboarding.js`. Adding one to Python
  alone leaves it invisible on screen with nothing failing. `tests/test_role_family.py`
  asserts they match.
- **Move a pattern, do not copy it.** `classify` answers None when two families match the
  description window, so leaving `content strateg` in marketing while adding it to content
  would have made Content Strategist unreadable rather than content.
- **What a tool can classify is not what it can find.** The first content hunt with the
  keyless boards alone found 575 jobs and zero content roles, because those boards are
  engineering. With the aggregators on: 225 content roles and 65 in the queue.
- **Saving a field is not the same as applying it.** Typing "fintech" into Rather not
  stored the answer and left every score untouched, because only the chips called
  `rescore_needed`. Anything that feeds a stored decision has to trigger the recompute.

## 6. Open items

Scope as Abhinav reset it on 2026-08-17, after the Gmail and YC work. **Two things are
left: Alfred, and a new demo video.** Everything below numbered 3 and up is done.

### The remaining work
1. **The hunt takes four to five minutes and the screen says one or two.** Measured on a
   real first run, 2026-08-17. Not a correctness bug: the hunt finishes and reports honestly.
   These are the gaps, worst first, with what each one costs.

   **1a. No timeout is passed to jobspy.** `jobspy_src.fetch` calls `scrape_jobs()` with
   `site_name`, `search_term`, `location`, `results_wanted`, `hours_old`, `country_indeed`,
   `is_remote`, `verbose`, and no timeout. It is the slowest call in the hunt and the only
   network call whose deadline we do not set. Everything of our own uses
   `base.TIMEOUT = httpx.Timeout(20.0, connect=10.0)`.

   **1b. The jobspy queries run one at a time.** `_fetch_jobspy` is a plain
   `for term, location in plan:` over up to `MAX_QUERIES = 10` pairs, each hitting four
   boards. The real log shows failures 22 to 28 seconds apart, so ten queries is four to five
   minutes. This single loop is why a hunt feels long; every other source is already parallel.

   **1c. Nothing learns from a board that just refused.** Naukri answers
   `406 recaptcha required` on query 1 and we ask it nine more times. Glassdoor answers 403
   and we ask it nine more times. About nine wasted round trips per dead board per hunt, and
   the reason the terminal repeats the same two lines. `jobspy_src` already tracks
   `ASKED_SITES` and `ANSWERED_SITES` for the honest amber status, so the information needed
   to drop a site mid-run is already being collected.

   **1d. No overall deadline on a hunt.** Nothing says "stop after N minutes and keep what
   you have". Two sequential loops sit behind that with bad worst cases:
   `_fill_missing_descriptions` is a `for` loop of up to `DETAIL_LIMIT = 120` requests at 20s
   each, and the link check is up to `LINK_CHECK_LIMIT = 25` HEAD requests at 8s each.

   **1e. jobspy's own logger writes to the terminal.** We pass `verbose=0` and its logger
   still emits ERROR lines for Naukri's captcha and Glassdoor's 403. Those are expected, and
   the app already reports them in amber, so a user watching the terminal sees alarming red
   text for a condition that is handled. Nothing suppresses that logger.

   **1f. No retries anywhere.** A single blip loses that board for the whole run.

   **1g. The scanning screen has no elapsed time, no per-board progress and no cancel.** It
   shows queued, then scanning, then the outcome. For four minutes.

2. **The coffee video, on the scanning step.** Abhinav has recorded it. Where it goes:
   - The file: `web/promo/`, alongside `inbetween-promo.mp4`. Served from
     `/static/promo/<name>.mp4`; `app.main` mounts `web/` at `/static`.
   - The place: `obHunt` in `web/js/screens/onboarding.js`. The paragraph to replace is
     `<p class="ob-note" id="scan-note">This takes a minute or two. It is reading real boards,
     right now, from your machine.</p>`, which is the sentence that is currently wrong.
   - The pattern to copy: `startReel` in the same file already embeds a video honestly. It
     only takes over on `canplaythrough` and removes itself on `error`, so a missing or
     unplayable file is not an error state, just the text remaining. Do the same here, and
     honour `rm` (reduced motion) as that function does.
   - The copy has to give the real number. "One or two minutes" is measurably false. Say four
     to five, and say what it is doing. Run the words through the house style rules in
     `CLAUDE.md` first.
   - The four checks still have to pass. `logo_integrity.py` covers logos, not video, and
     `build_guards.py` will fail on an em dash in the new copy.

3. **Alfred.** Specified in full in `ALFRED_spec.md`, not started. Held in future scope
   deliberately: keep the spec current, do not start it. Eight phases, A1 to A8, and each
   ships alone. A1 is `build_status()` and the status projection, deterministic and no model.
   Stopping after A4 still leaves something worth using.
4. **Region packs.** Future scope, 2026-08-17. The product is India only and now says so in
   the README, above the fold, with other regions named as coming. The work when it happens:
   one data file next to `companies.json` holding city aliases, country tokens, the currency
   symbol with its units and pay floor and ceiling, the aggregator site list, and which seed
   company file to load. Then `Settings.region`, one question in first run, and five modules
   reading the active pack instead of module constants: `ingestion/enrich.py` (pay is lakh and
   crore), `connectors/jobspy_src.py` (the India board set), `services/preferences.py` (chips
   render `₹25L+`), `ingestion/relevance.py:140` (rejects a job as "not remote from India"),
   `ingestion/cities.py` (20 Indian city aliases, `INDIA_TOKENS`). Ship two packs, not one: a
   seam with a single implementation is a guess. `connectors/yc.py` `INDIA_WORDS` moves too.
5. **More professions.** Only seven are askable: product, software, ai-ml, data, devops,
   design, content. Sales, finance, people, legal, support, operations and program are
   classified so a rejection can name them, but nobody in those jobs can hunt. The gap is the
   same one content had: no role chip means the role filter switches OFF, so they get every
   job rather than none. Add to `TARGET_FAMILIES`, to the aliases in
   `role_family.families_in_sentence`, to `hunt.FAMILY_WORDS`, and to the picker list in
   `onboarding.js`, which a test asserts stays in step.
6. **A new demo video.** The welcome one is off brand, see below. Deferred again, not now.

### Done on 2026-08-17, after round 3
3. **Gmail alerts, connectable.** Done on 2026-08-17, and it was not a test run. The
   feature had never been reachable: connecting an inbox meant setting two environment
   variables before starting the server, so nobody had got past the credential and four
   parser bugs sat behind it in code that had never run. Now a card in Settings and on the
   Connections step takes an address and a Google app password, signs in for real before
   saving, rolls back to whatever worked if the new one fails, and counts the alerts it can
   read instead of turning a light green. Spaces in the pasted password are stripped. The
   parser reads `href` attributes, so an HTML only alert stops arriving with no links,
   accepts Indeed's `/rc/clk` and `/pagead/clk` and Glassdoor's `jobListing.htm`, and
   rejects listing pages so "see all jobs" is no longer a job. 39 new tests, none touching
   the network.
4. **The YC toggle, now a real feed.** Done on 2026-08-17. It used to query 26 boards, all
   26 already queried by `ats`, returning 958 jobs and zero new boards, with the YC logo on
   a toggle that read no YC anything. It now reads YC's public list of companies that say
   they are hiring (`yc-oss.github.io/api/companies/hiring.json`, one request, cached a day
   in `~/.inbetween/yc_hiring.json`), then finds each company's own public board with the
   same `discover` the "add a company by name" box uses. Measured on the real feed: 1487
   companies hiring, 532 worth probing, 35 boards found so far, **1674 real jobs**, and zero
   overlap with `ats`. The toggle now says "Y Combinator, hiring now".

   Three things worth knowing before touching it:
   - `Company.via` is the boundary. NULL is the seed list or a company the user typed in,
     both fetched by `ats`. `"yc"` is fetched by `startup_feeds`. Without it both sources
     query every board and the second correctly reports finding nothing new. Migration
     `c3d2e5f88b21`.
   - **Mid-size Indian startups mostly do not run a readable ATS.** Ten Indian YC companies
     in a row had no discoverable board. India is still probed first, because a US onsite job
     is fetched and then rejected at the door anyway, but the honest expectation is that most
     jobs this source finds are US or remote-US. 333 of 1674 were India or remote.
   - Ten new companies are probed per hunt, in parallel, about 10 to 20 seconds. Sequential
     took two minutes because a miss costs the full eighteen requests. Misses are remembered
     in `~/.inbetween/yc_probed.json`, a file so they never ride inside an export.

### Waiting on Abhinav
- **The domains read from his CV.** `fintech` and `healthtech` are honest reads, from real
  lines about payments work and pharma clients, but they are one-off projects rather than
  domains he works in. The "Worked in" field on Profile is the control. His edit, not ours.

### Usable by a stranger, done 2026-08-17
- **The install line pointed at someone else's package.** `README.md` opened with
  `uvx inbetween`. `inbetween` on PyPI is an unrelated package by Erdem Aybek, so everyone
  following the README ran a stranger's code. The README now leads with the clone and says
  plainly that this is not on PyPI. `[project.name]` is `inbetween-os`, which was free when
  checked. **A name is not reserved until it is published**, so if the one line install
  matters, publish to claim it. That needs Abhinav's PyPI account and is his call.
- **Version and author were wrong.** `pyproject.toml` said `1.1.0` at tag `v1.2.0`, and the
  author was "Abhinav" while `LICENSE` says Abhinav Dudhagawali. Both corrected, version now
  `1.3.0`.
- **CI exists.** `.github/workflows/ci.yml` runs the same four checks on every push and pull
  request, on Ubuntu and Windows, on Python 3.11 and 3.13. Only GitHub's own `checkout` and
  `setup-python` actions, then plain pip: a workflow runs on pull requests from strangers, so
  the list of other people's code in it should be as short as possible. Installs `.[dev]`
  only, which keeps torch out and the run near two minutes.
  Proved on a clean venv before shipping: `pip install -e ".[dev]"` then all four commands,
  408 passed and 3 skipped, the three being the embedding tests, correctly named as skipped.
- **No third party tooling is required of anyone.** `run.sh`, `run.cmd` and `run.ps1` all use
  `uv` when it is there and fall back to `python -m venv` plus pip when it is not. Python
  3.11+ and a browser is the whole prerequisite list.

### Open source, done 2026-08-17
`LICENSE` (MIT, copyright Abhinav Dudhagawali), `NOTICE`, `CONTRIBUTING.md`,
`CODE_OF_CONDUCT.md`, `SECURITY.md`, and `.github/` issue and pull request templates.

The attribution question is closed in the honest direction: the two career-ops notices in
`app/services/verify.py` and `app/services/applications.py` **stay**. MIT grants the use and
asks the notice travels with it, and shipping MIT while stripping someone else's required
notice would be the one licence problem worth avoiding. `NOTICE` names them in one place and
`BORROWED.md` keeps the detail.

### Known, not fixed
- **The welcome video is off brand.** It still shows the old product name, an em dash,
  and "every board, every morning", which contradicts on-demand hunting. It is rendered
  pixels, so no code change reaches it. Re-rendering needs the 463MB Remotion toolchain
  in `promo/node_modules`, which is deliberately not in the repo:
  `cd promo && npm install && npx remotion render src/index.ts <CompId> out/inbetween-promo.mp4`,
  then copy the mp4 to `web/promo/inbetween-promo.mp4`.
- **Indeed locations print raw**, for example `MH, IN`. Correct, just not how a person
  writes it.

### Not tested against a real inbox
- **Gmail job alerts.** Buildable and covered by tests, but no real Gmail account has been
  signed into yet. The credential path, the sign in, the rollback and the parsing are all
  tested with fixtures. What is unproven is one real alert email from each of the five
  senders, because the account available on this machine has none. Connect an inbox that
  receives alerts, press Test it now, and the number it prints is the answer.
- **Two secrets now live in `secrets.json`**, the Anthropic key and the Gmail app password.
  `secrets.py` says so in its docstring, and a test asserts an export carries neither.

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
> `C:\Users\ue\Desktop\JOB seeker OS`. Read `BUILD_LOG.md` first, then `CLAUDE.md`. Do not
> re-plan or re-QA anything already recorded there.
>
> State: v1.5.0 on `main`, pushed to `github.com/loveforthegame/inbetweenOS`, public, MIT.
> 538 tests pass, all four checks are green, and CI runs them on Ubuntu and Windows across
> Python 3.11 and 3.13. Three QA rounds and every defect they found are recorded and fixed.
> Section 5 lists the traps this codebase has already hit; do not rediscover them.
>
> Rules that matter: every string a user reads is plain and short, no em dashes, and length
> limits are enforced in code rather than asked for in a prompt. Deterministic code decides
> ranking, filtering, seniority, role family, pay and dedup; the model only writes prose.
> Anything that cannot be computed is marked unavailable, never guessed and never scored as
> full marks. A green light means something was actually checked. After any change,
> `uv run pytest` plus the three scripts in `checks/` all have to pass, and non-trivial logic
> leaves one runnable check behind, proven by breaking it once.
>
> **What I want next, in this order.** Section 6 has the detail for every one of these.
>
> **1. The hunt takes four to five minutes and the screen claims one or two.** Nothing is
> broken, it is slow and it is noisy. Seven gaps, in `BUILD_LOG.md` section 6 item 1: no
> timeout passed to jobspy at all; the ten jobspy queries run one at a time and that loop is
> the whole four minutes; a board that just answered "captcha required" gets asked nine more
> times in the same hunt; no overall deadline, with a 120-request loop and a 25-request loop
> behind it; jobspy's own logger prints red ERROR lines for conditions we already handle in
> amber; no retries anywhere; and the scanning screen has no elapsed time, no per-board
> progress and no cancel. Plan it, show me the plan, wait for approval.
>
> **2. The coffee video on the scanning step.** I have recorded it. Section 6 item 2 says
> which file to drop it beside, which paragraph in `obHunt` to replace, and which existing
> function to copy so a missing video degrades to text instead of breaking. The copy must say
> the real number of minutes, because "one or two" is measurably false.
>
> Held in future scope, do not start unless I say so: **Alfred** (fully specified in
> `ALFRED_spec.md`), **region packs** (the product is India only), **more professions** (seven
> are askable, seven more are classified but cannot be hunted for), and **a new welcome
> video**. Thumbs up and down on AI written content is cut, not deferred, so do not raise it.
>
> To run it: `.\run.ps1`, then open the address it prints. Data lives in `~/.inbetween`;
> delete that folder for a true first run. My CV is in `CV/` and is gitignored, keep it that
> way. Expect red Naukri and Glassdoor errors in the terminal: those are jobspy's logger, the
> boards genuinely refuse a home machine, and the app already reports it in amber.
