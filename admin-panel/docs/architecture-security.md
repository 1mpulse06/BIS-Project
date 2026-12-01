# Architecture & Security

## Architecture

The admin panel is a Django project with one application, `ums`.

```
admin-panel/
├── config/                  project settings and URL routing
│   ├── settings.py
│   └── urls.py
├── ums/                     university application
│   ├── models.py            data model and business rules
│   ├── admin.py             admin and manager panel
│   ├── signals.py           role → access rights, login logging
│   ├── sites.py             admin site with a dashboard on the home page
│   ├── dashboard.py         numbers for the dashboard
│   ├── analytics.py         analytics backend: JSON API with filters
│   ├── tokens.py            token lifetime, issue and revoke
│   └── management/commands/seed_demo.py   demo data
└── templates/
    ├── admin/base_site.html header
    ├── admin/index.html     dashboard: cards, needs attention, pending requests, log
    └── admin/analytics.html analytics frontend: filters, charts, tables (JavaScript)
```

### Layers

| Layer | Where | What it does |
|---|---|---|
| Data | `models.py` | Tables: User, Course, Enrollment, Request, News, Message, LogRecord |
| Business rules | `Enrollment.clean()` | 21-credit limit, free places, max 3 failed courses, grade limits |
| Access | `signals.py` | Gives rights depending on the user's role |
| Interface | `admin.py`, `sites.py`, `dashboard.py`, `templates/` | Lists, filters, search, actions, dashboard |
| API | `analytics.py` | JSON data for the analytics page |

### Analytics (backend + frontend)

1. The browser opens `/admin/analytics/` — an HTML page with a filter form.
2. JavaScript loads filter options from `/admin/analytics/options/`.
3. On every filter change it calls `/admin/analytics/data/?school=…&major=…&year=…&course=…&gpa=…&debt=…`.
4. The backend filters students with the ORM, counts the numbers and returns JSON.
   The debt filter (`filter_by_debt`) counts failed courses per student (total < 50 after the final)
   and splits students into: no debts, 1–2 failed, 3+ failed (registration closed by the business rule).
   The same function is used by the user list filter and by the API.
5. The page redraws cards, charts and tables without reloading. An older request is cancelled
   (`AbortController`), so a slow answer cannot overwrite a newer filter.

### Data model

- **User** — one custom user model (`AUTH_USER_MODEL = 'ums.User'`) with a `role` field:
  Admin, Manager, Teacher, Student. Student and teacher fields (major, GPA, h-index) live in the same table.
- **Course** — credits, target major and year, capacity, teachers (many-to-many).
- **Enrollment** — student ↔ course link with attestation 1, attestation 2 and final exam scores.
- **Request** — request from a user, status: pending / approved / rejected.
- **News**, **Message** — communication.
- **LogRecord** — action log: who, what, when.

## Security

### Authentication

- Login uses Django's built-in authentication.
- Passwords are never stored in plain text: Django stores a salted **PBKDF2-SHA256** hash.
- Password validators in `settings.py` reject short, common and numeric-only passwords.

### API tokens

- The JSON API of the admin panel uses token authentication (`Authorization: Bearer <token>`).
- A token lives `TOKEN_LIFETIME_DAYS` days (7 by default). An expired token is deleted and rejected;
  the next login issues a new one.
- A token is also removed on logout, password reset, blocking of the account (by an admin or after
  too many wrong passwords).
- Admins see tokens in the panel (owner, role, issue and expiry time, only the last 4 characters of the key)
  and can revoke them. Managers have no access to this page.
- Issuing and revoking tokens is written to the action log. Code: `ums/tokens.py`, `ums/api/auth.py`.
- In shared database mode the Angular portal uses this API, so these tokens control the portal logins.
- Limit: the FastAPI portal backend (default mode) uses its own tokens.

### Role-based access control

Access is decided by the user's role. When a user is saved, `sync_role_access` in `signals.py` sets the rights:

| Role | `is_staff` | `is_superuser` | Group | Access |
|---|---|---|---|---|
| Admin | yes | yes | — | everything |
| Manager | yes | no | `Managers` | courses, enrollments, requests, news, messages, view users and attendance |
| Teacher | no | no | — | no panel access |
| Student | no | no | — | no panel access |

- Manager permissions are listed in `MANAGER_PERMISSIONS` and applied to the `Managers` group after every `migrate`.
- A manager cannot create or delete users and cannot open the action log (HTTP 403).
- Teachers and students are redirected to the login page.
- The dashboard is part of the admin site, so only staff can open it; the log block is shown only with the `view_logrecord` permission.
- The "Needs attention" block shows each warning only if the user has the `view` permission for that table,
  and the attendance block only with `view_attendance`, so the dashboard never leaks data the user cannot open.

### Account control

- Admin can **block / unblock** users (`is_active = False`). A blocked user cannot log in.
- Admin cannot block their own account.
- Admin can **reset a password**: a random temporary password is generated with `secrets.token_urlsafe`.
- Actions that change data (block, unblock, reset password, approve, reject) require the `change`
  permission, so a manager cannot block users or reset passwords.

### Brute-force protection

After **5 wrong passwords within 15 minutes** the account is blocked automatically
(`log_failed_login` in `signals.py`). Limits are set by `MAX_FAILED_LOGINS` and `LOCK_WINDOW_MINUTES`.
Admin unblocks the account from the user list.

### Audit log

Every important action is written to `LogRecord`:

- create, change and delete of any object through the panel (`LoggedAdmin`);
- blocking and unblocking users;
- approving and rejecting requests;
- successful login, logout and **failed login attempts** (Django auth signals).

The log is read-only in the panel: nobody can add or edit records by hand.

### Analytics API

- Both API URLs are wrapped in `admin_view`: only logged-in staff can call them, others are redirected to login.
- An extra check requires the `view_user` permission (admin and manager).
- Filter values are validated in `parse_filters`: unknown schools, non-numeric years and unknown GPA ranges
  are ignored, never passed to the database as they are.
- The page builds all elements with `textContent`, so names from the database cannot inject HTML or scripts.

### Data export

Any table can be exported to CSV (`export_csv` action). Password hashes are never exported,
and every export is written to the log.

### Data validation

`Enrollment.clean()` checks the rules before saving, so wrong data cannot get into the database:

- only students can be enrolled;
- total credits ≤ 21;
- no enrollment after 3 failed courses;
- course must have free places;
- attestation ≤ 30, final exam ≤ 40.

### Built-in Django protection

- **CSRF** tokens on every form (`CsrfViewMiddleware`).
- **Clickjacking** protection (`XFrameOptionsMiddleware`).
- **SQL injection** protection — all queries go through the ORM.
- **XSS** protection — templates escape output; colored labels are built with `format_html`.

### Before production

- move `SECRET_KEY` to an environment variable;
- set `DEBUG = False` and fill `ALLOWED_HOSTS`;
- use PostgreSQL instead of SQLite;
- serve over HTTPS.
