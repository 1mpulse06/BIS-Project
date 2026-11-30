from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _, pgettext_lazy

MAX_CREDITS = 21          # лимит кредитов на студента
MAX_FAILED_COURSES = 3    # после 3 заваленных курсов регистрация закрыта
PASSING_SCORE = 50


class User(AbstractUser):
    """Один пользователь системы. Роль определяет, что он может делать."""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", _("Администратор")
        MANAGER = "MANAGER", _("Менеджер")
        TEACHER = "TEACHER", _("Преподаватель")
        STUDENT = "STUDENT", _("Студент")

    class School(models.TextChoices):
        FIT = "FIT", "FIT"
        BS = "BS", "Business School"
        SEOGI = "SEOGI", "SEOGI"
        ISE = "ISE", "ISE"

    role = models.CharField(_("Роль"), max_length=10, choices=Role.choices, default=Role.STUDENT)
    school = models.CharField(_("Школа"), max_length=10, choices=School.choices, default=School.FIT)

    # Только для студентов
    major = models.CharField(_("Специальность"), max_length=50, blank=True)
    year_of_study = models.PositiveSmallIntegerField(pgettext_lazy("year of study", "Курс"), null=True, blank=True)
    gpa = models.DecimalField("GPA", max_digits=3, decimal_places=2, null=True, blank=True)

    # Только для преподавателей
    title = models.CharField(_("Должность"), max_length=50, blank=True)
    h_index = models.PositiveSmallIntegerField("h-index", default=0)

    class Meta:
        verbose_name = _("Пользователь")
        verbose_name_plural = _("Пользователи")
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
    name = models.CharField(_("Название"), max_length=100, unique=True)
    code = models.CharField(_("Код"), max_length=20, unique=True, null=True, blank=True)
    credits = models.PositiveSmallIntegerField(_("Кредиты"), default=3)
    target_major = models.CharField(_("Для специальности"), max_length=50, default="Any")
    target_year = models.PositiveSmallIntegerField(_("Для курса (0 = любой)"), default=0)
    capacity = models.PositiveSmallIntegerField(_("Мест"), default=30)
    instructors = models.ManyToManyField(
        User, blank=True, related_name="teaching_courses",
        limit_choices_to={"role": User.Role.TEACHER}, verbose_name=_("Преподаватели"),
    )
    created_at = models.DateTimeField(_("Создан"), auto_now_add=True)

    class Meta:
        verbose_name = _("Курс")
        verbose_name_plural = _("Курсы")
        ordering = ["name"]

    def __str__(self):
        return _("{name} ({credits} кр.)").format(name=self.name, credits=self.credits)

    @property
    def free_places(self):
        return self.capacity - self.enrollments.count()


class Enrollment(models.Model):
    """Запись студента на курс + оценки (аттестации и финал)."""

    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="enrollments",
        limit_choices_to={"role": User.Role.STUDENT}, verbose_name=_("Студент"),
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments", verbose_name=_("Курс"))
    attestation1 = models.PositiveSmallIntegerField(_("Аттестация 1 (из 30)"), null=True, blank=True)
    attestation2 = models.PositiveSmallIntegerField(_("Аттестация 2 (из 30)"), null=True, blank=True)
    final_exam = models.PositiveSmallIntegerField(_("Финал (из 40)"), null=True, blank=True)
    enrolled_at = models.DateTimeField(_("Дата записи"), auto_now_add=True)

    class Meta:
        verbose_name = _("Запись на курс")
        verbose_name_plural = _("Записи на курсы")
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
            raise ValidationError(_("Записать на курс можно только студента."))

        others = Enrollment.objects.filter(student=self.student).exclude(pk=self.pk)
        credits = sum(e.course.credits for e in others.select_related("course"))
        if credits + self.course.credits > MAX_CREDITS:
            raise ValidationError(
                _("Превышен лимит {limit} кредитов: уже {have}, курс добавит {add}.").format(
                    limit=MAX_CREDITS, have=credits, add=self.course.credits)
            )
        if sum(1 for e in others if e.is_failed) >= MAX_FAILED_COURSES:
            raise ValidationError(
                _("У студента {n}+ заваленных курса — регистрация закрыта.").format(n=MAX_FAILED_COURSES))
        if self._state.adding and self.course.free_places <= 0:
            raise ValidationError(_("На курсе нет свободных мест."))

        limits = {"attestation1": 30, "attestation2": 30, "final_exam": 40}
        for field, limit in limits.items():
            value = getattr(self, field)
            if value is not None and value > limit:
                raise ValidationError({field: _("Максимум {limit} баллов.").format(limit=limit)})


class Request(models.Model):
    """Заявка от пользователя, которую рассматривает менеджер."""

    class Status(models.TextChoices):
        PENDING = "PENDING", _("На рассмотрении")
        APPROVED = "APPROVED", _("Одобрена")
        REJECTED = "REJECTED", _("Отклонена")

    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="requests", verbose_name=_("Отправитель"))
    content = models.TextField(_("Текст заявки"))
    status = models.CharField(_("Статус"), max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(_("Создана"), auto_now_add=True)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_requests", verbose_name=_("Рассмотрел"),
    )

    class Meta:
        verbose_name = _("Заявка")
        verbose_name_plural = _("Заявки")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sender}: {self.content[:40]}"


