from datetime import date, datetime, timedelta
from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload
from app.db.models import Attendance, Book, ClassSession, Course, Enrollment, Loan, Message, Role, Task, User

MAX_CREDITS, MAX_FAILED_COURSES, PASSING_SCORE = 21, 3, 50
POINTS = ((95, "A", 4.0), (90, "A-", 3.67), (85, "B+", 3.33), (80, "B", 3.0), (75, "B-", 2.67), (70, "C+", 2.33), (65, "C", 2.0), (60, "C-", 1.67), (55, "D+", 1.33), (50, "D", 1.0))


def fail(status: int, detail: str):
    raise HTTPException(status_code=status, detail=detail)


def letter(total: int | None) -> str | None:
    if total is None: return None
    return next((name for limit, name, _ in POINTS if total >= limit), "F")


def points(value: str) -> float:
    return next((score for _, name, score in POINTS if name == value), 0.0)


def user_json(user: User) -> dict:
    return {"id": str(user.id), "username": user.username, "fullName": user.full_name, "role": user.role, "program": user.program, "year": user.year, "gpa": user.gpa, "department": user.department, "title": user.title}


def instructors(course: Course) -> str:
    return ", ".join(user.full_name for user in course.instructors)


def enrollment_json(row: Enrollment) -> dict:
    return {"code": row.course.code, "title": row.course.title, "credits": row.course.credits, "att1": row.att1, "att2": row.att2, "finalScore": row.final_score, "total": row.total, "letter": letter(row.total)}


def registration_payload(db: Session, user: User) -> dict:
    enrolled = db.scalars(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.student_id == user.id)).unique().all()
    enrolled_ids = {x.course_id for x in enrolled}; credits = sum(x.course.credits for x in enrolled)
    failed = sum(1 for x in enrolled if x.total is not None and x.total < PASSING_SCORE)
    courses = db.scalars(
        select(Course)
        .options(joinedload(Course.instructors), joinedload(Course.enrollments), selectinload(Course.sessions))
        .order_by(Course.code)
    ).unique().all()
    rows = []
    for course in courses:
        reason = None
        if course.id in enrolled_ids: reason = "Already registered"
        elif credits + course.credits > MAX_CREDITS: reason = f"Credit limit is {MAX_CREDITS}"
        elif failed >= MAX_FAILED_COURSES: reason = "Too many failed courses"
        elif course.target_major != "Any" and course.target_major != user.program: reason = f"Only for {course.target_major}"
        elif course.target_year and course.target_year != user.year: reason = f"Only for year {course.target_year}"
        elif len(course.enrollments) >= course.capacity: reason = "No free places"
        rows.append({
            "code": course.code,
            "title": course.title,
            "credits": course.credits,
            "instructor": instructors(course),
            "targetMajor": course.target_major,
            "targetYear": course.target_year,
            "lectureDays": sorted({session.day for session in course.sessions if session.kind == "LECTURE"}),
            "enrolled": course.id in enrolled_ids,
            "eligible": reason is None,
            "reason": reason,
        })
    return {"credits": credits, "limit": MAX_CREDITS, "courses": rows}


def require_course(db: Session, code: str) -> Course:
    course = db.scalar(select(Course).where((Course.code == code) | (Course.title == code)))
    if not course: fail(404, "Course not found")
    return course


def schedule_payload(db: Session, user: User) -> dict:
    if user.role == Role.STUDENT:
        course_ids = select(Enrollment.course_id).where(Enrollment.student_id == user.id)
        courses = db.scalars(select(Course).options(joinedload(Course.instructors), joinedload(Course.enrollments)).where(Course.id.in_(course_ids))).unique().all()
    elif user.role == Role.TEACHER:
        courses = db.scalars(select(Course).options(joinedload(Course.instructors), joinedload(Course.enrollments)).where(Course.instructors.any(User.id == user.id))).unique().all()
    else:
        courses = db.scalars(select(Course).options(joinedload(Course.instructors), joinedload(Course.enrollments))).unique().all()
    sessions = db.scalars(select(ClassSession).options(joinedload(ClassSession.course).joinedload(Course.instructors)).where(ClassSession.course_id.in_([c.id for c in courses])).order_by(ClassSession.day, ClassSession.start)).unique().all() if courses else []
    return {"courses": [{"code": c.code, "title": c.title, "credits": c.credits, "instructor": instructors(c), "score": next((e.total for e in c.enrollments if e.student_id == user.id), None) if user.role == Role.STUDENT else None, "grade": letter(next((e.total for e in c.enrollments if e.student_id == user.id), None)) if user.role == Role.STUDENT else None} for c in courses], "sessions": [{"code": s.course.code, "title": s.course.title, "kind": s.kind, "day": s.day, "start": s.start.strftime("%H:%M"), "end": s.end.strftime("%H:%M"), "room": s.room, "instructor": instructors(s.course)} for s in sessions]}


