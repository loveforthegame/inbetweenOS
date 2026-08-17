# QA round 3, v1.2.0

**Date:** 2026-08-17
**Method:** the whole flow walked in Chrome from an empty database. `~/.inbetween` deleted
first, so this was a genuine first run. Real CV from `CV/`, and the real criteria: remote
Product Manager, Pune or Bangalore, 25 LPA or more, startup or MNC, up to 4 years, nothing
posted more than 5 days ago. Every claim on screen was read back from the API or straight
out of SQLite. Nothing here was accepted by looking at it.

**Result: all four v1.2 changes verified working on real data. Seven new defects were
found during the round, and all seven are fixed and covered by a test.**

**Suite:** 343 tests pass, up from 281. All four checks green.

---

## 1. What the four changes were supposed to do, and what they did

### The 10 chunk cap. Works.

The real CV parsed to exactly **10 chunks**, not 12. Screen said `parsed 10 chunks`,
`/api/profile` said `chunk_count: 10`, the database agreed. Every chunk was a real fact
with its numbers intact: "Recovered retention from 20% to 36% at Predis.ai", "Lifted trial
to paid conversion from 29-30% to 35-36%".

The cap sits in three places, because the prompt is a request and a request body is
untrusted. A stubbed 25-chunk reply yields 10. Posting 15 to the confirm endpoint saves 10.
Typing by hand is untouched: 14 typed chunks all save.

### The missing jobs. This was the big one.

LinkedIn had **never been searched, not once**. It was listed in `SITES` at
`jobspy_src.py:19`, left out of `DEFAULT_SITES` at line 28, and no caller ever passed a
`sites` argument. Everything downstream already expected LinkedIn rows.

One hunt on the real criteria, read from the database:

| Board | Jobs |
|---|---|
| greenhouse | 1957 |
| smartrecruiters | 513 |
| ashby | 489 |
| lever | 406 |
| **linkedin** | **331** |
| indeed | 133 |

**4,087 seen, 258 duplicates collapsed, 44 survived the door.** Round 1 produced a queue of
**3** from the same criteria. And the top of the queue is now almost entirely LinkedIn,
which is exactly the set he could see with his own eyes and the app could not.

Naukri and Glassdoor refused this machine again, and the run says so rather than reporting
an empty market: `partial, no answer from glassdoor, naukri`.

Four more causes went with it, all confirmed fixed: only the first city chip was searched,
three generic phrases were the whole query, the fetch window ignored the freshness chip and
spent the result budget on rows the door would bin, and a dollar salary went into a rupee
column where it satisfied a 25 lakh floor.

### The score. Median 72, was about 55.

44 jobs scored, all on the v2 formula:

| Band | Jobs |
|---|---|
| 70-79 | 33 |
| 60-69 | 7 |
| 50-59 | 3 |
| 40-49 | 1 |

High 79, median **72**. Three quarters of the queue is at 70 or better, and the ones below
are below for reasons the row states.

One score checked line by line, "Product Manager, B2B SaaS & AI" at Charlie, score 79:

```
Role and level        33 / 33   product role, and that is your family
Skills covered       0.0 / 25   UNAVAILABLE: the posting names no skills
Profile similarity     16 / 27   closest to 3 of your own chunks, cosine 0.58
Kind of company        20 / 20   B2B SaaS, and you have worked in that
Your preferences       10 / 20   city Bengaluru, posted recently

available points = 79 = the stored score      weights = 100      silent zeros: none
```

The ring on Today, the number in the job kit header and the table behind "see all five
factors" all read 79 from the same stored row. The unavailable factor prints `-`, never 0,
and its weight is redistributed with the reason on screen.

### Connecting Claude. Works, and it is now step 2.

Connections moved ahead of the knowledge base, so the brain is connected before the CV read
needs it. The panel ran its own check on arrival with no button pressed and reported
`Working. Claude answered in 8.4s. Writing runs on claude-opus-5.` Next unlocked on the
green result. Settings spends no call on open, says `found, not used yet` after a restart
rather than claiming green, and its button returned `Working, 7.3s`.

---

## 2. The seven defects found this round

### D1. The welcome screen broke at a wide window, FIXED
Reported by Abhinav with a screenshot. The left column collapsed to one word per line and
the reel hung off the right edge.

