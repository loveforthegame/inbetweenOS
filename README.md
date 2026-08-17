# Job Seeker OS

A local-first job hunt operating system.

It fetches jobs from public boards every time you ask, filters them at ingestion with a
stated reason for every rejection, scores what survives with a transparent formula,
builds a CV whose every line traces back to a fact you verified, finds you a way in,
drafts the words, and tracks the whole pipeline.

**It never sends anything. You press every send.**

## Run it

```
uvx jobseeker-os
```

Or, from a clone:

```
./run.sh        # macOS, Linux
run.cmd         # Windows
./run.ps1       # Windows PowerShell
```

The app starts on a local port and opens your browser. No Docker, no Node, no database
server, no account, no API key required.

| Platform | Status |
|---|---|
| macOS (Apple Silicon and Intel) | supported |
| Windows 10 / 11 | supported |
| Linux | supported |
| Needs | Python 3.11+, a browser, ~500MB disk if you install the embedding model |

## The eight rules this app is built on

1. Nothing is ever sent automatically.
2. No authenticated write surface. It never logs into a third-party account to write.
3. Never drop a job on a quality signal. It is flagged with a reason you can read.
4. Every generated number traces to your knowledge base, or it is thrown away.
5. Relevance filters at ingestion, not at query time.
6. A job's source link is never empty.
7. The ways-in ladder ends in a dash, never in "nobody found".
8. Never a cheap model for anything carrying your name.

Each one is an automated check in `tests/test_hard_rules.py`. They fail the build, not
a code review.

## Your data

Everything lives in one directory, `~/.jobseeker-os` by default. Back it up by copying
that folder. Delete it and the product is gone, including every trace of your job
search. Settings has an export button and a delete button that do the same thing from
inside the app.

Only the words we write for you go to Claude: the job description and the chunks a
given CV or opener is built from. The fetching, the filtering, the scoring and the
search all happen on your machine.

## The brain

An API key is not required. The app picks whichever credential exists:

| What you have | What it uses |
|---|---|
| `claude` CLI, signed in | the CLI, free with Claude Pro or Max |
| `ANTHROPIC_API_KEY` set | the Anthropic SDK, faster and cheaper per call |
| neither | everything except generation still works, and it says so |

## Optional extras

```
pip install 'jobseeker-os[embeddings]'    # search by meaning, local, ~130MB once
pip install 'jobseeker-os[aggregators]'   # Naukri, Indeed, Glassdoor via JobSpy
```

Search by meaning needs the first one. Without it, the app says so rather than
substituting keyword matching and calling it meaning.

### Why local is an advantage here, not a limitation

Naukri reliably serves India-based residential IPs. Hosted scrapers pay for residential
proxies to look like exactly what you already are: a person in India on a home
connection, running software on their own laptop.

## Gmail alerts, read only

Optional, off by default. Set `JOBSEEKER_GMAIL_USER` and
`JOBSEEKER_GMAIL_APP_PASSWORD` (a Google app password, not your account password). The
connector imports `imaplib` and never `smtplib`, opens the mailbox read-only, and only
ever issues SELECT, SEARCH and FETCH. A test asserts that by reading the file.

## Development

```
uv run pytest              # the suite, including the eight hard-rule checks
uv run python -m app       # run it
```

## Credit

- Deterministic fact-verification and status normalisation ported from
  [career-ops](https://github.com/santifer/career-ops) by Santiago Fernandez de
  Valderrama, MIT. Ported files are logged in `BORROWED.md`.
- Board connectors are written from each vendor's own public API documentation.

## Licence

MIT.
