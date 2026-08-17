# Content inventory — data-field contract (captured live from demo_v0.html at localhost:8765)

This is the contract every later phase checks against. Nothing here may be dropped in `demo_scrapbook.html`; renaming/regrouping/restyling is free.

## Current dark-glass tokens (being replaced wholesale by Design_language_v2.md)
```
--bg:#0A0D18  --text:#E9ECF5  --muted:#98A1B6  --faint:#5F6880
--glass:rgba(255,255,255,.045)  --glass-hi:rgba(255,255,255,.08)
--edge:rgba(255,255,255,.07)  --edge-soft:rgba(255,255,255,.045)
--accent:#8B9BFF  --accent-deep:#5E72E4  --good:#4ADE9C  --warn:#F5C36B  --bad:#F08080  --cyan:#67E8F9
--r:14px  --r-sm:10px
```

## Corrected finding (not a bug)
Today queue's score ring briefly shows a smaller number than the true score (e.g. 17 vs 87) purely because `animateCounts()` runs a 700ms count-up animation on every `go('today'|'job')` call; DOM-verified both `.score[data-score]` and `.cnt[data-n]` read the true value (87) immediately, only the visible on-screen count lags during the animation. Not a data mismatch. Preserve the count-up animation in the rebuild.

---

## Screen: Welcome / hero
**Bones** (`.welcome-grid`, parent 980x310): `.ob-copy` 53.9% width, 100% height, bleeds left, no padding. `.heroframe` 40.6% width, 94% height, bleeds right, no padding. **Confirms painpoint: video column is only 40.6% of the hero width** — hero-compose's video-integration.md wants this far larger (~54vw+), bled to the edge.

**Copy (verbatim):**
- Heading: "Your job hunt, run like an operating system."
- Subhead: "It hunts every morning, explains every score, and preps every application. You press every send."
- Trust list (3 items, checkmark icon each): "runs on your laptop — nothing leaves it" / "never sends anything for you" / "never hides a job without a reason you can read"
- CTA button: "Set up — about 3 minutes"
- App-window frame title bar: "job seeker os — the morning hunt, live"
- Reel scene 1: `"product roles in Bangalore, 25L+, no service companies"` -> chips role/where/pay/exclude -> verdict line "you speak, it compiles — nothing runs unseen"
- Reel scene 2: scan rows (Naukri/Indeed/Glassdoor "6 found", 92 company boards "5 found", Gmail alerts "2 found") -> verdict "every morning, every board, filtered with reasons"
- Reel scene 3: hit card (Razorpay logo, "PM — Payments · Razorpay", "resume + referral paths + coaching, ready", score "87") -> verdict "it prepares everything · you press every send"
- Caption under reel: "the pitch, in 12 seconds"
- Real mp4 (`promo/out/jobseeker-os-promo.mp4`) takes over from the coded reel once it can play through; caption/step-dots hide when it does.
- Demo-mode switcher (bottom right, decorative/out of scope for the product itself): DEMO / Day 1 / Returning

**Assets:** avatar SVG (64px) top-left of copy column. Background ambient ombient video (Pexels) behind the reel scenes when motion isn't reduced.

---

## Screen: Onboarding step 1 — Profile
**Bones** (`#ob-stage`, parent 560x602): step label 100%w/2.7%h · H2 100%w/4.1%h · lead para 100%w/6.6%h · avatar block `.ob-av` 100%w/32.4%h · form fields block 58.9%w/33.7%h (NOT full width — leaves 41% empty on the right, a placement gap worth fixing in the redesign) · nav row 100%w/5.3%h.

