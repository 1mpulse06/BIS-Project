# Architecture

![Architecture](diagrams/architecture.png)

```mermaid
flowchart LR
    S["Student / Teacher<br/>(browser)"] --> FE["Frontend<br/>Angular :4200"]
    FE -- "JSON API<br/>Bearer token" --> BE["Portal API<br/>FastAPI :8000"]
    BE --> DB1[("Portal DB<br/>SQLite")]
    A["Admin / Manager<br/>(browser)"] --> AP["Admin panel<br/>Django :8001"]
    AP --> DB2[("Admin DB<br/>SQLite")]
    FE -. "shared mode: JSON API" .-> AP
```

| Part | Folder | Technology | What it does |
|---|---|---|---|
| Frontend | `frontend/` | Angular, TypeScript | student and teacher portal: login, registration, schedule, grades, attendance, library, messages |
| Portal API | `backend/` | Python, FastAPI, SQLAlchemy, Alembic | JSON API used by the portal, registration and grade rules, timetable preview |
| Admin panel | `admin-panel/` | Python, Django admin | users and roles, courses, requests, dashboard, analytics with filters, RU/EN; also keeps the first version of the portal API |
| Database | `database/` | SQL for PostgreSQL | schema and transaction for checking places before registration |

By default the portal API (FastAPI) and the admin panel have separate SQLite databases.
In **shared database mode** the frontend uses the JSON API of the admin panel instead
(`npm start -- --proxy-config proxy.shared.conf.json`), so both parts work with one database.
Keeping one backend is planned.

Details of the admin panel: [admin-panel/docs/architecture-security.md](../admin-panel/docs/architecture-security.md).
