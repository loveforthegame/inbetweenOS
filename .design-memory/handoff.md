# Handoff — current truth

## THE DESIGN WORK IS DONE. THE BUILD IS NEXT.

**As of 2026-08-17 the project moved from designing the demo to building the product.** If you are a fresh chat picking this up, read these four files at the repo root first, in order, and treat them as the spec:

1. `BUILD_PLAN_v1.md` — the full v1 product build plan: stack, architecture, data model, phases B1 to B9, and a coverage matrix mapping every demo feature to a phase
2. `OPEN_DECISIONS.md` — what is still unanswered, including seven external dependencies that block specific phases
3. `BORROWED.md` — what gets copied from `reference/career-ops` (MIT) and `reference/unemployed` (**no licence, do not copy verbatim**)
4. `ALFRED_spec.md` — the v1.1 agent, built after v1 is complete

`demo_scrapbook.html` is now the **visual and behavioural spec** for that build, not the deliverable. It stays frozen in the repo and is never served. Everything below this line is the record of how it got made.

---

**Status:** Round 2 COMPLETE (2026-08-16). 2A structure, 2B declutter, 2C CV pipeline, 2D nudges, 2F onboarding coverage all built into `demo_scrapbook.html` and verified by DOM assertion (2E). Both checks pass: `python .design-memory/build/build.py` and `python .design-memory/checks/logo_integrity.py`. Round 1 delivered the file; round 2 restructured it.

**Round 2 decisions closed by Abhinav:** scan rhythm is on-demand by default with an opt-in daily toggle (this closes one of PLAN v1.0 §8's three open questions); Profile auto-saves with a visible marker and no Save button; AI-content feedback controls are still not built; the ATS check demos the conflict state. Full detail at the top of plan.md.

**`demo_scrapbook.html` IS THE PROJECT SOURCE OF TRUTH** (Abhinav, 2026-08-16). It supersedes `demo_v0.html` everywhere the older file was cited as the spec, including HANDOFF §2/§5/§7. `demo_v0.html` is frozen, read-only, kept only as the historical dark-glass record. The `unemployed` copying-rule test is now "which screen or step of `demo_scrapbook.html` does this serve?"

**Nav is four items, not five:** Today, Tracker, Profile, Settings. Knowledge base merged into Profile.

## Flow
Welcome/hero (video) -> Onboarding: 1 Profile, 2 Knowledge base, 3 Goal, 4 First hunt, 5 lands on Today -> Today (returning-user also enters here) -> Job kit detail -> Tracker (kanban) -> Knowledge base (main) -> Profile -> Settings.

## Hard rules carried from the product itself (also data-field-contract items)
1. Nothing is ever sent automatically.
2. No authenticated write surface.
3. Never drop a job on a quality signal — flag with a reason.
4. Every generated number traces to the user's KB.
5. Relevance filters at ingestion, not query time.
6. Job-post source link never empty.
7. Ways-in ladder ends in "-", never "nobody found".
8. Never a cheap model for anything with the user's name on it.

## Frozen screens
None. Every screen is "redesign".

## Product vocabulary
Today, Job kit, Tracker, Knowledge base (KB), fit score, "here because", ways-in, bump (follow-up), chips, goal compile.

## Known issues (pre-existing in reference, not introduced by this round)
- Today queue score-ring shows a different (smaller) number than the job-kit detail page's fit score for the same job — looks like a display bug in `demo_v0.html` itself. Not touching `demo_v0.html`; will carry the CORRECT (detail-page) score into the ring on the new build since the ring is meant to render the same score, not a different metric.

## Kickoff prompt (for a fresh chat resuming this project)

"Build round 2 of the Job Seeker OS scrapbook redesign. Everything is already decided and on disk, so do not re-run intake and do not re-ask what was already settled.

Read these first, in order: `.design-memory/plan.md` (round 2 scope 2A to 2F is at the top, plus the north star and the round 1 locked decisions below it), `.design-memory/handoff.md`, `.design-memory/lessons.md`, `.design-memory/journal.md`, `.design-memory/content-inventory.md` (the data-field contract), and `PLAN_v1.1_edits_in_progress.md` (the plan-level product decisions).

`demo_scrapbook.html` is the source of truth for this project. `demo_v0.html` is frozen and read-only, never edit it.

Build in this order: 2A structure (Profile absorbs the knowledge base, nav goes to four items) first because it changes what every other screen links to, then 2B declutter, 2C CV pipeline, 2D nudges, 2F onboarding setup coverage, then 2E verify.

Invoke `placement-brain` for the merged Profile screen before writing any markup for it, and re-run it for Today and Job kit since both are being recomposed. Invoke `ux-writing` for all new strings. Zero em dashes anywhere, this is a hard project rule.

After every edit run `python .design-memory/build/build.py` and `python .design-memory/checks/logo_integrity.py`. Both must pass before anything is called done. Verify in Chrome against `http://localhost:8765/demo_scrapbook.html` (start the server with `python -m http.server 8765` from the project folder if it is not running). Verify by DOM assertion, not by screenshot alone.

The acceptance bar is clean, intuitive, clear. Report back with what changed and anything you had to judge rather than follow."

## Screens (round 2)
Welcome/hero, onboarding 1 Profile, 2 Knowledge base, 3 Connections (new), 4 Goal + run rhythm, 5 First hunt, then Today, Job kit, Tracker, Profile (holds identity + uploaded CV + chunk library + add-a-chunk), Settings. `scr-kb` no longer exists.

## Open items carried forward
- Feedback control (thumbs up/down) on AI-assisted content (resume bullets, coaching card, drafted opener) is still absent. Abhinav's call in round 2: not this round, it is a new feature rather than a redesign. Backend-phase item.
- Two of PLAN v1.1's Section 1 questions are still open and were not needed for this build: dev + PM as one ranked list or two lanes, and whether "global" means remote-only or relocation too.
- The job kit's right rail bottoms out at 920px against a 900px target, so the drafted-opener Copy button needs about 20px of scroll. Supporting detail, not the primary action, so it was left rather than compressed.

## Closed in round 2 (were open items in round 1)
- Coaching card position: moved to the job kit's LEFT column, per Abhinav's 2B scope.
- Search-results and all-chunks: merged into one filtered list on Profile.
- Profile save model: auto-save on change with a visible "saved" marker.
- Chunk count: computed from the rendered rows, so the count and the list can never disagree. The old hardcoded "9 chunks stored" against 6 visible rows is gone; the badge reads 6.
