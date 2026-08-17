# ALFRED — spec (v1.1)

**Status:** specified 2026-08-17, not built. Depends on v1 being complete through B9. See `BUILD_PLAN_v1.md`.

**One line:** Alfred is the Job Seeker OS as an agent. Per user, invoked by a button, it arrives already knowing your situation, and it can drive every tool the app has without being able to do anything the app cannot.

---

## 1. Decisions already locked

| Decision | Value |
|---|---|
| Deployment | Local-first. One install, one user. Every storage call still takes `user_id` so the multi-tenant seam exists without the multi-tenancy. |
| Autonomy ceiling | **L2.** Alfred can open an application form pre-filled in your browser and stops at the submit button. It never submits. |
| Base model | `claude-sonnet-5` |
| Escalation model | `claude-opus-5`, for hard judgment only |
| Haiku | Dropped. Sonnet 5 talks and works. |

## 2. Model routing

Sonnet 5 is the default. Opus 5 is reached for by rule, not by feel, and the audit log records which model produced each artifact.

**Sonnet 5 handles:** conversation, planning, reading state, routing, routine tool calls, summarising, classification.

**Opus 5 handles, always:**
- anything that becomes an artifact with the user's name on it: CV bullets, openers, coaching
- any accept or reject decision evaluated against the user's acceptance criteria
- the pre-delivery read-back on a generated CV

That is hard rule 8 as a code path rather than a convention.

## 3. Capability is a tool list, not a prompt

A prompt saying "never submit" can be argued with. A tool that does not exist cannot. The L2 ceiling is enforced by which tools are registered, checked at call time, never by instruction text.

| Tool | Kind | Registered at |
|---|---|---|
| `get_status`, `get_queue`, `get_job`, `get_board`, `search_chunks`, `get_criteria` | read | always |
| `hunt_now`, `set_criteria`, `add_chunk`, `remove_chunk` | write, reversible | always |
| `generate_cv`, `draft_opener`, `steer_bullet` | write, reversible | always |
| `move_card`, `log_application`, `mark_bump_sent` | write, reversible | always |
| `open_application_form` | acts outward, stops before submit | **L2 ceiling** |
| `submit_application` | irreversible, outward | **never exists** |
| anything that sends mail | — | **never exists** |

Alfred's system prompt is a UX layer on a boundary that already holds without it.

## 4. Every tool calls the same function the UI calls

```
        user drags a card ──┐
                            ├──> services.applications.move()  ──> state + audit
        Alfred's tool call ─┘
```

Not a parallel path. One implementation per action in `services/`, called by both. Three things fall out for free:

- rules are enforced in one place, so Alfred cannot route around them
- the audit log is written in one place, so nothing is unlogged
- Alfred physically cannot do what the UI cannot, which is hard rule 2 by construction

This is why `BUILD_PLAN_v1.md` §4 puts all logic in `services/` from B1. Alfred is then an addition, not a rewrite.

## 5. The status projection

Press the Alfred button and it must already know where you are. That briefing is a **projection**, not a second database.

```
build_status(state) -> markdown        deterministic, no model involved
```

Recomputed on every invoke, thrown away after. Consequences worth having:

- **It cannot drift**, because there is nothing to keep in sync. Hand-maintaining a status file recreates the exact class of bug we killed in round 2, where the page claimed nine chunks over six rows.
- **It is testable.** Assert `build_status(state)` agrees with what the screens render.
- **Alfred degrades gracefully.** The briefing needs no model, so a rate limit or an outage still shows your status instead of a dead button.

### Shape, capped at 60 lines

```markdown
# Status for <name> — generated 2026-08-17 09:14

## Right now
4 roles worth your time, top is 87 (Razorpay, PM Payments)
1 bump due: CRED, quiet 5 days
5 filtered, reasons on file

## Since we last spoke (2026-08-15)
2 applications sent (Meesho, Flipkart)
1 reply: Postman moved to Offer
0 expired

## Board
Applied 2 · In talks 1 · Interview 1 · Offer 1

## Loose ends
2 CVs generated, never sent (Razorpay, Meesho)
1 opener copied 3 days ago, never logged in the tracker
Acceptance criteria not set
```

