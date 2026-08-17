# BORROWED — what we copy, from where, and under what licence

**Purpose:** every file copied from another repo is logged here, so the eventual swap-or-license job is finite and known rather than discovered later. Required by PLAN v1.1.

**Status:** written 2026-08-17 from an actual read of `reference/`. Nothing copied yet.

---

## The licence situation, stated plainly

| Repo | Licence | What that means for us |
|---|---|---|
| `career-ops` (santifer) | **MIT** (`reference/career-ops/LICENSE`, Copyright 2026 Santiago Fernández de Valderrama) | Copy freely. Keep the copyright notice. Credit in our README. Commercially safe. |
| `unemployed` | **No LICENSE file at all** | Default copyright applies. No permission is granted to copy, modify, or distribute. Fine for personal study. **Blocking commercially.** |

PLAN v1.1 already called this: *"copying from a repo with no LICENSE is borrowing on friendship. Fine personally, blocking commercially."* That is now confirmed by inspection, not assumption.

### What we do about `unemployed`

Not one blanket decision. Split by what the file actually is:

**Tier A — write ourselves from the vendor's public docs. Do not open their file while writing.**
The board connectors are thin HTTP calls against documented public JSON endpoints (Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, Workday). The endpoint shapes are public API surface, not their work product. Writing these from each vendor's own documentation gives us the same capability with clean provenance. This is most of what we wanted from the repo.

**Tier B — genuine work product. Do not copy. Reimplement from behaviour, or ask.**
`ingestion/relevance.py`, `ingestion/seniority.py`, `ingestion/role_family.py`, `ingestion/cities.py`, `ingestion/discover.py`, `ingestion/enrich.py`. These encode real heuristics somebody worked out. Copying these is where the missing licence actually bites. Two honest routes: build our own from the demo's stated behaviour, or ask the author for an MIT grant.

**Tier C — architecture and ideas, always fine.**
Schema shape, module layout, the single-choke-point LLM seam, the decision to use SQLite and local embeddings, the run-script packaging. Ideas are not copyrightable and we credit the influence in the README regardless.

**Recommended action, and it is cheap:** ask the `unemployed` author to add a licence. One message. If they say MIT, Tier B collapses into Tier A and we save real work. Until then we proceed on Tiers A and C only, and nothing from `unemployed` is copied verbatim.

---

## From `career-ops` (MIT, copy freely)

The deterministic scripts. No API key, no model call, they just do the thing. All Node `.mjs`.

| Source file | What it does | Plan |
|---|---|---|
| `lib/latex-escape.mjs` | escape text for safe document output | port to Python |
| `lib/latex-content.mjs` | document content assembly | port, or drop if `fpdf2` covers it |
| `lib/context-budget.mjs` | token budgeting for prompts | port, useful for the Claude seam |
| `dedup-tracker.mjs` | deduplicate tracker entries | port into `services/applications` |
| `normalize-statuses.mjs` | normalise application statuses | port |
| `merge-tracker.mjs` | merge tracker files | port if we add import |
| `reconcile-pipeline.mjs` | reconcile pipeline state | port into a consistency check |
| `verify-pipeline.mjs` | validate pipeline integrity | port into the test suite |
| `jd-similarity.mjs` | job-description similarity | reference only. we use local embeddings instead. |
| `verify-cv-facts.mjs` | check CV claims against source facts | **port. This is our hard rule 4 made executable.** |
| `cv-sync-check.mjs` | check CV consistency | port |
| `generate-pdf.mjs`, `img-to-pdf.mjs` | PDF output | reference only. `fpdf2` is the local-first choice. |

**Why port rather than shell out:** requiring both Python and Node on a user's laptop for a local-first app is real friction. These scripts are small. Ported with the MIT notice retained, they cost less than the dependency.

### Never taken from `career-ops`
Anything that sends. `apply.md`, `agent-inbox.md`, `auto-pipeline.md`, `email.md`, `followup.md` and the mode files around them describe automated sending flows. Those violate hard rule 1 and hard rule 2. Prompts and heuristics from them may inform our copy, the sending mechanics never ship.

