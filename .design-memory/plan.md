# Plan — locked decisions, painpoints, open questions

## ROUND 2 STATUS: built and verified 2026-08-16. 2A-2F all shipped.

Four questions were put to Abhinav at the start of the round and answered:
1. **Scan rhythm (was open from PLAN v1.0 §8, now CLOSED):** on demand is the base, daily hunt is an opt-in
   toggle, default off. Present in onboarding step 4 and in Settings under "When it runs".
   Consequence applied: two lines that promised a daily run were rewritten, since a default that
   contradicts the copy is a product change. Welcome subhead "It hunts every morning" -> "It hunts when you
   ask". Day-1 brief "Tomorrow this refreshes before your coffee" -> "Hunt again whenever you want, or
   switch on the daily hunt in settings". Returning-user mode still says "21 new overnight", which is
   consistent: a returning user has switched daily on.
2. **Profile save model (CLOSED):** auto-save on change with a visible "saved" marker. No Save button
   invented, matching the reference.
3. **Feedback control on AI-assisted content (CLOSED for this round):** not built. Stays flagged as a
   backend-phase item.
4. **ATS demo state (CLOSED):** the prototype shows the conflict state, naming a specific layout problem and
   offering a single-column copy, with the user's own layout preselected.

## ROUND 2 scope (user feedback 2026-08-16) — supersedes round 1 where they conflict

**Source of truth:** `demo_scrapbook.html`. `demo_v0.html` frozen, read-only, historical only. Copying-rule test now points at the scrapbook file.

**2A structure**
- Knowledge base merges into Profile. Nav 5 -> 4 (Today, Tracker, Profile, Settings).
- Profile holds identity fields + uploaded CV + chunk library + add-chunk action.
- Chunks accept pasted text, links, GitHub repos, case studies. One word, "chunk", no sub-vocabulary.
- New Placement Spec required for Profile; re-run for Today and Job kit (both recomposed).

**2B declutter**
- "Why N" -> one-line summary card, 5 factors behind an expand. NOT deleted (v1.0 §3 trust feature + data-field contract).
- Per-row factor dump leaves the Today queue.
- Filtered-out -> collapsed `Show filtered (N)` drawer. NOT deleted (hard rule 3). This restores v1.0 §3's original spec; the always-expanded rail list was a round-1 build error.
- Coaching block moves to job kit LEFT column.
- Density loosens: fewer borders, more whitespace. Round 1 nested bordered cards inside bordered regions, violating "compact rows not boxes". Rail drops 4 cards -> 2.

**2C CV pipeline**
- Hard rule text on-page verbatim: "Every bullet is built from something already in your knowledge base and traced back to it. Anything the model cannot trace, and any number it invents, is thrown away before the page is made."
- Template mirrors the user's uploaded CV.
- ATS conflict resolved: mirror by default; if the original layout fails the ATS check, name the specific problem and offer a single-column safe variant. User picks. Never silently override, never silently ship unparseable.
- Prompt-level edit control per CV bullet card.
- Claude pre-delivery relevance + formatting check. Allowed (deterministic-only rule covers ranking/dedup/expiry/seniority/YOE parsing, not prose QA). Runs on the good model per hard rule 8.

