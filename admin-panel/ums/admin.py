from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Count
from django.utils.html import format_html

from .models import Course, Enrollment, LogRecord, Message, News, Request, User

admin.site.site_header = "University Management System"
admin.site.site_title = "UMS Admin"
admin.site.index_title = "Панель управления"


def log(request, action):
    LogRecord.objects.create(user=request.user, action=action)


class LoggedAdmin(admin.ModelAdmin):
    """Каждое создание, изменение и удаление через панель пишется в журнал."""

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        verb = "Изменено" if change else "Создано"
        log(request, f"{verb}: {obj._meta.verbose_name} «{obj}»")

    def delete_model(self, request, obj):
        log(request, f"Удалено: {obj._meta.verbose_name} «{obj}»")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            log(request, f"Удалено: {obj._meta.verbose_name} «{obj}»")
        super().delete_queryset(request, queryset)


# ─── Пользователи ────────────────────────────────────────

@admin.register(User)
class UserAdmin(LoggedAdmin, BaseUserAdmin):
    list_display = ("username", "full_name", "role_badge", "school", "major", "gpa", "is_active")
    list_filter = ("role", "school", "is_active", "year_of_study")
    search_fields = ("username", "first_name", "last_name", "email", "major")
    ordering = ("role", "last_name")
    actions = ["block_users", "unblock_users"]

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Данные университета", {"fields": ("role", "school")}),
        ("Студент", {"fields": ("major", "year_of_study", "gpa"), "classes": ("collapse",)}),
        ("Преподаватель", {"fields": ("title", "h_index"), "classes": ("collapse",)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Данные университета", {"fields": ("first_name", "last_name", "email", "role", "school")}),
    )

    ROLE_COLORS = {"ADMIN": "#dc3545", "MANAGER": "#fd7e14", "TEACHER": "#0d6efd", "STUDENT": "#198754"}

    @admin.display(description="ФИО", ordering="last_name")
    def full_name(self, obj):
        return obj.get_full_name() or "—"

    @admin.display(description="Роль", ordering="role")
    def role_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:12px">{}</span>',
            self.ROLE_COLORS.get(obj.role, "#6c757d"), obj.get_role_display(),
        )

    @admin.action(description="Заблокировать выбранных")
    def block_users(self, request, queryset):
        queryset = queryset.exclude(pk=request.user.pk)  # себя заблокировать нельзя
        for user in queryset:
            log(request, f"Заблокирован пользователь «{user}»")
        count = queryset.update(is_active=False)
        self.message_user(request, f"Заблокировано: {count}", messages.WARNING)

    @admin.action(description="Разблокировать выбранных")
    def unblock_users(self, request, queryset):
        for user in queryset:
            log(request, f"Разблокирован пользователь «{user}»")
        count = queryset.update(is_active=True)
        self.message_user(request, f"Разблокировано: {count}")


# ─── Курсы и записи ──────────────────────────────────────

class EnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 0
    fields = ("student", "attestation1", "attestation2", "final_exam", "total_score")
    readonly_fields = ("total_score",)
    autocomplete_fields = ("student",)

    @admin.display(description="Итого")
    def total_score(self, obj):
        return obj.total if obj.pk else "—"


@admin.register(Course)
class CourseAdmin(LoggedAdmin):
    list_display = ("name", "credits", "target_major", "target_year", "students_count", "places", "teachers")
    list_filter = ("credits", "target_major", "target_year")
    search_fields = ("name",)
    filter_horizontal = ("instructors",)
    inlines = [EnrollmentInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n_students=Count("enrollments", distinct=True))

    @admin.display(description="Студентов", ordering="n_students")
    def students_count(self, obj):
        return obj.n_students

    @admin.display(description="Свободно мест")
    def places(self, obj):
        free = obj.capacity - obj.n_students
        color = "#dc3545" if free <= 0 else "#198754"
        return format_html('<b style="color:{}">{} / {}</b>', color, free, obj.capacity)

    @admin.display(description="Преподаватели")
    def teachers(self, obj):
        return ", ".join(t.get_full_name() for t in obj.instructors.all()) or "—"


@admin.register(Enrollment)
class EnrollmentAdmin(LoggedAdmin):
    list_display = ("student", "course", "attestation1", "attestation2", "final_exam", "total_score", "status")
    list_filter = ("course",)
    search_fields = ("student__username", "student__last_name", "course__name")
    autocomplete_fields = ("student", "course")

    @admin.display(description="Итого")
    def total_score(self, obj):
        return obj.total if obj.total is not None else "—"

    @admin.display(description="Статус")
    def status(self, obj):
        if obj.final_exam is None:
            return "Идёт"
        return format_html('<b style="color:#dc3545">Не сдал</b>') if obj.is_failed else \
            format_html('<b style="color:#198754">Сдал</b>')


# ─── Заявки, новости, сообщения ─────────────────────────

@admin.register(Request)
class RequestAdmin(LoggedAdmin):
    list_display = ("sender", "short_content", "status_badge", "created_at", "reviewed_by")
    list_filter = ("status", "created_at")
    search_fields = ("content", "sender__username", "sender__last_name")
    readonly_fields = ("created_at", "reviewed_by")
    actions = ["approve", "reject"]

    STATUS_COLORS = {"PENDING": "#6c757d", "APPROVED": "#198754", "REJECTED": "#dc3545"}

    @admin.display(description="Заявка")
    def short_content(self, obj):
        return obj.content[:60]

    @admin.display(description="Статус", ordering="status")
    def status_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:12px">{}</span>',
            self.STATUS_COLORS[obj.status], obj.get_status_display(),
        )

    def _review(self, request, queryset, status, label):
        for req in queryset:
            log(request, f"Заявка {label}: «{req.content[:40]}»")
        count = queryset.update(status=status, reviewed_by=request.user)
        self.message_user(request, f"{label.capitalize()}: {count}")

    @admin.action(description="Одобрить выбранные заявки")
    def approve(self, request, queryset):
        self._review(request, queryset, Request.Status.APPROVED, "одобрена")

    @admin.action(description="Отклонить выбранные заявки")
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

    @admin.display(description="Текст")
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
