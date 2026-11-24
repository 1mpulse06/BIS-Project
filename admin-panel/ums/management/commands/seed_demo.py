import random
from datetime import date, timedelta

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.utils import timezone

from ums.models import (
    Attendance,
    Course,
    Enrollment,
    LibraryBook,
    LibraryLoan,
    LogRecord,
    Message,
    News,
    Request,
    Session,
    Task,
    User,
)

# Те же тестовые аккаунты, что и в консольной версии на Java
USERS = [
    dict(username="admin", password="admin123", first_name="Алихан", last_name="Маратов", role="ADMIN"),
    dict(username="manager", password="manager123", first_name="Аружан", last_name="Бектур", role="MANAGER"),
    dict(username="teacher1", password="teach123", first_name="Диас", last_name="Танирберген",
         role="TEACHER", title="Professor", h_index=5),
    dict(username="teacher2", password="teach123", first_name="Мирас", last_name="Оспанов",
         role="TEACHER", title="Senior Lecturer", h_index=2),
    dict(username="student1", password="stud123", first_name="Нұржан", last_name="Қалмурат",
         role="STUDENT", major="CS", year_of_study=2, gpa=3.5),
    dict(username="student2", password="stud123", first_name="Алия", last_name="Серік",
         role="STUDENT", major="IS", year_of_study=1, gpa=3.9),
]

FIRST_NAMES_M = ["Арман", "Данияр", "Ерлан", "Тимур", "Нурсултан", "Айдос", "Бекзат", "Руслан", "Санжар", "Ильяс"]
FIRST_NAMES_F = ["Айгерим", "Дана", "Камила", "Асель", "Мадина", "Жанель", "Аружан", "Томирис", "Дильназ", "Сабина"]
LAST_NAMES = ["Нурланов", "Ахметов", "Сейткали", "Жумабаев", "Омаров", "Касымов", "Абенов", "Тулегенов",
              "Мукашев", "Садыков", "Бекенов", "Исаев", "Ермеков", "Алиев", "Сарсенбаев"]
MAJORS = ["CS", "IS", "SE", "Math", "Finance"]
TEACHER_TITLES = ["Professor", "Associate Professor", "Senior Lecturer", "Lecturer"]

# название, кредиты, специальность, курс, мест
COURSES = [
    ("Programming Principles", 5, "Any", 1, 40),
    ("Discrete Mathematics", 4, "Any", 1, 40),
    ("Web Development", 4, "SE", 2, 25),
    ("Algorithms", 5, "CS", 2, 30),
    ("Computer Networks", 4, "IS", 3, 20),
    ("Operating Systems", 4, "CS", 3, 20),
    ("Machine Learning", 5, "CS", 4, 15),
    ("Statistics", 3, "Any", 2, 35),
    ("Accounting", 3, "Finance", 1, 30),
    ("Linear Algebra", 4, "Math", 1, 30),
    ("Information Security", 4, "IS", 4, 6),
]

# Коды курсов для расписания и регистрации: название → код
COURSE_CODES = {
    "OOP": "CSCI 205",
    "Math": "MATH 201",
    "Databases": "CSCI 310",
    "Programming Principles": "CSCI 101",
    "Discrete Mathematics": "MATH 150",
    "Web Development": "CSCI 320",
    "Algorithms": "CSCI 305",
    "Computer Networks": "CSCI 350",
    "Operating Systems": "CSCI 340",
    "Machine Learning": "CSCI 460",
    "Statistics": "MATH 251",
    "Accounting": "FIN 101",
    "Linear Algebra": "MATH 210",
    "Information Security": "CSCI 420",
}

# курс, тип, день недели, начало, конец, аудитория
TIMETABLE = [
    ("OOP", "LECTURE", 1, "09:00", "10:30", "B-204"),
    ("OOP", "LAB", 4, "14:00", "15:30", "L-3"),
    ("Math", "LECTURE", 1, "11:00", "12:30", "A-105"),
    ("Math", "PRACTICE", 3, "09:00", "10:30", "A-105"),
    ("Databases", "LECTURE", 2, "10:00", "11:30", "C-110"),
    ("Databases", "LAB", 4, "09:00", "10:30", "L-2"),
    ("Algorithms", "LECTURE", 2, "13:00", "14:30", "B-301"),
    ("Algorithms", "LAB", 5, "10:00", "12:00", "L-1"),
    ("Web Development", "LECTURE", 3, "11:00", "12:30", "B-210"),
    ("Operating Systems", "LECTURE", 5, "13:00", "14:30", "C-203"),
    ("Statistics", "PRACTICE", 3, "14:00", "15:30", "B-105"),
    ("Information Security", "LECTURE", 4, "11:00", "12:30", "C-301"),
]

