# BUILD PLAN v1 — Job Seeker OS

**Status:** written 2026-08-17. This is the plan for building the real product. Nothing here is built yet.

**What exists today:** `demo_scrapbook.html`, a single-file demo of the entire UI, UX, and feature set, DOM-verified. It is the visual and behavioural spec. It is not the product.

**What this plan covers:** v1, the full working product. Alfred is v1.1 and is specified separately in `ALFRED_spec.md`.

**Read alongside:** `BORROWED.md` (what we copy and from where), `OPEN_DECISIONS.md` (what is still unresolved), `PLAN_v1.0.md` and `PLAN_v1.1_edits_in_progress.md` (product decisions), `.design-memory/content-inventory.md` (the data-field contract).

---

## 1. The product in one paragraph

A local-first job hunt operating system. It fetches jobs from public boards every time you ask, filters them at ingestion with a stated reason for every rejection, scores what survives with a transparent formula, builds a CV whose every line traces back to a fact you verified, finds you a way in, drafts the words, and tracks the whole pipeline. It never sends anything. You press every send.

## 2. Hard rules

These are product invariants, not preferences. Each one becomes an automated check in phase B1.

1. Nothing is ever sent automatically.
2. No authenticated write surface. The app never logs into a third-party account to write.
3. Never drop a job on a quality signal. Flag it with a reason the user can read.
4. Every generated number traces to the user's knowledge base, or it is thrown away.
5. Relevance filters at ingestion, not at query time.
6. A job's source link is never empty.
7. The ways-in ladder ends in a dash, never in "nobody found".
8. Never a cheap model for anything carrying the user's name.

## 3. Stack

Decided, with reasons. Change these only with a recorded decision.

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | The deterministic code we are reusing is Python. `sentence-transformers` is Python. |
| API | FastAPI + uvicorn | Proven in `unemployed` at this exact shape. Local, single process. |
| Storage | SQLite via SQLAlchemy 2 + Alembic | Zero setup, one file, backs up by copying. Correct default for local-first. |
| Embeddings | `sentence-transformers`, bge-small-en-v1.5, local | No API key, nothing leaves the machine, free per query. |
| Generation | Anthropic SDK, `claude-sonnet-5` base, `claude-opus-5` escalated | PLAN v1.1: Claude is the brain from day one, one LLM seam. |
| PDF | `fpdf2` | Pure Python, no GTK, no browser, no LaTeX toolchain. Local-first friendly. |
| Doc parsing | `pdfplumber`, `python-docx` | Same reason. |
| Job sources | Tiered. See §3a. | ATS public JSON first, JobSpy second, paid API optional |
| Frontend | Vanilla ES modules, no framework, no build step | See below. |
| Scheduler | `APScheduler` in-process | One process, no daemon, no cron dependency. |
| Entry point | `run.sh` / `run.cmd` starts uvicorn and opens the browser | Matches how `unemployed` ships. |

## 3a. Job sources, tiered

Researched 2026-08-17. The finding that shapes this: **every major ATS already publishes a keyless public JSON API for its open roles.** No scraping, no proxy, no browser, no rate limits worth managing. That becomes the backbone rather than an afterthought.

| Tier | Sources | Cost | Reliability | Default |
|---|---|---|---|---|
| **1. ATS public JSON** | Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Personio | free forever, no key | high. It is a documented API, not a scrape. | **on** |
| **2. Aggregators via JobSpy** | Naukri, Indeed, Glassdoor, LinkedIn, ZipRecruiter, Google Jobs | free | medium. Bot management, expect intermittent failure. | **on, with honest failure states** |
| **3. Paid scraping API** | user plugs in their own Scrapfly, ScraperAPI, Apify, or Firecrawl key | user's own account | high | **off. Advanced setting.** |

### Local-first is a scraping advantage, not a limitation

Naukri reliably serves **India-based residential IPs**. Cloud scrapers pay hundreds a month for residential proxies to look like exactly what our user already is: a person in India on a home connection running software on their own laptop.