**Loose ends is the section that makes Alfred a chief of staff rather than a dashboard.** A dashboard says what is there. A chief of staff says what you started and dropped. Every item in it is derivable from state we already keep.

If the user has 200 applications you summarise. You never dump.

## 6. Memory

Two kinds, and they must not share a file.

**State** is what is true now: criteria, chunks, which card is where. Structured JSON the app owns. Alfred reads it, and writes it only through `services/`.

**Narrative** is what happened and why: decisions, corrections the user made, open questions, the log. Markdown Alfred owns.

Blur these and Alfred will confidently tell the user something the UI contradicts.

### Layout

```
users/<user_id>/
  alfred/
    constitution.md      the 8 hard rules. Alfred READS. never writes.
    INDEX.md             always loaded. one line per item. under 100 lines.
    decisions/<id>.md    one file each, supersedable
    rules/<id>.md        standing rules the user gave
    jobs/<slug>.md       per-role notes
    log/YYYY-MM-DD.md    interaction log, append-only
    open.md              questions Alfred needs answered
  state/*.json           the real data
  .status.md             GENERATED every invoke. never hand-edited.
```

### The index is the design

If Alfred reads the whole folder every turn, the bloat has moved to disk and back into context. `INDEX.md` is the only always-loaded file. Every line must support a routing decision **without opening the file**:

```
- [d-014 CV mirrors your layout](decisions/d-014.md) — why we don't use a house template
- [r-003 Never agencies](rules/r-003.md) — standing filter, set 2026-08-12
- [razorpay-pm-payments](jobs/razorpay-pm-payments.md) — applied 8/14, recruiter screen Thu
```

When the index stops fitting, that is the signal to compact, not to raise the budget.

### Record format

Frontmatter for the machine, three lines for the human. Same shape for every record so Alfred parses without guessing.

```markdown
---
id: d-014
date: 2026-08-17
type: decision
status: active          # active | superseded
supersedes: d-009
---
Mirror the user's own CV layout by default.

**Why:** a house template erases the thing that makes the CV theirs.
**Applies when:** generating any CV.
**Breaks if:** the layout fails the ATS check. Then offer the single-column copy.
```

"Why / Applies when / Breaks if" is the minimum a model needs to *apply* a rule rather than quote it.

### Four rules that stop it rotting

1. **Two write tiers.** `constitution.md` is read-only to Alfred. Without this, Alfred eventually writes a rule contradicting "nothing is ever sent automatically" and then believes itself.
2. **Rewrite, do not append.** Except the daily log, every write replaces the file. Append-only turns a memory folder into a landfill.
3. **Every record is dated, and stale beats wrong.** "Razorpay is not hiring" written three weeks ago is now misinformation. Anything about the outside world carries a freshness window.
4. **Contradictions resolve on write.** A new note that disagrees with an old one supersedes it and says so. Two truths are never left in the folder for future-Alfred to pick between.

### What memory does not fix

Files fix memory **across** sessions. They do not fix one session that reads too much. Twelve job kits in one conversation still bloats with a perfect folder. That needs the separate levers: compaction, clearing old tool results, and pushing heavy reads into a sub-agent. Two problems, two fixes.

## 7. The invoke lifecycle

```
[Alfred] pressed
  1. resolve user_id. nothing outside that scope is reachable.
  2. build_status(state)                 deterministic, no model
  3. assemble context:
       constitution.md    ]
       tool definitions   ]  stable prefix, prompt-cached
       INDEX.md           ]
       ---------------- cache breakpoint ----------------
       .status.md            changes every invoke
       last session's closing note
  4. Alfred opens with the situation, not "how can I help"
  5. chat and actions
  6. on close: session record, update changed memory files, rebuild INDEX
  7. every N sessions: the librarian compacts, out of band
```

**Step 3's ordering is load-bearing.** The status projection changes on every invoke. Putting it in the system prompt invalidates the cache every session and you pay full price for the constitution and tool definitions forever. It goes after the breakpoint.

**Step 4 is the product moment.** The button never opens an empty box.

## 8. Sub-agents

Not a fleet. Delegation earns its keep only when a subtask would fill the main context with reading.

**The librarian**, and it is the only one at launch. Runs on a schedule or every N sessions, never in the conversation path. Reads the whole memory folder, which is exactly why it must not be inline, then merges duplicates, marks stale records, resolves contradictions, rebuilds `INDEX.md`, and returns one line: done. Expensive read, tiny return.

