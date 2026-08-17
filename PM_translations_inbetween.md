# PM Translations — inbetween_

- **HANDOFF.md** — the catch-up file. Everything decided and built so far, in one place, so a fresh session can start cold.
- **The copying rule** — we build our own app, but where our demo already shows a feature the borrowed app solved, we may reuse its code. Anything not in our demo, we only learn from. Keeps the product ours and the scope tight.
- **PLAN_v1.0.md** — the direction document. Says what we build, in what order, and the hard rules that never bend (nothing auto-sends, nothing hidden silently, every number must be real).
- **PLAN_v1.1_edits_in_progress.md** — the running list of Abhinav's edits to the plan, folded into v1.1 when the walkthrough ends.
- **demo_v0.html** — a clickable mock of the finished product, all in one file. Nothing in it is real (fake jobs, fake scan) — it exists so we can feel the product before building it. Open it in any browser.
- **Liquid glass (glassmorphism)** — the visual style we settled on: a dark screen with soft colored glows, and panels that look like frosted glass floating above it. Feels premium and calm on a big monitor.
- **Kanban board** — the tracker layout: four columns (Applied, In talks, Interview, Offer) and each application is a card you drag between them. Same idea as Trello, so nobody needs to learn it.
- **Data URI** — a trick to bake an image directly inside the HTML file as text, so the real company logos show even with no internet.
- **promo/ folder** — a separate mini-project (Remotion, a video-from-code tool) that renders the short product video from real screenshots of the demo.
- **The avatar system** — one cartoon character drawn in layers (skin, hair, glasses, shirt, mood) so mixing options is free. It's your profile face and the voice of the morning brief.
- **demo_scrapbook.html** — a second, parallel demo of the exact same product, restyled entirely in a "scrapbook" look (cream paper, thick hand-drawn-style borders, tilted sticker buttons) borrowed from another of Abhinav's projects. Same data, same screens, same rules, different skin — built to compare against the dark-glass version, not to replace it.
- **Inkbleed** — a small animated ink effect (a WebGL canvas) that makes a headline invert like ink on paper as your cursor moves near it. Used sparingly, only behind the "getting started" screen titles and the job-detail page header, never on the busy job list or the video intro.
- **The verified-vs-draft look** — a small design rule: anything shown with a solid border and a checkmark is a confirmed fact; anything with a dashed border and a pencil mark is a guess or something not yet confirmed. Lets you tell at a glance what to trust.
- **build.py / checks folder** — small scripts that automatically catch mistakes before calling a file "done": no leftover broken code comments, no missing images, only the approved 6 colors used, and (new this round) no em dashes anywhere and no scrambled logo files.

## Round 2 additions (2026-08-16)

- **Chunk** — one verified fact about you, pulled from your CV or pasted in yourself. One word, no sub-types. A link, a GitHub repo, a case study and a paragraph of text all become chunks. Everything a generated resume says has to trace back to one.
- **The merged Profile page** — identity fields, your uploaded CV, and your whole chunk library on one page. It replaces the separate "Knowledge base" page. The menu is now four items.
- **Computed count** — the "6" badge next to Your chunks is counted from the rows on screen rather than typed into the page. It is the cheapest possible guarantee that a number and the thing it counts stay in agreement.
- **The filtered drawer** — a closed strip labelled "Show filtered (5), with reasons". Jobs the system rejected are never deleted; they sit here with the reason and an unhide link. Closed by default so the screen leads with what passed.
- **ATS check** — ATS means "applicant tracking system", the software that reads your CV before a human does. Some layouts confuse it. The app now names the exact problem it found and offers a plain single-column copy, with YOUR layout still selected. It will not quietly change your design, and it will not quietly hand you a file the software will misread.
- **Steer this line** — a small text box on each CV bullet where you say what to change ("lead with the 40k number") instead of regenerating the whole document.
- **Pre-delivery read-back** — before you get the PDF, Claude reads the finished page and checks each line is relevant to that specific role and the formatting survived. It runs on the good model because the document has your name on it.
- **Nudge** — a one-line suggestion that appears after you finish something ("CV ready, want to pick a way in?"). It proposes and never acts. Both buttons are the same size, so saying no costs the same as saying yes.
- **Connections (onboarding step 3)** — the new step where you grant reach: which job boards it reads, whether it reads your Gmail alerts, and that Claude is the brain. Everything is read-only, and that promise is stated here rather than buried in Settings.
- **Run rhythm** — when the hunt happens. On demand by default (one button), with a "daily at 07:00" toggle you switch on yourself. Set in onboarding, edited in Settings, same control in both places.
- **Taped section heading** — headings are now 20px with a small strip of tape drawn behind the corner. The tape is translucent yellow used as a material, not as the action colour, so the rule that yellow means "primary button" still holds.
- **Build guards** — the automatic checks now also assert the exact list of screens and that the menu has exactly four items (so nobody accidentally revives the deleted page), and that no text sits under the ink effect with a blend mode. Each guard was deliberately broken once to prove it actually fails.

