# QA round 1 — full run findings

**Date:** 2026-08-17
**Build:** commit `3641638` plus the logo change, run on Windows 11, Python 3.12, Claude Code CLI backend, both optional extras installed (`embeddings`, `aggregators`).
**Method:** first-run walkthrough in Chrome from an empty database, driven as a real user. Every claim below was checked twice: once on screen, once against the API or the database. Nothing here was fixed. This is the record only.

**What was asked for:** remote Product Manager roles, Pune or Bangalore, 25 LPA or more, startup or MNC, up to 4 years of experience, nothing posted more than 5 days ago.

**What actually happened:** the CV upload produced nothing, the first hunt killed the server, and the queue that eventually appeared honoured 2 of the 6 criteria.

---

## Blockers

### B1. Uploading a CV produces nothing, and says nothing
**Where:** `app/ai/parse.py:69`, `app/services/resume_intake.py:216`, `web/js/screens/onboarding.js:239`

Drop a real CV on onboarding step 2. It says "Reading … on this machine", then the drop zone empties itself. No chunks, no error, no retry, and the upload control is gone from the page. The counter still reads `0 chunks saved so far`.

Root cause, from the captured model reply: the prompt asks for `kind` / `title` / `body` / `tech`, and the model returns the same facts under `fact` / `source` instead.

```json
{"chunks": [{"fact": "Grew daily orders from 200 to 3000 within 30 days.",
             "source": "ACME Corp, Product Manager 2024-2025"}]}
```

`parse.py:69` skips any chunk with an empty `title`, so all of them are dropped. They are dropped by that filter rather than by the grounding check, so they never reach the `dropped` list either, and `note` stays empty. Reproduced three times, twice from the UI and once against the API directly. `proposed: 0, dropped: 0, note: ""` every time.

Two separate defects sit here:
1. The parser accepts one schema and the model answers in another, with no tolerance and no complaint.
2. `onboarding.js:239` renders an empty string when `proposed` is empty, which destroys the drop zone. The failure path that was designed for this (`resume_intake.py:220`, "you can add chunks by hand") only fires on an exception, and this is not one.

**Severity:** the knowledge base is the foundation of every generated CV. The product's first real action fails silently.

### B2. Running the first hunt kills the server
**Where:** the `POST` hunt path, observed from the UI

Onboarding step 5 starts the hunt automatically. The three sources show "scanning", and about 90 seconds later the server process exits with code 3 and no traceback. No jobs are written, `ingestion_runs` stays empty, and the browser sits on "HUNTING…" until it eventually shows "Could not reach the app on your own machine. Is it still running?"

The pipeline itself is fine. Running the same hunt in-process completed cleanly: **4,485 fetched, 1,085 duplicates, 18 kept, 3,382 filtered, 18 scored**. So this is the server process dying under the request, not the hunt logic. Most likely a native-library abort (torch or a JobSpy dependency) inside the request thread; the embedding model is loaded twice during a hunt.

**Severity:** the one action the whole product is built around cannot be run from the product.

---

## High

### H1. The goal compiler silently drops most of what you asked for
Typed: *"Remote product manager roles in Pune or Bangalore, 25L+, startups or MNCs, up to 4 years experience, posted in the last 5 days"*

Compiled to three chips: `role: product`, `where: Bengaluru · remote-IN`, `pay: ₹25L+`.

Dropped without a word: **Pune**, **up to 4 years**, **posted in the last 5 days**, **startup or MNC**. Four of six criteria, one of them halved.

The screen then says "That is how it read you. Tap × on any chip to fix it." You can only remove chips. There is no way to add the thing it missed, so a dropped criterion cannot be recovered on that screen. The product promise is "no search runs that you have not seen", and this is the opposite: it runs a search you did not ask for while showing you a summary that looks complete.

### H2. A job posting with no listed skills gets 45 of 100 points for free
**Where:** `matches.factors` for job 567

The top result was a **Program Manager** role at Meesho, scoring 69, ranked above every genuine Product Manager role in the list. Its factor breakdown:

