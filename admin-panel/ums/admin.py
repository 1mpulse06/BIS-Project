import csv
import secrets

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Count, F, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from rest_framework.authtoken.models import TokenProxy

from . import tokens
from .analytics import DEBT_CHOICES, filter_by_debt, with_total
from .models import (
    MAX_CREDITS,
    PASSING_SCORE,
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


def log(request, action):
    LogRecord.objects.create(user=request.user, action=action)


@admin.action(description=_("Экспорт выбранных в CSV"))
def export_csv(modeladmin, request, queryset):
    """Выгружает выбранные строки любой таблицы в CSV (открывается в Excel)."""
    meta = queryset.model._meta
    fields = [f for f in meta.concrete_fields if f.name != "password"]

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    filename = f"{meta.model_name}_{timezone.localdate():%Y-%m-%d}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # BOM, чтобы Excel правильно показал кириллицу

    writer = csv.writer(response)
    writer.writerow([f.verbose_name for f in fields])
    for obj in queryset:
        writer.writerow([getattr(obj, f.name) for f in fields])

    log(request, f"Экспорт в CSV: {meta.verbose_name_plural} ({queryset.count()})")
    return response


admin.site.add_action(export_csv)


# ─── Фильтры ─────────────────────────────────────────────

class GpaFilter(admin.SimpleListFilter):
    title = "GPA"
    parameter_name = "gpa_range"

    RANGES = {"low": (0, 2), "mid": (2, 3), "high": (3, 4.01)}

    def lookups(self, request, model_admin):
        return [("low", _("ниже 2.0")), ("mid", "2.0 – 3.0"), ("high", _("3.0 и выше"))]

    def queryset(self, request, queryset):
        if self.value() in self.RANGES:
            low, high = self.RANGES[self.value()]
            return queryset.filter(gpa__gte=low, gpa__lt=high)
        return queryset


class HasTeacherFilter(admin.SimpleListFilter):
    title = _("преподаватель")
    parameter_name = "has_teacher"

    def lookups(self, request, model_admin):
        return [("yes", _("назначен")), ("no", _("без преподавателя"))]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(instructors__isnull=False).distinct()
        if self.value() == "no":
            return queryset.filter(instructors__isnull=True)
        return queryset


class FreePlacesFilter(admin.SimpleListFilter):
    title = _("места")
    parameter_name = "places"

    def lookups(self, request, model_admin):
        return [("free", _("есть свободные")), ("full", _("заполнен"))]

    def queryset(self, request, queryset):
        if self.value() == "free":
            return queryset.filter(n_students__lt=F("capacity"))
        if self.value() == "full":
            return queryset.filter(n_students__gte=F("capacity"))
        return queryset


class EnrollmentStatusFilter(admin.SimpleListFilter):
    title = _("результат")
    parameter_name = "result"

    def lookups(self, request, model_admin):
        return [("passed", _("сдал")), ("failed", _("не сдал")), ("progress", _("идёт обучение"))]

    def queryset(self, request, queryset):
        if self.value() == "progress":
            return queryset.filter(final_exam__isnull=True)
        if self.value() in ("passed", "failed"):
            graded = with_total(queryset.filter(final_exam__isnull=False))
            if self.value() == "passed":
                return graded.filter(score__gte=PASSING_SCORE)
            return graded.filter(score__lt=PASSING_SCORE)
        return queryset


class CreditsLoadFilter(admin.SimpleListFilter):
    title = _("загрузка (кредиты)")
    parameter_name = "load"

    def lookups(self, request, model_admin):
        return [("none", _("не записан")), ("partial", _("до 15")), ("full", "15–21")]

    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        queryset = queryset.annotate(load=Coalesce(Sum("enrollments__course__credits"), Value(0)))
        if self.value() == "none":
            return queryset.filter(load=0)
        if self.value() == "partial":
            return queryset.filter(load__gt=0, load__lt=15)
        return queryset.filter(load__gte=15)


class DebtFilter(admin.SimpleListFilter):
    """Студенты по числу заваленных курсов; 3+ — регистрация на новые курсы закрыта."""
    title = _("задолженности")
    parameter_name = "debt"

    def lookups(self, request, model_admin):
        return DEBT_CHOICES

    def queryset(self, request, queryset):
        if self.value() in dict(DEBT_CHOICES):
            return filter_by_debt(queryset.filter(role=User.Role.STUDENT), self.value())
        return queryset


class LoggedAdmin(admin.ModelAdmin):
    """Каждое создание, изменение и удаление через панель пишется в журнал."""

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        verb = "Изменено" if change else "Создано"  # журнал хранится на одном языке
        log(request, f"{verb}: {obj._meta.verbose_name} «{obj}»")

    def delete_model(self, request, obj):
        log(request, f"Удалено: {obj._meta.verbose_name} «{obj}»")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            log(request, f"Удалено: {obj._meta.verbose_name} «{obj}»")
        super().delete_queryset(request, queryset)


# ─── Пользователи ────────────────────────────────────────

class StudentEnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 0
    verbose_name_plural = _("Курсы студента")
    fields = ("course", "attestation1", "attestation2", "final_exam", "total_score")
    readonly_fields = ("total_score",)
    autocomplete_fields = ("course",)

    @admin.display(description=_("Итого"))
    def total_score(self, obj):
        return obj.total if obj.pk and obj.total is not None else "—"

@admin.register(User)
class UserAdmin(LoggedAdmin, BaseUserAdmin):
    list_display = ("username", "full_name", "role_badge", "school", "major", "gpa", "is_active")
    list_filter = ("role", "school", "major", "year_of_study", GpaFilter, DebtFilter, CreditsLoadFilter, "is_active")
    search_fields = ("username", "first_name", "last_name", "email", "major")
    ordering = ("role", "last_name")
    actions = ["block_users", "unblock_users", "reset_password"]
    readonly_fields = ("credits_info",)

    fieldsets = BaseUserAdmin.fieldsets + (
        (_("Данные университета"), {"fields": ("role", "school")}),
        (_("Студент"), {"fields": ("major", "year_of_study", "gpa", "credits_info"), "classes": ("collapse",)}),
        (_("Преподаватель"), {"fields": ("title", "h_index"), "classes": ("collapse",)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_("Данные университета"), {"fields": ("first_name", "last_name", "email", "role", "school")}),
    )

    def get_inlines(self, request, obj):
        if obj and obj.role == User.Role.STUDENT:
            return [StudentEnrollmentInline]
        return []

    @admin.display(description=_("Кредиты / заваленные курсы"))
    def credits_info(self, obj):
        if not obj.pk or obj.role != User.Role.STUDENT:
            return "—"
        return _("{have} из {limit} кредитов, заваленных курсов: {failed}").format(
            have=obj.registered_credits, limit=MAX_CREDITS, failed=obj.failed_courses)

    ROLE_COLORS = {"ADMIN": "#dc3545", "MANAGER": "#fd7e14", "TEACHER": "#0d6efd", "STUDENT": "#198754"}

    @admin.display(description=_("ФИО"), ordering="last_name")
    def full_name(self, obj):
        return obj.get_full_name() or "—"

    @admin.display(description=_("Роль"), ordering="role")
    def role_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:12px">{}</span>',
            self.ROLE_COLORS.get(obj.role, "#6c757d"), obj.get_role_display(),
        )

    @admin.action(description=_("Заблокировать выбранных"), permissions=["change"])
    def block_users(self, request, queryset):
        queryset = queryset.exclude(pk=request.user.pk)  # себя заблокировать нельзя
        tokens.revoke(list(queryset), "аккаунт заблокирован", actor=request.user)
        for user in queryset:
            log(request, f"Заблокирован пользователь «{user}»")
        count = queryset.update(is_active=False)
        self.message_user(request, _("Заблокировано: {}").format(count), messages.WARNING)

    @admin.action(description=_("Разблокировать выбранных"), permissions=["change"])
    def unblock_users(self, request, queryset):
        for user in queryset:
            log(request, f"Разблокирован пользователь «{user}»")
        count = queryset.update(is_active=True)
        self.message_user(request, _("Разблокировано: {}").format(count))

    @admin.action(description=_("Сбросить пароль (временный)"), permissions=["change"])
    def reset_password(self, request, queryset):
        for user in queryset:
            temp = secrets.token_urlsafe(6)
            user.set_password(temp)
            user.save()
            tokens.revoke([user], "сброс пароля", actor=request.user)
            log(request, f"Сброшен пароль пользователя «{user}»")
            self.message_user(request, _("{user}: временный пароль {password}").format(user=user.username, password=temp), messages.WARNING)


# ─── Курсы и записи ──────────────────────────────────────

class EnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 0
    fields = ("student", "attestation1", "attestation2", "final_exam", "total_score")
    readonly_fields = ("total_score",)
    autocomplete_fields = ("student",)

    @admin.display(description=_("Итого"))
    def total_score(self, obj):
        return obj.total if obj.pk else "—"


@admin.register(Course)
class CourseAdmin(LoggedAdmin):
    list_display = ("name", "credits", "target_major", "target_year", "students_count", "places", "teachers")
    list_filter = ("credits", "target_major", "target_year", HasTeacherFilter, FreePlacesFilter)
    search_fields = ("name",)
    filter_horizontal = ("instructors",)
    inlines = [EnrollmentInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n_students=Count("enrollments", distinct=True))

    @admin.display(description=_("Студентов"), ordering="n_students")
    def students_count(self, obj):
        return obj.n_students

    @admin.display(description=_("Свободно мест"))
    def places(self, obj):
        free = obj.capacity - obj.n_students
        color = "#dc3545" if free <= 0 else "#198754"
        return format_html('<b style="color:{}">{} / {}</b>', color, free, obj.capacity)

    @admin.display(description=_("Преподаватели"))
    def teachers(self, obj):
        return ", ".join(t.get_full_name() for t in obj.instructors.all()) or "—"


@admin.register(Enrollment)
class EnrollmentAdmin(LoggedAdmin):
    list_display = ("student", "course", "attestation1", "attestation2", "final_exam", "total_score", "status")
    list_filter = (EnrollmentStatusFilter, "course", "student__school", "student__year_of_study")
    search_fields = ("student__username", "student__last_name", "course__name")
    autocomplete_fields = ("student", "course")

    @admin.display(description=_("Итого"))
    def total_score(self, obj):
        return obj.total if obj.total is not None else "—"

    @admin.display(description=_("Статус"))
    def status(self, obj):
        if obj.final_exam is None:
            return _("Идёт")
        return format_html(_('<b style="color:#dc3545">Не сдал</b>')) if obj.is_failed else \
            format_html(_('<b style="color:#198754">Сдал</b>'))


# ─── Заявки, новости, сообщения ─────────────────────────

@admin.register(Request)
class RequestAdmin(LoggedAdmin):
    list_display = ("sender", "short_content", "status_badge", "created_at", "reviewed_by")
    list_filter = ("status", "created_at", "sender__role")
    search_fields = ("content", "sender__username", "sender__last_name")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "reviewed_by")
    actions = ["approve", "reject"]

    STATUS_COLORS = {"PENDING": "#6c757d", "APPROVED": "#198754", "REJECTED": "#dc3545"}

    @admin.display(description=_("Заявка"))
    def short_content(self, obj):
        return obj.content[:60]

    @admin.display(description=_("Статус"), ordering="status")
    def status_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:12px">{}</span>',
            self.STATUS_COLORS[obj.status], obj.get_status_display(),
        )

    def _review(self, request, queryset, status, label):
        queryset = queryset.filter(status=Request.Status.PENDING)  # уже рассмотренные не трогаем
        for req in queryset:
            log(request, f"Заявка {label}: «{req.content[:40]}»")
            # отправитель получает сообщение о решении
            Message.objects.create(sender=request.user, receiver=req.sender,
                                   text=f"Ваша заявка {label}: «{req.content[:100]}»")
        count = queryset.update(status=status, reviewed_by=request.user)
        self.message_user(request, _("Рассмотрено заявок: {}").format(count))

    @admin.action(description=_("Одобрить выбранные заявки"), permissions=["change"])
    def approve(self, request, queryset):
        self._review(request, queryset, Request.Status.APPROVED, "одобрена")  # журнал и сообщение студенту — на русском

    @admin.action(description=_("Отклонить выбранные заявки"), permissions=["change"])
    def reject(self, request, queryset):
        self._review(request, queryset, Request.Status.REJECTED, "отклонена")