def registration_preview(db: Session, user: User, code: str) -> dict:
    """Return the student's existing week plus an unpersisted candidate course."""
    candidate = require_course(db, code)
    if db.scalar(select(Enrollment).where(Enrollment.student_id == user.id, Enrollment.course_id == candidate.id)):
        fail(409, "Already registered")

    existing_ids = select(Enrollment.course_id).where(Enrollment.student_id == user.id)
    sessions = db.scalars(
        select(ClassSession)
        .options(joinedload(ClassSession.course).joinedload(Course.instructors))
        .where((ClassSession.course_id.in_(existing_ids)) | (ClassSession.course_id == candidate.id))
        .order_by(ClassSession.day, ClassSession.start)
    ).unique().all()
    items = [
        {
            "code": session.course.code,
            "title": session.course.title,
            "kind": session.kind,
            "day": session.day,
            "start": session.start.strftime("%H:%M"),
            "end": session.end.strftime("%H:%M"),
            "room": session.room,
            "instructor": instructors(session.course),
            "status": "NEW" if session.course_id == candidate.id else "EXISTING",
            "courseId": session.course_id,
        }
        for session in sessions
    ]
    conflict_indexes: set[int] = set()
    for index, first in enumerate(sessions):
        for other_index, second in enumerate(sessions[index + 1 :], index + 1):
            if first.course_id == second.course_id or first.day != second.day:
                continue
            if first.start < second.end and second.start < first.end:
                conflict_indexes.update((index, other_index))
    for index in conflict_indexes:
        items[index]["status"] = "CONFLICT"
    return {"course": {"code": candidate.code, "title": candidate.title}, "sessions": items, "hasConflicts": bool(conflict_indexes)}


def search_payload(db: Session, query: str) -> dict:
    """Search courses, books and people. Every word of the query must match one of the columns."""
    words = query.strip()[:100].split()
    if len("".join(words)) < 2:
        return {"courses": [], "books": [], "people": []}

    def matches(*columns):
        # SQLite ignores letter case only for Latin letters, so other spellings are tried as well.
        # autoescape: "%" and "_" typed by a user are searched as ordinary characters.
        return and_(*[
            or_(*[column.contains(form, autoescape=True)
                  for column in columns for form in {word, word.lower(), word.title()}])
            for word in words
        ])

    courses = db.scalars(
        select(Course).options(joinedload(Course.instructors))
        .where(matches(Course.code, Course.title)).order_by(Course.code).limit(20)
    ).unique().all()
    books = db.scalars(select(Book).where(matches(Book.title, Book.author, Book.isbn)).order_by(Book.title).limit(20)).all()
    people = db.scalars(
        select(User).where(User.active.is_(True), matches(User.username, User.first_name, User.last_name))
        .order_by(User.last_name).limit(20)
    ).all()
    taken = dict(db.execute(
        select(Loan.book_id, func.count()).where(Loan.returned_at.is_(None)).group_by(Loan.book_id)
    ).all())
    return {
        "courses": [{"code": c.code, "title": c.title, "credits": c.credits, "instructor": instructors(c)} for c in courses],
        "books": [{"title": b.title, "author": b.author, "isbn": b.isbn, "copies": b.copies,
                   "available": max(b.copies - taken.get(b.id, 0), 0)} for b in books],
        "people": [{"username": u.username, "fullName": u.full_name, "role": u.role} for u in people],
    }


def library_payload(db: Session, user: User) -> dict:
    books = db.scalars(select(Book).order_by(Book.title)).all()
    loans = db.scalars(select(Loan).options(joinedload(Loan.book)).where(Loan.user_id == user.id).order_by(Loan.returned_at, Loan.borrowed_at.desc())).unique().all()
    return {"books": [{"id": b.id, "title": b.title, "author": b.author, "isbn": b.isbn, "copies": b.copies, "available": max(b.copies - db.scalar(select(func.count()).select_from(Loan).where(Loan.book_id == b.id, Loan.returned_at.is_(None))), 0)} for b in books], "loans": [{"id": l.id, "title": l.book.title, "borrowedAt": l.borrowed_at.isoformat(), "dueAt": l.due_at.isoformat(), "returnedAt": l.returned_at.isoformat() if l.returned_at else None} for l in loans]}


def messages_payload(db: Session, user: User) -> dict:
    inbox = db.scalars(select(Message).options(joinedload(Message.sender), joinedload(Message.recipient)).where(Message.recipient_id == user.id).order_by(Message.sent_at.desc())).unique().all()
    sent = db.scalars(select(Message).options(joinedload(Message.sender), joinedload(Message.recipient)).where(Message.sender_id == user.id).order_by(Message.sent_at.desc())).unique().all()
    row = lambda m: {"sender": m.sender.username, "recipient": m.recipient.username, "body": m.body, "sentAt": m.sent_at.strftime("%Y-%m-%d %H:%M")}
    contacts = db.scalars(select(User).where(User.id != user.id).order_by(User.last_name, User.first_name)).all()
    return {"inbox": [row(m) for m in inbox], "sent": [row(m) for m in sent], "contacts": [{"id": str(x.id), "username": x.username, "fullName": x.full_name} for x in contacts]}


def task_rows(db: Session) -> list[dict]:
    return [{"id": x.id, "title": x.title, "dueDate": x.due_date.isoformat(), "priority": x.priority, "done": x.done} for x in db.scalars(select(Task).order_by(Task.done, Task.due_date, Task.id)).all()]
