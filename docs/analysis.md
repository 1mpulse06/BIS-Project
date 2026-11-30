# Analysis

## Competitor analysis

| Competitor | What they do well | Weak points | How we are different |
|---|---|---|---|
| **Platonus** (academic information system used by many universities in Kazakhstan) | Covers the full academic process: curricula, registration, grades, transcripts; adapted to Kazakhstan's education rules | Large and complex, interface is hard for new users, customisation depends on the vendor | Small, simple system for one university; registration rules, analytics and the admin dashboard are built in and easy to change |
| **Moodle** (open-source LMS) | Free, very popular, many plugins for courses, assignments and quizzes | Focused on teaching content, not on administration: no built-in registration limits, schedule or library | We focus on university administration: registration with checks, schedule, attendance, library, requests |
| **Canvas LMS** (Instructure) | Modern interface, good mobile app, strong course and grade tools | Paid for institutions, administration of registration and student records is done in other systems | One system that joins student records, registration and analytics; free to run on our own server |

## SWOT

| | |
|---|---|
| **Strengths** — registration rules checked automatically (21 credits, places, failed courses); role-based access and action log; dashboard with "needs attention" and analytics with filters; two languages in the admin panel; automated tests | **Weaknesses** — student portal (Angular) and admin panel use separate backends; SQLite in development; small team and short time; no mobile app |
| **Opportunities** — universities want simple, local systems instead of large expensive ones; can connect email notifications, PDF reports, Excel import; can grow into a full student portal | **Threats** — existing systems (Platonus, Moodle) are already used and trusted; personal data must be protected; mistakes in grades or registration directly affect students |