This inverts the usual calculus. The thing that makes a hosted job scraper expensive and fragile is free for us. It is worth stating in the README, because it is a genuine reason this product works better local than hosted.

### Company discovery

Ship a **curated seed list** (Indian startups, funded companies, YC alumni) so the first hunt returns something, **and** let the user add any company by name and have its board discovered. Both, curated as the default. The seed list is a data file, versioned with the app, not baked into code.

### Consequences

- **Tier 1 covers the persona.** The demo's goal is "startups preferred". Startups and tech companies are overwhelmingly on Greenhouse, Lever, and Ashby. The free, stable tier is the one that matters most for this user.
- **v1 ships with zero required paid dependencies.** No scraping account, no proxy bill.
- **Tier 2 is allowed to fail.** A source that returns nothing shows as "Naukri unavailable, retried at 07:14" in the sources card, never as a silent gap. Hard rule 3 applied to sources, not just jobs.
- **Tier 3 is a seam, not an integration.** One interface, `fetch(query) -> list[Job]`. Any provider drops in behind it.

## 3b. The LLM seam: two backends, detected at runtime

An API key is not required. The seam picks whichever credential exists:

```
ai/client.py
  claude CLI on PATH and authenticated  ->  subprocess, --output-format json
                                            free for anyone with Claude Pro or Max
  ANTHROPIC_API_KEY set                 ->  Anthropic SDK
                                            faster, and unlocks effort, prompt caching,
                                            and schema-enforced structured outputs
  neither                               ->  onboarding explains both paths
```

PLAN v1.1 already commits to one LLM seam. This is a branch inside it, not a second architecture.

**What the CLI path gives up:** no `effort` control, no prompt-cache breakpoint placement, no schema-enforced structured output, slower per call, and subscription rate limits that a twelve-CV batch will find. The SDK path is better for heavy use; the CLI path is better for adoption. Ship both, default to whichever is present, prefer the SDK when both are.

### Why no frontend framework

`demo_scrapbook.html` already implements every screen in vanilla HTML, CSS, and JS, including kanban drag and drop, the count-up rings, disclosure drawers, and a WebGL canvas. It passes DOM-verified acceptance. Porting it to React or Next.js throws that away and adds a Node toolchain to a local-first app that otherwise needs only Python.

**Decision: split the demo into ES modules, serve them statically from FastAPI, keep it vanilla, no build step.** If a screen later becomes painful, adopt a framework for that screen only. Do not adopt one preemptively.

**Consequence: no Node runtime requirement.** The handful of deterministic `career-ops` scripts we want get ported to Python rather than shelled out to. See `BORROWED.md`.

## 4. Architecture

Three layers, one rule.

```
  screens (vanilla ES modules)
        |  HTTP, JSON
  ------+------------------------------------------
  api/          thin. validation and shape only.
  services/     <- ALL business logic lives here
  ------+------------------------------------------
  connectors/   deterministic fetch, no API key
  ingestion/    deterministic filter, dedupe, flags
  scoring/      deterministic formula
  ai/           the only place Claude is called
  db/           SQLAlchemy models + Alembic
```

**The one rule: every action has exactly one implementation in `services/`.** The API calls it. Later, Alfred's tools call the same function. Not a parallel path. This is what makes hard rule 2 hold by construction rather than by intention, and it is why v1.1 is an addition rather than a rewrite.

### The deterministic / AI boundary

Getting this wrong is the main way this product loses its identity. Written down so it cannot drift.

**Deterministic. Never asks a model.**

- fetching from every board and source
- relevance filtering at ingestion
- seniority classification and years-of-experience parsing
- role-family classification
- deduplication and quality flags (agency repost, ghost job, dead link, expired)
- the fit score: 30% required skills, 25% profile similarity, 15% preferred skills, 15% keywords, 15% preferences
- similarity search over chunks (local embeddings, cosine)
- ways-in URL construction and alumni search links
- the bump rule (one ever, after 4 to 5 quiet days, 200 characters)
- reply-rate statistics, computed from the user's own timestamps

