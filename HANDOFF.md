# Job Seeker OS — Handoff (state as of 2026-08-16)

> **SUPERSEDED FOR THE BUILD, 2026-08-17.** Backend planning is done. A new chat should read these four root files first and treat them as the spec: `BUILD_PLAN_v1.md`, `OPEN_DECISIONS.md`, `BORROWED.md`, `ALFRED_spec.md`.
>
> Where this file and those disagree, those win. Specifically: the source of truth is now `demo_scrapbook.html`, nav is four items with the knowledge base inside Profile, the LLM is Claude with no API key required (Claude Code CLI or SDK), and **nothing may be copied from `reference/unemployed`, which has no licence**. This document remains the record of how the design got here.

**Read this first in a new chat.** It captures everything decided and built so far, and points at the next job: planning the backend.

Owner: Abhinav. Persona v1: himself — experienced technical, 2–5 yrs, India, dev + PM roles.
Built for his own daily use first, commercial later without structural change.

---

## 1. Where we are

| Done | Not done |
|---|---|
| Two reference repos cloned into `reference/` | Section-by-section walkthrough of PLAN_v1.0 (only Section 1 was opened) |
| Full visual language decided after 3 rounds (dark liquid glass) | PLAN_v1.1 never formally issued — edits sit in `PLAN_v1.1_edits_in_progress.md` |
| Clickable demo of the whole product built + QA'd in Chrome (`demo_v0.html`) | Any product code — zero backend, zero frontend app code written |
| 15s cinematic promo rendered from real demo captures (`promo/`) | Backend plan (this is the next task) |
| Real company/board logos sourced and embedded | Naukri coverage never actually tested live |

**No product code exists yet.** That was deliberate: the demo is the visual + flow spec that the build follows.

---

## 2. Files, and the order to read them

| File | What it is |
|---|---|
| `HANDOFF.md` | this file |
| `PLAN_v1.0.md` | the direction doc — product shape, kill list, hard rules, build order B1–B4 |
| `PLAN_v1.1_edits_in_progress.md` | every edit made since v1.0 (all UI/UX + kanban + demo-first phase B0). **Fold into a real PLAN_v1.1 when the walkthrough finishes.** |
| `REFERENCE_APPS.md` | plain-English writeups of unemployed / career-ops / proofwork, what to take, what to never port |
| `demo_v0.html` | 84KB single file, no build step. The visual + flow spec for everything. Open by double-click, or serve it (`python -m http.server 8765`) |
| `promo/` | Remotion project that renders the 15s product film. `promo/PRODUCTION-SPEC.md` = decision record + storyboard. `promo/scripts/capture.mjs` = re-runnable screenshot capture |
| `learning_while_building_job_seeker_os.md` | running plain-language learnings (auto-maintained) |
| `PM_translations_job_seeker_os.md` | plain-language glossary of the tech (auto-maintained) |
| `reference/unemployed/` | the base app we fork (73MB, cloned) |
| `reference/career-ops/` | idea mine only, MIT, credit `santifer/career-ops` |

---

## 3. Hard rules — never violate, carry into every build

1. Nothing is ever sent automatically. The tool prepares; the human clicks send.
2. No authenticated write surface, ever. Read public APIs, your own Gmail alerts, your own LinkedIn CSV export. Never act inside a logged-in account.
3. Never drop a job on a quality signal. Flag it with a readable reason under "filtered, with reasons".
4. Every number in generated material traces to the user's verified knowledge base, or it doesn't appear.
5. Relevance filters run at ingestion, not query time.
6. Job-post source link is never empty on any surfaced row.
7. Way-in resolution fails silently: verified email → pattern guess (labeled) → LinkedIn link → "—". Never a "nobody found" state.
8. Never use a cheap model for anything carrying the user's name.

---

## 4. Visual language (locked, 2026-08-16)

Three rounds got here. Neumorphism was rejected (boxy, cluttered). Light quiet-minimal was rejected ("defaulted to material"). Final:

