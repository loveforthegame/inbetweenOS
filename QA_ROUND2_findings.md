# QA round 2, after the fixes

**Date:** 2026-08-17
**Method:** every round 1 defect re-tested, then the whole flow walked again from an empty database with the same CV and the same six criteria. Checked twice each time: once on screen, once against the API or the database.

**Result: 2 of 2 blockers fixed, 8 of 8 high fixed, 8 of 8 medium fixed.** Three new defects were found during this round and fixed. One item is carried forward, and it needs a tool this machine does not have.

**Suite:** 281 tests pass (was 251), plus 31 new regression tests, one per defect. All four checks green, and every build guard proven by breaking it.

---

## The two blockers

### B1. CV upload produces nothing, and says nothing, FIXED
The same file, the same drop zone: **12 chunks parsed**, each one a real fact from the CV, each removable before saving.

Cause was not what I first said. The model returns valid JSON, but with its own key names (`fact` / `source` instead of `title` / `body`), and `parse.py` dropped every chunk whose `title` was empty. The fix reads whichever key name arrived, derives a title from the body when there is none, and sends anything genuinely unreadable to the `dropped` list with a reason. A zero-chunk result can no longer be silent: `resume_intake` writes a note, and the screen prints it.

My first diagnosis blamed a `|` in the prompt reaching cmd.exe. That error is real and I saw it once, but it is intermittent and was not the cause. Recorded because a wrong root cause is worth remembering.

### B2. The first hunt kills the server, FIXED
The hunt now completes over HTTP in about 90 seconds, returns 200, and the server is still serving afterwards. Verified twice.

Cause, from a fault handler: `import jobspy` was running on a FastAPI worker thread and dying with an access violation inside `typing`. The import chain does not survive being run there. Fixed by importing it once at startup on the main thread (`_warm_imports`), which also means the first hunt is no longer the slowest. The thread stack was also raised, and the embedding model load is now behind a lock so two requests cannot race it.

---

## Your three questions

### Is the data on those cards accurate? It was not. Now it is.

| What the card said | Truth | Now |
|---|---|---|
| PhonePe, `INR 150 l` | The ad says the company processes "Total Payment Value of over INR 150 lakh crore". The parser read the company's transaction volume as the candidate's salary, then counted "pay floor" as a **matched** chip. | `pay not stated`. A rupee figure in prose is only read as pay when a salary word sits beside it, `lakh crore` is rejected outright, and the label is rendered from the parsed number (`₹25-40L`), never from the raw match. |
| `STARTUP` on PhonePe and Meesho | Set by the word "startup" appearing anywhere in the ad, which is in the culture paragraph of most large companies. | Only funding-stage and YC signals count. Swiggy, Paytm and Monks correctly carry no badge. |
| Every Product Manager tagged `lead`, 7 to 15 years | `seniority.py` matched the word "manager". Every PM title contains it, so your 3-year band filtered nothing. | "manager" alone is a job family, not a rank. `Product Manager` is unranked, `Staff` is staff, `Senior` is senior, `Director` is director, and `Engineering Manager` is still lead. |
| Missing posted date | Only shown when it happened to be a matched chip. | On every card, and marked in pink past a fortnight. |

All four job links returned 200 in round 1 and still do. Titles, companies and locations were accurate then and now.

### Why were the scores so low? The keyword factor was measured backwards.

`_coverage(job_kw, kb_text)` took the ad's top 40 words and asked how many appeared in **your** knowledge base. A job ad has 40 content words and a knowledge base is a handful of sentences, so it could not score for anyone. It was asking whether your CV contains the job ad.

Combined with an empty requirements list scoring 30 of 30 and 15 of 15, the ranking was inverted: the more thoroughly an ad described the job, the lower it scored. Meesho's vague Program Manager ad got 69 while Swiggy's detailed PM II got 40.

Three changes:
1. Overlap is now measured against the smaller side and reported as "N words in common with the ad".
2. An ad that names no skills is marked **unavailable**, not full marks. Its weight moves to the factors that could be computed, and the job kit says so in plain words: *"One factor could not be computed, so its weight was spread across the rest rather than guessed."*
3. Where is one question. Asking for "Bengaluru or remote" and then docking a Bengaluru job for not being remote was scoring your own answer as a miss. An unstated salary is skipped rather than failed.

Same jobs, new ranking, and the order is now defensible:

| | Round 1 | Round 2 |
|---|---|---|
| Program Manager, Meesho | **69, ranked 1st** | filtered: program role, not product |
| Product Manager II, Swiggy | 40 | **55, ranked 1st** |
| Product Manager (Remote), Monks | 38 | 54 |
| Senior Product Manager, Paytm | 37 | 34 |

### Posted date on every card, done
`Swiggy · Bengaluru · pay not stated · posted 2d ago · smartrecruiters`

---

## Round 1 high, all eight fixed

