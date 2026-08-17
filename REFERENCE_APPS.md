# Reference Apps

The three apps the Job Seeker OS builds on top of. Written plainly: what each is, what it does, how it works, and what to take or avoid.

Decision on record (COMPILED-PLAN v2.1, 2026-08-05): **unemployed is the base**, career-ops is ported as **ideas and prompts (not code)**, proofwork contributes its scout + a few rules. Proof-of-work is demoted to helper text shown while applying (Abhinav, 2026-08-15).

---

## 1. unemployed (the base)

**Where:** `cloned applier tool/unemployed` · by Maan Teckwani
**License:** ⚠️ NO LICENSE FILE YET — legally all-rights-reserved until Maan adds MIT. This is the #1 blocker before building on it.

**What it is:** A job finder + honest resume writer that runs fully on your laptop. No accounts, no API keys, nothing leaves the machine. Built for students/new grads (we retune to 2–5 yrs India).

**What it does:**
- Pulls openings from the public job boards of 90+ companies (Greenhouse, Lever, Ashby, SmartRecruiters). Type any company name in settings and it finds its board live, no restart.
- Filters hard at ingestion: wrong region, too senior, wrong role family. Every rejection carries a readable reason.
- Scores each job on 5 visible factors: required-skill coverage (30%), similarity to your profile (25%), preferred skills (15%), keywords (15%), preference fit (15%). No black box.
- Writes a resume where every bullet must trace to real work you entered in its knowledge base. Invented claims and made-up numbers are rejected before they reach the page. Output is a one-page ATS-safe PDF, verified by reading the PDF back as text.
- Suggests 5 kinds of people to contact for a referral (alumni, recruiters, engineering leaders, people in the role, founders) with a short grounded opener. Nothing is scraped — you run the search yourself.
- Suggests one portfolio project per company aimed at the skills you can't yet prove.

**How it works (user's view):** run one script → app opens at localhost:3000 → set region/roles/experience → add your real work to the knowledge base → run a scan → review the ranked "Today" queue → generate resume → apply yourself.

**Tech:** FastAPI (Python) backend, Next.js frontend, one SQLite file, local models via Ollama. The LLM lives behind one swappable file (`backend/app/ai/llm.py`) — pointing it at Claude instead of Ollama is a one-file change.

**Keep (per plan):** everything except `web/app/board` (their social wall), `landing/`, `installer/`, the Docker paths, and the Postgres migration. Fresher defaults (max 1 yr experience) are data, not code — retune to `max_years=6`, mid seniority, software/ai_ml/data/devops/product families.

---

## 2. career-ops (the idea mine)

**Where:** `cloned applier tool/career-ops` · upstream `santifer/career-ops` v1.24.0, 62,854 stars (the Yuvraj3905 clone is a zero-original-commit fork)
**License:** ✅ MIT — free to build on and even sell, just credit `santifer/career-ops` and never use the "CareerOps" name (trademarked).

**What it is:** A free "job search command center" that runs inside AI coding assistants (Claude Code, Codex, Gemini, etc.). You open your AI CLI in its folder and type `/career-ops scan` or paste a job link. Deliberately a filter, not an auto-applier: the AI researches, scores, writes and tracks; you press the final button.

**What it does, by stage:**
- *Finding:* scans 100+ preset companies and 55+ job sources; keyword sweeps over whole public ATS databases; surfaces recently-funded companies as fresh leads; checks a posting is still live; flags ghost jobs (re-posted roles) and scam postings.
- *Applying:* scores each job 1–5 on six areas; tailored ATS-friendly CV PDF; cover letter and application email drafts; form-fill help that reuses saved answers; a "hiring manager audit" where a second AI critiques your CV; finds the right human to contact and drafts a short note; deep company research.
- *Tracking:* one markdown table as the single source of truth; dashboard; follow-up timing + reminders; reads employer replies and suggests the status change; rejection-pattern analysis and per-channel success rates.
- *Interviews:* prep plan, practice with feedback, debrief, STAR story bank, company red-flag detector.
- *Offers:* contract clause walk-through, lawyer question list, salary-gap analysis, negotiation scripts.

**How it works (user's view):** install → chat through onboarding (paste CV, targets, salary, deal-breakers) → scan or paste a job URL → it scores, reports, builds the PDF, adds a tracker row → you review and send → log replies → correct it and it learns.

**Tech:** Node.js scripts + a Go terminal dashboard; everything is plain files (markdown/YAML) on your machine; works with free/local models; treats job postings as untrusted data.

**Port as ideas/prompts (per plan):** trust validator (flag-only, 0–100), SimHash JD fingerprint (catches agency reposts with employer name stripped), repost/ghost detection (2+ URLs in 90 days), liveness check (gate before any expensive build), funded-company RSS feed, YC/Getro/Consider startup boards, LinkedIn alert-email ingest (read your own Gmail job alerts — zero scraping, zero ban risk), 10 India-relevant ATS connectors, follow-up cadence math, reply classification, interview-invite matching, status taxonomy, the whole interview/offer/negotiation prompt set.

**AVOID — never port:** `send-linkedin-outreach.mjs`, `send-outreach.mjs`, `send-email.mjs`, `email-discover.mjs` and friends. They send messages from your logged-in accounts (LinkedIn DMs in bulk, real Gmail sends). Account-ban territory — this exact surface killed the AIHawk auto-applier. Hard rule: nothing is ever sent automatically; no authenticated write surface, ever.

---

## 3. proofwork (our own, now a feature)

**Where:** `Abhinav Personal OS` · repo github.com/loveforthegame/proofwork · paused 2026-07-25
**License:** ours.

**What it was:** Job hunting where you attach proof instead of a cover letter — for each good match the tool built something real for that company (a teardown deck, small demo, or video), using only numbers you verified about your own past work.

**What it becomes (decision 2026-08-15):** helper text while applying. Keep the coaching brain — "they'll ask X, here's your answer path, or the one small thing worth building" — shown on startup-type jobs (~15–20% of the market; mass hirers never open a portfolio pre-interview). No artifact factory.

**What still gets reused:**
- `scripts/scout.py` — JobSpy adapter for **Indeed, Naukri, Glassdoor** (the only Indian-aggregator coverage across all three apps; live-tested: 11 found, 11 graded, 4 surfaced) plus optional Apify adapter for LinkedIn/Wellfound on the user's own token.
- Channel routing: classify company startup / mid MNC / mass hirer; startups get the proof coaching + founder way-in, mass hirers get referral paths.
- Way-in resolution that fails silently: verified email → pattern guess → LinkedIn link → "—". Never a "nobody found" message.
- One follow-up bump ever, ≤200 chars, after 4–5 quiet days.
- The grounding rule: no verified inventory match → no number.

**State:** Phase 1 (scout) merged and live-tested. Phase 2 (review pages) built, review-approved, never merged, sits on a `ship/` branch. Phases 3–7 never started. The pause was motivational, not technical.

---

## Hard rules across everything we build

1. Nothing is ever sent automatically. The tool prepares; the human clicks send.
2. No authenticated write surface, ever. Read public APIs, your own Gmail alerts, your own LinkedIn CSV export. Never act inside a logged-in account.
3. Never drop a job on a quality signal — flag it with a readable reason under "Show filtered".
4. Every number in generated material traces to the user's verified inventory, or it doesn't appear.
5. Filter at ingestion, not query time.
6. Never use the cheap model for anything carrying the user's name.