### Prompts and modes
`career-ops/modes/*.md` are a good reference for what a job-search prompt needs to cover. We write our own, because ours must carry our hard rules and our voice. Influence, not copy.

---

## New dependencies, not copies

| Package | Licence | For |
|---|---|---|
| `python-jobspy` | MIT | Naukri, Indeed, Glassdoor. Neither reference repo uses it, despite the demo naming it. |
| `sentence-transformers` | Apache 2.0 | local embeddings, no API key |
| `fpdf2` | LGPL 3.0 | PDF generation. **Check:** LGPL is fine for dynamic linking; confirm before shipping a bundled binary. |
| `fastapi`, `sqlalchemy`, `alembic`, `pdfplumber`, `python-docx`, `apscheduler` | MIT / BSD | see `BUILD_PLAN_v1.md` §3 |
| `anthropic` | MIT | the Claude seam |

---

## The copying rule, restated

From PLAN v1.1, and it now points at the scrapbook file:

> Before copying any file, ask: **which screen or step of `demo_scrapbook.html` does this serve?** No answer, no copy.

A feature that existed in `unemployed` but is cut or restructured in our demo is outside the boundary regardless of licence.

---

## Ledger

Every copy gets a row.

| Date | Source repo | Source file | Destination | Licence | Modified |
|---|---|---|---|---|---|
| 2026-08-17 | career-ops | `verify-cv-facts.mjs` | `app/services/verify.py` | MIT, notice retained in the file header | Rewritten in Python. Kept: the metric-noun claim vocabulary, the percentage / currency / multiplier patterns, `foldDigits` for non-ASCII numerals, and the thousands-separator normalisation. Added: magnitude expansion so 40k and 40,000 compare equal, and a `best_trace` step that names the chunk a bullet came from. Dropped: the CLI, the config file, and the LaTeX-aware markup stripping. |
| 2026-08-17 | career-ops | `normalize-statuses.mjs` | `app/services/applications.py` (`normalize_status`, `_STATUS_ALIASES`) | MIT, credited in the module docstring | Rewritten in Python and remapped from career-ops' nine canonical states to this product's four columns. |
| 2026-08-17 | career-ops | `dedup-tracker.mjs` | `app/services/applications.py` (idempotency key) | MIT, credited in the module docstring | Idea only: the key is derived from (user, job, action) rather than by fuzzy title matching, so a duplicate application is impossible at write time instead of merged afterwards. No code copied. |

### Not taken after all

- `latex-escape.mjs` and `latex-content.mjs`: not needed. `fpdf2` writes the PDF
  directly, so there is no LaTeX to escape.
- `context-budget.mjs`: not needed at this size. The prompts are bounded by slicing the
  job description and the chunk list, which is three lines in `ai/generate_cv.py`.
- `merge-tracker.mjs`, `reconcile-pipeline.mjs`, `verify-pipeline.mjs`: these reconcile
  a markdown tracker across batch runs. This product's tracker is a database table with
  one writer, so there is nothing to reconcile.
- `cv-sync-check.mjs`: superseded. The read-back in `services/generation.build_pdf`
  opens the finished PDF and compares it to the stored bullets, which is the same idea
  against the actual artifact.
- `jd-similarity.mjs`, `generate-pdf.mjs`, `img-to-pdf.mjs`: reference only, as planned.

### From `unemployed`

Nothing. Not one line. The board connectors in `app/connectors/` were written against
each vendor's own published API documentation, and each carries the doc URL it was
written from:

| Connector | Written from |
|---|---|
| `greenhouse.py` | developers.greenhouse.io/job-board.html |
| `lever.py` | github.com/lever/postings-api |
| `ashby.py` | developers.ashbyhq.com/docs/public-job-posting-api |
| `smartrecruiters.py` | developers.smartrecruiters.com/reference/postings-1 |
| `workable.py` | workable.readme.io/docs/job-board-api |
| `recruitee.py` | docs.recruitee.com/reference/offers-1 |
| `workday.py` | the CXS endpoint Workday's own careers sites call from the browser |

The Tier B heuristics (`relevance`, `seniority`, `role_family`, `cities`, `discover`,
`enrich`) were written from scratch from the demo's own stated behaviour, as planned.
Each module's docstring names the demo line it was written from.