@admin.register(News)
class NewsAdmin(LoggedAdmin):
    list_display = ("title", "author", "is_published", "created_at")
    list_filter = ("is_published", "created_at")
    list_editable = ("is_published",)
    search_fields = ("title", "content")
    exclude = ("author",)

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user  # автор — тот, кто опубликовал
        super().save_model(request, obj, form, change)


@admin.register(Message)
class MessageAdmin(LoggedAdmin):
    list_display = ("sender", "receiver", "short_text", "sent_at")
    search_fields = ("text", "sender__username", "receiver__username")
    list_filter = ("sent_at",)

    @admin.display(description=_("Текст"))
    def short_text(self, obj):
        return obj.text[:60]


# ─── Журнал (только чтение) ─────────────────────────────

@admin.register(LogRecord)
class LogRecordAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "user", "action")
    list_filter = ("timestamp", "user")
    search_fields = ("action", "user__username")
    date_hierarchy = "timestamp"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ─── Расписание, посещаемость, библиотека, задачи ────────

@admin.register(Session)
class SessionAdmin(LoggedAdmin):
    list_display = ("course", "kind", "day_of_week", "start_time", "end_time", "room")
    list_filter = ("kind", "day_of_week", "course")
    search_fields = ("course__name", "course__code", "room")


@admin.register(Attendance)
class AttendanceAdmin(LoggedAdmin):
    list_display = ("student", "session", "date", "status")
    list_filter = ("status", "date", "session__course")
    search_fields = ("student__username", "student__last_name")
    date_hierarchy = "date"