# название, автор, ISBN, экземпляров
BOOKS = [
    ("Clean Code", "Robert C. Martin", "9780132350884", 4),
    ("Introduction to Algorithms", "Thomas H. Cormen", "9780262046305", 6),
    ("Database System Concepts", "Abraham Silberschatz", "9780078022159", 3),
    ("Artificial Intelligence: A Modern Approach", "Stuart Russell", "9780136042594", 2),
    ("Linear Algebra and Its Applications", "David C. Lay", "9780321982384", 5),
    ("Computer Networks", "Andrew S. Tanenbaum", "9780132126953", 4),
]

# задача, срок, приоритет
TASKS = [
    ("Pass the fluorography", date(2026, 12, 1), "HIGH"),
    ("Submit the dormitory documents", date(2026, 12, 15), "HIGH"),
    ("Finish the internship report", date(2027, 2, 1), "MEDIUM"),
    ("Defend the diploma project", date(2027, 6, 15), "LOW"),
]

REQUESTS = [
    "Прошу перенести экзамен по Algorithms", "Нужна справка с места учёбы",
    "Прошу открыть дополнительную группу по Web Development", "Хочу сменить специальность на SE",
    "Прошу пересдачу по Statistics", "Нужен доступ в компьютерный класс вечером",
    "Прошу добавить курс Machine Learning в расписание", "Прошу академический отпуск на семестр",
    "Нужен проектор в аудиторию 305", "Прошу увеличить количество мест на курсе Information Security",
    "Прошу назначить научного руководителя", "Нужна ведомость по OOP",
]

NEWS = [
    ("Хакатон BIS Challenge", "Регистрация команд открыта до пятницы."),
    ("Изменение расписания", "Занятия по Algorithms переносятся на среду."),
    ("Неделя карьеры", "Встречи с компаниями-партнёрами в главном корпусе."),
    ("Итоги первой аттестации", "Результаты доступны у преподавателей."),
]

LOG_ACTIONS = [
    "Вход в панель", "Изменено: курс «{course}»", "Создано: запись на курс «{student} → {course}»",
    "Изменено: запись на курс «{student} → {course}»", "Заявка одобрена", "Создано: новость",
    "Экспорт в CSV: пользователи", "Неудачная попытка входа: guest",
]


