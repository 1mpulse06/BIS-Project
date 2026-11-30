# Demo data

Demo data is created by seed scripts, so every developer gets the same data with one command.
Only demo accounts — no real people and no real passwords.

## Admin panel (Django)

Script: [admin-panel/ums/management/commands/seed_demo.py](../admin-panel/ums/management/commands/seed_demo.py)

```bash
cd admin-panel
python manage.py migrate
python manage.py seed_demo
```

The command is safe to run again: it does not create duplicates.

| What | Amount |
|---|---|
| users | 52 (1 admin, 1 manager, 8 teachers, 42 students) |
| courses | 14 (one full course: Information Security) |
| enrollments with grades | about 150 |
| schedule (classes) | 12 |
| attendance marks | about 540 (4 weeks) |
| requests, news, messages | 14, 5, 11 |
| library books and loans | 6 books, 1 overdue loan |
| action log records | about 120 for the last 7 days (plus new logins) |

Special cases for testing: `student42` has 3 failed courses (registration closed),
some students have attendance below 70%, one course has no free places.

Demo accounts:

| Role | Login | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Manager | `manager` | `manager123` |
| Teacher | `teacher1` | `teach123` |
| Student | `student1` | `stud123` |

## Student portal backend (FastAPI)

Script: [backend/app/seed.py](../backend/app/seed.py) — course catalogue, users, schedule, books and tasks.
The password for demo users is taken from the `SEED_PASSWORD` environment variable, it is not stored in the code:

```bash
cd backend
SEED_PASSWORD='choose-a-local-password' python -m app.seed
```