@admin.register(LibraryBook)
class LibraryBookAdmin(LoggedAdmin):
    list_display = ("title", "author", "isbn", "copies", "available_now")
    search_fields = ("title", "author", "isbn")

    @admin.display(description=_("Свободно"))
    def available_now(self, obj):
        return obj.available


@admin.register(LibraryLoan)
class LibraryLoanAdmin(LoggedAdmin):
    list_display = ("book", "user", "borrowed_at", "due_at", "returned_at")
    list_filter = ("returned_at", "due_at")
    search_fields = ("book__title", "user__username")
    autocomplete_fields = ("book", "user")


@admin.register(Task)
class TaskAdmin(LoggedAdmin):
    list_display = ("title", "due_date", "priority", "done")
    list_filter = ("priority", "done")
    search_fields = ("title",)
    list_editable = ("done",)


# ─── Токены аутентификации ──────────────────────────────

class TokenStateFilter(admin.SimpleListFilter):
    title = _("состояние токена")
    parameter_name = "state"

    def lookups(self, request, model_admin):
        return [("active", _("действует")), ("expired", _("истёк"))]

    def queryset(self, request, queryset):
        border = timezone.now() - tokens.lifetime()
        if self.value() == "active":
            return queryset.filter(created__gt=border)
        if self.value() == "expired":
            return queryset.filter(created__lte=border)
        return queryset


