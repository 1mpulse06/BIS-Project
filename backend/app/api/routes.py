from datetime import date, timedelta
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.security import create_token, current_user, require, verify_password
from app.db.database import get_db
from app.db.models import Attendance, Book, ClassSession, Course, Enrollment, Loan, Message, News, Role, ServiceRequest, Task, User
from app.services.portal import MAX_CREDITS, MAX_FAILED_COURSES, PASSING_SCORE, enrollment_json, fail, instructors, letter, library_payload, messages_payload, registration_payload, registration_preview, require_course, schedule_payload, search_payload, task_rows, user_json

router = APIRouter(prefix="/api")

class LoginIn(BaseModel): username: str = Field(min_length=1); password: str = Field(min_length=1)
class CodeIn(BaseModel): code: str = Field(min_length=1, max_length=100)
class MarkIn(BaseModel): code: str; studentId: int; att1: int = Field(ge=0, le=30); att2: int = Field(ge=0, le=30); finalScore: int = Field(ge=0, le=40)
class AttendanceIn(BaseModel): sessionId: int; studentId: int; date: date; status: str
class BookIn(BaseModel): bookId: int
class LoanIn(BaseModel): loanId: int
class MessageIn(BaseModel): recipient: str = Field(min_length=1); body: str = Field(min_length=1, max_length=2000)
class TaskIn(BaseModel): title: str = Field(min_length=1, max_length=200); dueDate: date; priority: str
class DoneIn(BaseModel): id: int; done: bool
class RequestIn(BaseModel): content: str = Field(min_length=5, max_length=500)

@router.post("/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == data.username.strip()))
    if not user or not user.active or not verify_password(data.password, user.password_hash): fail(401, "Invalid username or password")
    return {"token": create_token(user), "user": user_json(user)}

@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(_: User = Depends(current_user)): return None

@router.get("/me")
def me(user: User = Depends(current_user)): return user_json(user)

@router.get("/schedule")
def schedule(user: User = Depends(current_user), db: Session = Depends(get_db)): return schedule_payload(db, user)

@router.get("/registration")
def registration(user: User = Depends(require(Role.STUDENT)), db: Session = Depends(get_db)): return registration_payload(db, user)

@router.post("/registration/preview")
def preview_registration(data: CodeIn, user: User = Depends(require(Role.STUDENT)), db: Session = Depends(get_db)):
    return registration_preview(db, user, data.code.strip())

@router.post("/registration")
def enroll(data: CodeIn, user: User = Depends(require(Role.STUDENT)), db: Session = Depends(get_db)):
    course = require_course(db, data.code.strip())
    if db.scalar(select(Enrollment).where(Enrollment.student_id == user.id, Enrollment.course_id == course.id)): fail(409, "Already registered")
    current = db.scalars(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.student_id == user.id)).unique().all()
    if course.target_major != "Any" and course.target_major != user.program: fail(409, f"Only for {course.target_major}")
    if course.target_year and course.target_year != user.year: fail(409, f"Only for year {course.target_year}")
    if sum(x.course.credits for x in current) + course.credits > MAX_CREDITS: fail(409, f"Credit limit is {MAX_CREDITS}")
    if sum(1 for x in current if x.total is not None and x.total < PASSING_SCORE) >= MAX_FAILED_COURSES: fail(409, "Too many failed courses")
    if registration_preview(db, user, course.code)["hasConflicts"]:
        fail(409, "This course overlaps with your current schedule")
    count = db.scalar(select(__import__('sqlalchemy').func.count()).select_from(Enrollment).where(Enrollment.course_id == course.id))
    if count >= course.capacity: fail(409, "No free places")
    db.add(Enrollment(student_id=user.id, course_id=course.id)); db.commit()
    return registration_payload(db, user)

@router.get("/grades")
def grades(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == Role.STUDENT:
        rows = db.scalars(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.student_id == user.id).join(Enrollment.course).order_by(Course.code)).unique().all()
        return {"role": "STUDENT", "rows": [enrollment_json(x) for x in rows]}
    if user.role != Role.TEACHER: fail(403, "Grades are not available for your role")
    courses = db.scalars(select(Course).options(joinedload(Course.enrollments).joinedload(Enrollment.student)).where(Course.instructors.any(User.id == user.id)).order_by(Course.code)).unique().all()
    return {"role": "TEACHER", "courses": [
        {"code": c.code, "title": c.title, "students": [
            {"id": str(e.student.id), "fullName": e.student.full_name, "att1": e.att1,
             "att2": e.att2, "finalScore": e.final_score, "total": e.total,
             "letter": letter(e.total)}
            for e in sorted(c.enrollments, key=lambda e: e.student.last_name)
        ]}
        for c in courses
    ]}

