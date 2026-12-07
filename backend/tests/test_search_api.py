"""Search over courses, books and people."""
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.database import Base, get_db
from app.db.models import Book, Course, Role, User
from app.main import app

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


def client_with_data():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        db.add_all([
            User(username="aliya", password_hash=hash_password("pw"), first_name="Aliya", last_name="Serik", role=Role.STUDENT),
            Course(code="CS101", title="Programming Fundamentals", credits=4, target_major="Any", target_year=0, capacity=30),
            Book(title="Clean Code", author="Robert C. Martin", isbn="9780132350884", copies=3),
        ])
        db.commit()

    def override():
        with Session() as db:
            yield db

    app.dependency_overrides[get_db] = override
    return TestClient(app)


def test_search_finds_three_kinds_of_data():
    try:
        client = client_with_data()
        token = client.post("/api/auth/login", json={"username": "aliya", "password": "pw"}).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        find = lambda q: client.get("/api/search", params={"q": q}, headers=headers).json()

        assert [c["code"] for c in find("program")["courses"]] == ["CS101"]
        assert [b["title"] for b in find("martin")["books"]] == ["Clean Code"]
        assert [p["username"] for p in find("aliya serik")["people"]] == ["aliya"]
        assert find("a") == {"courses": [], "books": [], "people": []}   # too short
        assert find("%%")["people"] == []                                  # "%" is not a wildcard
        assert client.get("/api/search", params={"q": "code"}).status_code == 401
    finally:
        app.dependency_overrides.clear()
