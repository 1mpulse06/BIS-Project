# Backend

**Owner:** Shadeyev Amir

Planned:
- API for courses and registration
- limit for courses: a student cannot register for more than 21 credits

The same rule is already checked in the admin panel (`admin-panel/ums/models.py`, `Enrollment.clean`),
keep the limits the same.

The JSON API the site uses is already implemented in the Django project
(`admin-panel/ums/api/`): token auth, schedule, registration with the 21-credit limit,
grades, transcript, attendance, library, messages and tasks.

Keep the business rules in one place — `admin-panel/ums/models.py` (`Enrollment.clean`)
and the registration view that wraps it in `transaction.atomic()`.