- **Liquid glassmorphism on dark.** Base `#0A0D18`, ambient radial glows (indigo `rgba(94,114,228,.16)`, cyan `rgba(103,232,249,.07)`, purple `rgba(168,120,255,.10)`). Frosted surfaces `rgba(255,255,255,.045)` + `backdrop-filter: blur(22px)`, 1px edges `rgba(255,255,255,.07)`.
- **Type/colour:** Inter. Text `#E9ECF5` / muted `#98A1B6` / faint `#5F6880`. Accent `#8B9BFF`, cyan highlight `#67E8F9`, good `#4ADE9C`, warn `#F5C36B`, bad `#F08080`.
- **Density rule — the one that kept getting missed: designed for a huge screen, zoomed out.** 12.5px base type, 13px icons, compact rows not boxes. Today is a real dashboard (wide queue + right rail), not one narrow column.
- **Real assets:** actual favicons for Razorpay, CRED, Meesho, Postman, Naukri, Indeed, Glassdoor, Greenhouse, Lever, Ashby, SmartRecruiters, Gmail, LinkedIn, YC — embedded as base64 data URIs so the file works offline. Fake/filtered companies keep monograms.
- **Avatar:** hand-drawn layered SVG we authored (skin / hair / glasses / shirt / mood), user-customisable, blinks in the brief. Profile feature only — **no community feature** (that was the source of the original inspiration art, it is not being built).
- **Delight:** score ≥85 lands with a spark burst + ring glow pulse; chips shimmer once on compile. All gated behind `prefers-reduced-motion`.
- **Hero:** welcome screen video sits in an app-window frame (traffic lights, monospace title bar, perspective tilt, light spill, edge-melt). Real mp4 fades in when present; coded 3-beat reel plays as fallback. Never a naked video box.

---

## 5. What the demo depicts — this IS the functional spec

Screens in `demo_v0.html`: **Today, Job kit, Tracker (kanban), Knowledge base, Profile, Settings**, plus a 5-step day-1 onboarding.

