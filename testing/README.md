# Testing

Folder for testing work: test plans, test cases, bug reports and test results.

## What goes here

```
testing/
├── README.md        this file: how to run tests, what is covered, manual checklist
├── test-cases/      test cases: steps, expected result, actual result
├── reports/         test results and screenshots
└── bugs/            descriptions of found bugs (or link to the GitHub issue)
```

Automated tests stay next to the code they check (for example `admin-panel/ums/tests.py`),
this folder is for documents and manual testing.

## Status

| Part | Automated tests | Status |
|---|---|---|
| `admin-panel/` (Django) | 30 tests in `admin-panel/ums/tests.py` | all passing |
| `admin-panel/ums/api/` (JSON API for the site) | — | not covered yet |
| `frontend/` (Angular) | `ng test` is set up, no test files yet | not covered yet |
| `database/` (SQL) | — | checked manually |

## Run the tests

```bash
cd admin-panel
source .venv/bin/activate
python manage.py test ums
```

Expected result:

```
Ran 30 tests
OK
```

Django creates a separate empty test database, fills it with demo data (`seed_demo`) and deletes it after the run,
so tests never touch the real `db.sqlite3`.

Run one group or one test:

```bash
python manage.py test ums.tests.AnalyticsTests
python manage.py test ums.tests.EnrollmentRulesTests.test_credit_limit
```

Frontend (when test files are added):

```bash
cd frontend
npm install
npm test
```

## What is covered

### Roles and access — `RoleAccessTests` (6)

- each role gets the right flags (`is_staff`, `is_superuser`, `Managers` group);
- admin opens every page, manager gets **403** on adding users and on the action log;
- a student is redirected to the login page;
- a failed login is written to the log;
- changing a user's role updates their rights.

### Admin features — `AdminFeatureTests` (12)

- account is locked after 5 wrong passwords;
- CSV export works and never contains password hashes;
- password reset gives a new temporary password;
- a manager cannot block users;
- approving a request sends a message to the sender;
- course filters (without teacher, free places) and GPA filter;
- dashboard: charts, «Требует внимания» block (every link opens without an error), attendance;
- a manager does not see the action log or warnings for tables they cannot open;
- a student's page shows their courses and credits.

### Analytics and filters — `AnalyticsTests` (7)

- analytics page and JSON API work for admin and manager, a student is redirected;
- filters (school, year, GPA, course, debts) return the right numbers;
- wrong filter values (`?school=HACK&year=abc`) are ignored;
- debt filter: no debts / 1–2 failed / 3+ failed, the same in the API and the user list;
- enrollment result filter (passed / failed / in progress) and credit load filter.

### Registration rules — `EnrollmentRulesTests` (5)

- no more than 21 credits;
- no enrollment when the course is full;
- no enrollment after 3 failed courses;
- attestation ≤ 30, final exam ≤ 40;
- only students can be enrolled.

## Manual checklist

Before a demo or merging into `main`. Prepare the data first:

```bash
cd admin-panel
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Test accounts: `admin` / `admin123`, `manager` / `manager123`, `student1` / `stud123`.

**Login and roles**

- [ ] `admin` logs in and sees all tables
- [ ] `manager` logs in, sees courses and requests, cannot add users
- [ ] `student1` cannot open `/admin/`
- [ ] 5 wrong passwords lock the account; admin unblocks it in the user list

**Dashboard** (`/admin/`)

- [ ] cards, charts and «Требует внимания» are shown
- [ ] every line in «Требует внимания» opens a filtered list
- [ ] attendance block shows students below 70%

**Analytics** (`/admin/analytics/`)

- [ ] changing a filter updates cards and charts without reloading
- [ ] «Открыть список студентов» opens the user list with the same filters
- [ ] a link with filters in the address opens the page with those filters

**Registration rules**

- [ ] enrolling a student over 21 credits shows an error
- [ ] enrolling into a full course (Information Security) shows an error

**Requests**

- [ ] approving a pending request changes its status and sends a message to the sender

## Found a bug?

Open an issue with the **Bug** template (`.github/ISSUE_TEMPLATE/bug.md`): steps to reproduce,
what you expected, what happened. When fixing it, add a test that fails without the fix.
