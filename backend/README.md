# UMS Portal Backend

This is the standalone API for the Angular portal. It replaces the portal JSON
views embedded in `admin-panel`; the Django project can remain only as an
administrative UI during a gradual cutover.

## Frontend contract implemented

The Angular app calls all endpoints below with `Authorization: Bearer <token>`
except login. Request and response field names deliberately remain camelCase.
Errors are consistently returned as `{ "error": "…" }`, because that is the
shape its HTTP error adapter displays.

- `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/me`
- `GET /api/schedule`
- `GET|POST /api/registration`
- `POST /api/registration/preview` — read-only proposed timetable, with
  `EXISTING`, `NEW`, and `CONFLICT` session states
- `GET|POST /api/grades`, `GET /api/transcript`
- `GET|POST /api/attendance`
- `GET /api/library`, `POST /api/library/borrow`, `POST /api/library/return`
- `GET|POST /api/messages`
- `GET|POST /api/tasks`, `POST /api/tasks/done`

The schedule UI is a Mon–Fri hourly week view. It consumes a flat `sessions`
array using numeric `day` values (1 through 5) and `HH:mm` start/end times; it
does not consume a server-built timetable grid or conflict-preview format.

## Run locally

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
SEED_PASSWORD='choose-a-local-password' python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Point Angular's existing development proxy at `http://localhost:8000`. API
documentation is available at `http://localhost:8000/docs`.

To create a migration after changing models:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Rules retained from the existing portal

- Registration is student-only: maximum 21 enrolled credits, target
  major/year checks, full-course protection, and a block after more than three
  failed courses.
- Grade thresholds retain the current portal scale: A from 95, D from 50;
  incomplete marks have no grade. Teachers can update marks only for courses
  they teach and only for enrolled students.
- Attendance records are upserted per student, weekly session, and date.
- A user can hold one active loan per book; due dates are 14 days after loan.

## Security and deployment notes

Passwords use Argon2id and sessions are signed, expiring JWTs. Configure a
real `JWT_SECRET`, database URL, and CORS origins before deployment. SQLite is
for local development; PostgreSQL works through `DATABASE_URL`. The seed
command refuses `ENVIRONMENT=production` and requires `SEED_PASSWORD`.