## Round 2 feedback pass (2026-08-17)

- **Inkbleed is dark mode only** — the animated ink effect uses its original colours (white edge, cyan, pink, near-black core), and the two panels it appears on are now dark cards sitting in the cream page. Dark ink needs a dark background to be seen; putting it on cream is what forced the earlier colour change.
- **Measured opacity** — the ink is drawn at 45% strength. That is the highest setting where the pale text on top still passes the standard readability threshold, worked out by calculating the contrast rather than judging by eye.
- **Collapsed paste-a-reply** — on the tracker, pasting an employer email is now a one-line strip you click open, not a full panel. The kanban board is the point of that screen.

## Build planning (2026-08-17)

- **ATS public JSON APIs** — Greenhouse, Lever, Ashby and the other hiring systems already publish every open role as free, open data that anyone can read. No password, no key, no scraping. This is now the main way the app finds jobs, and it is the reliable half.
- **JobSpy** — a free open-source tool that reads Naukri, Indeed and LinkedIn. No account needed. Less reliable than the above because those sites try to block automated reading, so the app treats it as the backup and says plainly when a source failed.
- **Residential IP advantage** — Naukri trusts requests coming from ordinary Indian home internet. Because the app runs on the user's own laptop, it looks exactly like a person browsing, which is the thing cloud services pay hundreds a month to imitate.
- **The two brains setup** — the app can use Claude either through the Claude Code you may already have installed (free if you pay for Claude) or through an API key. It checks which one you have and uses that. Same code either way.
- **uv** — a modern tool that installs Python and everything the app needs in one command. It is why the whole install is `uvx inbetween` and not a page of setup steps.
- **Seed list** — a starter list of companies shipped with the app so your first search finds something, plus the ability to type any company name and have the app go find their careers page.

## The built product (2026-08-17)

### What each part does

- **`app/api/`** — the switchboard. Takes a request from the screen, checks the shape of it, and hands it to the right worker. It contains no rules of its own, on purpose.
- **`app/services/`** — the workers, and the only place any rule lives. Every action in the product has exactly one worker. When Alfred arrives, it calls these same workers rather than getting its own copy, which is why Alfred can never do something the app cannot.
- **`app/connectors/`** — one small file per job board. Each one only reads. None of them can log in or write anything anywhere.
- **`app/ingestion/`** — the door. Decides which jobs get in, and writes down a reason for every one it sets aside.
- **`app/scoring/`** — the fit score and the sentence that explains it. Pure arithmetic, no model involved, so the same job always gets the same number.
- **`app/ai/`** — the only place in the entire product that talks to Claude. Seven jobs, listed in one file. If a feature is not in that list, it does not use a model.
- **`app/db/`** — the filing cabinet. One file on your disk.
- **`web/`** — the screens. Plain browser code split into small files, no build step, no framework.
- **`checks/` and `tests/`** — 239 automated checks that run in about 24 seconds, including one for each of the eight promises the product makes.

### The pipeline, in order

1. **You say what you want** in a sentence. It turns into filters you can see and edit before anything runs.
2. **The hunt** calls 34 company job boards at once. Around 3,500 live roles in about 80 seconds.
3. **The collapse.** The same role found on three different sites becomes one row, keeping the best link.
4. **The door.** Each job is checked against your filters. Everything is kept, and anything set aside gets a plain-English reason you can read and undo.
5. **The score.** Five ingredients, fixed weights, stored once so every screen reads the same number.
6. **The kit.** Open a job and you get the score explained, five ways in, a CV, and a first message.
7. **The CV.** Claude writes from your own facts, then code checks every single line and every single number against those facts and throws away anything it cannot trace.
8. **The PDF.** Made on your machine, then opened back up and read to confirm nothing was lost.
9. **The tracker.** Four columns. One follow-up, ever. Paste a reply and it suggests a move it will not make for you.