**H1. The compiler dropped four of six criteria.** All seven chips now compile from your sentence: `product`, `Pune · Bengaluru · remote-IN`, `₹25L+`, `posted in 5 days`, `up to 4 yrs`, `startups`, `mncs`. Pune survives because city matching returns every city named, not the first. Freshness and experience are new chip kinds that the door actually filters on. A chip is an instruction and gets no slack, unlike the profile band.

**H2. Vague ads got 45 free points.** Fixed above. A Program Manager ad can no longer outrank a Product Manager one, and a test asserts a matching ad beats a vague one.

**H3. Staff and Director roles in a 3-year queue.** Gone from the queue. The band now parses "3 years", and when an ad states no years the rank in its title is used instead.

**H4. Stale jobs surfaced, staleness presented as a match.** The queue is 2d, 3d and 5d old. 20 postings were filtered with "posted 30d ago, your chip asks for 5 days". Age is only cited as a reason when it is inside the freshness chip.

**H5. The fact-checker rejected true facts.** 6 bullets generated, **6 accepted, 0 rejected**. The two facts wrongly struck out in round 1 are now accepted with correct traces. The claim index is built by extracting claims from the knowledge base the same way they are extracted from the bullet, so "Converted 30+ paying clients" and "30 clients" read as the same fact. Invented multipliers and inflated numbers are still rejected, both covered by tests.

**H6. A refused source reported as healthy.** The rail now reads **"1 kept, no answer from naukri, glassdoor"** with an amber dot. The scraper swallows a board's 403 and returns the rest, so the app compares boards asked against boards that answered and names the difference.

**H7. Blank first page.** First load rendered correctly. A request that hangs never reaches a catch block, so the page now has its own 8 second deadline that shows the error state and a retry.

**H8. CONNECTED without ever testing a call.** The badge now reads **"found, not used yet"** before any call and **"working"** after one succeeds. A failure shows "last call failed" plus the message. It changed from one to the other in front of me during the CV parse.

---

## Round 1 medium, all eight fixed

- **M1. Invented method detail.** The prompt now states that the method is a fact too, with the exact failure as the example. The new bullets carry no unsupported method: every "by doing X" traces to the chunk.
- **M2. Unenforceable pay filter.** An unstated salary is no longer counted as a failed check.
- **M3. `INR 150 l`.** One renderer for every row.
- **M4. ATS contradiction.** A measured problem outranks a model opinion. The two-column finding can no longer be replaced with "nothing to fix".
- **M5. Free-text band and families.** Both are chosen now: a dropdown of five bands and toggle chips for the six families.
- **M6. Chunks invisible.** Saved chunks are listed with their text and a remove button, not just counted.
- **M8.** The YC logo was a truncated PNG **in the frozen reference too**, so the integrity check had been faithfully preserving a broken image. Refetched, and the check now also asserts every logo decodes. Placeholders no longer truncate, the parenthesis spacing is gone, and the hunt says "a minute or two" because that is what it takes.

Plus your four follow-ups: the favicon is legible at 16px (the artwork's own colours, the underscore as the glyph, no container), the dark blackboard treatment is on the two cards that carry the most attention, the Ways In dead rows collapse behind one line, and every generated string is now short and plain by house rule.

---

## New in this round, found and fixed

1. **A reload after finishing setup sent you back to the welcome video.** Profile, chunks, chips and 4,483 fetched jobs were all on disk, and the app showed step zero. Boot now finishes setup when every step is done, and resumes at the first unfinished step otherwise.
2. **The Hiring team rung could never resolve.** It only looked for the company's domain in the posting's links, which all point at the job board. It now tries the obvious domain and verifies it over the network: **careers@swiggy.com**, labelled a guess. Any answer proves the host exists, because swiggy.com returns 403 to anything that is not a browser, and requiring a 2xx was throwing real domains away.
3. **The browser served a stale app after an update.** Chrome keeps the module graph in its disk cache and never asks again, so edited files were not what the page ran. This cost me several confused minutes during QA and would cost a user the same after upgrading. Static files are served `no-store` and the entry module carries a build stamp.

---

## Carried forward

**The welcome video.** It still shows the old product name, an em dash, and "every board, every morning", which contradicts on-demand hunting. It is rendered pixels, so no code change reaches it. Re-rendering needs the 463MB of Remotion tooling that is deliberately not in the repo. It needs one deliberate render, not a code fix.

**Two things that are honest, not broken.** Naukri answers a captcha demand and Glassdoor a 403 from this machine, so aggregator coverage is one board out of three today; the app now says so instead of showing green. And the queue is 3 jobs from 4,483 because six strict filters is what you asked for: 3,226 were the wrong role family, 96 the wrong city, 20 too old, 18 too senior. Widen any chip and the queue widens with it.

**One cosmetic.** Indeed returns locations like `MH, IN`, which is printed as-is. Not wrong, just not how a person writes it.
