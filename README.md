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
| 24B030322 | [amirshadeev](https://github.com/amirshadeev) | Backend: limit for courses; to-do list page |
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
| 5+ functions | Works | 1) course registration with rules and a timetable conflict preview, 2) schedule, 3) grades and transcript, 4) attendance, 5) library, 6) messages, news and requests with statuses, 7) profile, 8) role-based admin panel with dashboard and analytics | [frontend/src/app](frontend/src/app), [backend/app](backend/app), [admin-panel/ums](admin-panel/ums) |
| Multi-language | Works | Student portal: EN / RU switch in the header and on the login page. Admin panel: RU / EN switch | [frontend i18n](frontend/src/app/core/i18n.ru.ts), [admin-panel/locale](admin-panel/locale) |
| Search | Works | Student portal: one search over courses, library books and people. Admin panel: search in users, courses, enrollments, requests, messages, log; analytics with 6 filters | [search page](frontend/src/app/search), [portal API](backend/app/services/portal.py), [admin.py](admin-panel/ums/admin.py) |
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

Tools: Git; Python 3.9+ for the admin panel and Python 3.10+ for the portal API; Node.js 22.22.3+, 24.15+ or 26+
with npm for the frontend (needed by Angular 22).

The system has two parts that run side by side and use separate databases:
the student portal (frontend + portal API) and the admin panel.

### 1. Portal API (FastAPI), port 8000

```bash
cd backend
python3 -m venv .venv          # Python 3.10 or newer
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
SEED_PASSWORD='choose-a-local-password' python -m app.seed
uvicorn app.main:app --reload --port 8000
```

API documentation: http://localhost:8000/docs. Details: [backend/README.md](backend/README.md).

### 2. Student portal (Angular), port 4200

In a second terminal:

```bash
cd frontend
npm install
npm start          # http://localhost:4200, /api is proxied to http://localhost:8000
```

Sign in with `student2` or `teacher` and the `SEED_PASSWORD` you chose when seeding.

### 3. Admin panel (Django), port 8001

In a third terminal:

```bash
cd admin-panel
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your own DJANGO_SECRET_KEY into .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 8001
```

Open http://localhost:8001 — test accounts: `admin` / `admin123`, `manager` / `manager123`.

Details: [admin-panel/README.md](admin-panel/README.md),
[architecture & security](admin-panel/docs/architecture-security.md).

### Shared database mode (portal + admin panel)

The portal can also work with the admin panel's data through the JSON API in `admin-panel/ums/api/`.
Then both show the same users, courses and grades, and revoking a token in the admin panel signs the user out
of the portal. FastAPI is not needed in this mode.

```bash
cd admin-panel && python manage.py runserver 8001          # terminal 1 (after step 3)
cd frontend && npm start -- --proxy-config proxy.shared.conf.json   # terminal 2
```

Portal logins in this mode are the admin panel's demo accounts: `student1` / `stud123`, `teacher1` / `teach123`.

## Portal API paths

Send the token as `Authorization: Bearer <token>` (it comes from `POST /api/auth/login`).

| Path | Methods |
|---|---|
| `/api/auth/login`, `/api/auth/logout` | POST |
| `/api/me` | GET |
| `/api/schedule` | GET |
| `/api/registration` | GET (options), POST (enrol) |
| `/api/registration/preview` | POST (timetable with conflicts) |
| `/api/search?q=` | GET (courses, books, people) |
| `/api/news` | GET |
| `/api/requests` | GET (own requests), POST (new request) |
| `/api/grades` | GET, POST (teacher saves marks) |
| `/api/transcript` | GET |
| `/api/attendance` | GET, POST (teacher marks a session) |
| `/api/library`, `/api/library/borrow`, `/api/library/return` | GET, POST |
| `/api/messages` | GET, POST |
| `/api/tasks`, `/api/tasks/done` | GET, POST |

The admin panel still contains the first version of the portal API (`admin-panel/ums/api/`).

## How to contribute

See [CONTRIBUTING.md](CONTRIBUTING.md): one branch per task, pull request into `main`.
