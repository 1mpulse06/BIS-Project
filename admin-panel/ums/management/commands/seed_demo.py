import random
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.utils import timezone

from ums.models import Course, Enrollment, LogRecord, Message, News, Request, User

# Те же тестовые аккаунты, что и в консольной версии на Java
USERS = [
    dict(username="admin", password="admin123", first_name="Алина", last_name="Сарсен", role="ADMIN"),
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

        oop, _ = Course.objects.get_or_create(name="OOP", defaults=dict(credits=5, target_major="CS", target_year=2))
        math, _ = Course.objects.get_or_create(name="Math", defaults=dict(credits=4))
        db, _ = Course.objects.get_or_create(name="Databases", defaults=dict(credits=4, target_major="IS", target_year=1))
        oop.instructors.add(users["teacher1"])
        math.instructors.add(users["teacher2"])
        db.instructors.add(users["teacher2"])

        Enrollment.objects.get_or_create(student=users["student1"], course=oop,
                                         defaults=dict(attestation1=25, attestation2=27))
        Enrollment.objects.get_or_create(student=users["student2"], course=math,
                                         defaults=dict(attestation1=28, attestation2=26, final_exam=35))
        Enrollment.objects.get_or_create(student=users["student2"], course=db)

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
        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS("Тестовые данные готовы. Вход: admin / admin123 или manager / manager123"))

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