**Claude. Only these.**

- parsing an uploaded CV into fact-chunks
- writing CV bullets from chunks, with a traceability check
- the ATS layout assessment and its named problem
- the coaching card
- the drafted opener
- classifying a pasted employer reply
- the pre-delivery read-back on a generated CV

If a new feature is not on the second list, it does not call a model.

## 5. Repo layout

```
jobseeker-os/
  run.sh  run.cmd  run.ps1
  pyproject.toml
  BUILD_PLAN_v1.md  BORROWED.md  OPEN_DECISIONS.md  ALFRED_spec.md
  demo_scrapbook.html          frozen reference. never edited, never served.
  app/
    main.py  config.py  schemas.py
    api/          one module per screen
    services/     the only home for business logic
    connectors/   greenhouse lever ashby smartrecruiters recruitee workday jobspy gmail
    ingestion/    discover enrich relevance seniority role_family cities dedupe flags
    scoring/      formula.py  explain.py
    ai/           client.py  parse.py  generate_cv.py  ats.py  opener.py  coach.py  classify.py
    db/           models.py  session.py  retention.py
    alembic/
  web/
    index.html
    css/          tokens.css  components.css  screens.css
    js/           app.js  router.js  api.js  screens/*.js  components/*.js
    assets/
  checks/         build guards, promoted from .design-memory/
  tests/
```

`demo_scrapbook.html` stays in the repo as the frozen reference for what every screen should look like and do. It is never served and never edited.

## 6. Data model

Start from `unemployed`'s schema shape, which already covers this domain, and change it to match our data-field contract. Tables:

`candidate_profile` · `kb_chunks` · `preferences` · `companies` · `jobs` · `job_requirements` · `job_embeddings` · `matches` · `resumes` · `resume_templates` · `applications` · `contacts` · `pipeline_runs` · `ingestion_runs`

Additions our contract needs that `unemployed`'s does not have:

- `jobs.apply_url` — the direct application link, distinct from the posting source. Absent from both the reference and the demo, and everything an applier does depends on it.
- `jobs.filtered_reason` — the readable reason a job was filtered, so hard rule 3 is storage-level rather than presentational.
- `matches.factors` — the five factor scores stored, not recomputed, so the ring and the detail page can never disagree.
- `resumes.template_source` — which uploaded CV this generation mirrored.
- `run_schedule` — on-demand plus the optional daily toggle.

Every number the UI displays is read from one of these columns. Nothing is computed twice in two places. This is the round-2 lesson, applied at schema level.

## 7. Build phases

Each phase ships something that works on its own. Do not start the next until the current one's ship test passes.

### B1 Foundations
Repo, `pyproject.toml`, FastAPI boots, SQLite + Alembic with the full schema, config, `run.sh` opens a browser, and the frontend split out of `demo_scrapbook.html` into ES modules serving static screens with real routing.

The build guards move out of `.design-memory/checks/` and become part of the repo test suite: six colours only, zero em dashes, the exact screen set, no blend mode over the ink canvas.

**Ship test:** `./run.sh` opens the app, all screens render from `/api/*` returning empty collections, nothing is hardcoded, guards pass in CI.

### B2 Profile and knowledge base
Identity fields. CV upload. Parse to chunks via Claude. Local embeddings. Semantic search over chunks. Add-a-chunk accepting pasted text, a link, a GitHub repo, or a case study. Delete. Auto-save with the saved marker.

**Ship test:** upload a real CV, get real chunks, search by meaning and get sensible results, count badge equals rendered rows.

### B3 Sources and ingestion
Connectors for Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, Workday. JobSpy for the aggregators. Company discovery. Filter at the door. Dedupe. Quality flags with reasons. `ingestion_runs` recorded.