class News(models.Model):
    title = models.CharField(_("Заголовок"), max_length=200)
    content = models.TextField(_("Текст"))
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_("Автор"))
    is_published = models.BooleanField(_("Опубликована"), default=True)
    created_at = models.DateTimeField(_("Дата"), auto_now_add=True)

    class Meta:
        verbose_name = _("Новость")
        verbose_name_plural = _("Новости")
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages", verbose_name=_("От кого"))
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_messages", verbose_name=_("Кому"))
    text = models.TextField(_("Текст"))
    sent_at = models.DateTimeField(_("Отправлено"), auto_now_add=True)

    class Meta:
        verbose_name = _("Сообщение")
        verbose_name_plural = _("Сообщения")
        ordering = ["-sent_at"]

    def __str__(self):
        return f"{self.sender} → {self.receiver}"


class LogRecord(models.Model):
    """Журнал действий: кто, что и когда сделал."""

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_("Пользователь"))
    action = models.CharField(_("Действие"), max_length=255)
    timestamp = models.DateTimeField(_("Время"), auto_now_add=True)

    class Meta:
        verbose_name = _("Запись журнала")
        verbose_name_plural = _("Журнал действий")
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
        LECTURE = "LECTURE", _("Лекция")
        PRACTICE = "PRACTICE", _("Практика")
        LAB = "LAB", _("Лабораторная")

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sessions", verbose_name=_("Курс"))
    kind = models.CharField(_("Тип"), max_length=10, choices=Kind.choices, default=Kind.LECTURE)
    day_of_week = models.PositiveSmallIntegerField(_("День недели (1 = понедельник)"))
    start_time = models.TimeField(_("Начало"))
    end_time = models.TimeField(_("Конец"))
    room = models.CharField(_("Аудитория"), max_length=30)

    class Meta:
        verbose_name = _("Пара")
        verbose_name_plural = _("Расписание")
        ordering = ["day_of_week", "start_time"]

    def __str__(self):
        return f"{self.course.name}: {self.get_kind_display()} {self.start_time:%H:%M}–{self.end_time:%H:%M}"


class Attendance(models.Model):
    """Отметка посещаемости: студент, пара и дата."""

    class Status(models.TextChoices):
        PRESENT = "PRESENT", _("Присутствовал")
        ABSENT = "ABSENT", _("Отсутствовал")
        LATE = "LATE", _("Опоздал")

    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="attendance",
        limit_choices_to={"role": User.Role.STUDENT}, verbose_name=_("Студент"),
    )
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="attendance", verbose_name=_("Пара"))
    date = models.DateField(_("Дата"))
    status = models.CharField(_("Статус"), max_length=10, choices=Status.choices, default=Status.PRESENT)

    class Meta:
        verbose_name = _("Посещаемость")
        verbose_name_plural = _("Посещаемость")
        unique_together = ("student", "session", "date")
        ordering = ["-date"]

    def __str__(self):
        return f"{self.student} — {self.date:%d.%m.%Y} — {self.get_status_display()}"


class LibraryBook(models.Model):
    title = models.CharField(_("Название"), max_length=200)
    author = models.CharField(_("Автор"), max_length=200)
    isbn = models.CharField("ISBN", max_length=20, unique=True)
    copies = models.PositiveSmallIntegerField(_("Экземпляров"), default=1)

    class Meta:
        verbose_name = _("Книга")
        verbose_name_plural = _("Библиотека")
        ordering = ["title"]

    @property
    def available(self):
        return max(self.copies - self.loans.filter(returned_at__isnull=True).count(), 0)

    def __str__(self):
        return _("{title} ({available} из {copies})").format(
            title=self.title, available=self.available, copies=self.copies)


class LibraryLoan(models.Model):
    book = models.ForeignKey(LibraryBook, on_delete=models.CASCADE, related_name="loans", verbose_name=_("Книга"))
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="loans", verbose_name=_("Читатель"))
    borrowed_at = models.DateField(_("Выдана"), default=timezone.localdate)
    due_at = models.DateField(_("Вернуть до"), default=default_due_date)
    returned_at = models.DateField(_("Возвращена"), null=True, blank=True)

    class Meta:
        verbose_name = _("Выдача книги")
        verbose_name_plural = _("Выдачи книг")
        ordering = ["-borrowed_at"]

    def __str__(self):
        return f"{self.book.title} → {self.user}"


class Task(models.Model):
    """Задача из списка дел студента (приоритет и срок)."""

    class Priority(models.TextChoices):
        HIGH = "HIGH", _("Высокий")
        MEDIUM = "MEDIUM", _("Средний")
        LOW = "LOW", _("Низкий")

    title = models.CharField(_("Задача"), max_length=200)
    due_date = models.DateField(_("Срок"))
    priority = models.CharField(_("Приоритет"), max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    done = models.BooleanField(_("Выполнена"), default=False)

    class Meta:
        verbose_name = _("Задача")
        verbose_name_plural = _("Список дел")
        ordering = ["done", "due_date", "id"]

    def __str__(self):
        return self.title
