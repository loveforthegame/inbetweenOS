# Journal (append-only)

## 2026-08-16 — Round 1 kickoff
Started full ux-improve pass on Job Seeker OS's `demo_v0.html` to produce a parallel `demo_scrapbook.html` in the "Pesto scrapbook" design system (`Design_language_v2.md`): cream paper, hard ink outlines/shadows, monospace, tilted sticker buttons. All Phase -1 intake pre-answered by the user (see plan.md). Welcome/hero routed to hero-compose; Inkbleed placement pre-decided (onboarding headlines + job-kit header only, not on the video hero or the Today job rows).

## 2026-08-16 — Round 1 complete
Ran Phases 0-8. Phase 1 capture confirmed the "17 vs 87" score-ring discrepancy flagged as a P1 painpoint was a false alarm (count-up animation caught mid-flight in a screenshot, not a data bug) and quantified the two real P0s (video at 40.6% width, onboarding container with zero bounding). Phase 2 committed art direction (tension source: handmade warmth vs. institutional honesty, expressed as a solid-border=verified / dashed-border=draft grammar). Phase 3 produced Placement Specs for all 8 screens via two parallel fork agents. Phase 4 seeded MASTER.md verbatim from Design_language_v2.md, discarding ui-ux-pro-max search.py's own generic teal/Amatic-SC suggestion per the skill's override rule; pattern research surfaced real citations (Gumroad's shipped hard-shadow system, Linear's dashed-circle draft convention, Trello's Card Aging Power-Up, Todoist/Notion's suggest-then-confirm pattern) that directly validated the design decisions already made.

Phase 5 build produced `demo_scrapbook.html` (~95KB) preserving all reference JS/data, restyling entirely to the locked tokens, containerizing onboarding (P0 fix), reframing the promo video as a taped-in photograph (hero-compose), and wiring the WebGL Inkbleed effect (adapted from hero-compose/blocks/inkbleed.html) to the two pre-approved spots only.

