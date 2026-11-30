# Architecture

![Architecture](diagrams/architecture.png)

```mermaid
flowchart LR
    S["Student / Teacher<br/>(browser)"] --> FE["Frontend<br/>Angular"]
    FE -- "JSON API<br/>Bearer token" --> API["JSON API<br/>Django (admin-panel/ums/api)"]
    A["Admin / Manager<br/>(browser)"] --> AP["Admin panel<br/>Django admin"]
    API --> DB[("Database<br/>SQLite")]
    AP --> DB
    BE["Standalone API<br/>FastAPI (backend/)"] -. "in progress" .-> FE
```

| Part | Folder | Technology | What it does |
|---|---|---|---|
| Frontend | `frontend/` | Angular, TypeScript | student and teacher portal: login, registration, schedule, grades, attendance, library, messages |
| JSON API | `admin-panel/ums/api/` | Python, Django REST framework | API the Angular portal uses now (token auth) |
| Backend | `backend/` | Python, FastAPI, SQLAlchemy, Alembic | standalone portal API that will replace the Django one (in progress) |
| Admin panel | `admin-panel/` | Python, Django admin | users and roles, courses, requests, dashboard, analytics with filters, RU/EN |
| Database | `database/` | SQLite in development, `schema.sql` for PostgreSQL | schema and transaction for checking places before registration |

Details of the admin panel: [admin-panel/docs/architecture-security.md](../admin-panel/docs/architecture-security.md).