class TokensByUser(QuerySet):
    """У TokenProxy в панели pk = id пользователя, поэтому отмеченные строки ищем по user_id."""

    def filter(self, *args, **kwargs):
        if "pk__in" in kwargs:
            kwargs["user_id__in"] = kwargs.pop("pk__in")
        return super().filter(*args, **kwargs)


admin.site.unregister(TokenProxy)  # вместо стандартной страницы DRF


@admin.register(TokenProxy)
class TokenAdmin(admin.ModelAdmin):
    """Кто вошёл по токену, когда он истекает, и кнопка «Отозвать». Полный ключ не показывается."""

    list_display = ("user", "role", "masked_key", "issued", "expires", "state")
    list_display_links = None
    list_filter = (TokenStateFilter, "user__role")
    search_fields = ("user__username", "user__last_name")
    actions = ["revoke_tokens"]

    def get_queryset(self, request):
        return TokensByUser(self.model).select_related("user").order_by("-created")

    def has_add_permission(self, request):
        return False  # токен выдаётся только при входе

    def has_change_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)  # отзыв только своим действием — он пишет в журнал
        actions.pop("export_csv", None)       # ключи токенов не выгружаются
        return actions

    @admin.display(description=_("Роль"), ordering="user__role")
    def role(self, obj):
        return obj.user.get_role_display()

    @admin.display(description=_("Токен"))
    def masked_key(self, obj):
        return f"••••{obj.key[-4:]}"

    @admin.display(description=_("Выдан"), ordering="created")
    def issued(self, obj):
        return timezone.localtime(obj.created).strftime("%d.%m.%Y %H:%M")

    @admin.display(description=_("Истекает"))
    def expires(self, obj):
        return timezone.localtime(tokens.expires_at(obj)).strftime("%d.%m.%Y %H:%M")

    @admin.display(description=_("Статус"))
    def state(self, obj):
        if tokens.is_expired(obj):
            return format_html('<b style="color:#dc3545">{}</b>', _("истёк"))
        return format_html('<b style="color:#198754">{}</b>', _("действует"))

    @admin.action(description=_("Отозвать выбранные токены"), permissions=["delete"])
    def revoke_tokens(self, request, queryset):
        count = tokens.revoke([t.user for t in queryset], "отозван админом", actor=request.user)
        self.message_user(request, _("Отозвано токенов: {}").format(count), messages.WARNING)