**Day-1 onboarding, in this exact order** (matches unemployed's real first-run flow):
1. Profile — name, email (resume header), college (alumni way-in), avatar
2. Knowledge base — drop resume → parsed into fact-chunks → **user reviews/removes each before anything is saved**
3. Goal — plain-English sentence → compiles into visible editable chips → nothing runs unseen
4. First hunt — one action: fetch → filter at the door → score what survives
5. Land on Today

**Returning user:** morning brief (new count, worth-your-time count, filtered count, bump due) → ranked queue → tracker.

**Today** = command bar (NL → chips) + ranked job rows (logo, title, meta with source link, "here because" reason line, 5-factor breakdown, score ring) + right rail (morning digest, due-today bump, filtered-out-with-reasons, source status).

**Job kit** = grounded resume bullets each tracing to a KB chunk, with **rejected bullets shown struck through with their reason**; "Why 87" factor table; 5 ways-in with the labeled fallback ladder ending in "—"; drafted opener (copy only, never send); coaching card on startup-type roles only.

**Tracker** = kanban board, 4 columns: Applied → In talks → Interview → Offer. Drag-and-drop. Bump-due card amber-edged, offer card green-edged. Reply-rate stats per channel above it. Paste-a-reply box classifies and *suggests* a move; nothing moves without a click.

**Knowledge base** = semantic search with similarity scores, chunk list with type badges, drop zone for documents.

---

## 6. Scoring formula (keep it, it's the trust feature)

```
score = 0.30·required-skill coverage
      + 0.25·semantic similarity
      + 0.15·preferred-skill coverage
      + 0.15·keyword overlap
      + 0.15·preference fit
```
Transparent weighted formula, never "ask the model if it's a good match".

---

## 7. THE BUILD DECISION — our own build, scoped copying (Abhinav, 2026-08-16)

**Not a fork.** We do not clone unemployed and retune it. We write our own app, and the demo defines its surface.

**The copying rule: the demo is the boundary.** Code may be copied from `unemployed` **only where that feature actually appears in `demo_v0.html`**. If it's on a demo screen, their implementation is fair game as a starting point. If it isn't in the demo, we don't take the code — no dragging in their extra features, their board/social wall, their landing page, installer, Docker or Postgres paths.

Practical test before copying any file: *"which screen or step of `demo_v0.html` does this serve?"* No answer → don't copy it.

Everything else (career-ops, and anything from unemployed not depicted in the demo) stays **behaviour/ideas only**.

This supersedes PLAN_v1.0's "fork the app, retune settings" framing everywhere it appears (§5 build order, §7 blocker 2, REFERENCE_APPS "Keep (per plan)").

What we carry from each, and in what form:

| Source | We carry | Form |
|---|---|---|
| `unemployed` — **features the demo shows** | grounded-resume generation + traceability rejection, the 5-factor score, KB parse/chunk/embed/semantic search, ingestion-time filtering with reasons, ATS-safe PDF + read-back verification, 5-way referral kit + grounded opener, ATS connectors | **code may be copied and adapted** |
| `unemployed` — **anything not in the demo** | first-run ordering, deterministic-classification discipline, one-LLM-seam design | **lesson only, no code** |
| `career-ops` (MIT, credit `santifer/career-ops`) | trust validator, SimHash JD fingerprint, ghost/repost detection, liveness check, funded-company + YC feeds, Gmail-alert ingest, follow-up cadence math, reply classification, status taxonomy | **ideas / prompt logic**, never their scripts |
| `proofwork` (ours) | JobSpy adapter for Naukri/Indeed/Glassdoor, channel routing, way-in ladder, one-bump rule, grounding rule | ours already — reusable directly |

**Never port from career-ops:** `send-linkedin-outreach.mjs`, `send-outreach.mjs`, `send-email.mjs`, `email-discover.mjs`. They send from logged-in accounts. Account-ban territory; violates hard rules 1 and 2.

### Reference map

`reference/unemployed/backend/` — copy from here **only for demo-depicted features** (see rule above):
- Stack they used: FastAPI · SQLAlchemy · Alembic · SQLite (one file, WAL) · `bge-small-en-v1.5` embeddings · Next.js
- Route surface worth mirroring conceptually (`app/api/routes/`): `profile`, `kb`, `jobs`, `matches`, `applications`, `companies`, `outreach`, `resumes`, `preferences`, `pipeline`
- AI seam (`app/ai/llm.py`) — one swappable LLM file. **Ours is Claude from day one**, so this is a shape to reuse, not an Ollama swap job.
- Pipeline stages: discover boards → fetch → score
- Deliberately deterministic, and we keep this rule: ranking, dedup, expiry, seniority + role classification, years-of-experience parsing are **plain code, never model calls**
- `reference/unemployed/TEST_FLOW.md` — 50 numbered manual tests. Best single description of intended behaviour; use it as an acceptance checklist for our own build.

**Build order (restated under this decision):** B0 demo (done) → B1 our own foundation: schema, profile + KB with review-before-save, Claude behind one seam → B2 discovery + command bar (**daily-usable at the end of B2**) → B3 quality layer + application kit → B4 tracker depth. Keka/Darwinbox/Zoho = 2-day time-boxed spike, ships or dies.

---

## 8. Open questions — answer these before/while planning the backend

From PLAN_v1.0 Section 1, asked but never answered:
1. **Scan rhythm:** daily automatic, on-demand runs, or both?
2. **Dev + PM:** one ranked list, or two lanes (different resume + pitch per lane)?
3. **"Global":** remote-only, or relocation postings too?

Still open from v1.0 Section 8: how far goals go (weekly targets? auto-scheduling?), coaching card content/timing, whether tracker needs Gmail-read in v1 or paste-only is enough.

---

## 9. Blockers

1. **`unemployed` has no LICENSE — still live, and §7's copying rule keeps it live.** All-rights-reserved by default, so copied code is borrowed on friendship, not licence. Fine for Abhinav's personal use. **Blocking for anything commercial** — the moment money is involved, either get MIT from Maan in writing or replace every copied file with our own implementation. Track which files were copied as you go (a `BORROWED.md` list) so that swap is a known, finite job instead of an archaeology dig. **Ask Maan this week.**
2. ~~Repo strategy~~ — **decided: our own repo.** Not a fork. Reference repos stay in `reference/` as read-only study material, gitignored or kept out of our repo.
3. Model policy not written down: which passes run on Claude now, what moves to a free tier later.
4. Naukri coverage is the **acceptance test for discovery** and has not been live-tested in this project yet (it was live-tested in proofwork's scout: 11 found, 11 graded, 4 surfaced).
5. New, from §7: for demo-depicted features not copied (or later un-copied), we own the hard parts — ATS-safe PDF layout, embeddings/vector search, resume traceability checking. Decide per piece: existing library vs copy vs build. Lazy-senior rule applies — do not rebuild what a dependency already does well.

---

## 10. How to run what exists

```bash
# demo — either works
start "" "demo_v0.html"                    # double-click / open from disk
python -m http.server 8765                 # then http://localhost:8765/demo_v0.html

# promo video
promo/out/jobseeker-os-promo.mp4           # 15s, 1080p30, 1.86MB
cd promo && npx remotion render src/index.ts <CompId> out/jobseeker-os-promo.mp4   # re-render
```

The demo needs internet only for the Google Fonts line and the Pexels ambient texture; logos and the promo are local.

---

## 11. Next task

**Plan the backend.** Suggested shape for that session: decide repo strategy (fork vs consume), confirm the Claude swap boundary in `app/ai/llm.py`, decide what B1 strips, map the demo's screens to existing vs new routes, and settle the three open questions in §8 — then write it as a build spec, not code.
