from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

MAX_CREDITS = 21          # лимит кредитов на студента
MAX_FAILED_COURSES = 3    # после 3 заваленных курсов регистрация закрыта
PASSING_SCORE = 50


class User(AbstractUser):
    """Один пользователь системы. Роль определяет, что он может делать."""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Администратор"
        MANAGER = "MANAGER", "Менеджер"
        TEACHER = "TEACHER", "Преподаватель"
        STUDENT = "STUDENT", "Студент"

    class School(models.TextChoices):
        FIT = "FIT", "FIT"
        BS = "BS", "Business School"
        SEOGI = "SEOGI", "SEOGI"
        ISE = "ISE", "ISE"

    role = models.CharField("Роль", max_length=10, choices=Role.choices, default=Role.STUDENT)
    school = models.CharField("Школа", max_length=10, choices=School.choices, default=School.FIT)

    # Только для студентов
    major = models.CharField("Специальность", max_length=50, blank=True)
    year_of_study = models.PositiveSmallIntegerField("Курс", null=True, blank=True)
    gpa = models.DecimalField("GPA", max_digits=3, decimal_places=2, null=True, blank=True)

    # Только для преподавателей
    title = models.CharField("Должность", max_length=50, blank=True)
    h_index = models.PositiveSmallIntegerField("h-index", default=0)

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ["role", "last_name"]

    def __str__(self):
        name = self.get_full_name() or self.username
        return f"{name} ({self.get_role_display()})"

    @property
    def registered_credits(self):
        return sum(e.course.credits for e in self.enrollments.select_related("course"))

    @property
    def failed_courses(self):
        return sum(1 for e in self.enrollments.all() if e.is_failed)


class Course(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)
    code = models.CharField("Код", max_length=20, unique=True, null=True, blank=True)
    credits = models.PositiveSmallIntegerField("Кредиты", default=3)
    target_major = models.CharField("Для специальности", max_length=50, default="Any")
    target_year = models.PositiveSmallIntegerField("Для курса (0 = любой)", default=0)
    capacity = models.PositiveSmallIntegerField("Мест", default=30)
    instructors = models.ManyToManyField(
        User, blank=True, related_name="teaching_courses",
        limit_choices_to={"role": User.Role.TEACHER}, verbose_name="Преподаватели",
    )
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Курс"
        verbose_name_plural = "Курсы"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.credits} кр.)"

    @property
    def free_places(self):
        return self.capacity - self.enrollments.count()


class Enrollment(models.Model):
    """Запись студента на курс + оценки (аттестации и финал)."""

    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="enrollments",
        limit_choices_to={"role": User.Role.STUDENT}, verbose_name="Студент",
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments", verbose_name="Курс")
    attestation1 = models.PositiveSmallIntegerField("Аттестация 1 (из 30)", null=True, blank=True)
    attestation2 = models.PositiveSmallIntegerField("Аттестация 2 (из 30)", null=True, blank=True)
    final_exam = models.PositiveSmallIntegerField("Финал (из 40)", null=True, blank=True)
    enrolled_at = models.DateTimeField("Дата записи", auto_now_add=True)

    class Meta:
        verbose_name = "Запись на курс"
        verbose_name_plural = "Записи на курсы"
        unique_together = ("student", "course")

    def __str__(self):
        return f"{self.student} → {self.course.name}"

    @property
    def total(self):
        parts = [self.attestation1, self.attestation2, self.final_exam]
        if all(p is None for p in parts):
            return None
        return sum(p or 0 for p in parts)

    @property
    def is_failed(self):
        return self.final_exam is not None and (self.total or 0) < PASSING_SCORE

    def clean(self):
        """Бизнес-правила регистрации — те же, что в консольной версии на Java."""
        if not self.student_id or not self.course_id:
            return
        if self.student.role != User.Role.STUDENT:
            raise ValidationError("Записать на курс можно только студента.")

        others = Enrollment.objects.filter(student=self.student).exclude(pk=self.pk)
        credits = sum(e.course.credits for e in others.select_related("course"))
        if credits + self.course.credits > MAX_CREDITS:
            raise ValidationError(
                f"Превышен лимит {MAX_CREDITS} кредитов: уже {credits}, курс добавит {self.course.credits}."
            )
        if sum(1 for e in others if e.is_failed) >= MAX_FAILED_COURSES:
            raise ValidationError(f"У студента {MAX_FAILED_COURSES}+ заваленных курса — регистрация закрыта.")
        if self._state.adding and self.course.free_places <= 0:
            raise ValidationError("На курсе нет свободных мест.")

        limits = {"attestation1": 30, "attestation2": 30, "final_exam": 40}
        for field, limit in limits.items():
            value = getattr(self, field)
            if value is not None and value > limit:
                raise ValidationError({field: f"Максимум {limit} баллов."})


