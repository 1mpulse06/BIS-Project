# BIS Project — University Management System

| | |
|---|---|
| **Lecture time** | Tuesday, 17:00–20:00 |
| **Group** | Group 3 — University Management System |
| **Team number** | 3 |
| **Project name** | University Management System |

## Team

| Student ID | GitHub username | My contribution |
|---|---|---|
| 22B031321 | [1mpulse06](https://github.com/1mpulse06) | GitHub repository and project management; admin panel (Django): roles and access, registration rules, security and action log, dashboard, analytics with filters, RU/EN; docs and tests |
| 24B031689 | [Jonny440](https://github.com/Jonny440) | Frontend (Angular): registration, schedule, authorization; portal JSON API; standalone FastAPI backend |
| 24B030322 | [amirshadev](https://github.com/amirshadev) | Backend: limit for courses; to-do list page |
| 23B031242 | [akbotabakytnur](https://github.com/akbotabakytnur) | Database: SQL schema, transaction for checking places before registration |
| 23B031207 | [Alim1512](https://github.com/Alim1512) | Testing, analytics and integrations |

## What the system does

One system for a university: students register for courses (with checks: 21 credits, free places,
no registration after 3 failed courses), see their schedule, grades, transcript and attendance, borrow
library books and send messages; teachers enter grades and attendance; managers and admins control
everything in the admin panel with a dashboard and analytics.

## Demo components

| Component | Status | What is done | Code |
|---|---|---|---|
| 5+ functions | Works | 1) course registration with rules, 2) schedule, 3) grades and transcript, 4) attendance, 5) library, 6) messages and requests, 7) role-based admin panel with dashboard and analytics | [frontend/src/app](frontend/src/app), [admin-panel/ums](admin-panel/ums) |
| Multi-language | Partly | Admin panel: Russian / English switch in the header (all pages, dashboard and analytics). The student portal is English only | [admin-panel/locale](admin-panel/locale), [base_site.html](admin-panel/templates/admin/base_site.html) |
| Search | Works | Admin panel: search in users, courses, enrollments, requests, messages, log; analytics with 6 filters | [admin-panel/ums/admin.py](admin-panel/ums/admin.py), [analytics.py](admin-panel/ums/analytics.py) |
| Admin panel | Works | Roles and access, user blocking and password reset, request review, CSV export, action log, dashboard with "needs attention", analytics | [admin-panel/](admin-panel) |

Project documents (aim, objectives, competitors, SWOT, use-case and ER diagrams): [docs/](docs).
Demo data: [seed/](seed). AI usage: [AI_USAGE.md](AI_USAGE.md).

## Structure

```
BIS-Project/
├── admin-panel/   Django admin & manager panel
├── frontend/      user interface
├── backend/       API and business logic
├── database/      SQL schema, transactions
├── docs/          project documents and diagrams
├── seed/          demo data description
├── src/           where the code of each part is
└── testing/       testing
```

Each folder has its own README with what goes there and how to run it.

## How to run

Tools: Python 3.9+, Git; for the frontend: Node.js 22.22.3+, 24.15+ or 26+ with npm (needed by Angular 22).

### Admin panel and API (Django)

```bash
cd admin-panel
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your own DJANGO_SECRET_KEY into .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://localhost:8000 — test accounts: `admin` / `admin123`, `manager` / `manager123`.

Details: [admin-panel/README.md](admin-panel/README.md),
[architecture & security](admin-panel/docs/architecture-security.md).

### Frontend (Angular)

```bash
cd frontend
npm install
npm start          # http://localhost:4200, /api is proxied to http://localhost:8000
```

The Django server has to run first (`python manage.py runserver` in `admin-panel`).
Sign in with a demo account: `student1` / `stud123`, `teacher1` / `teach123`,
`manager` / `manager123` or `admin` / `admin123`.

## API

The Angular app talks to a token-authenticated JSON API implemented in `admin-panel/ums/api/`.
Send the token as `Authorization: Bearer <token>` (it comes from `POST /api/auth/login`).

| Path | Methods |
|---|---|
| `/api/auth/login`, `/api/auth/logout` | POST |
| `/api/me` | GET |
| `/api/schedule` | GET |
| `/api/registration` | GET (options), POST (enrol) |
| `/api/grades` | GET, POST (teacher saves marks) |
| `/api/transcript` | GET |
| `/api/attendance` | GET, POST (teacher marks a session) |
| `/api/library`, `/api/library/borrow`, `/api/library/return` | GET, POST |
| `/api/messages` | GET, POST |
| `/api/tasks`, `/api/tasks/done` | GET, POST |

The rules are the panel's own: 21-credit limit, three failed courses, free places,
attestations 0–30 and exam 0–40. Registration runs in a transaction with `select_for_update()`,
so two students cannot take the last place at the same time.

## How to contribute

See [CONTRIBUTING.md](CONTRIBUTING.md): one branch per task, pull request into `main`.
