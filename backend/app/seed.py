"""Development-only idempotent sample data. Run: python -m app.seed."""
import os
from datetime import time
from app.core.security import hash_password
from app.db.database import Base, SessionLocal, engine
from app.db.models import Book, ClassSession, Course, Enrollment, Role, Task, User

def main():
    if os.environ.get("ENVIRONMENT", "development").lower() == "production":
        raise SystemExit("Refusing to seed production")
    password = os.environ.get("SEED_PASSWORD")
    if not password: raise SystemExit("Set SEED_PASSWORD before seeding")
    Base.metadata.create_all(engine); db = SessionLocal()
    try:
        if db.query(User).count(): print("Database already contains users; nothing seeded."); return
        users = [
            User(username="admin", password_hash=hash_password(password), first_name="Portal", last_name="Admin", role=Role.ADMIN),
            User(username="manager", password_hash=hash_password(password), first_name="Mira", last_name="Manager", role=Role.MANAGER),
            User(username="teacher", password_hash=hash_password(password), first_name="Aruzhan", last_name="Teacher", role=Role.TEACHER, department="FIT", title="Lecturer"),
            User(username="student", password_hash=hash_password(password), first_name="Ayan", last_name="Student", role=Role.STUDENT, program="CS", year=2, department="FIT"),
            User(username="student2", password_hash=hash_password(password), first_name="Baurzhan", last_name="Student", role=Role.STUDENT, program="CS", year=2, department="FIT"),
        ]; db.add_all(users); db.flush(); teacher, student = users[2], users[3]
        courses=[Course(code="CS101",title="Programming Fundamentals",credits=4,target_major="CS",target_year=2,capacity=30,instructors=[teacher]), Course(code="MATH201",title="Discrete Mathematics",credits=3,target_major="Any",target_year=0,capacity=30,instructors=[teacher])]; db.add_all(courses); db.flush()
        db.add(Enrollment(student_id=student.id, course_id=courses[0].id, att1=25, att2=27, final_score=32))
        # MATH201 deliberately overlaps CS101's Monday lecture so the schedule
        # preview can demonstrate the red conflict treatment on a fresh setup.
        db.add_all([ClassSession(course_id=courses[0].id,kind="LECTURE",day=1,start=time(9),end=time(10),room="301"), ClassSession(course_id=courses[0].id,kind="LAB",day=3,start=time(10),end=time(11),room="Lab 2"), ClassSession(course_id=courses[1].id,kind="LECTURE",day=1,start=time(9),end=time(10),room="204")])
        db.add_all([Book(title="Clean Code",author="Robert C. Martin",isbn="9780132350884",copies=3), Book(title="Database Systems",author="Ramakrishnan",isbn="9780072465631",copies=2), Task(title="Review lecture notes",due_date=__import__('datetime').date.today(),priority="MEDIUM")]); db.commit(); print("Seeded admin, manager, teacher, and student.")
    finally: db.close()
if __name__ == "__main__": main()
