"""JSON shapes shared by the API views.

The field names and the letter-grade scale match the ones the Angular frontend expects
(same rules as the Java version: A >= 95 ... F < 50).
"""

PASSING_SCORE = 50

LETTERS = (
    (95, "A"), (90, "A-"), (85, "B+"), (80, "B"), (75, "B-"),
    (70, "C+"), (65, "C"), (60, "C-"), (55, "D+"), (50, "D"),
)

POINTS = {
    "A": 4.0, "A-": 3.67, "B+": 3.33, "B": 3.0, "B-": 2.67,
    "C+": 2.33, "C": 2.0, "C-": 1.67, "D+": 1.33, "D": 1.0, "F": 0.0,
}


def letter_for(total):
    if total is None:
        return None
    for threshold, letter in LETTERS:
        if total >= threshold:
            return letter
    return "F"


def points_for(letter):
    return POINTS.get(letter, 0.0)


def full_name(user):
    return user.get_full_name() or user.username


def course_code(course):
    """Courses created before the API existed have no code yet — fall back to the name."""
    return course.code or course.name


def instructors_of(course):
    return ", ".join(full_name(teacher) for teacher in course.instructors.all())


def user_json(user):
    return {
        "id": str(user.pk),
        "username": user.username,
        "fullName": full_name(user),
        "role": user.role,
        "program": user.major or None,
        "year": user.year_of_study,
        "gpa": float(user.gpa) if user.gpa is not None else None,
        "department": user.school or None,
        "title": user.title or None,
    }


def enrollment_total(enrollment):
    """Total is only known once all three marks are entered."""
    parts = (enrollment.attestation1, enrollment.attestation2, enrollment.final_exam)
    if any(part is None for part in parts):
        return None
    return sum(parts)


def enrollment_json(enrollment):
    total = enrollment_total(enrollment)
    return {
        "code": course_code(enrollment.course),
        "title": enrollment.course.name,
        "credits": enrollment.course.credits,
        "att1": enrollment.attestation1,
        "att2": enrollment.attestation2,
        "finalScore": enrollment.final_exam,
        "total": total,
        "letter": letter_for(total),
    }


def session_json(session):
    return {
        "code": course_code(session.course),
        "title": session.course.name,
        "kind": session.kind,
        "day": session.day_of_week,
        "start": session.start_time.strftime("%H:%M"),
        "end": session.end_time.strftime("%H:%M"),
        "room": session.room,
        "instructor": instructors_of(session.course),
    }
