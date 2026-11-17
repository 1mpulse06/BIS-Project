# University Portal — front end

**Owner:** Batyrbekov Zhanibek

Angular single-page application for the Django backend: sign in, schedule, course registration,
grades, transcript, attendance, library, messages and a to-do list on the dashboard.
Navigation is filtered by role (student, teacher, manager, admin).

## Development server

```bash
npm install
npm start
```

Open `http://localhost:4200`. Requests to `/api` are proxied to Django on `http://localhost:8000`
through `proxy.conf.json`, so start the backend first:

```bash
cd ../admin-panel
source .venv/bin/activate
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Sign in with a demo account: `student1` / `stud123`, `teacher1` / `teach123`,
`manager` / `manager123` or `admin` / `admin123`.

## Build

```bash
npm run build     # output in dist/
```

The build emits static files; serve them behind any web server that forwards `/api` to Django.

## Structure

```
src/app
  core/       auth, schedule and portal services, api.ts, page.ts, auth.guard.ts
  login/      sign-in page
  dashboard/  to-do list with priorities and deadlines
  schedule/   timetable and enrolled courses
  register/   course registration
  grades/     marks, or mark entry for teachers
  transcript/ credits and GPA
  attendance/ summary, or marking for teachers
  library/    books and loans
  messages/   inbox, sent and compose
  topbar/     navigation, signed-in user and sign out
```

Styling is intentionally minimal: everything lives in `src/styles.css`.