@router.post("/grades")
def save_mark(data: MarkIn, user: User = Depends(require(Role.TEACHER)), db: Session = Depends(get_db)):
    course = db.scalar(select(Course).where((Course.code == data.code.strip()) | (Course.title == data.code.strip()), Course.instructors.any(User.id == user.id)))
    if not course: fail(403, "You do not teach this course")
    row = db.scalar(select(Enrollment).where(Enrollment.course_id == course.id, Enrollment.student_id == data.studentId))
    if not row: fail(400, "Student is not registered to this course")
    row.att1, row.att2, row.final_score = data.att1, data.att2, data.finalScore; db.commit(); return {"ok": True}

@router.get("/transcript")
def transcript(user: User = Depends(require(Role.STUDENT)), db: Session = Depends(get_db)):
    rows = db.scalars(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.student_id == user.id).join(Enrollment.course).order_by(Course.code)).unique().all()
    entries=[]; earned=0; credits=0; weighted=0.0
    from app.services.portal import points
    for row in rows:
        grade = letter(row.total)
        if grade is None: continue
        passed = row.total >= PASSING_SCORE; p = points(grade); credits += row.course.credits; weighted += p * row.course.credits; earned += row.course.credits if passed else 0
        entries.append({"code":row.course.code,"title":row.course.title,"credits":row.course.credits,"letter":grade,"points":p,"passed":passed})
    return {"credits": earned, "gpa": round(weighted / credits, 2) if credits else 0, "entries": entries}

@router.get("/attendance")
def attendance(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == Role.STUDENT:
        enrollments = db.scalars(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.student_id == user.id)).unique().all()
        records = db.scalars(select(Attendance).options(joinedload(Attendance.session).joinedload(ClassSession.course), joinedload(Attendance.student)).where(Attendance.student_id == user.id).order_by(Attendance.date.desc()).limit(20)).unique().all()
        summary=[]
        for e in enrollments:
            course_records=[r for r in records if r.session.course_id == e.course_id]
            summary.append({"code":e.course.code,"title":e.course.title,"present":sum(r.status in ("PRESENT","LATE") for r in course_records),"total":len(course_records)})
        return {"role":"STUDENT","summary":summary,"records":[{"code":r.session.course.code,"student":r.student.full_name,"date":r.date.isoformat(),"status":r.status} for r in records]}
    if user.role != Role.TEACHER: fail(403, "Attendance is not available for your role")
    sessions=db.scalars(select(ClassSession).options(joinedload(ClassSession.course).joinedload(Course.enrollments).joinedload(Enrollment.student)).where(ClassSession.course.has(Course.instructors.any(User.id == user.id))).order_by(ClassSession.day, ClassSession.start)).unique().all()
    record_query = (
        select(Attendance)
        .options(joinedload(Attendance.session).joinedload(ClassSession.course), joinedload(Attendance.student))
        .where(Attendance.session.has(ClassSession.course.has(Course.instructors.any(User.id == user.id))))
        .order_by(Attendance.date.desc())
        .limit(20)
    )
    records = db.scalars(record_query).unique().all()
    return {"role":"TEACHER","sessions":[{"id":s.id,"code":s.course.code,"title":s.course.title,"day":s.day,"start":s.start.strftime('%H:%M'),"end":s.end.strftime('%H:%M'),"students":[{"id":str(e.student.id),"username":e.student.username,"fullName":e.student.full_name} for e in s.course.enrollments]} for s in sessions],"records":[{"code":r.session.course.code,"student":r.student.full_name,"date":r.date.isoformat(),"status":r.status} for r in records]}