| Factor | Weight | Points |
|---|---|---|
| Required skills | 30 | **30 / 30** |
| Profile similarity | 25 | 19 / 25 |
| Preferred skills | 15 | **15 / 15** |
| Keywords | 15 | 0 / 15 |
| Your preferences | 15 | 5 / 15 |

The stored factor carries its own explanation: `"note": "the posting names no required skills"`. It awards full marks anyway. A posting that lists nothing scores better than a posting that lists requirements you partly meet, and the UI shows a full pink bar reading "30 / 30" with the note nowhere on screen.

This single rule is why the least relevant job in the list is at the top of it.

### H3. The seniority promise is broken on screen
Onboarding step 1 states: *"Your band and role families set the seniority filter, so nothing wildly senior or junior reaches the queue."* The band was set to 3 years.

In the queue of 18: **Staff Product Manager** (Freshworks, ranked 2nd), **Director Product - Lending** (Paytm), **Staff Platform Manager** (Airbnb), and five separate **Senior Product Manager** roles. These are 8 to 15 year roles.

### H4. Stale jobs are surfaced, and staleness is presented as a match
Asked for nothing older than 5 days. Of the 18 surfaced: 27d, 24d, 20d, 17d, 16d, 13d, 9d, 6d, 6d, 6d and a 40d. Only 5 of 18 are within 5 days.

Worse, the top row's reason line reads:

> here because: matches your chips: city Bengaluru **· posted 6d ago**

It is citing a 6-day-old posting as a reason to look at it, on a search that asked for 5 days.

### H5. The fact-checker rejects facts that are in the knowledge base
**Where:** `app/services/verify.py`, `verify_bullet`

Two generated bullets were struck through as unverified:

> ✕ REJECTED · no verified number for **30 clients** in your knowledge base. Add it with proof or it never appears.
> ✕ REJECTED · no verified number for **1,000 interviews** in your knowledge base.

The knowledge base chunk says, verbatim: *"running 1,000+ AI voice interviews at once. Converted 30+ paying clients from 100+ recruiter signups."*

Both facts are there. Confirmed at the function level: `extract_claims` returns `30 clients` for the bullet **and** for the chunk, yet `verify_bullet` reports it unsupported. The claim index built from the source text does not match what extraction produces from the bullet, because the source reads "30+ **paying** clients" and the adjective sits between the number and the noun.

The user-facing consequence is worse than a hallucination: the product deletes true, provable achievements from your CV and instructs you to go and prove something you already proved.

### H6. A source that refused the request is reported as healthy
The hunt log shows:

```
JobSpy:Glassdoor - Glassdoor: bad response status code: 403
JobSpy:Naukri   - Naukri API response status code 406 - {"message":"recaptcha required"}
```

The API reports that same source group as `status: "ok"`, `error: null`, and the Today rail shows **Naukri · 2 kept ·** with a green dot. Two of that group's three boards refused outright; only Indeed answered. Naukri is the single most important board for these roles, and the product says it is fine.

### H7. The very first page load renders a blank screen
First navigation to the app after startup produced a blank cream page. No page errors in the console, `#ob` and `#app` both without their `on` class, all five screen containers empty. `boot()` in `app.js:86` had not reached either branch, and the `catch` that exists for this did not fire either. Reload fixed it and it did not recur.

For a product whose entire first impression is one local URL, a blank page with no error and no retry is the worst possible failure.

### H8. The brain says CONNECTED without ever testing a call
Onboarding step 3 shows **Claude · Claude Code CLI — CONNECTED** in green. The check only confirms the binary exists on PATH. During this run one real call failed with `'project' is not recognized as an internal or external command`, which is cmd.exe reading a shell metacharacter out of an argument. Intermittent, seen once, not the cause of B1, but it proves the badge is asserting something it never verified.

---

## Medium

### M1. Invented method detail passes the traceability gate
Generated and accepted:

> Lifted trial-to-paid conversion from 29-30% to 35-36% at Predis.ai by pre-generating on-brand posts at signup, **a pricing-adjacent activation lever tied directly to perceived product value**