**Copy:** step label "1 of 5 · Profile". Heading "Who are the resumes for?" Lead: "Name and email go on the resume header. College powers the alumni way-in. The avatar fronts your morning brief."
**Avatar customization rows:** Skin (4 swatches), Hair (4: crop/curly/long/bun, labels C/U/L/B), Glasses (3: none/round/rect, labels –/○/▭), Shirt (4 swatches). [Mood/mouth exists in data model (MOUTHS array: smile/grin/flat) but is NOT rendered as a swatch row in this step — profile screen (main app) shows Mood as a 5th row; onboarding step 1 only shows 4 rows. Flag: intentional simplification for onboarding brevity or an omission? Preserve as-is per data-field contract — don't add a 5th row here that the original doesn't have.]
**Fields:** Name (prefilled "Abhinav") · Email (prefilled "abhinav@example.com") · College (prefilled "NIT Surathkal", helper: "used to find alumni at target companies")
**Nav:** Back / "Next — knowledge base"

---

## Screen: Onboarding step 2 — Knowledge base
**Copy:** step label "2 of 5 · Knowledge base". Heading "Drop your resume. Review what it found." Lead: "It parses your documents into fact-chunks. You edit or remove each one before anything is saved — resumes can only ever use what survives your review."
**Parse state (after ~1.6s simulated delay):** success line "parsed 3 chunks — only facts found in the document, nothing invented"
**3 parsed chunks, each with type badge "WORK", title, description, "remove" action:**
1. "UPI autopay — 40k merchants" / "Shipped UPI mandate flows; verified metric: 40k merchants."
2. "Checkout PO rotation, 4 pods" / "Acting product owner; weekly experiment reviews across 4 pods."
3. "Team scope — 4 direct reports" / "Led a squad of 4 engineers through two release cycles."
**Nav:** Back / "Save 3 chunks — next" (disabled until parse completes)

---

