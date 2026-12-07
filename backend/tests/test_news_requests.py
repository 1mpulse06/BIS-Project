"""News and service requests."""
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.database import Base, get_db
from app.db.models import Book, Course, News, Role, User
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
            News(title="Hello", content="First news"),
            Book(title="Clean Code", author="Robert C. Martin", isbn="9780132350884", copies=3),
        ])
        db.commit()

    def override():
        with Session() as db:
            yield db

    app.dependency_overrides[get_db] = override
    return TestClient(app)


def test_news_and_own_requests():
    try:
        client = client_with_data()
        token = client.post("/api/auth/login", json={"username": "aliya", "password": "pw"}).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert [n["title"] for n in client.get("/api/news", headers=headers).json()["news"]] == ["Hello"]
        created = client.post("/api/requests", json={"content": "Certificate, please"}, headers=headers)
        assert created.status_code == 201 and created.json()["requests"][0]["status"] == "PENDING"
        assert client.post("/api/requests", json={"content": "a"}, headers=headers).status_code >= 400
        assert client.get("/api/news").status_code == 401
    finally:
        app.dependency_overrides.clear()
