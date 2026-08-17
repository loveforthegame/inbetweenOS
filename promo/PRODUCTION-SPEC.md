# Job Seeker OS promo — production spec & decision record

Mode: 自主自由创作 (autonomous free creation), video-shotcraft pipeline stages 0-7.

## Stage 0 — product brief
- Product: Job Seeker OS — local-first job search tool for Indian tech job seekers.
  Positioning line (from product): "Your job hunt, run like an operating system. It
  hunts every morning, explains every score, and preps every application. You press
  every send."
- Audience for video: prospective users (Indian tech job seekers), launch/teaser use.
- Hard constraints from brief: 12-15s, 1920x1080, 30fps, three fixed beats + end
  card; wordmark hold >= 1s; sound = riser -> impact -> sparkle design (BGM optional,
  omitted at this length); demo data is fictional by design — confirmed safe to show.
- Must-show (from brief): (1) plain-English goal compiling into editable chips,
  (2) boards being hunted with counts (Naukri/Indeed/Glassdoor 6, company boards 5,
  Gmail 2), (3) Razorpay "PM — Payments" match scoring 87 in glowing cyan with
  spark + "resume + referral paths + coaching, ready", (4) end card tagline +
  wordmark.

## Stage 1 — visual direction (styleframe skipped, reason recorded)
- Tokens extracted verbatim from demo_v0.html :root and verified against the brief;
  since the exact brand tokens exist in code, a styleframe adds nothing — skipped.
- Direction: "the video lives inside the product's own ambient glow field" — bg
  #0A0D18 + the product's three radial washes; glass surfaces; Inter 400/500/600;
  accent #8B9BFF; cyan #67E8F9 reserved exclusively for the hot score.
- Motion voice: professional-trust preset (fintech/B2B): ~21f entrances,
  bezier(0.2,0.75,0.25,1), no overshoot on fades; overshoot only on physical
  landings (rise bezier(0.2,1.25,0.3,1), y1>1 per landing rule).

## Stage 2 — feature-to-shot mapping
| beat | shot card | demo source read |
|---|---|---|
| S1 compile | type-and-filter (typing/caret/breath/ripple grammar) | template/src/aifl/live/SceneFlyIn.tsx |
| S2 hunt | ai-stream-response (summary-first, evidence rows, status lag, single completion pulse) | demos/ai-stream-response/StreamResponse.tsx |
| S3 match | spotlight-hero-card (roam->lock, oblique push, rise/hover/beam x2/reseat) + DigitRoll | template/src/aifl/live/SceneOpen.tsx |
| S4 end | brand-open letterpress grammar (from SceneOpen brand段), reskinned to tokens | template/src/aifl/live/SceneOpen.tsx |

## Stage 3 — frame timeline (450f @30fps = 15.0s)
| shot | from | dur | content |
|---|---|---|---|
| S1 | 0 | 126 | kicker; goal sentence lands word-by-word (cue 8+i*4); caret solid->blink; breath; Compile press + dual accent ripple (62); 5 real chip captures pop (74+i*6, pop ladder 0.40->0.22); still ~19f |
| S2 | 126 | 106 | glass panel grows with content; "FIRST HUNT · 07:12" + summary (6-18); real scan rows at 30/39/47/54 (body first, spinner, "N found" +15f); completion line + single border pulse (76-88); still >=15f |
| S3 | 232 | 136 | real Today page (hero-hidden backplate + 3x hero row capture composited); spotlight roam 6-30, lock pulse, push 36-52 (zoom .88->1.42, rotY16/rotX6); rise 52-62; hover bob; beam lap1 66-80 / lap2 84-100; score ring + DigitRoll 0->87 (64-90) cyan glow; spark burst 90-104 (seeded, deterministic); 3D annotation 68-100 ("resume + referral paths + coaching, ready."); reseat 102-120; camera dead-locked still 120-136 |
| S4 | 368 | 82 | tagline "It prepares everything. You press every send." (0-10); lockup: gradient logo-mark + "Job Seeker OS" letterpress glyphs 12+i*1.5 (land ~42); subline "runs on your laptop — nothing leaves it" (44-54); hold 42->82 = 40f (1.33s >= 1s) |

## Recorded deviations / adaptations (autonomous decisions)
1. type-and-filter typing granularity: word-by-word (4f/word) instead of 3f/char —
   59-char sentence at 3f/char = 5.7s cannot fit the 4.2s beat; ai-stream-response
   card sanctions semantic-block reveals at promo timescales. Keyboard foley kept.
2. S1/S2 are composed displays (non-replication scenes) built from REAL element
   captures (chips, cmd bar geometry, scan rows, statuses) + token-exact rebuilt
   Compile pill; S3 replicates the real page and uses full-page screenshot + real
   row capture. Wordmark/logo-mark rebuilt from tokens for crispness at 96px.
3. Hero-row capture got background rgba(255,255,255,.03) + radius injected at
   capture so it reads as a card when levitating (product's hover state analog).
4. Score cluster (ring + digits) rebuilt live at its captured bbox so ring sweep,
   odometer and glow animate in sync; hidden until hover so "00" never shows.
5. spotlight-hero-card two-lap beam kept; rim-light omitted (dark glass theme).
6. Demo bar (Day 1 / Returning) hidden at capture — dev control, not product story.
7. No BGM: 15s piece carried by pinned SFX; ending grammar riser(356) ->
   impact(410) -> sparkle(415).
8. pix_fmt: rendered with --color-space=bt709 => strict yuv420p.

## SFX pin table
See src/Main.tsx SFX array — every entry is a relative expression (SHOTS.x.from + n)
with an action note. Repinned after both S2 timeline changes.

## Captions (C1)
- S1: "you speak — it compiles — nothing runs unseen"
- S2: "every board, every morning — filtered, with reasons"
- S3: "ranked by fit — every score explains itself" + 3D annotation carries the
  beat-3 message; S4 has no caption (brand kept clean).

## Post-review fixes (independent stage-7 review, all verified)
1. MUST-FIX D4: the demo's `ycombinator` base64 PNG is corrupt in the product
   itself (362 bytes, inflate error -> blank white square). Repaired at capture
   with a token-faithful inline YC mark (orange square, white Y). Product bug —
   reported to Abhinav.
2. A2/A4: impact-cine.mp3 swells ~0.43s before its peak; repinned from s4+42 to
   s4+29 so the acoustic peak lands on the wordmark completion (verified:
   -3.0dB at 13.60-13.95s vs -14.4dB at 14.10-14.50s).
3. B3/R1: chip cues moved to 70+[0,7,13,18,22] (accelerating stagger per R2);
   last chip settles f101, >=0.5s true rest before scene exit at f118.
4. B3: S2 completion moved to 74-84; post-pulse stillness now >=15f.
5. S3 vignette release moved to [112,124] so the shot closes on static frames
   before the exit fade at 130.

## Data safety
All on-screen data is the product demo's fictional dataset (Razorpay/CRED/Meesho/
Postman rows, fictional recruiter names live only in unshown screens). Brief
explicitly confirms demo data is safe. No keys, no real personal data. The demo's
own "Abhinav" profile name appears in the side rail of the Today page texture at
establishing zoom (product-faithful demo persona).
