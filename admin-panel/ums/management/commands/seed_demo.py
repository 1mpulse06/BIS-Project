from django.core.management.base import BaseCommand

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
        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS("Тестовые данные готовы. Вход: admin / admin123 или manager / manager123"))
