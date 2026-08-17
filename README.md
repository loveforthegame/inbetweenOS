<img src="web/img/logo.png" alt="inbetween_" width="140">

# inbetween_

A local-first job hunt operating system.

It fetches jobs from public boards every time you ask, filters them at ingestion with a
stated reason for every rejection, scores what survives with a transparent formula,
builds a CV whose every line traces back to a fact you verified, finds you a way in,
drafts the words, and tracks the whole pipeline.

**It never sends anything. You press every send.**

> ### For a job hunt in India
>
> Right now this only works properly if you are looking for work in India, or remote from
> India. The filters, the cities, and the pay reading are all built around that: a job in
> Berlin is rejected at the door with the reason "not remote from India".
>
> **Which professions it serves.** Seven: product, software, ai-ml, data, devops, design and
> content, where content covers content and brand strategist, content and brand manager,
> social media manager, copywriter and editor. Sales, finance, HR, legal, support and
> operations roles are recognised well enough to be filtered out, but you cannot hunt for
> them yet.
>
> That is the product today, not a bug. **Other regions are coming.** The plan is a region
> pack holding the cities, the currency and the boards, with India as one of several. Until
> that lands, installing this outside India gives you an empty queue.

## What you need

Two things. That is the whole list.

| | |
|---|---|
| **Python 3.11 or newer** | the language this is written in |
| **A browser** | the one you already use |

No Docker. No Node. No database to set up. No account with anyone. No API key needed to
run it. About 200MB of disk, or 500MB if you later add the search-by-meaning model.

Works on macOS (Apple Silicon and Intel), Windows 10 and 11, and Linux.

## Run it

### Step 1: check you have Python

Open a terminal and type this:

```
python3 --version
```

On Windows, try `python --version` instead. If you see `3.11` or higher, skip to step 2.

If you see nothing, an error, or a number below 3.11, install Python:

