"""Development-only idempotent sample data. Run: python -m app.seed."""
import os
from datetime import date, time
from random import Random

from app.core.security import hash_password
from app.db.database import Base, SessionLocal, engine
from app.db.models import News, Book, ClassSession, Course, Enrollment, Role, Task, User


# Course code, English title, credits. Derived from the supplied 2026–2027
# autumn catalogue. The original source's Cyrillic look-alike characters are
# normalized in the two affected codes to make searching and registration sane.
CATALOGUE = [
    ("EN1306", "3D Factory Simulation", 3),
    ("INFS4144", "DevOps I", 3),
    ("CSE297", "ICPC ACM Programming Contest 1", 4),
    ("INFT3230", "IT Audit", 3),
    ("ISE1324", "International Economics 1", 3),
    ("INFT3141", "JS Framework Vue", 3),
    ("INFT3140", "JS Framework Angular", 3),
    ("INFT3139", "JS Framework React", 3),
    ("CSCI1301", "Linux for DevOps and Cloud", 3),
    ("ISE1229", "Microeconomics II (retake)", 3),
    ("CSCI4236", "Power BI: Business Analysis and Data Visualization", 3),
    ("MNG1331", "Python for Business Analytics", 3),
    ("SPD24290", "Senior Project Design II", 7),
    ("INFT4244", "UI/UX Design", 3),
    ("INFT2205", "Web Development", 4),
    ("LAN1159", "Abay Studies", 3),
    ("ISE1306", "Abstract Mathematics I", 3),
    ("KMA1354", "Marine Automation", 8),
    ("CEEN3313", "Automation of Standard Technological Processes", 3),
    ("CEEN1301", "Automated Control Systems with SIMATIC S7-1200", 3),
    ("ACEN4145", "Autonomous Mobile Robot", 3),
    ("LAN1116", "Academic Kazakh Language (B1)", 3),
    ("LAN1116A", "Academic Kazakh Language (B2)", 3),
    ("LAN11102", "Academic Speaking (B1-B2)", 3),
    ("ENG222", "Academic Writing", 3),
    ("LAN1154", "Academic Reading", 3),
    ("INFT1404", "Acceleration of Startups", 3),
    ("MAT1214", "Algebra", 3),
    ("ISE1219", "Algebra I", 3),
    ("CSCI2105", "Algorithms and Data Structures", 3),
    ("FIN1306", "Financial Statement Analysis", 3),
    ("ECO1209", "Data Analysis and Economic Forecasting", 3),
    ("ECO1218", "Data Analysis with Python", 1),
    ("LAN1204", "English for Petroleum Engineers (Coursera)", 2),
    ("CSCI3115", "Computer Architecture", 3),
    ("KMA1316", "Celestial Navigation", 6),
    ("CSCI2104", "Databases", 3),
    ("INFS1301", "Software Security and Secure Development", 3),
    ("MNG1226", "Business Analytics", 3),
    ("STAT1210", "Business Statistics", 3),
]


def random_sessions(course: Course, rng: Random) -> list[ClassSession]:
    """Create two reproducible weekly sessions for a course's demo timetable."""
    sessions = []
    for kind in ("LECTURE", "PRACTICE"):
        day = rng.randint(1, 5)
        hour = rng.randint(8, 16)
        room = f"{rng.randint(1, 4)}{rng.randint(1, 9):02d}"
        sessions.append(ClassSession(course=course, kind=kind, day=day, start=time(hour), end=time(hour + 1), room=room))
    return sessions


def main() -> None:
    if os.environ.get("ENVIRONMENT", "development").lower() == "production":
        raise SystemExit("Refusing to seed production")
    password = os.environ.get("SEED_PASSWORD")
    if not password:
        raise SystemExit("Set SEED_PASSWORD before seeding")

    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(User).count():
            print("Database already contains users; nothing seeded.")
            return

        users = [
            User(username="admin", password_hash=hash_password(password), first_name="Portal", last_name="Admin", role=Role.ADMIN),
            User(username="manager", password_hash=hash_password(password), first_name="Mira", last_name="Manager", role=Role.MANAGER),
            User(username="teacher", password_hash=hash_password(password), first_name="Aruzhan", last_name="Teacher", role=Role.TEACHER, department="FIT", title="Lecturer"),
            User(username="teacher2", password_hash=hash_password(password), first_name="Daniyar", last_name="Suleimenov", role=Role.TEACHER, department="FIT", title="Senior Lecturer"),
            User(username="student", password_hash=hash_password(password), first_name="Ayan", last_name="Student", role=Role.STUDENT, program="CS", year=2, department="FIT"),
            User(username="student2", password_hash=hash_password(password), first_name="Baurzhan", last_name="Amanov", role=Role.STUDENT, program="CS", year=2, department="FIT"),
            User(username="student3", password_hash=hash_password(password), first_name="Aigerim", last_name="Bekova", role=Role.STUDENT, program="CS", year=2, department="FIT"),
            User(username="student4", password_hash=hash_password(password), first_name="Nursultan", last_name="Kadyrov", role=Role.STUDENT, program="CS", year=2, department="FIT"),
            User(username="student5", password_hash=hash_password(password), first_name="Madina", last_name="Omarova", role=Role.STUDENT, program="CS", year=2, department="FIT"),
        ]
        db.add_all(users)
        db.flush()
        teacher, teacher2, student = users[2], users[3], users[4]

        core_courses = [
            Course(code="CS101", title="Programming Fundamentals", credits=4, target_major="CS", target_year=2, capacity=30, instructors=[teacher]),
            Course(code="MATH201", title="Discrete Mathematics", credits=3, target_major="Any", target_year=0, capacity=30, instructors=[teacher2]),
        ]
        catalogue_courses = [
            Course(code=code, title=title, credits=credits, target_major="Any", target_year=0, capacity=30, instructors=[teacher if index % 2 == 0 else teacher2])
            for index, (code, title, credits) in enumerate(CATALOGUE)
        ]
        db.add_all([*core_courses, *catalogue_courses])
        db.flush()

        db.add(Enrollment(student_id=student.id, course_id=core_courses[0].id, att1=25, att2=27, final_score=32))
        # MATH201 deliberately overlaps CS101's Monday lecture so the preview
        # demonstrates the conflict treatment immediately after reseeding.
        db.add_all([
            ClassSession(course=core_courses[0], kind="LECTURE", day=1, start=time(9), end=time(10), room="301"),
            ClassSession(course=core_courses[0], kind="LAB", day=3, start=time(10), end=time(11), room="Lab 2"),
            ClassSession(course=core_courses[1], kind="LECTURE", day=1, start=time(9), end=time(10), room="204"),
            ClassSession(course=core_courses[1], kind="PRACTICE", day=4, start=time(13), end=time(14), room="204"),
        ])
        rng = Random(20261124)
        for course in catalogue_courses:
            db.add_all(random_sessions(course, rng))

        db.add_all([
            Book(title="Clean Code", author="Robert C. Martin", isbn="9780132350884", copies=3),
            Book(title="Database Systems", author="Ramakrishnan", isbn="9780072465631", copies=2),
            Task(title="Review lecture notes", due_date=date.today(), priority="MEDIUM"),
            News(title="Course registration is open", content="Register for the next term and check your timetable for conflicts.", author="Dean's office"),
            News(title="Library opening hours", content="The library works from 9:00 to 20:00 on weekdays.", author="Library"),
        ])
        db.commit()
        print(f"Seeded {len(users)} users and {len(core_courses) + len(catalogue_courses)} courses.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