@router.post("/attendance")
def mark_attendance(data: AttendanceIn, user: User = Depends(require(Role.TEACHER)), db: Session = Depends(get_db)):
    if data.status.upper() not in {"PRESENT","ABSENT","LATE"}: fail(400, "Status must be PRESENT, ABSENT or LATE")
    session=db.scalar(select(ClassSession).where(ClassSession.id == data.sessionId, ClassSession.course.has(Course.instructors.any(User.id == user.id))))
    if not session: fail(403, "This session is not yours")
    if not db.scalar(select(Enrollment).where(Enrollment.course_id == session.course_id, Enrollment.student_id == data.studentId)): fail(400, "Student is not registered to this course")
    record=db.scalar(select(Attendance).where(Attendance.session_id == session.id, Attendance.student_id == data.studentId, Attendance.date == data.date))
    if record: record.status=data.status.upper()
    else: db.add(Attendance(session_id=session.id, student_id=data.studentId, date=data.date, status=data.status.upper()))
    db.commit(); return {"ok": True}

@router.get("/search")
def search(q: str = "", _: User = Depends(current_user), db: Session = Depends(get_db)): return search_payload(db, q)

@router.get("/library")
def library(user: User = Depends(current_user), db: Session = Depends(get_db)): return library_payload(db, user)

@router.post("/library/borrow")
def borrow(data: BookIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    book = db.get(Book, data.bookId)
    if not book: fail(404, "Book not found")
    if db.scalar(select(Loan).where(Loan.book_id == book.id, Loan.user_id == user.id, Loan.returned_at.is_(None))): fail(409, "You already have this book")
    active = db.scalar(select(__import__('sqlalchemy').func.count()).select_from(Loan).where(Loan.book_id == book.id, Loan.returned_at.is_(None)))
    if active >= book.copies: fail(409, "No copies available")
    db.add(Loan(book_id=book.id, user_id=user.id, due_at=date.today() + timedelta(days=14))); db.commit()
    return library_payload(db, user)

@router.post("/library/return")
def return_book(data: LoanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    loan = db.scalar(select(Loan).where(Loan.id == data.loanId, Loan.user_id == user.id, Loan.returned_at.is_(None)))
    if not loan: fail(404, "Loan not found")
    loan.returned_at = date.today(); db.commit(); return library_payload(db, user)

@router.get("/messages")
def messages(user: User = Depends(current_user), db: Session = Depends(get_db)): return messages_payload(db, user)

@router.post("/messages")
def send_message(data: MessageIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    recipient = db.scalar(select(User).where(User.username == data.recipient.strip()))
    if not recipient: fail(400, "Unknown recipient")
    if recipient.id == user.id: fail(400, "You cannot message yourself")
    db.add(Message(sender_id=user.id, recipient_id=recipient.id, body=data.body.strip())); db.commit()
    return messages_payload(db, user)

@router.get("/tasks")
def tasks(_: User = Depends(current_user), db: Session = Depends(get_db)): return {"tasks": task_rows(db)}

@router.post("/tasks", status_code=201)
def add_task(data: TaskIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.priority.upper() not in {"HIGH", "MEDIUM", "LOW"}: fail(400, "Priority must be HIGH, MEDIUM or LOW")
    db.add(Task(title=data.title.strip(), due_date=data.dueDate, priority=data.priority.upper())); db.commit()
    return {"tasks": task_rows(db)}

@router.post("/tasks/done")
def task_done(data: DoneIn, _: User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.get(Task, data.id)
    if not task: fail(404, "Task not found")
    task.done = data.done; db.commit(); return {"tasks": task_rows(db)}

@router.get("/news")
def news(_: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(News).order_by(News.created_at.desc(), News.id.desc()).limit(30)).all()
    return {"news": [{"id": n.id, "title": n.title, "content": n.content, "author": n.author,
                      "createdAt": n.created_at.date().isoformat()} for n in rows]}

def request_rows(db: Session, user: User):
    rows = db.scalars(select(ServiceRequest).where(ServiceRequest.sender_id == user.id).order_by(ServiceRequest.id.desc())).all()
    return {"requests": [{"id": r.id, "content": r.content, "status": r.status,
                          "createdAt": r.created_at.date().isoformat()} for r in rows]}

@router.get("/requests")
def my_requests(user: User = Depends(current_user), db: Session = Depends(get_db)): return request_rows(db, user)

@router.post("/requests", status_code=201)
def send_request(data: RequestIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if len(data.content.strip()) < 5: fail(400, "The request is too short")
    db.add(ServiceRequest(sender_id=user.id, content=data.content.strip())); db.commit()
    return request_rows(db, user)