class Request(models.Model):
    """Заявка от пользователя, которую рассматривает менеджер."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "На рассмотрении"
        APPROVED = "APPROVED", "Одобрена"
        REJECTED = "REJECTED", "Отклонена"

    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="requests", verbose_name="Отправитель")
    content = models.TextField("Текст заявки")
    status = models.CharField("Статус", max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_requests", verbose_name="Рассмотрел",
    )

    class Meta:
        verbose_name = "Заявка"
        verbose_name_plural = "Заявки"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sender}: {self.content[:40]}"


class News(models.Model):
    title = models.CharField("Заголовок", max_length=200)
    content = models.TextField("Текст")
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Автор")
    is_published = models.BooleanField("Опубликована", default=True)
    created_at = models.DateTimeField("Дата", auto_now_add=True)

    class Meta:
        verbose_name = "Новость"
        verbose_name_plural = "Новости"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages", verbose_name="От кого")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_messages", verbose_name="Кому")
    text = models.TextField("Текст")
    sent_at = models.DateTimeField("Отправлено", auto_now_add=True)

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        ordering = ["-sent_at"]

    def __str__(self):
        return f"{self.sender} → {self.receiver}"


class LogRecord(models.Model):
    """Журнал действий: кто, что и когда сделал."""

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Пользователь")
    action = models.CharField("Действие", max_length=255)
    timestamp = models.DateTimeField("Время", auto_now_add=True)

    class Meta:
        verbose_name = "Запись журнала"
        verbose_name_plural = "Журнал действий"
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp:%d.%m.%Y %H:%M}] {self.action}"


# ─── Расписание, посещаемость, библиотека, задачи ──────────

def default_due_date():
    """Книгу выдают на две недели."""
    return timezone.localdate() + timedelta(days=14)


class Session(models.Model):
    """Одна пара в недельном расписании курса."""

    class Kind(models.TextChoices):
        LECTURE = "LECTURE", "Лекция"
        PRACTICE = "PRACTICE", "Практика"
        LAB = "LAB", "Лабораторная"

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sessions", verbose_name="Курс")
    kind = models.CharField("Тип", max_length=10, choices=Kind.choices, default=Kind.LECTURE)
    day_of_week = models.PositiveSmallIntegerField("День недели (1 = понедельник)")
    start_time = models.TimeField("Начало")
    end_time = models.TimeField("Конец")
    room = models.CharField("Аудитория", max_length=30)

    class Meta:
        verbose_name = "Пара"
        verbose_name_plural = "Расписание"
        ordering = ["day_of_week", "start_time"]

    def __str__(self):
        return f"{self.course.name}: {self.get_kind_display()} {self.start_time:%H:%M}–{self.end_time:%H:%M}"


class Attendance(models.Model):
    """Отметка посещаемости: студент, пара и дата."""

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Присутствовал"
        ABSENT = "ABSENT", "Отсутствовал"
        LATE = "LATE", "Опоздал"

    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="attendance",
        limit_choices_to={"role": User.Role.STUDENT}, verbose_name="Студент",
    )
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="attendance", verbose_name="Пара")
    date = models.DateField("Дата")
    status = models.CharField("Статус", max_length=10, choices=Status.choices, default=Status.PRESENT)

    class Meta:
        verbose_name = "Посещаемость"
        verbose_name_plural = "Посещаемость"
        unique_together = ("student", "session", "date")
        ordering = ["-date"]

    def __str__(self):
        return f"{self.student} — {self.date:%d.%m.%Y} — {self.get_status_display()}"


class LibraryBook(models.Model):
    title = models.CharField("Название", max_length=200)
    author = models.CharField("Автор", max_length=200)
    isbn = models.CharField("ISBN", max_length=20, unique=True)
    copies = models.PositiveSmallIntegerField("Экземпляров", default=1)

    class Meta:
        verbose_name = "Книга"
        verbose_name_plural = "Библиотека"
        ordering = ["title"]

    @property
    def available(self):
        return max(self.copies - self.loans.filter(returned_at__isnull=True).count(), 0)

    def __str__(self):
        return f"{self.title} ({self.available} из {self.copies})"


class LibraryLoan(models.Model):
    book = models.ForeignKey(LibraryBook, on_delete=models.CASCADE, related_name="loans", verbose_name="Книга")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="loans", verbose_name="Читатель")
    borrowed_at = models.DateField("Выдана", default=timezone.localdate)
    due_at = models.DateField("Вернуть до", default=default_due_date)
    returned_at = models.DateField("Возвращена", null=True, blank=True)

    class Meta:
        verbose_name = "Выдача книги"
        verbose_name_plural = "Выдачи книг"
        ordering = ["-borrowed_at"]

    def __str__(self):
        return f"{self.book.title} → {self.user}"


class Task(models.Model):
    """Задача из списка дел студента (приоритет и срок)."""

    class Priority(models.TextChoices):
        HIGH = "HIGH", "Высокий"
        MEDIUM = "MEDIUM", "Средний"
        LOW = "LOW", "Низкий"

    title = models.CharField("Задача", max_length=200)
    due_date = models.DateField("Срок")
    priority = models.CharField("Приоритет", max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    done = models.BooleanField("Выполнена", default=False)

    class Meta:
        verbose_name = "Задача"
        verbose_name_plural = "Список дел"
        ordering = ["done", "due_date", "id"]

    def __str__(self):
        return self.title
