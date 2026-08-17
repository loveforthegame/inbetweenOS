# Lessons (seeded)

Seeded from generic rules proven in past builds. Project-specific lessons get appended below the seed. Generic-looking new rules get tagged `[candidate-for-skill]` for manual promotion into the skill.

## Seed — product thinking
- Question belonging before improving: polishing an element that shouldn't exist wastes a round. First-run flows show no past-performance numbers or invented history.
- Every number on every screen derives from one constant; two screens can never disagree.
- Cost/consequence renders at the step where it is decided, never only at review.
- Summaries echo only what the user actually entered. Never invent verifiable claims (discounts, stats, goals).
- Every free-text input gets suggestions to react to; reacting is easier than inventing.
- Inputs with downstream/invisible effects explain themselves inside the component (preview, consequence line).
- Blocked buttons push back: say what's missing and light up the gap; never silently grey.
- Copy names the true actor ("We'll keep posting for X", not "X keeps posting").
- Prefer the product's own vocabulary; renaming for clarity is allowed, but an ambiguous product term becomes a question before renaming.

## Seed — placement & visual
- Judge sizes on rendered output at realistic zoom (72-85%), never by the CSS number; a 2px signal becomes 1px.
- Containment beats pointing: parent color flowing into a dependent panel says "this IS that"; arrows say "this refers to that".
- One accent with exactly two jobs (primary action + selected state); one tint per section topic; state must also read without color.
- Boxes read as clickable: never box non-interactive content; notes must not look like buttons; unreached wizard steps are not buttons.
- Show things as themselves: real faces, product photos, real logos, swatches, live font specimens. Never display an image above native size; never crop a product photo.
- Layout must survive the LONGEST sample data, not the shortest.
- One fixed content width shared by every screen AND any floating bar; reserve the scrollbar gutter; collapsed elements still report count + status.
- User behavior that compensates for the design (zooming every visit) is a defect, not a preference.
- Icons: one drawn set; filled = what a thing IS, outline = what you can DO; never keyboard chars or emoji.
- Warm greys at the same lightness; contrast-check every shipped text/background pair.

## Seed — build & verify
- After every visual change, assert the computed value in the DOM; screenshots prove plausibility, not correctness.
- Build guards refuse to build on: unbalanced comments, images pointing at disk, screens without exactly one content frame. Prove each guard by failing it once.
- Every bug that happens twice becomes an automated check.
- Kill animations before measuring layout; background tabs freeze rAF and refuse video decode; drive clicks by element, not coordinates.
- Motion plays once then stops; idle content never moves; one-shot animation classes are cleaned up; end-state attaches to state, not to the animating class.
- Capture what surrounds the screenshots (app frame, sidebar); a short screen recording beats guessing; diff the mock against the LIVE product for regressions.
- Mobile = an override sheet appended to the same page, never a second diverging file.

## Project lessons
<!-- appended each round; tag generic rules [candidate-for-skill] -->
- This project already has its own design-system reference file (`Design_language_v2.md`, the Pesto scrapbook system) — MASTER.md must be seeded verbatim from it, not inferred from ui-ux-pro-max search or pixels.
- The reference file (`demo_v0.html`) has its own hard product rules that are also data-field-contract items: nothing auto-sends, no authenticated write surface, every generated number traces to the user's KB, source links never empty, ways-in ladder ends in "-" never "nobody found", never a cheap model for anything with the user's name on it.
- [candidate-for-skill] After a large single hand-authored Write of a big HTML file with embedded base64 assets, diff every asset byte-for-byte against its source rather than trusting the write succeeded silently — a handful of characters can flip or get truncated in transcription with zero visible symptom until the browser fails to decode the image. Promote to an automated check the first time it happens, not the second.
- [candidate-for-skill] Inkbleed's `mix-blend-mode:difference` invert trick is safe by design ONLY for a true hero/marketing headline that has supporting restatement nearby (subhead, paragraph). Applying it to a functional page heading (a detail-page title, a section label a user needs to read immediately) makes that heading invisible-by-default until the ink sweeps under it — a real Krug 3-second-glance-test failure, not just a taste call. When hero-compose's UI-perfecter role is invoked on a NON-hero screen, keep the invert mechanic off the actual functional heading text and use the canvas as pure ambient decoration instead.
- Background/non-focused automated browser tabs set `document.hidden=true`, which freezes `requestAnimationFrame` loops (count-up animations, etc.) mid-value. Don't mistake a frozen mid-count display for a data bug — check the underlying `data-*` source attributes directly; they're the ground truth, the animated display is cosmetic.
- [candidate-for-skill] A count rendered as prose ("9 chunks stored") and the rows it describes will drift the moment either changes. Compute the count from the rendered collection instead of carrying the string, so the two literally cannot disagree. Cheaper than a test.
- [candidate-for-skill] A decorative element pinned near a heading with a negative offset (tape, sticker, badge) must be positioned against the text's CAP HEIGHT, not the line box. A 14px and a 20px heading need different offsets for the same visual gap, so an offset tuned on one size silently covers glyphs at the other. Assert `tapeBottom <= textTop` rather than eyeballing it.
- Setting a default that contradicts copy elsewhere is a product change, not a settings change. Making the hunt on-demand by default falsified "It hunts every morning" on the welcome screen and "Tomorrow this refreshes before your coffee" in the day-1 brief. Fix the copy in the same edit or the product tells two stories.
- Timers started inside a screen that the user can leave (a simulated parse, a staged scan) must null-check their target before writing to it. A linear demo never exposes this; a scripted walk-through does, in the console, instantly.
- A vertical budget written from estimates is a hypothesis. Measure the built regions and correct the spec's numbers rather than the other way round: the job-kit left column was 994px against an estimated floor of 400, and only the measurement caught the primary action falling below the fold.
- [candidate-for-skill] An effect with a bright leading edge (ink bloom, glow, sweep) sets its own opacity ceiling. Solve for it: composite the ramp's brightest colour over the surface at each candidate opacity, compute contrast against the text, and take the highest value that still clears the floor. Then write the number and its derivation into the CSS comment, so the next person cannot "just bump it up a bit".
- A visual effect that needs a dark surface is a scoping decision, not a styling one. Scope it ("this effect is dark mode only"), give it its own dark container, and make the container's darkness a build guard. Retinting the effect to suit a light surface is the other answer, and it changes what the effect IS.
- When one screen grows two different disclosure widgets for the same job ("show the quiet thing"), collapse them onto one component. Two patterns for one idea is the clutter, not the widgets themselves.