**Ship test:** run a hunt, Today fills with real jobs, the filtered drawer shows real rejections with real reasons, no job appears twice, every row has a source link.

### B4 Scoring and the job kit read side
The deterministic formula. Factor storage. Why-N with the five-factor expand. Ways-in ladder with the dash terminator. Tags, source link, apply link.

**Ship test:** open any job, the ring and the detail page show the same number, the five factors sum correctly, the ladder terminates honestly when nothing is found.

### B5 Generation
CV generation from chunks with the traceability rule enforced in code, not just in the prompt: any bullet whose claim does not map to a chunk is rejected with its reason. Template mirrors the uploaded CV. ATS check names the specific problem and offers the single-column variant. Per-bullet prompt steering. PDF via `fpdf2`, read back and verified. Pre-delivery check on Opus. Opener drafting. Coaching card, gated to startup roles.

**Ship test:** generate a real PDF, open it, every bullet traces to a chunk you can point at, an invented number never survives, the rejected bullets state why.

### B6 Tracker and follow-through
Applications, four columns, drag to move, one bump ever with the 4 to 5 day rule and the 200 character cap, paste a reply and get a classification that proposes a move without making it, reply-rate stats from real timestamps.

**Ship test:** log an application, paste a real employer email, get a correct classification, confirm the card moves only on your click.

### B7 Rhythm, connections, settings
Hunt now. Daily toggle, off by default. Gmail read-only alert reading. Source toggles. The brain section. Everything set in onboarding is editable here and nothing exists in one place and not the other.

**Ship test:** switch daily on, confirm it fires, switch it off, confirm it does not.

### B8 Onboarding
The five steps wired to the real backend: Profile, Knowledge base, Connections, Goal plus rhythm, First hunt. Last because it is an assembly of everything above.

**Ship test:** a fresh install with an empty database walks a new user from nothing to a populated Today with no dead ends and no invented history.

### B9 Hardening
Retention and delete. Export. Real loading, empty, and error states on every screen. Rate-limit and offline behaviour. Backup by file copy. First-run docs.

**Ship test:** kill the network mid-hunt and get an honest message rather than a spinner; delete everything and the app returns to first-run cleanly.

### v1.1 Alfred
See `ALFRED_spec.md`. Everything it needs already exists by B9: one implementation per action in `services/`, a full audit trail, and a schema that can be projected into a status briefing.

## 7a. Scope coverage — every demo feature has an owner

The rule: **if it is in `demo_scrapbook.html`, it ships in v1.** This table exists so nothing falls between phases. Walked screen by screen against the demo and `.design-memory/content-inventory.md`.

