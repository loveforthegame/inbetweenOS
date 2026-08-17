# Plan v1.1 — edits captured so far (walkthrough in progress)

> **Build planning is complete as of 2026-08-17.** The product decisions below still hold. What they turned into lives in `BUILD_PLAN_v1.md` (stack, architecture, phases B1 to B9, coverage matrix), `OPEN_DECISIONS.md`, `BORROWED.md`, and `ALFRED_spec.md`.
>
> Two things below are now superseded:
> - **§"Build strategy changed" on career-ops**: it said ideas and prompts only. It is MIT, so we now port its deterministic scripts too, with the notice retained. `unemployed` moves the other way: **no licence at all, nothing copied verbatim.** See `BORROWED.md`.
> - **The three open questions in §"Open from Section 1"**: scan rhythm is answered (on demand, daily opt-in). The other two are still open and tracked in `OPEN_DECISIONS.md` §B2.

Running list of Abhinav's edits to PLAN_v1.0. Folded into PLAN_v1.1 when the section walkthrough finishes. Walkthrough position: Section 1 open (rhythm / lanes / global questions unanswered), Sections 2–8 not yet walked.

## New section for v1.1: Look & feel (decided 2026-08-15, revised 2026-08-16)

1. **Full cosmetic divergence from unemployed.** Their layout logic stays under the hood; the skin is 100% ours. Own name, wordmark, color system, fonts. We cannot ship looking like a copy.
2. **Style: liquid glassmorphism on dark** (final, 2026-08-16 — neumorphism rejected as boxy/cluttered; quiet-minimal-light rejected as "material default"). Deep navy #0A0D18 with ambient indigo/cyan/purple glows, frosted translucent surfaces with backdrop blur, faint 1px light edges, one gradient hero button, cyan glow reserved for great scores. Inter type.
2b. **Density rule: designed for a huge screen, zoomed out.** 12.5px base type, 13px icons, compact rows not boxes, Today is a full dashboard (wide queue + right rail: morning digest, due-today, filtered-with-reasons, source status). Scores are small rings; one idea per line.
2c. **Real assets:** actual company/board favicons (Razorpay, CRED, Meesho, Postman, Naukri, Indeed, Glassdoor, Greenhouse, Lever, Ashby, SmartRecruiters, Gmail, LinkedIn, YC) fetched from public favicon services, embedded as data URIs. Fake/filtered companies keep monograms.
2d. **Delight moments:** score ≥85 finishes with a spark burst + ring glow pulse; avatar blinks in the brief; chips shimmer once on compile. All respect prefers-reduced-motion.
2e. **Tracker is a kanban board** (Abhinav, 2026-08-16): Applied → In talks → Interview → Offer, drag-and-drop cards, bump-due card amber-edged, offer card green-edged. Reply-rate stats above the board.
2f. **Product story media:** welcome screen embeds a 12s coded reel (3 beats: compile → hunt → match) with a free Pexels ambient video texture behind it; a rendered Remotion promo mp4 (video-shotcraft pipeline) embeds when produced.
3. **Avatars: hand-drawn illustrated, profile-only.** Same warm comic style as unemployed's community wall, but authored by us as layered SVG (skin, hair, glasses, shirt, mood) so it's legally ours. Base avatar + user customization. Lives in header, morning briefs, empty states. **No community feature — the avatar grid/wall is confirmed dead.**
4. **Job cards:** score as animated ring, 5 fit factors as chips, source board always visible, "here because" reason line on every card.
5. **Command bar is the hero element.** The NL→chips compile animation is the signature moment.
6. **Filtered jobs drawer:** "Show filtered (N)", each with readable reason, styled as info not error.

## New build step: demo first

- **B0 (new, before B1): demo HTML of the final vision.** Single file (vanilla HTML/CSS/JS, no build step, opens anywhere). All screens: day-1 onboarding, returning-user Today, job detail + application kit, tracker, knowledge base, profile + avatar editor, settings. Rebuilt 2026-08-16 as `demo_v0.html` (v0.2, quiet-minimal style). The demo is the visual spec for every later B-phase.
- Day-1 onboarding follows the real decided pipeline, in order: welcome + trust list → profile (name, email for resume header, college for alumni way-in, avatar) → knowledge base (drop resume → parsed into fact-chunks → user reviews/removes each before save) → goal sentence → compiles to editable chips → first hunt (one action: fetch, filter at door, score) → queue.
- Returning-user flow: avatar morning brief (new counts, worth-your-time count, filtered count, bump due) → ranked queue → tracker.
- Screens must cover the whole pipeline: Today, job kit, Tracker, Knowledge base (semantic search + chunks + import), Profile, Settings. Nothing from the decided plan may be missing from the demo.

## Build strategy changed (Abhinav, 2026-08-16) — supersedes v1.0 §5 and §7.2

