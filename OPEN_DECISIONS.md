# OPEN DECISIONS

Kept separate so nothing here gets silently assumed during the build. Anything not answered blocks the phase named next to it.

**Answered and closed** items move to the bottom, with their answer, so the record shows what was decided rather than what was left out.

---

## A. Still open

**Nothing here blocks starting B1.** Two minor items, both with a default already chosen so the build does not stall waiting.

### A1. Feedback controls on AI-assisted content — decide by B5

Thumbs up and down on resume bullets, the coaching card, and the opener. Deferred in round 2 as a new feature rather than a redesign, and still deferred. It adds a data field the contract does not have.

**Default if unanswered:** not in v1. Revisit once real generated CVs exist and you can tell whether the signal would be useful.

### A2. `fpdf2` licence — decide at packaging, not before

LGPL 3.0. Fine imported as a library, which is what we do. Only carries obligations if you ship a bundled single-file binary.

**Default if unanswered:** no action. Flagged so packaging does not discover it.

---

## B. Answered by defaults, override any time

| Item | Default taken | Why |
|---|---|---|
| Embedding model, 130MB | downloaded on first run, not bundled | keeps the install small; needs internet once, which the first hunt needs anyway |
| Distribution | `uv` plus a release zip, no npm | npm adds a runtime nobody needs for a Python app. Reconsider only if you want npm for discoverability. |
| Promo video | ships. `promo/out/jobseeker-os-promo.mp4` exists, confirmed on disk. | `promo/node_modules` (463MB) is build tooling and does not ship |
| Alfred memory surface | v1.1, alongside Alfred | the surface is meaningless before the agent exists |

---

## C. Answered and closed

| Question | Answer | When |
|---|---|---|
| Company seed list | **Both.** Ship a curated list (Indian startups, funded companies, YC) as the default, and let the user add any company by name and have its board discovered. | 2026-08-17 |
| Dev and PM: one list or two lanes | **One ranked list**, mixing both role families. The fit score is the same formula across families, so ranking them together is honest. This is what the demo already shows. Closes PLAN v1.0 §8. | 2026-08-17 |
| What "global" means | **Remote, with relocation as its own separate chip.** Global means any company anywhere hiring remote from India. A distinct "open to relocation" chip adds onsite-abroad roles. Closes PLAN v1.0 §8. | 2026-08-17 |
| Welcome trust line | **"Your job search lives on your laptop. Only the words we write for you go to Claude."** Replaces "runs on your laptop, nothing leaves it". | 2026-08-17 |
| JobSpy key | **None required.** MIT, free, no account. Scrapes from the user's own machine. | 2026-08-17 |
| Anthropic API key required? | **No.** Two backends behind one seam: Claude Code CLI if present (free with Pro or Max), Anthropic SDK if a key is set. Detected at runtime. | 2026-08-17 |
| Gmail | **Stays in v1.** IMAP with an app password as the default, bring-your-own OAuth client as the advanced option. No Google verification and no CASA audit needed, because we never publish a shared OAuth app. My earlier "cut it" call was wrong and assumed a hosted app. | 2026-08-17 |
| Job sources | **Tiered.** ATS public JSON APIs are the free, keyless, stable backbone. JobSpy second, allowed to fail visibly. Paid scraping API third, off by default, user's own key. | 2026-08-17 |
| Does data leaving for generation matter? | **No.** JD and KB chunks reaching Claude is acceptable. Copy still needs rewording, see B1. | 2026-08-17 |
| Open source | Yes. Changes nothing about Claude usage (each user runs it locally with their own login) and makes copying `unemployed` **worse**, since redistribution is what an unlicensed work does not permit. | 2026-08-17 |
| Deployment model | Local-first, one install per user, `user_id` seam from day one | 2026-08-17 |
| Alfred autonomy ceiling | L2. Fills the form, stops at submit. `submit_application` never exists as a tool. | 2026-08-17 |
| Alfred base model | `claude-sonnet-5`, escalating to `claude-opus-5` for artifacts and judgment | 2026-08-17 |
| Haiku in the talk path | Dropped | 2026-08-17 |
| Frontend framework | None. Vanilla ES modules, no build step, ported from the demo. | 2026-08-17 |
| Backend stack | Python, FastAPI, SQLite, local embeddings | 2026-08-17 |
| Scan rhythm | On demand by default, daily as an opt-in toggle | 2026-08-16 |
| Profile save model | Auto-save with a visible marker, no Save button | 2026-08-16 |
| ATS demo state | Show the conflict, user picks, their layout preselected | 2026-08-16 |
| Coaching card position | Job kit left column | 2026-08-16 |
| Knowledge base location | Merged into Profile. Nav is four items. | 2026-08-16 |
| Inkbleed | Dark mode only, original coloured ramp, canvas opacity capped at .45 | 2026-08-17 |