> Raised the share of new users creating 3+ posts from 40% to 65%, **using customer behaviour data to redesign first-run experience and demo-quality first impression**

Neither bolded clause is in the knowledge base. The numbers are real, so the check passes. The gate only guards numbers, which means the *what* is verified and the *how* is free. In a CV, an invented "how" is the thing an interviewer asks about.

### M2. The pay filter cannot be enforced and does not say so
16 of the 18 surfaced jobs read `pay not stated`. The chip says `pay: ₹25L+`. A filter that cannot be applied to 89% of the list is presented identically to one that was applied. Nothing tells the user the floor was unenforceable for a given row.

### M3. Pay formatting
PhonePe's row renders `INR 150 l`. Lowercase unit, no symbol, and inconsistent with `₹25L+` used on the chip two inches above it.

### M4. The ATS check contradicts the app's own measurement
On upload the app recorded: *"Your CV is two columns. Many parsers flatten the two into one stream, which scrambles the order."* The job kit then says: **"ATS check found nothing to fix. Everything else parses fine."** Confirmed at the function level: the measured problem is passed to the model, the model returns `problem: None`, and the measured finding is discarded rather than shown. Deterministic evidence loses to a model opinion.

### M5. Experience band and role families are unvalidated free text
Both are plain text inputs. "3 years" was accepted against a placeholder of "2-5 years · mid". Nothing states what the parser understands, and the band drives the seniority filter that H3 shows is not working.

### M6. Chunks added by hand are invisible
Adding a chunk updates a counter ("3 chunks saved so far") and nothing else. You cannot see, edit, or remove what you just saved without leaving onboarding.

### M7. The welcome video is off-brand and contradicts the product
The hero video still carries the old product name, an em dash, and the line **"EVERY BOARD, EVERY MORNING — FILTERED, WITH REASONS"**. Hunting is on-demand by default now, so the first sentence a new user reads is untrue. It is rendered pixels, so the rename does not reach it; the promo needs a re-render.

### M8. Small ones
- The Y Combinator logo in the sources list renders as a broken image (empty box), on both onboarding and Today.
- The command bar placeholder and the goal field both truncate mid-sentence, so the example phrasing they are teaching cannot be read.
- `Show filtered ( 3382 ), with reasons` has stray spaces inside the parentheses.
- "This takes a few seconds. It is reading real boards, right now, from your machine." The real hunt takes about 90 seconds.

---

## What worked well

Recorded because it should not get lost in a list of defects.

- **The filtered drawer is the best thing in the product.** 3,382 rejections, each with a plain reason a person can argue with: *"sales role, and your chip asks for product"*, *"the title does not say what kind of role this is"*. Every row has an `unhide` that puts it back.
- **Traceability is real when it works.** Accepted bullets show `✓ VERIFIED · traces to KB #3` with the source text quoted underneath, and rejected ones show why and offer "Add proof in your chunks" rather than a dead end.
- **The ways-in ladder degrades honestly.** "no address in the posting", "no company domain in this posting", then the alumni path via IIT Kharagpur. It never pretends to have found someone.
- **The score is the same number everywhere.** Ring, header and detail all read 69, and the five factors sum to exactly 69. The old demo bug is gone.
- **The uploaded CV became the template even though its parse failed.** The job kit correctly says "mirrors Abhinav_Dudhagawali_CV_2026.pdf".
- **The hunt is fast and wide.** 4,485 jobs from live boards in about 90 seconds, deduped down by 1,085.
- **PDF generation worked**, and reported "PDF made and read back."
- **The error state, when it fires, is well written.** "Could not reach the app on your own machine. Is it still running?" with Try again and a way past it.

---

## Suggested order when fixing starts

1. B2, then B1. Nothing else can be judged until a hunt survives and a CV parses.
2. H2 and H1. The queue is only as good as the filters and the ranking, and both are wrong in ways that are invisible to the user.
3. H5, then M1. The fact-checker is the trust feature; right now it rejects true things and accepts invented things.
4. H6 and H8. Both are the product claiming something it has not checked.
5. H3, H4, M2. All three are the same shape: a stated filter that is not applied.