| Screen | Feature | Phase |
|---|---|---|
| **Welcome** | hero copy, CTA | B1 |
| | trust list, with the reworded line: *"Your job search lives on your laptop. Only the words we write for you go to Claude."* | B1 |
| | coded 3-beat reel (compile, hunt, match) | B1 |
| | promo mp4 takeover when it can play | B8, see `OPEN_DECISIONS.md` A6 |
| | Day 1 / Returning demo switcher | cut. It is demo chrome, not product. |
| **Onboarding 1 Profile** | name, email, college, experience band, role families | B2, assembled B8 |
| | avatar customiser, 5 parts, blink | B2 |
| **Onboarding 2 KB** | CV upload, parse to chunks, review and remove before save | B2 |
| | CV captured as the generation template | B5 |
| | add a chunk: text, link, GitHub repo, case study | B2 |
| **Onboarding 3 Connections** | Claude as the brain, marked required | B7 |
| | four source toggles | B7 |
| | Gmail as an explicit read-only connect | B7, see `OPEN_DECISIONS.md` A2 |
| | hard rule 2 stated at the point reach is granted | B7 |
| **Onboarding 4 Goal** | plain sentence compiles to editable chips | B3 |
| | run rhythm: hunt now, daily toggle off by default | B7 |
| **Onboarding 5 First hunt** | four source rows, queued to scanning to found | B3, assembled B8 |
| **Today** | command bar, sentence to chips, nothing runs unseen | B3 |
| | **one** ranked queue mixing dev and product, not two lanes | B4 |
| | `where` chip: remote means remote. "open to relocation" is a separate chip that adds onsite-abroad roles. | B3 |
| | ranked queue, real scores | B4 |
| | "here because" reason line per job | B4 |
| | score ring with count-up, spark at 85+ | B4 |
| | `Show filtered (N)` drawer with reasons and unhide | B3 |
| | morning digest with real counts | B3 |
| | due-today bump line | B6 |
| | sources card, last hunt time | B3 |
| **Job kit** | header band, tags, source link | B4 |
| | **apply link** | B3 schema, B4 surfaced |
| | Why N summary plus five-factor expand | B4 |
| | ways-in ladder, 5 rungs, ends in a dash | B4 |
| | verified vs pattern-guess email labelling | B4 |
| | CV panel, traceability rule stated on the page | B5 |
| | accepted bullets with KB trace, rejected with reason | B5 |
| | per-bullet prompt steering | B5 |
| | "add proof in your chunks" escape path on rejects | B5 |
| | template mirrors uploaded CV | B5 |
| | ATS check, named problem, single-column variant | B5 |
| | Generate PDF, read back and verified | B5 |
| | Claude pre-delivery check | B5 |
| | drafted opener, copy only | B5 |
| | coaching card, gated to startup roles | B5 |
| | completion nudges: CV done, opener copied | B6 |
| **Tracker** | four columns, drag to move, live counts | B6 |
| | bump-due and offer card treatments | B6 |
| | one bump ever, 4 to 5 quiet days, 200 chars | B6 |
| | reply-rate stats from real timestamps | B6 |
| | paste a reply, classify, propose a move | B6 |
| | nudge: reply pasted, suggest card move | B6 |
| **Profile** | identity band, auto-save with marker | B2 |
| | uploaded CV row, replace | B2 |
| | chunk library, live count, one list | B2 |
| | search by meaning, similarity scores | B2 |
| | add a chunk, first-class action | B2 |
| | drop zone | B2 |
| **Settings** | four source toggles | B7 |
| | when it runs: hunt now, daily toggle | B7 |
| | the brain: Claude, quality flags always on | B7 |
| **Cross-cutting** | six-colour system, hard shadows, tilt, monospace | B1 |
| | taped section headers, draft vs confirmed grammar | B1 |
| | Inkbleed on the two approved spots, dark bands | B1 |
| | zero em dashes, build guards | B1 |
| | loading, empty, error states per screen | B9 |
| | retention, delete, export | B9 |

**One cut, stated so it is not an oversight:** the DEMO / Day 1 / Returning switcher is scaffolding for showing the demo, not a product feature. Everything else in the demo ships.

## 7b. How it starts for someone else

Open source, local-first, one command.

```
uvx jobseeker-os
```

`uv` handles the Python version, the virtualenv, and the dependencies. The app starts uvicorn on a local port and opens the browser. No Docker, no Node, no database server, no account.

Fallbacks for people who do not have `uv`: `pipx install jobseeker-os`, or download the release zip and run `run.sh` / `run.cmd` / `run.ps1`, which is how `unemployed` already ships.

| Platform | Status |
|---|---|
| macOS (Apple Silicon and Intel) | supported |
| Windows 10 / 11 | supported |
| Linux | supported |
| Requirements | Python 3.11+ (installed by `uv` if missing), a browser, ~500MB disk for the embedding model |
| Not required | Docker, Node, Postgres, an account, an API key |

**Everything lives in one directory.** Back it up by copying the folder. Delete it and the product is gone, including every trace of your job search.

**First run needs internet once** to download the ~130MB embedding model. After that, fetching, filtering, scoring, and search all work with no network beyond the job boards themselves.

## 7c. The end user's flow

