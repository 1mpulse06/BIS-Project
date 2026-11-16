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
| Amangeldi Alimzhan | — |

## Structure

```
BIS-Project/
├── admin-panel/   Django admin & manager panel
├── frontend/      user interface
├── backend/       API and business logic
└── database/      SQL schema, transactions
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

## How to contribute

See [CONTRIBUTING.md](CONTRIBUTING.md): one branch per task, pull request into `main`.