### Dependencies, and why each one is there

- **FastAPI + uvicorn** — the small local web server that serves the screens and answers them. Runs on your machine only.
- **SQLAlchemy + Alembic + SQLite** — the filing cabinet and the tool that upgrades its shape when the app updates. SQLite is a single file, which is why a backup is just copying a folder.
- **httpx** — makes the web requests to job boards.
- **APScheduler** — the alarm clock for the optional daily hunt. Off unless you switch it on.
- **fpdf2** — writes the PDF.
- **pdfplumber and python-docx** — read your uploaded CV, and read our own PDF back to check it.
- **anthropic** — talks to Claude when you use an API key. Not needed if you use Claude Code.
- **sentence-transformers** (optional) — search by meaning, running entirely on your laptop. If you skip it, the app says search is unavailable rather than pretending.
- **python-jobspy** (optional) — the Naukri, Indeed and Glassdoor backup source.

### How we knew it worked

- **239 automated checks**, including one per promise, and each safety check was deliberately broken once to confirm it actually catches the thing it claims to catch.
- **A full walkthrough against the real internet**: fresh install to a populated queue, with every number on screen compared against the number in the database rather than eyeballed.
- **A swarm of independent reviewers** attacked the finished build, and a second set of reviewers had to disprove each complaint before we acted on it. 37 real problems found and fixed, each now covered by a check so it cannot come back.

## Round 1 QA on the real product (2026-08-17)

- **What was tested** — a real CV, a real set of criteria (remote PM, Pune or Bangalore, 25L+, up to 4 years, posted in the last 5 days), and a real hunt against live job boards, walked screen by screen in a browser like a first-time user.
- **Silent failure** — when something goes wrong and nothing on screen says so. Two of the three worst problems found were this shape: the CV upload produced an empty box, and the search quietly ignored half the sentence typed into it.
- **Schema mismatch** — the app asks the model for facts labelled one way, the model sends the same facts labelled another way, and the code throws them all away because the labels do not match. This is what broke the CV upload.
- **Vacuous full marks** — a job advert that lists no required skills scores full points for skills, because there is nothing to fail against. It is why the least relevant job ranked first.
- **False negative** — the fact-checker saying "you have not proved this" about something you did prove. Costlier than the opposite, because you never see the achievement it deleted.
- **Findings live in** `QA_ROUND1_findings.md`, ordered by severity, with what worked well recorded alongside what did not.

## Round 2, the fixes (2026-08-17)

- **Worker thread** , a background lane the web server uses to run slow jobs so the page stays responsive. Some libraries cannot be loaded in that lane, which is what was killing the app mid-hunt.
- **Schema tolerance** , accepting the model's answer whatever labels it puts on it. This is what unblocked the CV upload.
- **Weight redistribution** , when one of the five scoring factors cannot be measured, its share is spread across the four that can, and the app says so. Better than scoring an unknown as zero or as full marks.
- **Chip** , one filter you can see and delete. Round 2 added two kinds: how fresh a posting must be, and the most years of experience a role may ask for.
- **Claim extraction** , pulling "30 clients" out of a sentence so two differently worded versions of the same fact can be compared. Doing this on only one side is what rejected your true achievements.
- **Cache busting** , making the browser fetch the app again instead of reusing yesterday's copy. Without it an update can be invisible.
- **Domain verification** , guessing a company's website and checking something answers before offering an address built from it. Any answer counts, including a refusal, because a refusal still proves the site is there.
- **House style, enforced in code** , every string the app writes is trimmed and stripped of em dashes by the same two functions, because a rule stated in a prompt gets ignored about a third of the time.

## v1.2.0, the four fixes (2026-08-17)

