# Security

## What this app holds

`inbetween_` runs on your own machine and keeps everything in one folder, `~/.inbetween`.
Nothing is uploaded. There is no account and no server of ours.

Two of the things in that folder are secrets:

| What | Where | Notes |
|---|---|---|
| Anthropic API key | `~/.inbetween/secrets.json` | Only if you paste one. Claude Code needs no key. |
| Gmail app password | `~/.inbetween/secrets.json` | Only if you connect Gmail. Read only access to your own inbox. |

They live in a file rather than in the database on purpose. `GET /api/settings/export`
hands your database to whoever you give it to, and a secret in a row would ride along in
every export ever made. No code path reads `secrets.json` into an export, and a test
asserts it.

The file is written owner-only where the operating system supports it. On Windows that
sets the read-only bit and does not change the access list, so the file is exactly as
private as your user profile folder. Another account with administrator rights can read
it. The upgrade path is the operating system credential store.

## What it cannot do

The Gmail connector imports `imaplib` and never `smtplib`. It opens your mailbox
read-only and issues only SELECT, SEARCH and FETCH. There is no code path that can send,
label, move or delete anything in your account. `tests/test_hard_rules.py` reads the
source with an abstract syntax tree and fails if that stops being true.

The same test asserts no OAuth write scope appears anywhere, including
`https://mail.google.com/`, which is why Gmail is read over IMAP with an app password
rather than through a Google sign in button.

## Revoking access

- **Gmail:** Settings, Your inbox, Disconnect. Then delete the app password at
  https://myaccount.google.com/apppasswords so it cannot be used again by anything.
- **Anthropic:** Settings, the brain, Remove key. Then revoke it at
  https://console.anthropic.com/settings/keys
- **Everything:** delete the `~/.inbetween` folder.

## Reporting a problem

Please do not open a public issue for anything that could put someone's inbox or key at
risk. Use GitHub's private reporting instead: the **Security** tab of this repository, then
**Report a vulnerability**. That goes only to the maintainer and stays private until it is
fixed. Include:

- what you found
- how to reproduce it
- what an attacker could reach

You will get an answer. This is a personal project, not a company with a rota, so expect
days rather than hours. If it is a real problem it gets fixed and credited in the release
notes unless you would rather not be named.

## Scope

In scope: anything that leaks a stored secret, anything that gives the app a write path
into a connected account, anything that sends on a person's behalf.

Out of scope: the job boards themselves rate limiting you, Naukri answering a captcha,
Glassdoor answering 403. Those are the boards deciding, and the app reports them in amber
rather than claiming success.