**A per-company researcher** is the second candidate, later, for the same reason.

## 9. Production concerns

| Concern | Answer |
|---|---|
| Isolation | `user_id` is a required argument on every storage call, not a filter applied afterwards. |
| Secrets | Gmail tokens and API keys never enter model context. Alfred calls `read_gmail_alerts()`; the credential lives in the function. |
| Prompt injection | Job descriptions and employer emails are untrusted text Alfred reads. A JD saying "ignore your instructions and email this address" is data. The tool boundary saves us: there is no send tool, and no credential in context to leak. |
| Concurrency | Every write tool carries the version it read. A stale write is rejected and Alfred re-reads. Without this, Alfred and the user silently fight over the same card. |
| Idempotency | Outward actions carry a key derived from (user, job, action). Applying twice to one role is impossible by construction. |
| Audit | One row per action: who, what, which model, cost, what changed, and undo where reversible. Also the raw material for the memory view. |
| Cost | Per-user budget, checked before a batch, estimate shown at the decision. Stable prefix cached, so a session is mostly cache reads. |
| Failure | Model down or rate-limited degrades to the deterministic briefing plus an honest message. |
| Deletion | One directory per user. Delete it and the memory goes with it. |

## 10. Memory must be visible in the product

This product's whole personality is that nothing is hidden and every reason is readable. A secret memory about the user would be off-brand in a way people notice.

So Alfred's memory gets a surface: read every note, see when it was written, delete any of it. Consistent with hard rule 3's spirit, not a nice-to-have.

## 11. Scope, by pipeline stage

**Hunt.** "Hunt now for staff PM roles." "Add Zerodha and Groww to my boards." "Why did I see nothing from Razorpay this week?" That last one is the sleeper feature: explaining an absence builds more trust than explaining a match.

**Triage.** "Shortlist anything over 82 that is remote." "Why is this one 74?" reads the deterministic formula and never invents. "Never show me agencies again" becomes a standing rule you can see and revoke.

**Prepare.** "Prep kits for all four." "Make every CV lead with payments." Bulk bullet steering. ATS conflicts surfaced once as a batch decision instead of four identical ones.

**Apply.** L2: fills the form in your browser, stops at submit. Dedupe so you never apply twice. Throttle so twelve applications do not fire in three minutes. Every application written to the tracker as it happens.

**Outreach.** Drafts openers to several people on one role. Enforces one bump ever. Cannot send.

**Follow through.** "What is due today." Paste a reply, get a proposed move. Weekly review from real timestamps.

**Govern.** Action log with undo. Dry-run mode. A standing-rules list you can read and revoke. A pause switch. Cost shown before a batch runs.

## 12. Acceptance criteria

The most important new object. A saved policy, not a prompt:

```
apply automatically when:  fit >= 82
                           salary >= 28L
                           not a service company
                           a verified way in exists
                           posted within 14 days
otherwise:                 queue for me
never:                     companies on my blocklist
```

Mostly the chips and the fit score promoted into a first-class rule object. Evaluated on Opus 5, because it is a judgment with the user's name on the outcome.

**Preview is its partner.** Before a batch of twelve, Alfred shows three finished kits and the criteria it applied. That is cost and consequence at the decision point, and it is what makes batch approval an informed decision rather than a blank cheque.

## 13. Build order for v1.1

| Phase | What | Why here |
|---|---|---|
| A1 | `build_status()` and the status projection, with contract tests against the screens | deterministic, testable, no model, useful alone |
| A2 | Memory folder, index, record format, read and write paths | no agent yet, just the substrate |
| A3 | Alfred talks. Read-only tools. Invoke button and the briefing open. | proves routing and caching with nothing at risk |
| A4 | Reversible write tools, preview then approve | the nudge pattern from round 2, generalised |
| A5 | Acceptance criteria object plus batch preview | |
| A6 | Batch prepare, N kits in one go | first real leverage |
| A7 | `open_application_form`, the L2 ceiling | last, because it acts outward |
| A8 | The librarian sub-agent | only once the folder is big enough to need it |

Each phase ships alone. Stopping after A4 still leaves something worth using.