- **Default list vs supported list** , two different things. LinkedIn was on the list of boards the code *can* read and missing from the list it *does* read. Everything downstream was already built for it, waiting for rows that never came.
- **Query plan** , the set of searches one hunt runs, one per phrase per city. Six phrases across three cities is eighteen round trips, so it is capped at ten and the app says how many it skipped. A search that stopped early must not look like a finished one.
- **Fetch window** , how far back the app asks the boards to look. Matching it to your freshness filter means the limited number of results it can pull are all results you might actually want.
- **Soft cap** , a limit the product chooses rather than one the technology forces. Ten facts per CV upload, because ten is what a person will read and check. Typing your own is unlimited.
- **Fit score, rebuilt** , five factors: is this your kind of role at your level (25), can you do what it asks (25), does it look like the work you have done (20), is it your kind of company (15), does it match your filters (15). Word-counting is gone.
- **Three ways to match a skill** , the words are there, the words are there spelled differently, or the meaning is there. The third scores less than the first two, because "close in meaning" is weaker evidence than the words being present.
- **Semantic threshold** , the number above which two pieces of text count as being about the same thing. It is 0.58, and it is measured rather than picked: a test lists things that should match and things that should not, and fails if the number stops separating them.
- **Symmetric reading** , the app reads your CV with the same code it reads a job advert. Otherwise you get judged against a standard your own history could not meet.
- **Calibration fixture** , six example pairings marked good or bad by hand, with the app required to score every good one above 70, every bad one below 45, and to keep a 25 point gap between the two groups. It is how "the scores are better now" becomes a claim you can check rather than one you have to trust.
- **Preference vs filter** , "rather not fintech" lowers a score by 20 points and leaves the job in your queue. "No consulting" removes it. The first is an opinion, the second is a rule, and the app keeps them apart.
- **Connection check** , one real call to Claude that asks it to say hello. The only thing allowed to turn the badge green, because "the program is installed" and "the program works" are different claims.
- **Failure classification** , sorting an error into a kind so the screen can offer the next step. "Not signed in" and "your key was rejected" look almost identical in the text and mean opposite things. Anything the app cannot name shows the real error rather than a guess.
- **Secret at rest** , an API key you paste is written to a file next to your database, not into the database. The export button hands your database to someone else, and a key must not travel with it.
- **Findings live in** `QA_ROUND3_findings.md`, with the seven defects the round found and how each was proved fixed.
- **App password** , a 16 letter password Google gives you for one program. Your real password keeps working everywhere else, and deleting this one cuts off only this app. It needs 2-Step Verification switched on, because that is where Google keeps the page.
- **IMAP** , the standard way a program reads a mailbox. The app uses the reading half only. It never loads the part of the toolkit that can send, and a test reads the file to prove it.
- **Why not "Connect with Google"** , Google puts reading mail behind its strictest permission. To offer one click you either pay for a security review, or accept a login that dies every seven days with every user added by hand. Pasting one password once is fewer clicks than either.
- **Alerts first, then connect** , the order the card asks in. It reads alerts you already receive, so with none set up a perfect connection finds nothing. Setting them up first turns a dead end into a next step.
- **Which alerts are worth setting up** , Naukri and Glassdoor, because they block the app from reading them directly and their alert email is the only way in. LinkedIn and Indeed are already searched, so their alerts mostly repeat what you have.
- **Signed in vs found something** , two separate facts the card keeps apart. "Working, 12 alerts in the last 7 days" and "signed in, no alerts yet" are both successes, and neither is shown as an error.
- **Tested before saved** , the app signs in for real before it keeps what you typed, and puts back the password that was working if the new one fails. A saved password that gets refused later is worse than none, because the screen says connected.
- **The YC feed** , Y Combinator's public list of which of its companies say they are hiring. One file, no key, no account. Read once a day and kept in your folder.
- **Why it needs two steps** , the list says who is hiring, not what the jobs are. So the app finds each company's own job board and reads that. Nobody publishes a single list of every job at every YC company.
- **Board discovery** , guessing a company's job board address across the six common hiring systems and keeping the first that answers. Up to eighteen tries per company, which is why a company with no board is remembered and never checked twice.
- **`via`** , a note on each company saying which switch brought it in. Without it both switches asked the same companies and the second one honestly reported finding nothing new.
- **Ten per hunt** , the number of new YC companies checked for a board each time you hunt. The list grows every hunt and the screen says how many are still unchecked, so a capped search never reads like a finished one.
- **Why India comes first** , the app checks Indian companies for boards before remote ones and remote before everywhere else. Nothing is excluded on location. A job in San Francisco is still fetched and then rejected at the door with its reason, same as any other job.
- **NOTICE** , the file that names other people's work inside this one. MIT lets us use it and asks that the credit travels with it.
- **CI** , short for continuous integration. A robot on GitHub that runs your four checks on every change you or anyone else pushes. It is the difference between "it works on my laptop" and "it works".
- **The matrix** , the same checks run four times: Windows and Linux, oldest and newest Python. Most "works for me" bugs are one of those four squares being different.
- **Why only GitHub's own actions** , a robot in your repo can be handed code by a stranger opening a pull request. Every extra piece of somebody else's tooling in there is another thing you are trusting. Ours uses GitHub's own two pieces and pip, nothing more.
- **The package index** , where `pip install something` gets things from. The name `inbetween` there belongs to someone else, which is why this is `inbetween-os`, and why there is no one line install until it is actually published.
- **Region pack** , the future plan for working outside India: one file holding the cities, the money, and the job boards for a country, so the app can hold several instead of having India spelled into five different files.
- **The unblock card** , when nothing gets through, the app names the one chip in the way and how many jobs it is hiding. Each number is checked by re-running the filter with that one thing changed, so the button cannot over-promise.
- **Why it re-runs instead of counting** , a job rejected for its city might also be too senior. Counting rejections says 38, re-running says 21. Only the second one is a promise you can keep.
- **No second hunt needed** , changing a chip already re-checks every job you have stored, so the queue fills again in the same click.
- **Keyless boards** , RemoteOK, Himalayas and WeWorkRemotely. No account, no key, nothing to install, so they work in a fresh copy on the first hunt. On by default for that reason.
- **A salary of zero** , some boards write "no salary given" as the number zero. The app treats it as unknown, because believing it would hide the job for paying too little.
- **Who is hiring** , a thread on Hacker News each month where startups post their own openings. 200 real jobs, no company board to hunt for, which is why it works on the first try where the Y Combinator half needs a few goes.
- **Role family** , the profession a job belongs to. The app reads fourteen of them and, until now, only let you search for six. The other eight existed so it could tell you why a job was rejected.
- **Content family** , content and brand work as its own profession: content strategist, content manager, brand strategist, brand manager, social media manager, copywriter, editor. Separate from marketing on purpose, because the two hunt for different jobs.
- **Why no role chip is worse than a wrong one** , the filter treats a missing role as "anything goes". So a profession the app could not name did not get zero jobs, it got all of them.
- **Timeout** , how long we wait before giving up on a board. Ours is twenty seconds. The aggregator library has none set by us, which is why a slow board can hold the whole hunt.
- **Sequential vs parallel** , ten questions asked one after another take ten times as long as ten asked at once. The aggregator questions are the only ones still asked one at a time.
- **Why the same error repeats** , each question is asked fresh, so a board that refused the first question refuses all ten and prints ten times.
- **The hunt clock** , every hunt now carries a four minute limit and a stop button. When either fires it keeps everything already found and the row says it stopped early, with which of the two happened.
- **Three at a time** , the ten aggregator questions now go out three at a time instead of one after another. Three, not ten, because the boards themselves start refusing if you ask too fast.
- **Two strikes** , a board that refuses twice in one hunt is left alone until the next one. It is still named on screen as asked and refused, so a quiet board never reads as an empty market.
- **Catching the log** , the scraper's own red error lines are captured instead of printed, and turned into plain words on screen: "it asked for a captcha", "it refused this machine".
- **Progress endpoint** , a small address the screen asks once a second for what the hunt is doing. The hunt writes it as each piece of work finishes, so nothing on that screen is a guess.
- **The loader** , the box that says something is working. Now big enough to see, with the work named and a line saying what happens while you wait.
- **CV structure** , your uploaded CV read into its parts: the sections you have, in your order, and inside experience each company, job title and dates. Read once when you upload, kept, and used for every CV after that.
- **Copied, not written** , every piece of that structure has to appear in your own file or it is dropped. The model is doing a copying job, and the code checks it copied.
- **One call per job** , the bullets under each employer are written in their own separate request, with only that job's own lines and your verified facts. That is what stops one employer's work appearing under another.
- **Your own words** , where nothing new could be written for a job, your original lines from the file stay, marked as yours rather than as ours.
- **ATS rules** , the things that keep a CV readable by the software that reads CVs: one column, real text, no images, contact details in the body, dates on each job, plain bullets. All applied in code, and listed on the screen so you can check.
