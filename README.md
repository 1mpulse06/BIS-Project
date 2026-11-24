# BIS Project — University Management System

University Management System for a research-oriented university: users, courses, registration,
grades, requests, news and an admin / manager panel.

## Team

| Member | Task |
|---|---|
| Batyrbekov Zhanibek | Frontend: registration, schedule page, authorization |
| Shadeyev Amir | Backend: limit for courses |
| Maratov Alikhan | GitHub, project management, admin panel |
| Bakytnur Akbota | Database: SQL transaction for checking places before registration |
| Amangeldi Alimzhan | Testing,Analytics and integrations |

## Structure

```
BIS-Project/
├── admin-panel/   Django admin & manager panel
├── frontend/      user interface
├── backend/       API and business logic
├── database/      SQL schema, transactions
└── testing/       test plans, test cases, bug reports
```

Each folder has its own README with what goes there and how to run it.

## Admin panel

```bash
cd admin-panel
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://localhost:8000 — test accounts: `admin` / `admin123`, `manager` / `manager123`.

Details: [admin-panel/README.md](admin-panel/README.md),
[architecture & security](admin-panel/docs/architecture-security.md).

## Frontend (Angular)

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

## Testing

See [testing/README.md](testing/README.md): how to run the tests, what they cover and a manual checklist.

## How to contribute

See [CONTRIBUTING.md](CONTRIBUTING.md): one branch per task, pull request into `main`.
