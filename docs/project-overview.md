# Project overview

## Problem and users

Students, teachers and university staff use different tools for registration, grades, schedule,
attendance and the library, and much of it is still done by hand. Students cannot see their courses,
grades and schedule in one place, and staff have no single view of who is behind, which courses are full
and which requests are waiting.

**Users:** students, teachers, managers (dean's office) and administrators.

## Aim

Build one University Management System where students, teachers and staff do registration, grades,
schedule, attendance, library and requests in one place, with an admin panel to control and analyse it.

## Objectives

1. Students can register for courses with automatic checks: maximum 21 credits, free places,
   no registration after 3 failed courses.
2. Students can see their schedule, grades, transcript and attendance; teachers can enter grades and attendance.
3. Access depends on the role (admin, manager, teacher, student); passwords are stored only as hashes
   and every important action is written to a log.
4. Admins and managers have a panel with search, filters, a dashboard and analytics
   (debts, GPA, attendance, course fill).
5. The admin panel works in two languages (Russian and English) and is covered by automated tests.