- **Not a fork.** v1.0 said "fork runs tuned to persona". Dead. We build our own app in our own repo; `reference/` is read-only study material.
- **Copying rule: the demo is the boundary.** Code may be copied from `unemployed` only where the feature actually appears in `demo_v0.html`. Not depicted → behaviour/ideas only, no code. Test before copying any file: "which screen or step of the demo does this serve?"
- career-ops stays ideas/prompts only, MIT, credit `santifer/career-ops`, never the sending scripts.
- Claude is the brain from day one — one LLM seam, not an Ollama swap.
- Licence consequence, stated plainly: copying from a repo with no LICENSE is borrowing on friendship. Fine personally, **blocking commercially**. Keep a `BORROWED.md` list of every copied file so the eventual swap-or-license job is finite.

## Open from Section 1 (asked, not yet answered)

- Daily scan rhythm vs on-demand runs.
- Dev + PM: one ranked list or two lanes.
- "Global" = remote-only or relocation too.

## Information architecture change (Abhinav, 2026-08-16) — supersedes the 6-screen list in v1.1 §B0 and HANDOFF §5

- **Knowledge base is no longer a top-level screen. It merges into Profile.** Reasoning: the knowledge base IS the user's profile knowledge, splitting them was an artificial division. Nav drops from five items to four: Today, Tracker, Profile, Settings.
- Profile now holds: identity fields (name, email, college, experience band, role families, avatar), the uploaded CV, the chunk library, and an add-chunk affordance.
- **`demo_v0.html` is frozen** as the historical dark-glass record and does not receive this change. The two demos now differ structurally, not only cosmetically.

## `demo_scrapbook.html` is the source of truth (Abhinav, 2026-08-16)

**This supersedes every reference to `demo_v0.html` as the spec, everywhere it appears** (HANDOFF §2, §5, §7, and v1.1's B0 section).

Consequences, stated so they are not missed later:
1. **The copying rule now points at the scrapbook file.** HANDOFF §7's test before copying any code from `unemployed` becomes: *"which screen or step of `demo_scrapbook.html` does this serve?"* No answer, no copy. A feature that existed in `demo_v0.html` but is cut or restructured in the scrapbook version is no longer inside the boundary.
2. **The screen list that governs the build is the scrapbook one:** Welcome, onboarding 1 to 5, Today, Job kit, Tracker, Profile (now including the knowledge base), Settings. Knowledge base as a standalone route is out.
3. **`demo_v0.html` is read-only from here.** It is kept for history and for the divergence record, never edited, never used to settle a disagreement about intended behaviour.
4. B1 to B4 build phases inherit the scrapbook surface, including the merged Profile route and the CV rules below.

## Knowledge base scope (Abhinav, 2026-08-16)

- Chunks accept: pasted free text, links, GitHub repos, and case studies, in addition to parsed resume facts.
- Everything stays called a "chunk." One word, no sub-vocabulary, no new nomenclature to learn.
- Add-a-chunk is a first-class action on Profile, not buried in a drop zone.

## CV generation rules (Abhinav, 2026-08-16) — extends v1.0 §3 "grounded resume"

**New hard rule, stated verbatim on the page:**
> "Every bullet is built from something already in your knowledge base and traced back to it. Anything the model cannot trace, and any number it invents, is thrown away before the page is made."

- **The CV template mirrors the user's own uploaded CV** (which lives in the knowledge base), rather than imposing a house template.
- **ATS conflict resolution (decided):** mirror the original by default. If the original layout fails the ATS-safe check (two columns, tables, graphics), name the specific problem and offer a single-column safe variant alongside it. The user picks. Never silently override the user's layout, never silently ship a CV that parsers will mangle. This resolves the tension with HANDOFF §7's ATS-safe + read-back commitment.
- **Prompt-level edit control on every CV bullet card**, so a bullet can be re-steered without regenerating the whole document.
- **Claude runs a pre-delivery check** on the generated CV for relevance and formatting. This does not violate the deterministic-only rule (which covers ranking, dedup, expiry, seniority classification, and years-of-experience parsing, not prose QA). Per hard rule 8 it runs on the good model, since a CV carries the user's name.

## Surface simplification (Abhinav, 2026-08-16)

- **Score explanation collapses.** The "Why N" panel becomes a one-line summary card; the five weighted factors move behind an expand. Per-row factor detail leaves the Today queue. The full breakdown is preserved, not deleted: v1.0 §3 calls the explainable score the trust feature, and it stays reachable in one click.
- **Filtered-out collapses to a drawer.** v1.0 §3 always specified `Show filtered (N)`; the always-expanded rail list was a build error. Hard rule 3 is unchanged, nothing is silently hidden, the reasons are one click away.
- **Coaching block moves to the left column** of the job kit.
- Density loosens overall. The "huge screen, zoomed out" rule stands, but "compact rows not boxes" was violated by nesting bordered cards inside bordered regions. Fewer borders, more whitespace, separation by space before separation by line.

## Completion nudges (Abhinav, 2026-08-16)

Subtle next-best-action prompts that carry the user through the full flow: CV generated, then suggest picking a way in; opener copied, then offer to log it in the tracker; reply pasted, then suggest the card move.

**Constraint:** every nudge proposes, none execute. This is hard rule 1 ("nothing is ever sent automatically") and the tracker's "nothing moves without a click" applied to the nudge system. Each nudge is dismissible, uses no guilt or urgency copy, and is as easy to decline as to accept.
