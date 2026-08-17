# Job Seeker OS — Plan v1.0 (first direction)

Date: 2026-08-15. Author: Abhinav + Claude. Status: DIRECTION, expects edits.
Supersedes COMPILED-PLAN v2.1 (in `Abhinav Personal OS/`). Companion doc: `REFERENCE_APPS.md`.

Built as Abhinav's own daily tool first. Commercialized later, without structural change.

---

## 1. The one-liner

You tell it your goal in plain English. It hunts Indian and global jobs every morning, shows a ranked queue where every score explains itself, and hands you a grounded application kit. It prepares everything; you send everything.

**Persona v1:** Abhinav himself. Experienced technical, 2-5 years, India, dev + PM/product roles.
**Brain:** Claude API. No Ollama in v1 (one-file swap in `backend/app/ai/llm.py`).
**Base:** fork of `unemployed` (UI and pipeline kept), career-ops ported as ideas/prompts only, proofwork contributes scout + coaching rules.

## 2. Kill list (decided 2026-08-15)

| Cut | Why |
|---|---|
| Artifact engine as the product | Only startup founders (~15-20% of leads) ever open a pre-interview artifact. Survives as one coaching card. |
| Ollama free tier in v1 | Claude is the brain for own use. A 3B model grading jobs you act on is false economy. Returns at commercialization as the free tier. |
| Interview / offer / negotiation suite | career-ops does it free inside Claude Code. Commodity end of the funnel. Not in the OS until the OS wins at discovery. |
| Apify adapters | Paid, optional. Power-user path later. |
| 10 extra Western ATS connectors | Wrong region for v1. |
| Docker, their landing/, board/, installer/ | Someone else's growth features and a second install path. |
| Keka/Darwinbox/Zoho as "the moat" | Unknowns (may be JS-rendered or auth-gated). Demoted to a 2-day time-boxed spike. Ships or dies. |

## 3. Product shape

### Home = Today
unemployed's `today` page kept as the single home screen. One ranked queue answering "what do I apply to today and why". The 5-factor fit breakdown stays front and center; the explainable score is the trust feature.

### The command bar (the product's personality)
One natural-language input at the top:

> "find product roles in Bangalore, 25L+, no service companies, startups preferred"

**Rule: NL never executes invisibly.** Claude compiles the sentence into visible, editable filter chips (region, salary, seniority, family, exclusions) and shows the run it is about to do. You tweak a chip or hit run.
NL is the fast way to SET filters; chips are the honest way to SEE them.
Goals compile the same way: "get me 5 quality applications this week" becomes a saved run with a schedule, not magic.

### Discovery (the moat), three layers
1. **Sources:** 4 existing ATS connectors (Greenhouse/Lever/Ashby/SmartRecruiters) + JobSpy (Naukri, Indeed, Glassdoor; live-tested in proofwork's scout) + user's own Gmail LinkedIn-alert emails + funded-company RSS + YC/Getro/Consider boards.
   **Acceptance test: Naukri coverage works. Without it, discovery failed.**
2. **Quality:** trust score (0-100), SimHash agency-repost detection, ghost-job clustering (2+ URLs / 90 days), liveness check. All flag-only, all under "Show filtered (N)" with a readable reason per job. Never silently hide, never silently keep.
3. **Explanation:** every job carries "why it's here"; every exclusion carries "why it's not". Nothing appears or disappears without a sentence. This is the anti-confusion principle for the whole OS.

### Per job: one application kit
- Grounded resume (keep unemployed's validator: no knowledge-base match, no number; rejected bullets shown with reasons).
- 5 referral search links (alumni, recruiters, eng leaders, in-role, founders) + drafted opener. Nothing scraped; user runs the search.
- **Coaching card** (proofwork, demoted): only on startup-type jobs. "They'll ask why you've never done X. Here's your answer path, and the one small thing worth building if you want this badly." Helper text only.

### Tracker, thin
- Statuses through interview and offer.
- Follow-up due dates. Exactly one bump ever, ≤200 chars, after 4-5 quiet days.
- Paste-a-reply classification (career-ops idea, ported as prompt logic).
- Reply rates per channel from stored timestamps. No separate analytics store.

## 4. Hard rules (carry into every build, verbatim)

1. Nothing is ever sent automatically. The tool prepares; the human clicks send.
2. No authenticated write surface, ever. Read public APIs, your own Gmail alerts, your own LinkedIn CSV export. Never act inside a logged-in account.
3. Never drop a job on a quality signal. Flag it with a readable reason under "Show filtered".
4. Every number in generated material traces to the user's verified inventory, or it doesn't appear.
5. Relevance filters at ingestion, not query time.
6. Job-post source link is never empty on any surfaced row.
7. Way-in resolution fails silently: verified email → pattern guess (labeled) → LinkedIn link → "—". Never a "nobody found" state.
8. Never use a cheap model for anything carrying the user's name.

## 5. Build order (own use first)

- **B1 — Foundation:** fork runs tuned to persona (settings only: max_years=6, mid seniority, software/ai_ml/data/devops/product). Claude brain swap in `llm.py`. Strip board/, landing/, installer/, Docker, Postgres history.
- **B2 — Discovery + command bar:** NL → chips → run. JobSpy Naukri/Indeed/Glassdoor. Gmail alert ingest. *Daily-usable for Abhinav at the end of B2.*
- **B3 — Quality layer + application kit:** trust flags, SimHash, ghost/liveness. Coaching card. Referral kit.
- **B4 — Tracker depth.** Keka/Darwinbox/Zoho spike runs parallel, time-boxed to 2 days.

Each B-phase small enough to ship in days, not weeks. Momentum killed the last attempt; the plan's job is to never park before a differentiated phase.

## 6. Commercialization (later, structure unchanged)

- Re-add Ollama as the free tier (discovery, scoring, resume all local, zero keys).
- Claude/frontier passes become the paid one-time pack: ₹1,999-2,999 (lower layers ₹499-999). Never subscription. (Pricing locked 2026-08-05.)
- Attribute `santifer/career-ops` (MIT). Never use the "CareerOps" name (trademarked).

## 7. Blockers

1. **unemployed has no LICENSE file.** All-rights-reserved until Maan adds MIT. Low risk for personal use of a friend's repo; a lawsuit-shaped hole for commercialization. Ask Maan this week.
2. Repo strategy: fork unemployed (default) vs new repo consuming it.
3. Model policy written down: which passes run on Claude now, what moves to the free tier later.

## 8. Open for iteration (Abhinav's edits land here)

v1.0 is direction, not spec. Known iteration areas:
- New features from Abhinav's own job-seeking experience (he is the persona).
- Command bar scope: how far do goals go (weekly targets? auto-scheduling?).
- Coaching card content and when it appears.
- Whether tracker needs Gmail-read at all in v1 or paste-only is enough.