## Screen: Onboarding step 3 — Goal
**Copy:** step label "3 of 5 · The goal". Heading "What are you hunting?" Lead: "Say it like you'd tell a friend. It becomes filters you can see and edit — no search runs that you haven't seen."
**Typed example sentence (animates character by character):** "find product and dev roles in Bangalore, 25L+, no service companies, startups preferred"
**Resulting chips (5, matches Today's CHIPS data exactly — single source of truth):** role: product + dev · where: Bangalore · remote-IN · pay: ₹25L+ · exclude: service companies · prefer: startups
**Confirmation note (appears after chips animate in):** "That's how it read you. Tap ✕ on any chip to fix it."
**Nav:** Back / "Looks right — next" (disabled until typing + chip animation completes)

---

## Screen: Onboarding step 4 — First hunt
**Copy:** step label "4 of 5 · First hunt". Heading "Hunting…" Lead: "One action: fetch everything, filter at the door, score what survives. Every exclusion is logged with a reason."
**4 source rows, each animates queued -> scanning -> done with a found count:**
1. Naukri · Indeed · Glassdoor / "via JobSpy" / 6 found
2. Greenhouse · Lever · Ashby · SmartRecruiters / "92 company boards" / 5 found
3. Your Gmail job alerts / "read-only, your own inbox" / 2 found
4. Funded-company + YC feeds / "fresh startups" / 1 found
**CTA (appears after last row completes):** "See the queue" -> lands on Today (day-1 mode)

---

## Screen: Today (returning-user brief shown; day-1 brief differs, see below)
**Bones:** `.today-grid` is a single 100%x100% container (internal grid columns not sub-measured at this pass — command bar + queue + right rail, already confirmed visually as 3 stacked/grid zones: command bar row, queue column, right rail column).
**Command bar:** placeholder "Tell it what to hunt — \"product roles in Bangalore, 25L+, no service companies\"" · Compile button · helper line "Your sentence becomes editable chips before anything runs. Nothing executes invisibly."
**Active chips (5, same data as onboarding step 3):** role: product + dev · where: Bangalore · remote-IN · pay: ₹25L+ · exclude: service companies · prefer: startups · "+ filter" button
**Queue header:** "Worth your time" / "ranked by fit · every score explains itself"
**4 job rows (JOBS data — every field is a distinct data point):**
1. Product Manager — Payments · Razorpay · Bengaluru, hybrid · ₹28–35L · source Naukri · score 87 · tag "startup" · fac "skills 26/30 · sim 21/25 · pref 12/15 · keys 14/15 · fit 14/15" · why: "here because: payments + PM keywords · matches your \"startups preferred\" chip · verified live 2d ago"
2. Senior Backend Engineer · CRED · Bengaluru, onsite · ₹30–38L · source careers page · score 82 · fac "skills 25/30 · sim 19/25 · pref 12/15 · keys 13/15 · fit 13/15" · why: "here because: 4-yr band fits · your Go + Postgres chunks cover 5 of 6 required skills"
3. Product Manager, Growth · Meesho · Bengaluru, hybrid · ₹26–32L · source "your Gmail alert" · score 78 · fac "skills 23/30 · sim 20/25 · pref 10/15 · keys 12/15 · fit 13/15" · why: "here because: arrived in your own LinkedIn alert this morning · growth-PM keywords match your goal"
4. Full-stack Engineer, Platform · Postman · Remote, India · ₹27–33L · source Lever · score 74 · fac "skills 22/30 · sim 18/25 · pref 11/15 · keys 11/15 · fit 12/15" · why: "here because: remote-India matches your \"where\" chip · platform work overlaps your API-tooling chunks"
**Right rail — This morning (returning):** "Morning, Abhinav. 21 new overnight · 4 worth your time · 5 filtered with reasons · 1 bump due." (day-1 variant: "First queue done. 14 roles across 9 boards · 4 worth your time · 5 filtered with reasons. Tomorrow this refreshes before your coffee.")
**Right rail — Due today:** "One bump is due · CRED, quiet 5 days · draft ready, 184 chars · your one and only follow-up" · button "Review in tracker" (hidden entirely in day-1 mode)
**Right rail — Filtered out · 5, with reasons** (each row: company, reason, "unhide" action):
1. TalentBridge — "agency repost — 96% match of the Razorpay JD, employer stripped"
2. Infowiz — "your chip: no service companies"
3. GrowthKart — "ghost job — posted 3× in 90 days"
4. Zylo Labs — "dead link — removed 41 days ago"
5. DelhiverEase — "asks 9+ yrs, your band is 2–5"
**Right rail — Sources · last hunt 07:12:** JobSpy boards / 92 company boards / Your Gmail alerts / Startup feeds

---

## Screen: Job kit (detail)
**Bones** (`#scr-job`, parent 973x918): back button 5.2%w/2%h · `.kit-top` 100%w/5.3%h (**Inkbleed target — flat background, title-led, no video/photo, confirmed candidate**) · `.kit-tags` 100%w/2%h, 52px left padding · `.cols` 100%w/83.9%h (two-column: resume panel + right-rail panel).
**Header (`.kit-top`):** job title "Product Manager — Payments" · meta "Razorpay · Bengaluru, hybrid · ₹28–35L · Naukri ↗" · score "87" / "fit score" label
**Tags:** "startup" · "live · posted 2d ago" · "also on careers page"
**Resume panel header:** "Resume — every line traces to your knowledge base"
**4 bullets (2 accepted, 2 rejected — the rejection mechanic is a hard product rule, must survive exactly):**
1. ACCEPTED: "Shipped UPI mandate flows used by 40k merchants, cutting drop-off at the approval step." — traces to "KB #3 · \"UPI autopay — verified metric: 40k merchants\""
2. ACCEPTED: "Ran weekly experiment reviews across 4 pods as acting product owner for checkout." — traces to "KB #7 · \"checkout PO rotation, 4 pods\""
3. REJECTED (struck through): "Improved payment success rate by 12%" — reason: "rejected — no verified number for success rate in your KB. Add it with proof or it never appears."
4. REJECTED (struck through): "Led a team of 12 engineers" — reason: "rejected — your KB says 4. The honest number is the stronger story."
**Actions:** "Generate PDF" (primary) · "Edit bullets" (secondary) · helper "one page · ATS-safe · verified by reading the PDF back"
**Coaching card (gated: startup-type roles only):** header "Coaching — shows only on startup-type roles". Body: "They'll ask why you've never owned a payments P&L. Lead with the 40k-merchant mandate story — payments-adjacent ownership, and the approval-step insight is your hook." + "If you want this badly: a one-page teardown of Razorpay's mandate UX vs PhonePe's takes one evening and proves you think in their domain. Optional, never required."
**Right rail — Why 87 (5-factor breakdown, exact weights are a hard product rule):**
- Required skills · 30% — 26/30
- Profile similarity · 25% — 21/25
- Preferred skills · 15% — 12/15
- Keywords · 15% — 14/15
- Your preferences · 15% — 14/15
**Right rail — Ways in (5 items, fallback ladder ending in "—" is a hard product rule):**
1. Priya S. — Recruiter, Product · priya@razorpay.com · "verified" · action "Copy email"
2. Arjun M. — Group PM, Payments · a.mehta@razorpay.com · "pattern guess, labeled" · action "Copy email"
3. Alumni at Razorpay · "3 from your college · LinkedIn search, opens in your browser" · action "Open ↗"
4. PMs in this exact role · "LinkedIn search, opens in your browser" · action "Open ↗"
5. Founder / early team · "no verified path found — shown as is, never faked" · action "—" (no action, by design)
**Drafted opener (copy-only, hard product rule):** "Hi Priya — saw the Payments PM opening. I shipped UPI mandate flows used by 40k merchants, and Razorpay's approval-step drop-off is a problem I've worked on from the other side. 10 minutes this week?" · helper "drafted from your verified KB only · you send it, never us" · action "Copy"

---

## Screen: Tracker (kanban)
**Copy:** heading "Tracker" · lead "Drag cards as things move. One bump ever, ≤200 characters, after 4–5 quiet days. Reply rates come from your own timestamps."
**Reply-rate stats (3, exact numbers are a hard product rule — must trace to underlying counts):**
- 41% Referral intros — "7 of 17 · median 2.1 days"
- 24% Direct email — "6 of 25 · median 3.4 days"
- 9% Portal applies — "3 of 34 · median 9 days"
**4 columns (exact names/order are a hard product rule):**
- Applied (2 cards): "PM, Growth" / Meesho · via portal · "day 3 · bump unlocks day 4–5" — and "SDE II" / Flipkart · via Naukri · "applied yesterday"
- In talks (1 card, amber bump-due edge): "Senior Backend Engineer" / CRED · via direct email · "quiet 5d · bump due" · action "Review bump"
- Interview (1 card): "PM, Payments" / Razorpay · via referral (Priya S.) · "recruiter screen · Thu 11:00"
- Offer (1 card, green edge): "Full-stack Engineer" / Postman · via referral · "panel done · awaiting numbers"
**Paste-a-reply box:** helper "classification is a suggestion — you confirm every move" · action "Classify"

---

## Screen: Knowledge base (main)
**Copy:** heading "Knowledge base" · lead "The only source resumes and outreach can draw from. No match here, no claim there — that's the deal. 9 chunks stored." (**9 total = must equal actual chunk row count on this screen; verify at build time, don't just carry the string**)
**Search:** "Search by meaning" input · "Add item" action
**Search results (3 shown, each with type badge, title, description, tag list, similarity score, Delete action):**
1. work · "Billing service migration to Go" · "Rebuilt the billing pipeline as Go services, retiring the PHP monolith path." · tags "Go · Postgres · gRPC" · 0.81
2. work · "UPI autopay — 40k merchants" · "Shipped UPI mandate flows; verified metric: 40k merchants live." · tags "payments · UPI · product" · 0.74
3. project · "API-tooling side project" · "CLI that generates typed API clients from OpenAPI specs." · tags "TypeScript · OpenAPI" · 0.69
**All chunks section (3 more shown, no similarity score, still Delete action):**
1. work · "Checkout PO rotation, 4 pods" · "Acting product owner for checkout; weekly experiment reviews across 4 pods." · tags "product · experimentation"
2. work · "Team scope — 4 direct reports" · "Led a squad of 4 engineers through two release cycles." · tags "leadership"
3. edu · "B.Tech, NIT Surathkal" · "Computer Science, 2019." · tag "used for alumni search"
**Drop zone:** "Drop a resume or project doc · pdf, docx, txt, md — parsed into chunks you review before anything is saved"
(Note: 6 chunks are visibly rendered here — 3 "search results" + 3 "all chunks" — against a stated total of "9 chunks stored." The other 3 are presumably the ones captured during onboarding step 2. Not a contradiction, just not all rendered in one place; preserve the "9 chunks stored" string as-is, it's descriptive of total KB size not a literal visible row count.)

---

## Screen: Profile
**Copy:** heading "Profile" · lead "Who the resumes are for, and the face the morning brief wears."
**Avatar customization (5 rows here, vs 4 in onboarding step 1 — Mood is the 5th, present only on this full Profile screen):** Skin (swatches) · Hair (C/U/L/B labels) · Glasses (–/○/▭ labels) · Shirt (swatches) · Mood ()/D/– labels)
**Fields:** Name · Email (helper: "goes on the resume header, nowhere else") · College (helper: "used to find alumni at target companies") · Experience band (helper: "drives the seniority filter") · Role families

---

## Screen: Settings
**Copy:** heading "Settings" · lead "Sources, filters, and the brain. Filters run at ingestion — the wrong jobs never even get stored."
**Sources section (4 toggleable rows):**
1. "Naukri · Indeed · Glassdoor" — "via JobSpy — the India coverage"
2. "Greenhouse · Lever · Ashby · SmartRecruiters" — "90+ public company boards · add any company by name"
3. "Gmail job alerts" — "reads your own LinkedIn alert emails · read-only, never sends"
4. "Funded-company + YC feeds" — "fresh startups before they reach aggregators"
**The brain section (2 rows):**
1. "Claude" — "everything carrying your name runs on the good model — swappable in one file" — state: active
2. "Quality flags" — "agency reposts, ghost jobs, dead links — flagged with reasons, never hidden" — state: always on

---

## Avatar system (functional, must be preserved exactly, just restyled)
`avatarSVG(a, size, blink)` generates a layered SVG: base circle bg, shirt shape (color from SHIRTS array), face ellipse + ears (color from SKINS array), hair (4 variants: crop/curly/long/bun, each different path/shape group), eyebrows, eyes (with optional blink keyframe animation `avblink` — 4.2s cycle, scaleY squash), glasses (3 variants: none/round/rect), mouth (3 variants: smile/grin/flat). Used at 3 sizes: 26px (nav sidebar), 38px (morning brief), 64/84-106px (onboarding/profile hero size). Blink animation respects `prefers-reduced-motion`.

## Real logos (must stay — data URIs already embedded, only restyle their containers)
Razorpay, CRED, Meesho, Postman, Naukri, Indeed, Glassdoor, Greenhouse, Lever, Ashby, SmartRecruiters, Gmail, LinkedIn, YC — all base64 PNG, embedded inline, offline-safe already.

## Hard product rules (carried as invariants, restated from HANDOFF.md / PLAN docs — these are data-field-contract items, not just prose)
1. Nothing is ever sent automatically — every send-shaped action across the file is copy-only ("Copy email", "Copy" on the opener) or requires an explicit click ("Review bump", drag-and-drop in tracker).
2. No authenticated write surface — nothing in this file simulates logging into a third-party account.
3. Never drop a job on a quality signal — always shown in "Filtered out, with reasons" + unhide action, never silently gone.
4. Every generated number traces to the KB — resume bullets either trace to a KB chunk or are rejected with a stated reason.
5. Job-post source link never empty — every job row and detail page shows a named source.
6. Ways-in ladder ends in "—", never "nobody found" — see Founder/early team row above.
7. "Claude" stated explicitly as the model for anything carrying the user's name (Settings > The brain).

---

# Round 2 deltas to the data-field contract (2026-08-16)

Nothing above was dropped. This section records where fields MOVED, and the fields round 2 added.

## Moved
- **Knowledge base screen -> Profile screen.** Every chunk, its type badge, title, description, tag list,
  similarity score and Delete action survives, on Profile. The standalone `scr-kb` route is gone.
- **Search results + All chunks -> one list.** Search filters the single list in place. The three chunks that
  carried a similarity score still show it, and only when a search is active, which is exactly what the
  two-panel version meant. No similarity score was invented for the three that never had one.
- **"9 chunks stored" -> a live count badge.** The badge is computed from the rendered rows and currently
  reads 6, which is the number of chunk rows that have ever existed on this screen. The old string asserted
  9 against 6 visible rows; the number now cannot disagree with the list.
- **Per-row 5-factor string (`fac`) -> off the Today queue.** Preserved on each row's score cell as
  `data-fac` and as its `title`, and rendered in full on the job kit's Why-87 expand.
- **Filtered out (5 rows + reasons + unhide) -> a collapsed drawer** at the foot of the Today queue column.
  All five rows, reasons and unhide actions intact.
- **"Due today" card -> a line inside "This morning".** Same words, same "Review in tracker" button, one card
  instead of two. Still absent in day-1 mode.
- **Coaching card -> job kit LEFT column.** Same two paragraphs, same startup-only gating note.
- **Why 87 five-factor table -> behind an expand**, with a one-line summary always visible above it.

## Changed (a default made two lines untrue, so the lines changed)
- Welcome subhead: "It hunts every morning, explains every score..." -> "It hunts when you ask, explains
  every score...".
- Day-1 brief tail: "Tomorrow this refreshes before your coffee." -> "Hunt again whenever you want, or switch
  on the daily hunt in settings."
- Reel scene 2 verdict: "every morning, every board, filtered with reasons" -> "every board, every hunt,
  filtered with reasons".
- Returning-user brief is unchanged ("21 new overnight"), which stays true for a user who switched daily on.

## Added
**Profile:** uploaded-CV row (filename, "3 of your chunks came from this file, and generated CVs mirror its
layout", Replace action) · chunk count badge · search field · Add-a-chunk action and its input (paste text,
link, GitHub repo, case study) · per-field "saved" marker · Experience band and Role families now also appear
in onboarding step 1.

**Job kit:** the traceability rule, verbatim ("Every bullet is built from something already in your knowledge
base and traced back to it. Anything the model cannot trace, and any number it invents, is thrown away before
the page is made.") · template row ("Template: mirrors resume_abhinav.pdf", "your layout, not a house style")
· ATS verdict naming the specific problem, plus a two-option layout choice with "Keep my layout" preselected
and a helper stating neither silent override nor silent mangling · per-bullet "Steer this line" prompt control
on both accepted bullets · "Add proof in your chunks" escape path on both rejected bullets · Claude
pre-delivery read-back line · Why-87 one-line summary.

**Today:** drawer summary "Show filtered (5), with reasons" and its note.

**Onboarding step 3, Connections (new screen):** Claude row (marked required) · four source rows with toggles,
same names and sublines as Settings · Gmail row stating "read only. It can never send from your account." ·
footer stating hard rule 2 at the point reach is granted.

**Onboarding step 4 + Settings, "When it runs":** "Hunt now, whenever you ask" (always on) and "Also hunt
daily at 07:00" (toggle, default off). Onboarding sets them, Settings edits them, and the two lists match.

**Nudges (three, each proposes and never executes):** "CV ready. Want to pick a way in next?" / Show ways in ·
"Opener copied. Log it in the tracker so the reply clock starts?" / Log it in Applied · "This reads like an
interview invite. Move the CRED card to Interview?" / Move the card. Every one pairs with "Not now".