### Setup, about six minutes, once

| Step | What happens |
|---|---|
| **Install** | one command, browser opens |
| **Welcome** | the promise and the trust list. One button. |
| **1 Profile** | name, email, college, experience band, role families, avatar |
| **2 Knowledge base** | drop your CV, watch it become fact-chunks, remove any you do not want, add a GitHub repo or a link |
| **3 Connections** | pick your brain: Claude Code if you have it, otherwise paste a key. Toggle sources. Gmail optional. |
| **4 Goal** | type what you want in a sentence, watch it compile into chips you can edit. Choose the rhythm. |
| **5 First hunt** | four sources scan live, you land on a populated Today |

### The daily loop, about ten minutes

```
open the app
   |
Today: "4 worth your time. 1 bump due. 5 filtered, reasons on file."
   |
click a job
   |
Job kit: why 87, five factors, ways in, a CV whose every line traces to
         something you verified, an opener drafted from the same facts
   |
Generate PDF  ->  ATS check names a problem  ->  you pick your layout
   |
Apply link opens the real form. You fill it. You press submit.
   |
Tracker: the card appears. Four days later the bump comes due, drafted,
         184 characters, your one and only follow-up.
   |
Paste the reply when it comes. It classifies. It proposes a move.
You click. Nothing moves on its own.
```

### With Alfred, v1.1

The same loop, spoken. Press Alfred and it opens with the situation, not a blank box: *"Four worth your time. The CRED bump is due today. And you generated two CVs three days ago that you never sent."* Then: "prep kits for all four," "only show me over 82 and remote," "why did I see nothing from Razorpay this week."

### What is possible, and what is deliberately not

| Possible | Never |
|---|---|
| fetch from seven ATS platforms plus the aggregators | send an email for you |
| explain every score and every rejection | log into your accounts |
| build a CV where every line traces to a verified fact | submit an application on your behalf |
| find a way in, and say honestly when there is none | invent a number to make a bullet sound better |
| draft the words for you to send | hide a job without telling you why |
| open the application form pre-filled (v1.1, L2) | press submit |

## 7d. The one real technical risk

Named now rather than discovered in B5.

**"The CV template mirrors your uploaded CV" is the hardest thing in this plan.** Reproducing an arbitrary user's PDF layout is a genuinely hard problem: fonts you do not have, two-column grids, tables, spacing that came from Word's rendering engine. `fpdf2` will not reproduce it pixel for pixel, and neither would anything short of a rendering pipeline far heavier than this app should carry.

**Scope it honestly instead:** mirror what actually matters and can be extracted reliably.

- section order and section names as they wrote them
- one column or two
- serif or sans, and the heading-to-body size relationship
- date format and alignment convention
- bullet style

That is "it looks like yours" rather than "it is byte-identical to yours," and it is achievable. The ATS check then has something real to evaluate, because it is assessing a layout we actually control.

If pixel fidelity turns out to be required, the fallback is to keep their original file as the template and only swap the bullet text inside it, which works for `.docx` and does not for `.pdf`. Decide at B5 with a real user CV in hand, not now.

## 8. How we verify

Carried from round 2, where it caught three defects that screenshots did not.

- **Prove, do not look.** Assert computed values in the DOM. A screenshot proves plausibility, not correctness.
- **Every bug that happens twice becomes an automated check.**
- **Prove each guard by failing it once** before trusting it.
- **Contract tests**: any number rendered in two places is asserted equal in a test.
- **Layout survives the longest plausible sample**, not the average one.

## 9. Explicitly not in v1

- Mobile or responsive. Desktop only, one breakpoint.
- Multi-tenant hosting. Local-first, one user per install, but every storage call takes a `user_id` from day one so the seam exists.
- Any auto-submit of an application. See `ALFRED_spec.md` for the L2 ceiling.
- Feedback controls on AI-assisted content. Flagged, deferred.
- A community or social surface. Confirmed dead in PLAN v1.1.