**2D nudges**
- CV generated -> suggest picking a way in. Opener copied -> offer to log in tracker. Reply pasted -> suggest card move.
- Every nudge proposes, none execute (hard rule 1 + tracker's "nothing moves without a click"). Dismissible, no guilt/urgency copy, as easy to decline as accept (pm-brain ethical line).

**2E verify**
- Existing DOM pass + new check: ink canvas must never sit under text with a blend mode.

**2F onboarding must cover ALL setup requirements (Abhinav, 2026-08-16)**

Gap found: round 1's onboarding collects identity, knowledge base, and goal, then hunts. It never sets up the brain, the sources, or the scan rhythm. Those are real prerequisites that currently either sit unexplained in Settings or exist nowhere. A user who finishes onboarding today has not actually finished setup.

**Revised 5 steps (stays 5, covers everything):**
1. **Profile** identity: name, email (resume header), college (alumni way-in), experience band (seniority filter), role families, avatar.
2. **Knowledge base**: upload CV, parse to chunks, review and remove before save. The uploaded CV is ALSO captured as the template source for generation (2C). Add extra chunks here too: links, GitHub, case studies, free text.
3. **Connections** (NEW): the brain (Claude) plus which sources are on, plus Gmail alerts as an explicit read-only connect. This is where hard rule 2 gets stated in context, at the moment the user grants reach, not buried in Settings.
4. **Goal**: plain sentence compiles to visible editable chips, AND the run schedule. v1.0 §3 already specified this ("a saved run with a schedule, not magic"), so rhythm belongs here rather than as its own step.
5. **First hunt**: fetch, filter at the door, score, land on Today.

**Scan rhythm** was one of the three unanswered questions from PLAN_v1.0 §8. ANSWERED by Abhinav 2026-08-16: on demand is the base, daily hunt is an opt-in toggle, default off. The proposed "daily automatic, recommended" default was NOT taken. See the status block at the top of this file for the copy changes that followed.

Settings keeps the same controls afterwards for changing them. Onboarding sets them, Settings edits them. No data field exists in one and not the other.

Dummy/placeholder content is fine for anything not yet real (per Abhinav: "html can just show it right now as dummy item"), but the flow, the ordering, and the fields must be correct, and first-run screens stay honestly empty rather than showing invented history.

## Round 2 north star (Abhinav, 2026-08-16)

**"Clean, intuitive, clear."** This is the acceptance bar for the round, above any individual fix. Where a rule and clarity collide, prefer the clearest surface that still satisfies the rule, which is exactly why the score breakdown and filtered-out list collapse rather than disappear. Krug's 3-second glance test applies per screen: a first-time viewer should be able to say what the screen is, what matters most on it, and what to do next.

### Inkbleed decision (round 2)
Round 1's implementation fails on legibility by design, not by tuning. `mix-blend-mode:difference` yields readable text only over the flat page or the dark ink core; across the ramp's bloom/cyan/magenta mid-bands contrast collapses, and that mid-zone is most of the canvas most of the time. A near-black blob is also off-brand for warm cream paper.
**Resolution:** keep the ink motion, remove the blend from all text (text is always solid ink, full contrast), retint the ramp from near-black to a low-alpha pink/yellow/teal wash so it reads as watercolour bleeding into paper, reduce canvas opacity, and clip it to the header band. Preserves the signature moment, removes the failure, and fits the committed "handmade warmth" direction better than black.

**SUPERSEDED IN PART (Abhinav, 2026-08-17), see d-013.** The retint is reversed; the blend removal stands.
Abhinav's call: **inkbleed is dark mode only, with the original colored dark ramp.** So the ramp goes back to
white bloom / cyan `#7fd8d0` / magenta `#ff9fc4` / near-black core `#06060f`, and BOTH ink bands become dark
surfaces (`background:var(--ink)`, `color:var(--paper)`) to give that ink a field to bleed into. This keeps
the no-blend rule intact for a better reason than the retint did: legibility now comes from the surface, not
from an invert trick. Canvas opacity is capped at .45, derived rather than chosen, because the ramp's leading
edge is pure white at full alpha and paper text over that fringe measures 4.05 at opacity .40, 3.45 at .45,
2.96 at .50 and 2.11 at .62, so .45 is the highest value clearing the 3:1 large-text floor. Both halves of
this are now build guards: no blend mode on ink-band text, and ink bands must be dark.

**Still open for Abhinav:** at .45 the 11.5px meta line under the white fringe measures 3.45 against the 4.5
body-text ideal. Dropping to .35 clears it and dims the effect. Not changed without a decision.

### Header hierarchy defect (round 2)
Round 1 used the 10px uppercase tag style (`.lbl`, opacity .74) for section headers, which renders quieter than the 12.5px body beneath it. Hierarchy is inverted. `Design_language_v2.md` already defines a 20px/700/uppercase section-heading role; round 1 simply used the wrong token from the project's own scale. Fix is to use the documented role and add a taped-tab treatment so structure reads at a glance.

## Locked decisions (Phase -1 intake, confirmed with user)
- Reference: local `demo_v0.html`, served at http://localhost:8765/demo_v0.html
- Deliverable: NEW file `demo_scrapbook.html`. `demo_v0.html` stays untouched.
- Design system: `Design_language_v2.md` verbatim (Pesto scrapbook) — six colors only (paper #f5f1e8, card #fefcf7, ink #1a1a1a, pink #ff6b9d, yellow #ffd93d, teal #4ecdc4), system monospace only, hard offset shadows (no blur/gradient/glass), tilt -1.5deg, radii 999/12/10/8px.
- Flow: identical 1:1 screen set/order to reference (welcome/hero -> onboarding 1-5 -> Today -> job kit -> tracker -> KB -> profile -> settings).
- Every screen disposition: redesign (none FREEZE, none match-exactly).
- Welcome/hero routed to hero-compose. hero-compose also does two delegated finishing passes: (a) video reframe on welcome/hero, (b) Inkbleed on the two pre-approved spots below.
- Inkbleed: ONLY on (1) onboarding step headlines, (2) job-kit detail header band. NEVER on welcome/hero (video owns frame) or Today job rows (dense list, excluded by skill's own rule).
- Dark mode: paper-light everywhere, no dashboard dark-mode variant (user's explicit call over the recommended default).
- Device target: desktop only, single breakpoint, same density rule as reference ("huge screen, zoomed out").
- AI-output screens = yes (job scores, resume bullets) -> gate-load ai-native-ux.md in Phases 2+7. E-commerce = no.
- All copy through `ux-writing` skill. Zero em dashes anywhere in any generated content, project-wide hard rule (not just chat replies).

## Painpoint register
- P0: onboarding container (`#ob-stage`/`.ob-box`) currently has zero visual treatment — reads as floating text, not a contained page.
- P0: promo video boxed at fixed 400px/16:10 inside app-window frame — too small, not bled/graded per hero-compose's own video-integration primitives.
- P1: job-kit detail page called out by user as "boring" — needs full card treatment (ink borders, hard shadows, tilted tags), not just a token swap.
- RESOLVED (was flagged P1, not a bug): the Today queue score-ring briefly showing a smaller number than the job-kit detail page (e.g. 17 vs 87) is just `animateCounts()`'s 700ms count-up animation caught mid-flight in a screenshot. Verified via DOM: `.score[data-score]` and `.cnt[data-n]` both read 87 for that job; the ring animates from 0 to the true value on every `go()` call. No data mismatch exists. Preserve this count-up animation as-is in the rebuild (per motion-resilience rules: plays once, ends at true value).

## Open questions
(none blocking — dark-mode question already resolved via AskUserQuestion)

## Deferred
- Mobile/responsive override sheet: not requested, reference has none, out of scope unless user asks.

## PM-brain report (Phase 2)

Note on AI-output scope: the fit score is NOT AI output — it's a deterministic weighted formula (30/25/15/15/15), a hard product rule ("transparent formula, never ask the model"). Only the resume bullets, the coaching card text, and the drafted opener are AI-assisted. ai-native-ux.md checks below apply to those three surfaces only, not the score.

**Belonging** — every element on every screen traces to a real step in the decided pipeline (profile -> KB -> goal -> first hunt -> Today -> job kit -> tracker). Nothing reviewed so far reads as an element that shouldn't exist. First-run (Day 1) correctly shows no invented history ("First queue done," not a fake streak).

**Flow map** — old flow = new flow, 1:1, this round only changes skin not sequence. Every step's promise pays off: "parsing locally..." -> chunks appear; "hunting..." -> lands on populated Today; goal compile -> chips appear before anything runs.

**One story** — intro promise ("it prepares everything, you press every send") agrees with job-kit's copy-only buttons and tracker's "nothing moves without a click." Must stay word-consistent across the new copy pass (ux-writing gets this constraint).

**Single source of truth (constants table)** — [PENDING Phase 1 inventory for exact strings, filled in below once capture returns]:
- Fit score per job: ring value (Today) and detail-page value (job kit) must be the SAME number. Confirmed pre-existing bug in `demo_v0.html`: ring shows a different, smaller number than the detail page for the same job. Not replicating this bug in `demo_scrapbook.html` — the ring will render the correct score.
- Morning digest counts (new overnight / worth-your-time / filtered / bump-due) must equal what's actually rendered in the queue + filtered drawer + tracker due card. Verify counts match during build, not just carry the strings over blind.
- KB parsed-chunk count ("Save N chunks") must equal the number of chunk rows actually rendered.

**Cost/consequence at decision** — N/A (no monetary/quota cost in this product); the "one bump ever" rule is the closest analog and already renders at the point of drafting (due-today card), preserve as-is.

**Blank slate** — goal step's free-text demo types a canned example rather than starting blank; acceptable, this is a scripted demo not a live input. Preserve behavior.

**Self-explaining components** — "why 87" factor table and the ways-in fallback ladder are model examples of this rule already, done well. Preserve exactly, just reskin.

**Defaults + recommended** — avatar customization defaults to option 0 per part; no "recommended" label shown. Cosmetic-only screen, not adding a new label (would be inventing UI beyond the reskin's scope).

**Blocked buttons push back** — onboarding "Next" buttons disable + dim during async steps (parse/scan) but don't say what they're waiting for. P2 candidate improvement (not required): could add a one-line "waiting for parse to finish" caption. Flagged, not auto-applied, since it's new content beyond a pure reskin — ask before adding.

**Copy actor check** — first-person tool voice throughout ("it hunts," "you press send") is already correct per the product's own voice rules in the design doc; ux-writing pass must preserve this actor pattern, not drift to passive voice.

**Never invent verifiable claims** — every number observed so far traces to something rendered elsewhere on screen (chunk count = chunk rows, reply-rate % = channel counts shown). Carry this discipline into new copy; do not let ux-writing's rewrite invent smoother-sounding stats.

**Vocabulary** — preserve as-is: "fit score", "ways in", "here because", "bump", "chips", "worth your time", "Today", "Job kit". No renames needed; these are already plain and self-explanatory.

**AI-native-ux audit (resume bullets, coaching card, drafted opener only):**
- Explains why (HAX #11 / PAIR #7): "traces to KB #3" line under every bullet — pass, best-in-class, preserve exactly.
- Efficient correction (HAX #9): "Edit bullets" button present — pass.
- Verify path (hard rule): rejected bullets show their reason ("no verified number... add it with proof or it never appears") — pass, this IS the verify path.
- Consequential action confirmation (hard rule): drafted opener is copy-only, labeled "you send it, never us" — pass.
- Context-appropriate timing (HAX #3): coaching card gated to startup-type roles only — pass.
- Feedback controls (hard rule, thumbs up/down minimum): NOT present on resume bullets or coaching card. Gap noted for the record — NOT adding this in this round, it's a new feature beyond a visual reskin's scope (data-field contract preserves fields, doesn't add them). Flag to user as a possible future backend-phase item, not something to silently build now.
- Confidence disclosure (PAIR #5): score isn't a confidence estimate (it's a deterministic formula), so this check doesn't apply the way it would for a probabilistic AI feature — correctly out of scope.

**Open questions for the user:** none blocking. The one gap above (no feedback control on AI-assisted content) is noted, not blocking, and not being built this round.

## Art direction (Phase 2, design-taste-frontend)

**Design read:** this is a redesign-preserve of an existing product demo (not a greenfield marketing build) for a technical job-seeker persona, in a scrapbook/handmade-honesty language, built in vanilla HTML/CSS custom properties + system monospace per an already-locked design system (`Design_language_v2.md`). This skill's own aesthetic-family picks (Section 2, React/Tailwind stack, dial system) do not apply, the palette and stack are fixed; only the anti-slop discipline and the direction-commit exercise (tension source, signature moment) transfer.

**Tension source: handmade warmth vs. institutional honesty.** A scrapbook look usually reads as informal or cute. This product handles real stakes (salary numbers, job applications, resume claims), so the craft aesthetic is used as an HONESTY DEVICE, not decoration. The design's dual grammar, already specified in Design_language_v2.md section 3, does the work: a solid 2px ink border means a checked, confirmed fact; a dashed 2px border means a draft or note that hasn't been confirmed yet. Every screen in this build uses that grammar literally, verified resume bullets get solid borders, rejected bullets get a hand-scribble strike (not a flat CSS line-through), goal chips before compile are dashed, after compile are solid. The paper-and-ink craft says "a person made this, not a faceless model," while the hard, non-blurred edges and the exact progress bars say "nothing here is fuzzy, everything traces to something real." That pairing is the whole point, not two competing looks.

**Signature moment per screen:**
- **Welcome/hero:** the promo video framed like a photograph taped into the scrapbook, tilted -1deg per the doc's photo-frame spec, not floating as a plain box. hero-compose's reframe work should lean into this literal metaphor (visible "corner tape" or torn-edge treatment) rather than a generic app-window bleed.
- **Onboarding headlines:** Inkbleed only, already decided, this IS the signature moment for these five screens. Nothing else competes visually on the same screen, per the anti-slop consistency lock, one signature effect per screen.
- **Job kit:** subtle Inkbleed on the header band, plus the solid-vs-dashed, hand-scribble-strike grammar on resume bullets described above, that's the "boring page" fix the user asked for.
- **Today (job queue):** the highlighter-mark component (doc section 5) applied to the "here because" reason line only, looks hand-annotated, reinforces "a reason was written, not generated silently."
- **Tracker (kanban):** cards read as index cards, a small pin/paperclip accent on bump-due (amber) and offer (green) cards instead of just a colored edge.
- **Knowledge base:** the similarity-score progress bar (doc's 8-10px ink-bordered pill, pink fill) reads as a measured gauge, "measured, not guessed."
- **Profile:** avatar customization swatches styled as a tilted sticker sheet, each option a small sticker button.
- **Settings:** deliberately quiet, no signature flourish, plain toggles per spec. Settings should never compete for attention (matches the project's own density rule).

**Anti-slop rules applied:** em-dash ban (already independent hard project rule, doubly enforced here). One radius system, exactly 999px/12px/10px/8px, no freelance radii. One accent per job, pink = attention/error/pending only, yellow = primary action only, teal = confirmed/good only, never reused across meanings (this is the project's existing rule from Design_language_v2.md, restated as a consistency lock). Copy self-audit deferred to the `ux-writing` pass in Phase 5. No template-look risk is low here since the six-color budget and hard-shadow-only rule already rule out generic glass/gradient defaults.

## Placement Specs (Phase 3) — summary, full detail in decisions.jsonl

**Welcome/hero:** copy column ~46% width carries heading/subhead/trust-list/CTA (message); video zone ~54% dominant width, app-window framed (proof) — fixes the 40.6%-too-small painpoint. Demo Day1/Returning switcher demoted to minimal Z6 chrome, bottom-right. Open call: Design_language_v2.md caps headings at 22px, no oversized-type hero move available, visual impact must come from the video's dominant width + framing, not type scale — flag to hero-compose.

**Onboarding 1-5:** ONE identical bounded container (560-620px centered, 2px ink border, hard shadow, 12px radius, 28px page padding outside) shared across all 5 steps — this IS the P0 fix for the zero-bounding painpoint. Step label + heading + lead in a fixed header zone, step topic in an elastic body (floor 300px), back/next in a fixed nav row. Step5 (lands on Today) has no separate container, it's a transition. Vertical budget fits at 228px fixed + 300px floor of 900px target.

**Today:** command bar + chip row fixed (Z1), ranked job queue elastic (Z2, ~62% width, floor 220px/2 rows), right rail is 4 fixed supporting groups (~30% width, ~480px stack — this fixed stack, not the queue's floor, is the screen's real minimum-height constraint).

**Job kit detail:** `.kit-top` header band (title-led, flat, isolated from the tags band below it) is the confirmed Inkbleed target. Resume panel elastic (Z2, ~60% width, floor 400px), why-87/ways-in/drafted-opener as a fixed right-rail stack (Z4, ~40% width, ~700-770px). Open call: move the coaching card into the right rail as a 5th Z4 group (still within the 3-5 chunking limit) rather than leaving it in the left column — visible zone move, needs a yes before applying, not applied silently.

**Tracker:** reply-rate stats strip as Z4 above the board. 4 kanban columns as the primary zone, no global Z3 (per-card actions live on the card itself, per Trello/Linear convention, confirmed by Phase 4 research below). Paste-a-reply as a quiet Z5 below the fold.

**Knowledge base:** search input + results lead (Z2), "Add item" beside search (Z3), browse-all-chunks in the same visual family as results (Z4), drop zone quiet at the bottom (Z5). Open call: merge search-results and all-chunks into one continuous list with a subtle divider (recommended, not yet applied).

**Profile:** avatar customizer (5 rows) dominant (Z2), name/email/college grouped (Z4-B), experience-band/role-families grouped separately (Z4-C). No Save action invented, reference captures none. Open call: auto-save-on-change vs. an explicit Save button, needs a user decision, not assumed.

**Settings:** Sources (4 rows, changed more often) before The Brain (2 rows), deliberately no signature flourish per committed art direction, generous whitespace, nothing invented.

## Phase 4 — pattern research (real-product citations)

**Onboarding containers:** bounded per-step frames (not full-bleed) are right for a short, linear, data-entry wizard — real precedent: shadcn/ui-ecosystem onboarding blocks (ReUI "Workspace Setup Wizards", Beste UI onboarding blocks) use a fixed-width Card inside a Container on a plain background. Full-bleed fits a checklist-style onboarding instead (Stripe Apps' `OnboardingView` component, a persistent sidebar task list + full-canvas content, because users dip in and out rather than complete steps in strict sequence — not our case, ours is strict sequence, bounded frame is correct). Anti-pattern: sizing the card for a compact screen and reusing it unchanged at a "huge screen, zoomed out" density target, the frame's max-width must scale with the target viewport, which is exactly why our container is 560-620px centered with generous page padding, not a fixed small card floating in a much bigger frame.

**Kanban conventions (Tracker):** card aging/needs-follow-up is Trello's own **Card Aging Power-Up** (cards visibly fade/age the longer they sit untouched) — real precedent for our bump-due amber treatment, but per our own color-never-alone rule, pair it with the existing text label ("quiet 5d - bump due"), not amber alone (already true in the reference, preserve). Column count badges: Jira/Linear place the count immediately right of the column name, separate from any limit number, matches our existing kanban column headers. Paste-to-classify-then-confirm: Todoist Quick Add highlights the parsed result inline before the user commits; Notion AI Autofill writes suggestions to a separate field the user must accept, never overwriting the source of truth directly — both back up our existing "suggests a move, nothing moves without a click" rule for the paste-a-reply box, keep that mechanic exactly as specified, it already matches best practice.

**Confirmed-vs-draft visual grammar (the solid/dashed border device):** two real precedents. Google Docs Suggesting Mode pairs a shape change (underline/strikethrough) with color for provisional edits, never color alone. Linear's Issue Drafts feature uses a dashed-circle icon for provisional items vs. solid icons for committed ones, a direct precedent for our dashed-vs-solid ink border idea. Important anti-pattern surfaced by this research: a border-style distinction alone (dashed vs solid) can be too subtle at a glance or under low vision/zoom, exactly like relying on color alone. **Fix applied to our spec:** every dashed/solid border state must pair with a small icon (pencil = draft, check = confirmed) and a short text micro-label, never the border treatment by itself. This is now a build requirement, not just a nice-to-have.

**Domain inspiration (scrapbook/handmade patterns):** strongest citation for the whole visual system at scale is **Gumroad's 2021 redesign** (thick black outlines, flat fills, zero-blur `box-shadow`, oversized type, shipped in a working SaaS dashboard, not just a landing page) — direct proof this look survives a real product, not just marketing pages. **Apple Freeform**'s yellow sticky-notes-with-shadow on an infinite canvas is first-party, serious (non-toy) precedent for the sticker-button/hard-shadow language. **Mercury** (banking) and **Ramp** (fintech) are the key precedents for "handles real money stakes without corporate coldness" (cream/warm-gray canvas, exactly one accent reserved for the money-moment) — directly informs why our tension source (handmade warmth vs. institutional honesty) is a real, provable design position, not a novelty. **iA Writer**'s custom monospace family, built specifically to feel human rather than terminal-cold, is the citation for using system monospace as a warmth device in Design_language_v2.md, not a dev-tool signal. **Scrivener's Corkboard** and **Are.na**'s block/channel model are the citations for treating detail pages and the knowledge base as index-card objects.

**What we take vs. explicitly don't**, reconciled against the already-locked Placement Specs above: take the -1.5deg tilt-as-physical-object convention (Gumroad, Freeform), the hard zero-blur shadow at production scale (Gumroad), the "index card" framing for the job-kit detail page and KB chunks (Scrivener, Are.na), and Kinopio's warm/tactile (not physics-heavy) feel for kanban drag. Do NOT take: freeform/scattered card placement for the Today queue, it's a RANKED list, order is a data field per the scoring formula, scattering it would break the "ranked by fit" contract. Do NOT take: per-step color rotation for onboarding (the domain research's "binder tab" idea suggested pink/yellow/teal rotating per step) — Design_language_v2.md and our own Phase 2 consistency lock fix each accent to ONE job (pink=attention, yellow=primary action, teal=confirmed), rotating them per step would break that lock; the container shape stays identical across steps instead (already decided in the Placement Spec), personality comes from content and the Inkbleed headline effect, not from swapping accent meaning.

Phase 4 (research + design system) is complete. MASTER.md is seeded from Design_language_v2.md (see design-system/job-seeker-os-scrapbook/MASTER.md; the tool's own generic teal/Amatic-SC search output was discarded per the skill's own override rule). Proceeding to Phase 5 (build).
