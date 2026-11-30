# AI usage

Which AI tools the team used, for what, and what we checked or changed.
Each member fills in their own part.

## Admin panel, GitHub organisation, docs — 22B031321

**Tool:** Claude Code (Anthropic), an AI coding assistant that edits files and runs commands in the project folder.

**How it was used:** I described each task (from the team task list) and the AI wrote most of the code
and documents for my part, ran the tests and checked pages in a browser. It also made the git commits
and pushes from my GitHub account when I asked. I chose what to build, reviewed the result
in the running app, asked for changes and decided what stays.

| Task | What AI did | What I checked, decided or changed |
|---|---|---|
| Admin panel on Django (roles, courses, enrollments, requests, log) | Wrote models, admin classes, role → rights logic (`signals.py`), registration rules in `Enrollment.clean()` | Chose the standard Django admin instead of a third-party theme; ran the panel from VS Code and looked through it as admin |
| Security (password hashing, brute-force lock, action log, CSV export without hashes) | Wrote the code, the tests for it and `admin-panel/docs/architecture-security.md` | Reviewed the document; role restrictions are checked by automated tests, not by hand |
| Dashboard and analytics (task "filter / dashboard") | Wrote the JSON API (`analytics.py`), the JavaScript page (`analytics.html`), list filters and the "Needs attention" block | Chose which filter and blocks to add (debts, attendance, analytics section in the menu); noticed the demo admin had a made-up name and had it changed to mine |
| Bug: an older analytics request overwrote a newer filter | Noticed the wrong number (18 instead of 10) while checking the page in the browser and fixed it with `AbortController` | Reviewed the explanation of the fix |
| Multi-language (RU / EN) | Marked texts for translation, wrote the English translations and `locale/compile.py`, added a test | Asked for it to meet the end-term requirement |
| Tests (32) | Wrote `admin-panel/ums/tests.py` and ran them after every change | Can run them with `python manage.py test ums` |
| Repository: README, CONTRIBUTING, templates, docs, seed description, this file | Drafted the files from the course requirements and the code | Gave team information; decided the structure (for example, the `testing/` folder is left empty for the tester) |

**Teacher feedback:** after the "filter / dashboard" task the feedback was "fewer visual aspects" —
the AI-generated pages had too many cards and charts. This is planned for the next task.

**What to watch with AI:** it makes small mistakes (a race condition that showed wrong numbers,
a demo name I did not choose, too many visual elements), so its work has to be checked in the running
app and by tests, and I need to understand the code to explain and change it.

## Other members

| Student ID | AI tool | Used for | What was checked or changed |
|---|---|---|---|
| 24B031689 | _to fill_ | | |
| 24B030322 | _to fill_ | | |
| 23B031242 | _to fill_ | | |
| 23B031207 | _to fill_ | | |