class Command(BaseCommand):
    help = "Заполняет базу тестовыми данными (повторный запуск ничего не дублирует)"

    def handle(self, *args, **options):
        users = {}
        for data in USERS:
            data = dict(data)
            password = data.pop("password")
            user, created = User.objects.get_or_create(username=data["username"], defaults=data)
            if created:
                user.set_password(password)
                user.save()
            users[user.username] = user

        oop, _ = Course.objects.get_or_create(
            name="OOP", defaults=dict(code="CSCI 205", credits=5, target_major="CS", target_year=2))
        math, _ = Course.objects.get_or_create(name="Math", defaults=dict(code="MATH 201", credits=4))
        db, _ = Course.objects.get_or_create(
            name="Databases", defaults=dict(code="CSCI 310", credits=4, target_major="IS", target_year=1))
        oop.instructors.add(users["teacher1"])
        math.instructors.add(users["teacher2"])
        db.instructors.add(users["teacher2"])

        Enrollment.objects.get_or_create(student=users["student1"], course=oop,
                                         defaults=dict(attestation1=25, attestation2=27))
        Enrollment.objects.get_or_create(student=users["student2"], course=math,
                                         defaults=dict(attestation1=28, attestation2=26, final_exam=35))
        Enrollment.objects.get_or_create(student=users["student2"], course=db)

        # Ещё два курса для основного демо-студента, чтобы оценки и транскрипт были не пустыми
        algorithms = Course.objects.filter(name="Algorithms").first()
        statistics = Course.objects.filter(name="Statistics").first()
        if algorithms:
            Enrollment.objects.get_or_create(
                student=users["student1"], course=algorithms,
                defaults=dict(attestation1=26, attestation2=24, final_exam=33))
        if statistics:
            Enrollment.objects.get_or_create(
                student=users["student1"], course=statistics,
                defaults=dict(attestation1=20, attestation2=22))

        Request.objects.get_or_create(sender=users["student1"], content="Прошу открыть дополнительный курс по Python")
        Request.objects.get_or_create(sender=users["teacher2"], content="Нужна аудитория для практики по Math")
        News.objects.get_or_create(title="Открыта регистрация на весенний семестр",
                                   defaults=dict(content="Регистрация продлится до конца месяца.",
                                                 author=users["manager"]))
        Message.objects.get_or_create(sender=users["manager"], receiver=users["teacher1"],
                                      text="Проверьте, пожалуйста, список студентов по OOP")

        if not LogRecord.objects.exists():
            LogRecord.objects.create(action="Загружены тестовые данные")

        if not User.objects.filter(username="student3").exists():
            self.seed_bulk(users)

        self.apply_course_codes()
        self.seed_schedule()
        self.seed_attendance(users)
        self.seed_library(users)
        self.seed_tasks()
        self.seed_debtor()
        self.seed_bulk_attendance()

        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS("Тестовые данные готовы. Вход: admin / admin123 или manager / manager123"))

    @staticmethod
    def seed_bulk_attendance():
        """Отметки за 4 недели для всех студентов курсов с расписанием; у части студентов много пропусков."""
        if Attendance.objects.count() >= 100:
            return
        rng = random.Random(7)
        mondays = [date(2026, 10, 26) + timedelta(weeks=w) for w in range(4)]
        skippers = set()  # студенты, которые часто пропускают
        marks = []
        enrollments = Enrollment.objects.filter(course__sessions__isnull=False).select_related("student").distinct()
        for enrollment in enrollments:
            student = enrollment.student
            if student.pk not in skippers and rng.random() < 0.15:
                skippers.add(student.pk)
            miss = 0.45 if student.pk in skippers else 0.07
            for session in enrollment.course.sessions.all():
                for monday in mondays:
                    roll = rng.random()
                    status = (Attendance.Status.ABSENT if roll < miss else
                              Attendance.Status.LATE if roll < miss + 0.06 else Attendance.Status.PRESENT)
                    marks.append(Attendance(student=student, session=session,
                                            date=monday + timedelta(days=session.day_of_week - 1), status=status))
        Attendance.objects.bulk_create(marks, ignore_conflicts=True)

    @staticmethod
    def seed_debtor():
        """Один студент с 3 заваленными курсами — чтобы в фильтре «Задолженности» была группа «запись закрыта»."""
        Enrollment.objects.filter(student__username="student42", course__name="Discrete Mathematics").update(
            attestation1=10, attestation2=10, final_exam=10)

    @staticmethod
    def apply_course_codes():
        for name, code in COURSE_CODES.items():
            Course.objects.filter(name=name).update(code=code)

    @staticmethod
    def seed_schedule():
        for name, kind, day, start, end, room in TIMETABLE:
            course = Course.objects.filter(name=name).first()
            if course is None:
                continue
            Session.objects.get_or_create(
                course=course, kind=kind, day_of_week=day, start_time=start,
                defaults=dict(end_time=end, room=room),
            )

    @staticmethod
    def seed_attendance(users):
        if Attendance.objects.exists():
            return
        days = [date(2026, 11, 2), date(2026, 11, 9)]
        student = users["student1"]
        for enrollment in student.enrollments.select_related("course"):
            for session in enrollment.course.sessions.all():
                for offset, day in enumerate(days):
                    status = Attendance.Status.ABSENT if (session.pk + offset) % 6 == 0 else Attendance.Status.PRESENT
                    Attendance.objects.get_or_create(
                        student=student, session=session, date=day, defaults={"status": status},
                    )

    @staticmethod
    def seed_library(users):
        for title, author, isbn, copies in BOOKS:
            LibraryBook.objects.get_or_create(
                isbn=isbn, defaults=dict(title=title, author=author, copies=copies),
            )
        if LibraryLoan.objects.exists():
            return
        book = LibraryBook.objects.filter(isbn="9780132350884").first()
        LibraryLoan.objects.create(
            book=book, user=users["student1"],
            borrowed_at=date(2026, 11, 3), due_at=date(2026, 11, 17),
        )

    @staticmethod
    def seed_tasks():
        if Task.objects.exists():
            return
        for title, due, priority in TASKS:
            Task.objects.create(title=title, due_date=due, priority=priority)

    def seed_bulk(self, users):
        """Много реалистичных данных, чтобы панель выглядела как живая система."""
        rnd = random.Random(42)  # одинаковые данные при каждом запуске
        password = make_password("stud123")  # один хеш на всех — быстрее

        teachers = [users["teacher1"], users["teacher2"]]
        for i in range(3, 9):
            female = i % 2 == 0
            teachers.append(User.objects.create(
                username=f"teacher{i}", password=make_password("teach123"), role=User.Role.TEACHER,
                first_name=rnd.choice(FIRST_NAMES_F if female else FIRST_NAMES_M),
                last_name=rnd.choice(LAST_NAMES) + ("а" if female else ""),
                title=rnd.choice(TEACHER_TITLES), h_index=rnd.randint(0, 12),
                school=rnd.choice(User.School.values),
            ))

        students = [users["student1"], users["student2"]]
        for i in range(3, 43):
            female = rnd.random() < 0.5
            students.append(User.objects.create(
                username=f"student{i}", password=password, role=User.Role.STUDENT,
                first_name=rnd.choice(FIRST_NAMES_F if female else FIRST_NAMES_M),
                last_name=rnd.choice(LAST_NAMES) + ("а" if female else ""),
                major=rnd.choice(MAJORS), year_of_study=rnd.randint(1, 4),
                gpa=round(rnd.uniform(1.6, 4.0), 2), school=rnd.choice(User.School.values),
                is_active=rnd.random() > 0.05,
            ))

        courses = list(Course.objects.all())
        for name, credits, major, year, capacity in COURSES:
            course = Course.objects.create(name=name, credits=credits, target_major=major,
                                           target_year=year, capacity=capacity)
            course.instructors.add(*rnd.sample(teachers, rnd.randint(0, 2) if name == "Accounting" else 1))
            courses.append(course)

        # Записи на курсы с учётом лимита кредитов и мест
        for student in students[2:]:
            credits = 0
            for course in rnd.sample(courses, rnd.randint(2, 5)):
                if credits + course.credits > 21 or course.enrollments.count() >= course.capacity:
                    continue
                marks = {}
                if rnd.random() < 0.9:
                    marks["attestation1"] = rnd.randint(8, 30)
                if rnd.random() < 0.7:
                    marks["attestation2"] = rnd.randint(8, 30)
                if "attestation2" in marks and rnd.random() < 0.5:
                    marks["final_exam"] = rnd.randint(5, 40)
                Enrollment.objects.create(student=student, course=course, **marks)
                credits += course.credits

        now = timezone.now()
        staff = [users["admin"], users["manager"]]
        for text in REQUESTS:
            status = rnd.choice(Request.Status.values)
            req = Request.objects.create(
                sender=rnd.choice(students + teachers), content=text, status=status,
                reviewed_by=None if status == Request.Status.PENDING else users["manager"],
            )
            Request.objects.filter(pk=req.pk).update(created_at=now - timedelta(days=rnd.randint(0, 13)))

        for title, content in NEWS:
            news = News.objects.create(title=title, content=content, author=users["manager"])
            News.objects.filter(pk=news.pk).update(created_at=now - timedelta(days=rnd.randint(1, 20)))

        for _ in range(10):
            Message.objects.create(sender=rnd.choice(staff + teachers), receiver=rnd.choice(students),
                                   text="Напоминание: проверьте свои оценки за аттестацию.")

        # История действий за последнюю неделю — для графика активности
        enrollments = list(Enrollment.objects.select_related("student", "course"))
        for _ in range(120):
            e = rnd.choice(enrollments)
            action = rnd.choice(LOG_ACTIONS).format(course=e.course.name, student=e.student)
            record = LogRecord.objects.create(user=rnd.choice(staff), action=action)
            LogRecord.objects.filter(pk=record.pk).update(
                timestamp=now - timedelta(days=rnd.randint(0, 6), hours=rnd.randint(0, 10), minutes=rnd.randint(0, 59))
            )