`.welcome-grid` sized its second column as `54vw`, a slice of the **viewport**, inside a box
capped at `max-width:1040px`. On a wide screen that column was wider than the entire box, so
the copy column was crushed to whatever was left. A viewport unit inside a max-width
container is always this bug. Both tracks are now fractions of the container, and the grid
stacks below 900px instead of squeezing. The only remaining `vw` in the CSS is a toast,
which is positioned against the viewport and correct.

### D2. The source panel named three boards while the hunt searched four, FIXED
`Naukri · Indeed · Glassdoor` with LinkedIn quietly added behind it. Understating what was
searched is the same class of lie as the badge that said connected while every call failed,
pointed the other way. Now `Naukri · Indeed · Glassdoor · LinkedIn`, with the logo.

### D3. "Continue without it" stayed on screen after Claude answered, FIXED
The skip link was rendered before the check ran and never cleared, so a working brain still
offered to be skipped. `allowNext()` now clears it.

### D4. A partial hunt showed a green tick, FIXED
The first-hunt screen printed `✓ 598 found` on a run where two of the four boards refused
and eight of eighteen searches never ran. The status was `partial` and the code only handled
`failed`, `empty` and everything-else. It now reads
`598 found, some boards did not answer` in pink, with the detail on hover. This is hard rule
territory: a green tick has to mean every board answered.

### D5. The sources rail overlapped its own text, FIXED
`42 kept, no answer from glassdoor, naukri. 8 more searches not run, the cap is 10` wrapped
straight over the board name. The row put the name and the reason side by side with no room
to grow. The name is now on its own line with the reason underneath.

### D6. The domain factor read nothing from a real CV, FIXED
This was the serious one. `domains_read` was empty, so the new 15-point factor had nothing
on the person's side of the comparison for the very user it was built for.

Cause: it read the user's **chunks**. A chunk is an outcome, "lifted trial to paid conversion
from 29% to 36%", and an outcome never says what the company sold. The line that says it is
the CV header, `AI content generation SaaS for SMBs and e-commerce brands`, which is in the
document and never in a chunk.

Reading the whole CV is also the more symmetric read, since the job side gets the whole ad.
It now returns `b2b-saas · fintech · healthtech · ecommerce`, and every one of those is
traceable to a line in the document: "AI SaaS, B2B recruitment", "e-commerce brands",
"payments (ANPR, Fastag, POS)", "pharma clients".

### D7. Editing a scoring field on Profile changed nothing, FIXED
Typing `fintech` into "Rather not" saved the answer, and every score stayed exactly where it
was. Chips call `rescore_needed`; the profile did not. A control that saves and does nothing
visible reads as broken.

`profile.update` now rescores when a field that feeds the score changes, and only then.
Verified end to end on real data: the two fintech roles went **79 to 59**, stayed in the
queue, and their rows now read `fintech, which you said you would rather not`. Editing a
name still changes no score. That is the behaviour asked for: domain is a preference that
moves the number, never a filter that hides the job.

---

## 3. Looked at, not a defect

- **The em dash in the welcome reel.** The caption reading "ranked by fit", then a long
  dash, then "every score explains itself" is in the promo video, which is rendered pixels.
  Already recorded in the build log as known and not fixed, and Abhinav has parked the
  re-render. (Quoting it here verbatim failed the build guard, which is the guard working.)
- **The score ring showing a lower number for a moment.** `animateCounts` counts up from
  zero. A screenshot mid-animation catches 33 on its way to 79. It settles correctly.
- **An em dash in a job title.** The top-scoring role is written by its employer as
  "Product Manager", a long dash, "B2B SaaS & AI", and the app prints it as written. The
  rule covers strings this app writes, not ones it quotes.
- **8 of 18 searches not run.** The query cap is 10 pairs of phrase and city, and the run
  says so in the source panel. A hunt that stopped early must not read like a finished one.

---

## 4. Still open

- **Fintech and healthtech read from the CV.** Both are honest, from real lines about
  payments work and pharma clients, but they are one-off projects rather than a domain he
  works in. The "Worked in" field is exactly the control for that, and it is his edit to
  make, not ours to guess.
- **Naukri and Glassdoor still refuse this machine.** Environment, not a defect. Aggregator
  coverage is two boards of four and the app reports it in amber.
- The known items in `BUILD_LOG.md` section 6 are unchanged: the promo video, no LICENSE
  file, the two outside MIT copyright notices, and raw Indeed locations.