- **Windows:** get it from [python.org/downloads](https://www.python.org/downloads/). During
  setup, tick **Add python.exe to PATH**. That tick box is the one people miss, and without
  it your terminal will not find Python afterwards.
- **macOS:** get it from [python.org/downloads](https://www.python.org/downloads/), or run
  `brew install python@3.12` if you use Homebrew.
- **Linux:** `sudo apt install python3 python3-venv git` on Ubuntu or Debian. The
  `python3-venv` part matters, and it is a separate package on those systems.

### Step 2: get the code

```
git clone https://github.com/loveforthegame/inbetweenOS
cd inbetweenOS
```

No Git? Either install it from [git-scm.com](https://git-scm.com/downloads), or click the
green **Code** button at the top of this page, choose **Download ZIP**, unzip it, and open a
terminal in the folder you unzipped.

### Step 3: start it

Pick the line for your machine:

```
./run.sh        # macOS, Linux
run.cmd         # Windows, Command Prompt
./run.ps1       # Windows, PowerShell
```

On macOS or Linux, if it says permission denied, run `chmod +x run.sh` once and try again.

**The first time takes two or three minutes.** It builds itself a private folder of
dependencies and says `Setting up a virtual environment. This happens once.` while it does.
Every start after that is a few seconds.

When it is ready it prints this and opens your browser by itself:

```
inbetween_ is running at http://127.0.0.1:8765/
Everything lives in C:\Users\you\.inbetween. Back it up by copying that folder.
```

Trust the address it prints rather than one you remember. If port 8765 is busy it quietly
moves to the next free one and tells you which.

### Stopping and starting again

Press **Ctrl+C** in the terminal to stop it. To start it again, run the same one line from
step 3. Nothing is lost when it stops.

### If something goes wrong

| What you see | What to do |
|---|---|
| `python: command not found` | Python is not installed, or not on your PATH. Redo step 1, and on Windows tick **Add python.exe to PATH**. |
| `No module named venv` | On Ubuntu or Debian, run `sudo apt install python3-venv`. |
| `permission denied: ./run.sh` | Run `chmod +x run.sh` once. |
| The browser does not open | Open the address it printed by hand, usually `http://127.0.0.1:8765` |
| The page looks stale after an update | Hard reload. Ctrl+Shift+R, or Cmd+Shift+R on a Mac. |
| A source shows amber, not green | That is on purpose. It means the board refused or answered only partly, and the row says which. |

Still stuck? [Open an issue](https://github.com/loveforthegame/inbetweenOS/issues) and paste
what the terminal said. Never paste an app password or an API key into an issue.

### There is no one line install yet

This is not on PyPI. There **is** a package called `inbetween` on PyPI, written by somebody
else and unrelated to this. Do not install it expecting this app.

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

Everything lives in one directory, `~/.inbetween` by default. Back it up by copying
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

**You do not need to run anything here.** The start scripts already install the aggregator
boards, so Naukri, Indeed, Glassdoor and LinkedIn work from your first hunt.

One thing is left out on purpose, because it is a 130MB download of machine learning
libraries. Add it from inside the folder you cloned if you want search by meaning:

```
pip install -e ".[embeddings]"
```

Without it the app says search by meaning is off, rather than substituting keyword matching
and calling it meaning.

The start scripts use [uv](https://docs.astral.sh/uv/) when it is installed and fall back to
plain `python -m venv` and pip when it is not. You never need to install uv yourself.

### Why local is an advantage here, not a limitation

Naukri reliably serves India-based residential IPs. Hosted scrapers pay for residential
proxies to look like exactly what you already are: a person in India on a home
connection, running software on their own laptop.

## Gmail alerts, read only

Optional, off by default. Connect it in Settings, under Your inbox: your Gmail address
and a Google app password, which is a 16 letter password Google gives you for one
program. Your real password keeps working everywhere else, and deleting the app password
cuts off only this app. It needs 2-Step Verification switched on, because that is where
Google keeps the page. Spaces in what you paste are removed for you.

It signs in for real before it saves, puts back the password that was working if the new
one fails, and tells you how many alerts it can actually read rather than turning a light
green. Signing in to an inbox with no job alerts finds nothing, and that is reported as
what it is instead of as a failure.

Two of the five senders it reads, Naukri and Glassdoor, refuse to be searched directly
from a home machine, so their alert email is the only way in. LinkedIn and Indeed are
already searched directly, so their alerts mostly repeat what you have.

The connector imports `imaplib` and never `smtplib`, opens the mailbox read-only, and
only ever issues SELECT, SEARCH and FETCH. A test asserts that by reading the file with
an abstract syntax tree. The environment variables `INBETWEEN_GMAIL_USER` and
`INBETWEEN_GMAIL_APP_PASSWORD` still work and still win over what is saved, for anyone
who would rather not store it.

## Sources that work with no setup at all

Three public boards, on by default, needing no key, no account and nothing installed:
**RemoteOK**, **Himalayas** and **WeWorkRemotely**. A fresh clone returns about 220 real
jobs from them on its first hunt.

All three are remote roles, so how open each one is to somebody in India matters and is not
guessed. Himalayas says which countries may hold the job and WeWorkRemotely says the region,
and both go in as the job's location so the same door judges them as everything else.

Arbeitnow is deliberately not included. Its feed is the German market, in German, so every
row would be rejected at the door, and a source that rejects everything looks on screen like
a source that works.

## Y Combinator and Hacker News, hiring now

Optional, off by default. YC publishes which of its companies say they are hiring, but not
what the jobs are, and their own job site refuses anything that is not a browser. So this
reads that list, then finds each company's own public job board with the same code the "add
a company by name" box uses, and reads the real postings from there.

The list is one request, cached for a day in your own folder. Ten new companies are checked
for a board each hunt, in parallel, and the run says how many are still unchecked. A company
with no readable board is remembered so its probe is never spent twice.

The other half of this source is the monthly **"Ask HN: Who is hiring?"** thread, about 200
startup jobs posted by the companies themselves. It needs no board discovered, so it works
on the very first hunt while the Y Combinator half is still finding its first board.

Worth knowing: mid-size Indian startups mostly do not use the American hiring software this
can read, so most of what this source finds is US or remote. Indian companies are still
checked first, five of them in every batch of ten. Nothing is excluded on location here,
because every job still faces the same door as everything else.

## When nothing gets through

A hunt can return zero, and when it does the app names the one chip in the way and how many
jobs it is hiding: "Add Bengaluru and 21 more jobs get through." One button applies it and
the queue refills without a second hunt.

The number is measured, not counted. It re-runs the same filter with that one chip changed,
because counting rejection reasons said 38 where the truth was 21: some of those also fail
on years once the city is allowed. A button that promises 21 delivers 21.

## Development

Install the test tools once:

```
pip install -e ".[dev]"
```

Then all four of these have to pass, or the change is not done:

```
python -m pytest                      # the suite, including the eight hard-rule checks
python checks/build_guards.py         # six colours, zero em dashes, the screen set
python checks/js_modules.py           # every import resolves, every module parses
python checks/logo_integrity.py       # no asset was corrupted in a port
```

That is 410 tests in about a minute. Three of them skip if you have not installed the
embeddings extra, and they say so when they skip.

The same four run on every push and pull request, on Ubuntu and Windows, on Python 3.11 and
3.13. See `.github/workflows/ci.yml`.

Start the app while working on it with `python -m app`, or any of the `run.*` scripts.

## Contributing

`CONTRIBUTING.md` has how to run it, the four checks that have to pass, and the rules
that get a pull request turned down. `CODE_OF_CONDUCT.md` is short. For anything that
could leak a stored secret or reach a connected account, read `SECURITY.md` and do not
open a public issue.

## Licence

MIT. The full text is in `LICENSE`, copyright 2026 Abhinav Dudhagawali. Use it, change
it, ship it, sell it. Keep the notice.

Two functions are ported from [career-ops](https://github.com/santifer/career-ops) by
Santiago Fernandez de Valderrama, also MIT, and each file carries its copyright header.
`NOTICE` names them, and `BORROWED.md` records what was taken, what was deliberately
written from scratch instead, and why.

One dependency is not MIT or BSD: `fpdf2` is LGPL 3.0. It is used as a library and not
modified, which LGPL allows.