Phase 6 verification (DOM-based, "prove don't look") found and fixed 4 real defects:
1. **Data corruption**: 4 of 14 base64 logo assets got silently corrupted during the large single-file write (cred/gmail/naukri: single-char substitutions; postman: truncated by 4 bytes). Caught by diffing byte-for-byte against the reference, not by eyeballing. Fixed by copying exact bytes back from `demo_v0.html`. Promoted to a permanent check: `checks/logo_integrity.py`.
2. **Usability regression**: applying Inkbleed's `mix-blend-mode:difference` literally to the job-kit page's H2 title made the job title invisible by default (fails Krug's 3-second glance test) — a real functional heading, not a marketing hero, needs default legibility. Fixed by keeping the ink canvas as ambient background movement while reverting the title itself to always-legible solid ink. Onboarding headlines were left as-is (the mix-blend trick is defensible there: type-only hero moment, restated in the paragraph below, self-heals via the idle sweep).
3. **Layout defect**: the "STARTUP" tag on Today's job rows floated disconnected from a wrapped 2-line title (flex nowrap forcing an awkward split). Fixed by switching from flexbox to natural inline flow.
4. **Layout defect**: kanban card's "Review bump" link wrapped to 2 lines inside a narrow footer, visually colliding with its own dashed underline. Fixed with flex-wrap + nowrap on the button.
Build guards (unbalanced comments, disk-image paths, one-content-root-per-screen, six-color-only, zero-em-dash) all proven to fire on synthetic broken input, then run clean against the real deliverable.

Final acceptance walk covered all 8 screens plus the full onboarding flow (including the live Inkbleed WebGL render, confirmed no console/shader errors). One remaining known artifact: the score-ring count-up animation displays a partial number when captured via automation because `document.hidden===true` freezes rAF in the driven tab (confirmed via DOM: the underlying `data-score`/`data-n` attributes always match). This does not affect real foregrounded use and was not "fixed" since the animation logic itself is correct and unchanged from the reference.

## 2026-08-16 - Round 2 complete (2A to 2F)

Ran the six scoped changes against `demo_scrapbook.html`, plus the round-2 Inkbleed and header-hierarchy
resolutions from plan.md. Placement Specs d-009 (merged Profile), d-010 (Today), d-011 (Job kit) were
written before any markup and logged to decisions.jsonl; d-009 supersedes d-007 and absorbs d-006,
d-010 supersedes d-003, d-011 supersedes d-004.

**2A** Knowledge base merged into Profile, `scr-kb` deleted, nav is four items. Profile now leads with the
chunk library as its primary zone and demotes the avatar customiser to a compact identity band, reversing
d-007: a cosmetic avatar may not outrank the source of truth for every resume claim. The two chunk panels
(search results, all chunks) merged into ONE list with search filtering in place, closing the round-1 open
call. The chunk count badge is now COMPUTED from the rendered rows, which retires the round-1 mismatch
between the hardcoded "9 chunks stored" string and the 6 rows actually on screen.

**2B** Per-row 5-factor dump left the Today queue (preserved on the score cell's data-fac/title and in full
on the job kit). Filtered-out moved from the rail to a collapsed `Show filtered (5)` drawer at the foot of
the queue column, by proximity. Rail went 4 cards to 2: the separate "Due today" card restated the bump the
digest sentence already names, so the two merged. Why-87 collapsed to a one-line summary with the five
factors behind an expand; that collapse is what brought the job kit's fixed rail stack back inside the 900px
budget (round 1 was at 896 of 900, one pixel from failure).

**2C** CV pipeline: the traceability rule renders verbatim on the page, the template row states it mirrors
the uploaded CV, the ATS check names a specific problem and offers a single-column copy with the user's own
layout preselected, every accepted bullet carries a prompt-level "Steer this line" control, and rejected
bullets got an escape path ("Add proof in your chunks") rather than a dead end. Claude's pre-delivery
read-back is stated under the generate row.

**2D** Three nudges (CV generated, opener copied, reply pasted). Each proposes, none executes: DOM-verified
that the CRED card stays in In-talks after the classify nudge appears and moves only after the explicit
click. Dismiss is the same size and weight as accept, and a dismissed nudge stays dismissed.

**2F** Onboarding covers setup end to end: step 1 gained experience band and role families, step 2 states
the uploaded CV is also the generation template and offers add-a-chunk, step 3 Connections is new (the brain,
the four sources, Gmail as an explicit read-only connect, with hard rule 2 stated at the moment reach is
granted), step 4 gained the run rhythm, step 5 is the first hunt. Settings mirrors every one of those
controls, so no field exists in one and not the other.

**2E verify.** Existing DOM pass plus the new ink check. `mix-blend-mode` is now absent from every element in
the document, asserted live, not just on the two known selectors. The ramp was retinted from near-black to
paper-white/teal/pink/yellow and canvas opacity dropped to .40/.45, so the ink reads as a watercolour wash on
cream rather than a black blob. Two new build guards (exact screen set + 4-item nav, and no blend mode under
an ink canvas + canvases must stay clipped) were each proven by failing them on synthetic input first.

Three defects found and fixed during verification, none of them visible in a screenshot:
1. Job kit's Generate PDF sat at 926px, past the 900px budget. Four fixed regions trimmed, now 888.
2. The taped section-header tab overlapped the first glyphs of the rail headings. Offsets moved so the tape
   bottom clears the cap height, asserted numerically.
3. A latent timer bug: leaving onboarding step 2 or 5 before their timers fired threw on a dead node. Guarded.
Console is clean of page errors across the full driven flow.

## 2026-08-17 - Round 2 feedback pass

Two corrections from Abhinav after walking the build.

**Inkbleed is dark mode only.** The round-2 plan.md decision had two halves: remove the blend mode from
text, AND retint the ramp to a low-alpha pink/yellow/teal wash on cream. Abhinav kept the first half and
reversed the second: he wants the original colored dark ink back. The ramp is restored verbatim
(white bloom, cyan #7fd8d0, magenta #ff9fc4, near-black core #06060f) and BOTH ink bands are now dark
surfaces, `background:var(--ink)` with `color:var(--paper)`, so the colored ink has a dark field to bleed
into. That is what "dark mode only" buys: legibility now comes from the surface rather than from an invert
trick, so the ban on blend modes survives intact.

Canvas opacity is .45, and that number was solved for, not chosen. The ramp's leading edge is pure white at
full alpha, so the binding case is paper text over that fringe. Contrast of paper on the composite:
.40 -> 4.05, .45 -> 3.45, .50 -> 2.96, .62 -> 2.11. Above .45 the fringe drops under the 3:1 large-text
floor, so .45 is the ceiling. The other ramp bands at .45 are comfortably clear (cyan 4.92, magenta 5.39,
core 16.7). Flagged to Abhinav: the 11.5px meta line under that white fringe sits at 3.45 against the 4.5
body-text ideal, and .35 would clear it if he wants full compliance over punch.

The rule is now a build guard: both ink bands must be `background:var(--ink)` with `color:var(--paper)`,
proven by failing it twice on synthetic input. A band reverted to cream fails the build.

**The kanban board is the hero.** Paste-a-reply was a full bordered card with a big textarea sitting under
the board and competing with it. It is now a one-line collapsed drawer (39px against the board's 270px),
reusing the exact disclosure component built for Today's filtered drawer, so the screen has one pattern for
"quiet thing you can open" rather than two. Column floor raised to 270px so the board holds the screen.
Every field inside the paste block survives, and the classify nudge still proposes without moving the card.
