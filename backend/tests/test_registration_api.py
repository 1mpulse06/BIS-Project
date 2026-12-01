"""API tests for the portal backend: login, role access, course registration rules, grades.

Run from the backend folder:  pytest tests/test_registration_api.py -v
Uses an in-memory SQLite database, so it does not touch ums.db.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.database import Base, get_db
from app.db.models import Course, Enrollment, Role, User
from app.main import app

PASSWORD = "Test-pass-1"


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autocommit=False, autoflush=False)()
    app.dependency_overrides[get_db] = lambda: (yield session)
    yield session
    app.dependency_overrides.clear()
    session.close()


@pytest.fixture()
def client(db):
    return TestClient(app)


def make_user(db, username, role=Role.STUDENT, program="CS", year=2):
    user = User(username=username, password_hash=hash_password(PASSWORD), first_name="T", last_name=username,
                role=role, program=program, year=year)
    db.add(user); db.commit()
    return user


def make_course(db, code, credits=3, capacity=30, major="Any", year=0):
    course = Course(code=code, title=f"Title {code}", credits=credits, capacity=capacity, target_major=major, target_year=year)
    db.add(course); db.commit()
    return course


def mark(db, student, course, a1, a2, fin):
    db.add(Enrollment(student_id=student.id, course_id=course.id, att1=a1, att2=a2, final_score=fin)); db.commit()


def failed_courses(db, student, n):
    """Give the student n courses with a total of 30 (below the pass mark of 50)."""
    for i in range(n):
        mark(db, student, make_course(db, f"OLD{student.id}{i}", credits=1), 10, 10, 10)


def login(client, username, password=PASSWORD):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def auth(client, username):
    token = login(client, username).json()["token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- login and access ----------
def test_login_ok_returns_token(client, db):
    make_user(db, "s1")
    r = login(client, "s1")
    assert r.status_code == 200 and r.json()["token"]


def test_login_wrong_password_is_401(client, db):
    make_user(db, "s1")
    assert login(client, "s1", "wrong").status_code == 401


def test_login_unknown_user_is_401(client, db):
    assert login(client, "nobody").status_code == 401


def test_me_without_token_is_rejected(client):
    assert client.get("/api/me").status_code in (401, 403)


def test_teacher_cannot_register_for_courses(client, db):
    make_user(db, "t1", role=Role.TEACHER)
    make_course(db, "C1")
    r = client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "t1"))
    assert r.status_code == 403


# ---------- registration rules ----------
def test_student_can_register_for_free_course(client, db):
    make_user(db, "s1"); make_course(db, "C1")
    r = client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1"))
    assert r.status_code == 200 and r.json()["credits"] == 3


def test_duplicate_registration_is_409(client, db):
    make_user(db, "s1"); make_course(db, "C1")
    h = auth(client, "s1")
    client.post("/api/registration", json={"code": "C1"}, headers=h)
    assert client.post("/api/registration", json={"code": "C1"}, headers=h).status_code == 409


def test_unknown_course_is_404(client, db):
    make_user(db, "s1")
    assert client.post("/api/registration", json={"code": "NOPE"}, headers=auth(client, "s1")).status_code == 404


def test_exactly_21_credits_is_allowed(client, db):
    s = make_user(db, "s1")
    for i in range(3): mark(db, s, make_course(db, f"A{i}", credits=6), None, None, None)   # 18 credits
    make_course(db, "C3", credits=3)
    assert client.post("/api/registration", json={"code": "C3"}, headers=auth(client, "s1")).status_code == 200


def test_22_credits_is_rejected(client, db):
    s = make_user(db, "s1")
    for i in range(3): mark(db, s, make_course(db, f"A{i}", credits=6), None, None, None)   # 18 credits
    make_course(db, "C4", credits=4)
    r = client.post("/api/registration", json={"code": "C4"}, headers=auth(client, "s1"))
    assert r.status_code == 409 and "Credit limit" in r.json()["error"]


def test_full_course_is_rejected(client, db):
    other = make_user(db, "s2"); make_user(db, "s1")
    course = make_course(db, "C1", capacity=1); mark(db, other, course, None, None, None)
    r = client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1"))
    assert r.status_code == 409 and "No free places" in r.json()["error"]


def test_wrong_major_is_rejected(client, db):
    make_user(db, "s1", program="BS"); make_course(db, "C1", major="CS")
    assert client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1")).status_code == 409


def test_wrong_year_is_rejected(client, db):
    make_user(db, "s1", year=1); make_course(db, "C1", year=3)
    assert client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1")).status_code == 409


def test_two_failed_courses_can_still_register(client, db):
    s = make_user(db, "s1"); failed_courses(db, s, 2); make_course(db, "C1")
    assert client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1")).status_code == 200


def test_three_failed_courses_close_registration(client, db):
    """README / Django panel: registration is closed after 3 failed courses."""
    s = make_user(db, "s1"); failed_courses(db, s, 3); make_course(db, "C1")
    r = client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1"))
    assert r.status_code == 409 and "failed" in r.json()["error"]


def test_four_failed_courses_close_registration(client, db):
    s = make_user(db, "s1"); failed_courses(db, s, 4); make_course(db, "C1")
    assert client.post("/api/registration", json={"code": "C1"}, headers=auth(client, "s1")).status_code == 409


def test_registration_list_marks_course_not_eligible_after_three_failed(client, db):
    """The course list shown to the student must agree with the enrol endpoint."""
    s = make_user(db, "s1"); failed_courses(db, s, 3); make_course(db, "C1")
    rows = client.get("/api/registration", headers=auth(client, "s1")).json()["courses"]
    row = next(r for r in rows if r["code"] == "C1")
    assert row["eligible"] is False and row["reason"] == "Too many failed courses"


# ---------- grades ----------
def test_teacher_cannot_save_out_of_range_mark(client, db):
    t = make_user(db, "t1", role=Role.TEACHER); s = make_user(db, "s1")
    c = make_course(db, "C1"); c.instructors.append(t); db.commit(); mark(db, s, c, None, None, None)
    r = client.post("/api/grades", json={"code": "C1", "studentId": s.id, "att1": 31, "att2": 10, "finalScore": 10}, headers=auth(client, "t1"))
    assert r.status_code == 422


def test_student_cannot_save_marks(client, db):
    s = make_user(db, "s1"); c = make_course(db, "C1"); mark(db, s, c, None, None, None)
    r = client.post("/api/grades", json={"code": "C1", "studentId": s.id, "att1": 30, "att2": 30, "finalScore": 40}, headers=auth(client, "s1"))
    assert r.status_code == 403


def test_teacher_cannot_grade_someone_elses_course(client, db):
    make_user(db, "t1", role=Role.TEACHER); s = make_user(db, "s1")
    c = make_course(db, "C1"); mark(db, s, c, None, None, None)      # t1 does not teach C1
    r = client.post("/api/grades", json={"code": "C1", "studentId": s.id, "att1": 30, "att2": 30, "finalScore": 40}, headers=auth(client, "t1"))
    assert r.status_code in (403, 404)


def test_saved_mark_appears_in_student_transcript(client, db):
    t = make_user(db, "t1", role=Role.TEACHER); s = make_user(db, "s1")
    c = make_course(db, "C1"); c.instructors.append(t); db.commit(); mark(db, s, c, None, None, None)
    client.post("/api/grades", json={"code": "C1", "studentId": s.id, "att1": 30, "att2": 30, "finalScore": 40}, headers=auth(client, "t1"))
    tr = client.get("/api/transcript", headers=auth(client, "s1")).json()
    assert tr["gpa"] == 4.0 and tr["entries"][0]["letter"] == "A"


def test_transcript_gpa_is_weighted_by_credits(client, db):
    s = make_user(db, "s1")
    mark(db, s, make_course(db, "BIG", credits=6), 30, 30, 40)     # 100 -> 4.0
    mark(db, s, make_course(db, "SMALL", credits=1), 0, 0, 0)      # 0   -> 0.0
    tr = client.get("/api/transcript", headers=auth(client, "s1")).json()
    assert tr["gpa"] == pytest.approx(round(4.0 * 6 / 7, 2))
